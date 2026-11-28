"""Phase-1 experiment: identifiability + accuracy of correct vs. defective estimators."""

from __future__ import annotations

import sys
import time

import numpy as np

import proto
from sessions import CAL_DESIGNS, FIELD_DESIGNS, NOISE_MV, make_timestamps, sample_device
from ttmodel import simulate

F_SPAN, T_SPAN = 25.0, 50.0


def build_session(p, design, rng, field):
    F, T = design(rng)
    idx, ts = make_timestamps(F.size, rng)
    F, T = F[idx], T[idx]
    t_s = (ts - ts[0]) * 1e-9
    if field:
        s0 = T[0] + rng.choice([-1, 1]) * rng.uniform(3.0, 10.0)
        h0 = rng.uniform(0.5, 1.0) * p.w_n
    else:
        s0, h0 = T[0], 0.0
    Y, S, H = simulate(p, F, T, t_s, s0, h0, NOISE_MV, rng)
    return dict(F=F, T=T, t_s=t_s, Y=Y, S=S, H=H, s0=s0, h0=h0)


def run(seed):
    rng = np.random.default_rng(seed)
    p = sample_device(f"dev{seed}", rng)
    cal = [build_session(p, d, rng, False) for _, d in CAL_DESIGNS]
    fld = [build_session(p, d, rng, True) for _, d in FIELD_DESIGNS]
    t0 = time.time()
    coef, tau, w, rms = proto.calibrate(cal, NOISE_MV)
    tcal = time.time() - t0
    out = {"tau_true": p.tau_s, "tau_est": tau, "w_true": p.w_n, "w_est": w,
           "rms_ratio": (rms / NOISE_MV).round(3).tolist(), "tcal": tcal}

    variants = {}

    def recon(name, coef_=coef, tau_=tau, w_=w, h0_mode="est", absint=False, unload=True,
              tmode="tik", lam=0.5):
        errsF, errsT, Fs, Ts = [], [], [], []
        for s in fld:
            h0, s0 = proto.estimate_initial(s["Y"], coef_, NOISE_MV)
            if h0_mode == "zero":
                h0 = 0.0
            F, S, H, vs = proto.invert_samples(s["Y"], coef_, w_, NOISE_MV, h0, 0.0, s0,
                                               absolute_interaction=absint, unload_branch=unload)
            if tmode == "naive":
                T = proto.deconv_naive(S, s["t_s"], tau_)
            elif tmode == "none":
                T = S
            elif tmode == "ma":
                T = proto.moving_average(proto.deconv_naive(S, s["t_s"], tau_), 11)
            elif tmode == "tv":
                T, _ = proto.deconv_tikhonov(S, vs, s["t_s"], tau_, lam_q=lam, l1=True)
            else:
                T, _ = proto.deconv_tikhonov(S, vs, s["t_s"], tau_, lam_q=lam)
            F = np.clip(F, 0, None)
            T = np.clip(T, 10, 60)
            Fs.append(F)
            Ts.append(T)
        Fa, Ta = np.concatenate(Fs), np.concatenate(Ts)
        Ft = np.concatenate([s["F"] for s in fld])
        Tt = np.concatenate([s["T"] for s in fld])
        St = np.concatenate([s["S"] for s in fld])
        dF = np.concatenate([np.gradient(s["F"], s["t_s"]) for s in fld])
        sl_unload = dF < -1.0
        sl_trans = np.abs(Tt - St) > 2.0
        sl_comb = sl_trans & (Ft > 2.0)
        variants[name] = dict(
            F=round(proto.nrmse(Fa, Ft, F_SPAN) * 100, 2),
            T=round(proto.nrmse(Ta, Tt, T_SPAN) * 100, 2),
            F_unl=round(proto.nrmse(Fa[sl_unload], Ft[sl_unload], F_SPAN) * 100, 2),
            T_tr=round(proto.nrmse(Ta[sl_trans], Tt[sl_trans], T_SPAN) * 100, 2),
            F_comb=round(proto.nrmse(Fa[sl_comb], Ft[sl_comb], F_SPAN) * 100, 2),
            T_comb=round(proto.nrmse(Ta[sl_comb], Tt[sl_comb], T_SPAN) * 100, 2),
            phantom=round(max(float(np.max(f[:30])) for f in Fs), 3),
            phantom_min=round(min(float(np.max(f[:30])) for f in Fs), 3),
        )

    recon("tik_l2_0.5", lam=0.5)
    recon("tik_l2_0.2", lam=0.2)
    recon("tik_l2_1.0", lam=1.0)
    recon("tv", tmode="tv", lam=0.5)
    recon("ma11", tmode="ma")
    recon("naive", tmode="naive")
    recon("lag_ignored", tmode="none")
    recon("h0_zero", h0_mode="zero")
    recon("abs_interaction", absint=True)
    # defect 3: calibrate & invert with no unloading branch
    c3, tau3, w3, _ = proto.calibrate(cal, NOISE_MV, hyst_fn=proto.play_no_unload)
    recon("no_unload", coef_=c3, tau_=tau3, w_=w3, unload=False)
    # defect 2: dt in ms (x1000) -> tau pinned at bound
    c2, tau2, w2, _ = proto.calibrate(cal, NOISE_MV, dt_scale=1000.0)
    recon("dt_ms", coef_=c2, tau_=tau2 / 1000.0, w_=w2, tmode="naive")
    out["dt_ms_tau"] = tau2
    # no hysteresis modelled at all
    c0, tau0, _, _ = proto.calibrate(cal, NOISE_MV, use_hyst=False)
    recon("no_hyst", coef_=c0, tau_=tau0, w_=0.0)
    out["variants"] = variants
    return out


if __name__ == "__main__":
    seeds = [int(x) for x in sys.argv[1:]] or [1, 2, 3]
    for sd in seeds:
        o = run(sd)
        print(f"seed {sd}: tau {o['tau_true']:.3f}->{o['tau_est']:.3f}  w {o['w_true']:.3f}->{o['w_est']:.3f}"
              f"  rms/sigma {o['rms_ratio']}  tcal {o['tcal']:.1f}s  dt_ms_tau {o['dt_ms_tau']:.2f}")
        for k, v in o["variants"].items():
            print(f"   {k:16s} {v}")
