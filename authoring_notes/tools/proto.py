"""Prototype estimators used only for Phase-1 identifiability / threshold experiments."""

from __future__ import annotations

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla
from scipy.optimize import minimize

from ttmodel import T_REF_C, play_operator, thermal_state


def design(force, sens, hyst, absolute_interaction=False):
    ds = sens - T_REF_C
    inter = force * (sens if absolute_interaction else ds)
    return np.column_stack([np.ones_like(force), force, ds, inter, hyst])


def play_no_unload(force, w, h0):
    h = np.empty_like(force)
    prev = h0
    h[0] = prev
    for k in range(1, force.size):
        prev = max(prev, force[k] - w)
        h[k] = prev
    return h


def calibrate(sessions, noise, tau_bounds=(1.0, 12.0), w_bounds=(0.2, 3.0), hyst_fn=play_operator,
              dt_scale=1.0, use_hyst=True):
    """sessions: list of dict(F, T, t_s, Y). Returns (coef (5,C), tau, w, rms per channel)."""
    wts = 1.0 / np.asarray(noise)

    def build(tau, w):
        xs, ys = [], []
        for s in sessions:
            S = thermal_state(s["T"], s["t_s"] * dt_scale, tau, s["T"][0])
            H = hyst_fn(s["F"], w, 0.0) if use_hyst else np.zeros_like(s["F"])
            xs.append(design(s["F"], S, H))
            ys.append(s["Y"])
        return np.vstack(xs), np.vstack(ys)

    def cost(theta):
        tau = float(np.clip(theta[0], *tau_bounds))
        w = float(np.clip(theta[1], *w_bounds))
        X, Y = build(tau, w)
        if not use_hyst:
            X = X[:, :4]
        coef, *_ = np.linalg.lstsq(X, Y, rcond=None)
        res = (Y - X @ coef) * wts[None, :]
        return float(np.sum(res ** 2))

    best = None
    for tau in np.geomspace(tau_bounds[0], tau_bounds[1], 14):
        for w in np.linspace(w_bounds[0], w_bounds[1], 8):
            c = cost((tau, w))
            if best is None or c < best[0]:
                best = (c, tau, w)
    r = minimize(cost, x0=[best[1], best[2]], method="Nelder-Mead",
                 options={"xatol": 1e-4, "fatol": 1e-6, "maxiter": 400})
    tau = float(np.clip(r.x[0], *tau_bounds))
    w = float(np.clip(r.x[1], *w_bounds))
    X, Y = build(tau, w)
    if not use_hyst:
        X = X[:, :4]
    coef, *_ = np.linalg.lstsq(X, Y, rcond=None)
    if not use_hyst:
        coef = np.vstack([coef, np.zeros((1, Y.shape[1]))])
        X = np.column_stack([X, np.zeros(X.shape[0])])
    rms = np.sqrt(np.mean((Y - X @ coef) ** 2, axis=0))
    return coef, tau, w, rms


def invert_samples(Y, coef, w, noise, h0, f0=0.0, s0=0.0, absolute_interaction=False,
                   unload_branch=True):
    """Per-sample branch-aware Gauss-Newton for (F_k, s_k). Returns F, S, H, var_s."""
    b, af, at, q, r = coef
    wt = 1.0 / np.asarray(noise)
    n = Y.shape[0]
    F = np.empty(n)
    s_out = np.empty(n)
    H = np.empty(n)
    var_s = np.empty(n)
    hprev = h0
    f_cur, s_cur = f0, s0
    tq = T_REF_C if absolute_interaction else 0.0

    def solve(y, branch, f, s):
        for _ in range(6):
            if branch == 0:
                h, dh = hprev, 0.0
            elif branch == 1:
                h, dh = f - w, 1.0
            else:
                h, dh = f + w, 1.0
            pred = b + af * f + at * s + q * f * (s + tq) + r * h
            e = (y - pred) * wt
            J = np.column_stack([(af + q * (s + tq) + r * dh) * wt, (at + q * f) * wt])
            step, *_ = np.linalg.lstsq(J, e, rcond=None)
            f += step[0]
            s += step[1]
            if abs(step[0]) < 1e-9 and abs(step[1]) < 1e-9:
                break
        if branch == 0:
            h = hprev
        elif branch == 1:
            h = f - w
        else:
            h = f + w
        pred = b + af * f + at * s + q * f * (s + tq) + r * h
        cost = float(np.sum(((y - pred) * wt) ** 2))
        J = np.column_stack([(af + q * (s + tq) + r * (branch != 0)) * wt, (at + q * f) * wt])
        cov = np.linalg.inv(J.T @ J)
        return f, s, h, cost, cov[1, 1]

    for k in range(n):
        y = Y[k]
        cands = []
        branches = (0, 1, 2) if unload_branch else (0, 1)
        for br in branches:
            f, s, h, c, vs = solve(y, br, f_cur, s_cur)
            if br == 0:
                ok = abs(f - hprev) <= w + 1e-9
            elif br == 1:
                ok = f - w >= hprev - 1e-9
            else:
                ok = f + w <= hprev + 1e-9
            cands.append((not ok, c, f, s, h, vs))
        cands.sort(key=lambda z: (z[0], z[1]))
        _, _, f_cur, s_cur, h, vs = cands[0]
        F[k], s_out[k], H[k], var_s[k] = f_cur, s_cur, h, vs
        hprev = h
    return F, s_out + T_REF_C, H, var_s


def estimate_initial(Y, coef, noise, n0=20):
    """With F = 0 on the first n0 samples: shared H0, per-sample s_k (linear LS)."""
    b, af, at, q, r = coef
    wt = 1.0 / np.asarray(noise)
    C = Y.shape[1]
    rows, rhs = [], []
    for k in range(n0):
        for j in range(C):
            row = np.zeros(n0 + 1)
            row[k] = at[j] * wt[j]
            row[n0] = r[j] * wt[j]
            rows.append(row)
            rhs.append((Y[k, j] - b[j]) * wt[j])
    sol, *_ = np.linalg.lstsq(np.array(rows), np.array(rhs), rcond=None)
    return float(sol[n0]), float(sol[0])


def alphas(t_s, tau):
    return np.exp(-np.diff(t_s) / tau)


def deconv_naive(S, t_s, tau):
    a = alphas(t_s, tau)
    T = np.empty_like(S)
    T[1:] = (S[1:] - a * S[:-1]) / (1.0 - a)
    T[0] = T[1]
    return T


def deconv_tikhonov(S_hat, var_s, t_s, tau, lam_q=0.5, l1=False, iters=8, eps=0.05):
    """Smooth S so that T = D S has small first differences (L2 or IRLS-L1/TV)."""
    n = S_hat.size
    a = alphas(t_s, tau)
    # D: (n-1, n), T_k = (S_k - a_k S_{k-1}) / (1 - a_k), k=1..n-1
    g = 1.0 / (1.0 - a)
    D = sp.diags([-a * g, g], [0, 1], shape=(n - 1, n))
    L = sp.diags([-np.ones(n - 2), np.ones(n - 2)], [0, 1], shape=(n - 2, n - 1))
    LD = (L @ D).tocsr()
    Wd = sp.diags(1.0 / var_s)
    rw = np.ones(n - 2)
    S = S_hat.copy()
    for _ in range(iters if l1 else 1):
        R = sp.diags(rw / lam_q ** 2)
        A = (Wd + LD.T @ R @ LD).tocsc()
        S = spla.spsolve(A, Wd @ S_hat)
        if l1:
            dT = LD @ S
            rw = 1.0 / np.sqrt(dT ** 2 + eps ** 2) * eps
    T = np.empty(n)
    T[1:] = D @ S
    T[0] = T[1]
    return T, S


def moving_average(x, win):
    k = np.ones(win) / win
    pad = win // 2
    xp = np.pad(x, pad, mode="edge")
    return np.convolve(xp, k, mode="valid")[: x.size]


def nrmse(est, true, span):
    return float(np.sqrt(np.mean((est - true) ** 2)) / span)
