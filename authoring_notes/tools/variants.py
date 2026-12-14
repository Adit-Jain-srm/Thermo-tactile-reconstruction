"""Run alternative-correct and weak variants of the reference pipeline and score them.

usage: python variants.py [variant ...]
"""

from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path

import numpy as np
from scipy.signal import savgol_filter

import score
from generate_dataset import TASK

ROOT = TASK.parents[1]
spec = importlib.util.spec_from_file_location("solve_impl", TASK / "solution" / "solve_impl.py")
base = importlib.util.module_from_spec(spec)
sys.modules["solve_impl"] = base
spec.loader.exec_module(base)

ORIG = {name: getattr(base, name) for name in
        ("deconvolve_temperature", "initial_states", "invert_session", "play", "Session", "read_sessions")}


def reset():
    for k, v in ORIG.items():
        setattr(base, k, v)
    base.TEMP_SMOOTHNESS_C = 0.5


def naive(S, var, t_s, tau, smooth):
    a = np.exp(-np.diff(t_s) / tau)
    T = np.empty_like(S)
    T[1:] = (S[1:] - a * S[:-1]) / (1 - a)
    T[0] = T[1]
    return T


def ma(S, var, t_s, tau, smooth, win=11):
    T = naive(S, var, t_s, tau, smooth)
    pad = win // 2
    return np.convolve(np.pad(T, pad, mode="edge"), np.ones(win) / win, mode="valid")


def savgol(S, var, t_s, tau, smooth, win=21):
    """Uniform sample-index spacing, intentionally wrong across a dropout."""
    Ss = savgol_filter(S, win, 2)
    dS = savgol_filter(S, win, 2, deriv=1) / np.median(np.diff(t_s))
    return Ss + tau * dS


def savgol_timed(S, var, t_s, tau, smooth, win=21):
    """Local quadratic derivative estimate on recorded times, including gaps."""
    width = min(win, len(S))
    surface = np.empty_like(S)
    for k in range(len(S)):
        left = min(max(0, k - width // 2), len(S) - width)
        window = slice(left, left + width)
        dt = t_s[window] - t_s[k]
        design = np.column_stack((np.ones_like(dt), dt, dt**2))
        level, slope, _ = np.linalg.lstsq(design, S[window], rcond=None)[0]
        surface[k] = level + tau * slope
    surface[0] = surface[1]
    return surface


def kalman_rts(S, var, t_s, tau, smooth, q=0.6):
    """State [T, S]; T random walk (q degC per sample), S first-order lag; RTS smoother."""
    n = S.size
    x = np.array([S[0], S[0]])
    P = np.diag([25.0, var[0]])
    xs, Ps, xp_all, Pp_all, A_all = [], [], [], [], []
    for k in range(n):
        if k > 0:
            a = math.exp(-(t_s[k] - t_s[k - 1]) / tau)
            A = np.array([[1.0, 0.0], [1 - a, a]])
            Q = np.array([[q * q, (1 - a) * q * q], [(1 - a) * q * q, (1 - a) ** 2 * q * q]])
            x = A @ x
            P = A @ P @ A.T + Q
        else:
            A = np.eye(2)
        xp_all.append(x.copy())
        Pp_all.append(P.copy())
        A_all.append(A)
        Hm = np.array([0.0, 1.0])
        Sk = Hm @ P @ Hm + var[k]
        K = P @ Hm / Sk
        x = x + K * (S[k] - Hm @ x)
        P = P - np.outer(K, Hm @ P)
        xs.append(x.copy())
        Ps.append(P.copy())
    xsm = xs[-1]
    out = np.empty(n)
    out[-1] = xsm[0]
    Psm = Ps[-1]
    for k in range(n - 2, -1, -1):
        A = A_all[k + 1]
        C = Ps[k] @ A.T @ np.linalg.inv(Pp_all[k + 1])
        xsm = xs[k] + C @ (xsm - xp_all[k + 1])
        Psm = Ps[k] + C @ (Psm - Pp_all[k + 1]) @ C.T
        out[k] = xsm[0]
    return out


def lag_ignored(S, var, t_s, tau, smooth):
    return S.copy()


def zero_h0(Y, coef, wt, n0):
    h0, ds = ORIG["initial_states"](Y, coef, wt, n0)
    return 0.0, ds


def make_invert(abs_interaction=False, sign_bug=False, lagged=False, no_hyst=False):
    def invert(Y, model, wt, h0, ds0):
        b, kf, kt, kft, kh = model.coef
        if no_hyst:
            kh = np.zeros_like(kh)
        w = model.w
        tq = 25.0 if abs_interaction else 0.0
        n = Y.shape[0]
        F, DS, var = np.zeros(n), np.zeros(n), np.zeros(n)
        hp, f, d = h0, 0.0, ds0
        DS[0] = ds0
        for k in range(1, n):
            y = Y[k]
            best = None
            branches = (0,) if lagged else (0, 1, 2)
            for br in branches:
                ff, dd = f, d
                for _ in range(8):
                    if br == 0:
                        h, dh = hp, 0.0
                    elif br == 1 or sign_bug:
                        h, dh = ff - w, 1.0
                    else:
                        h, dh = ff + w, 1.0
                    e = (y - (b + kf * ff + kt * dd + kft * ff * (dd + tq) + kh * h)) * wt
                    j1 = (kf + kft * (dd + tq) + kh * dh) * wt
                    j2 = (kt + kft * ff) * wt
                    M = np.array([[j1 @ j1, j1 @ j2], [j1 @ j2, j2 @ j2]])
                    st = np.linalg.solve(M, [j1 @ e, j2 @ e])
                    ff += st[0]
                    dd += st[1]
                if br == 0:
                    ok = abs(ff - hp) <= w
                    h = hp
                elif br == 1:
                    ok = ff - w >= hp
                    h = ff - w
                else:
                    ok = ff + w <= hp
                    h = ff - w if sign_bug else ff + w
                e = (y - (b + kf * ff + kt * dd + kft * ff * (dd + tq) + kh * h)) * wt
                c = (not ok and not lagged, float(e @ e), ff, dd, h, 1.0 / M[1, 1] * 1.0)
                if best is None or c[:2] < best[:2]:
                    best = c
            _, _, f, d, h, v = best
            if lagged:
                h = min(max(hp, f - w), f + w)
            hp = h
            F[k], DS[k], var[k] = f, d, (0.25 / 9.2) ** 2
        var[:] = np.median(var[1:]) if not np.all(var[1:] > 0) else var
        var[0] = var[1]
        return F, DS, var
    return invert


def sign_bug_play(force, w, h0):
    out = np.empty_like(force)
    h = out[0] = h0
    for k in range(1, force.size):
        f = force[k]
        if h < f - w:
            h = f - w
        elif h > f + w:
            h = f - w
        out[k] = h
    return out


def no_hyst_play(force, w, h0):
    return np.zeros_like(force)


class MsSession(ORIG["Session"]):
    @property
    def t_s(self):
        return (self.timestamp_ns - self.timestamp_ns[0]).astype(np.float64) * 1e-6


class NominalSession(ORIG["Session"]):
    @property
    def t_s(self):
        return np.arange(self.timestamp_ns.size, dtype=np.float64) * 0.05


def nominal_read(path, columns, labelled):
    out = []
    for s in ORIG["read_sessions"](path, columns, labelled):
        m = NominalSession(s.device_id, s.session_id, s.sample_index, s.timestamp_ns, s.raw)
        m.ref_force, m.ref_temp = s.ref_force, s.ref_temp
        out.append(m)
    return out


def ms_read(path, columns, labelled):
    out = []
    for s in ORIG["read_sessions"](path, columns, labelled):
        m = MsSession(s.device_id, s.session_id, s.sample_index, s.timestamp_ns, s.raw)
        m.ref_force, m.ref_temp = s.ref_force, s.ref_temp
        out.append(m)
    return out


VARIANTS = {
    "oracle": lambda: None,
    "tik_0.25": lambda: setattr(base, "TEMP_SMOOTHNESS_C", 0.25),
    "tik_1.0": lambda: setattr(base, "TEMP_SMOOTHNESS_C", 1.0),
    "tik_2.0": lambda: setattr(base, "TEMP_SMOOTHNESS_C", 2.0),
    "kalman_rts": lambda: setattr(base, "deconvolve_temperature", kalman_rts),
    "savgol21": lambda: setattr(base, "deconvolve_temperature", savgol),
    "savgol_timed": lambda: setattr(base, "deconvolve_temperature", savgol_timed),
    "ma11": lambda: setattr(base, "deconvolve_temperature", ma),
    "naive": lambda: setattr(base, "deconvolve_temperature", naive),
    "lag_ignored": lambda: setattr(base, "deconvolve_temperature", lag_ignored),
    "h0_zero": lambda: setattr(base, "initial_states", zero_h0),
    "abs_interaction": lambda: setattr(base, "invert_session", make_invert(abs_interaction=True)),
    "lagged_h": lambda: setattr(base, "invert_session", make_invert(lagged=True)),
    "sign_bug": lambda: (setattr(base, "play", sign_bug_play),
                         setattr(base, "invert_session", make_invert(sign_bug=True))),
    "no_hyst": lambda: (setattr(base, "play", no_hyst_play),
                        setattr(base, "invert_session", make_invert(no_hyst=True))),
    "nominal_dt": lambda: setattr(base, "read_sessions", nominal_read),
    "dt_ms": lambda: (setattr(base, "read_sessions", ms_read),
                      setattr(base, "deconvolve_temperature", naive)),
}

KEYS = ["F_all", "T_all", "F_session_max", "T_session_max", "F_unloading", "F_loading", "T_loading",
        "T_thermal_transient", "T_combined", "F_cross_sensitive", "T_cross_sensitive",
        "event_count_mismatch", "ev_contact_max_off", "ev_thermal_max_off"]

if __name__ == "__main__":
    names = sys.argv[1:] or list(VARIANTS)
    for name in names:
        reset()
        VARIANTS[name]()
        out = ROOT / "authoring_notes" / "dev_runs" / f"var_{name}"
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            base.main(["--data-dir", str(TASK / "environment/data"), "--spec-dir", str(TASK / "environment/specs"),
                       "--out-dir", str(out)])
        r = score.score(out)
        devmax_F = max(v for k, v in r.items() if k.startswith("F_TTS"))
        devmax_T = max(v for k, v in r.items() if k.startswith("T_TTS"))
        taus = [round(v, 2) for k, v in r.items() if k.startswith("tau_err")]
        ws = [round(v, 2) for k, v in r.items() if k.startswith("w_err")]
        rr = max(max(v) for k, v in r.items() if k.startswith("resid_ratio"))
        parts = [f"{k}={round(r[k], 3) if isinstance(r[k], float) else (len(r[k]) if isinstance(r[k], list) else r[k])}"
                 for k in KEYS]
        print(f"{name:16s} devF={devmax_F:.3f} devT={devmax_T:.3f} " + " ".join(parts)
              + f" tau%={taus} w%={ws} resid_max={rr:.3f}", flush=True)
