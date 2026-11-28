"""Phase-2 simulator validation: controlled scenarios and single-effect ablations.

Each check prints PASS/FAIL with the measured quantity; exit code 1 on any FAIL.
"""

from __future__ import annotations

import sys

import numpy as np

from sessions import NOISE_MV, sample_device
from ttmodel import Builder, observe, play_operator, thermal_state

FAILS = []


def check(name, cond, detail):
    print(f"{'PASS' if cond else 'FAIL'}  {name}: {detail}")
    if not cond:
        FAILS.append(name)


rng = np.random.default_rng(11)
p = sample_device("val", rng, tau=4.0, w=2.0)
dt = 0.05

# 1. Constant force and temperature -> constant noise-free output, S == T, H == h0.
n = 400
t = np.arange(n) * dt
F = np.full(n, 8.0)
T = np.full(n, 35.0)
S = thermal_state(T, t, p.tau_s, 35.0)
H = play_operator(F, p.w_n, 8.0)
Y = observe(p, F, S, H)
check("constant inputs", np.ptp(Y, axis=0).max() < 1e-9 and np.allclose(S, 35.0) and np.allclose(H, 8.0),
      f"max ptp {np.ptp(Y, axis=0).max():.2e}")

# 2. Force ramp at reference temperature: response linear in F once H tracks F - w.
F = np.linspace(0, 20, n)
T = np.full(n, 25.0)
H = play_operator(F, p.w_n, 0.0)
Y = observe(p, F, thermal_state(T, t, p.tau_s, 25.0), H)
tail = F > p.w_n + 0.1
slope = np.polyfit(F[tail], Y[tail, 0], 1)[0]
check("force ramp slope", abs(slope - (p.a_f[0] + p.r[0])) < 1e-9,
      f"slope {slope:.4f} vs k_F+k_H {p.a_f[0] + p.r[0]:.4f}")
check("force ramp dead band", np.allclose(H[F <= p.w_n], 0.0), "H frozen at 0 until F exceeds w")

# 3. Load then unload: hysteresis loop (same F, different outputs on the two branches).
fb = Builder(0.0).ramp(20.0, 200).ramp(0.0, 200)
F = fb.array()
m = F.size
tt = np.arange(m) * dt
H = play_operator(F, p.w_n, 0.0)
Y = observe(p, F, np.full(m, 25.0), H)
k_up = np.argmin(np.abs(F[:200] - 10.0))
k_dn = 200 + np.argmin(np.abs(F[200:] - 10.0))
gap = Y[k_dn, 0] - Y[k_up, 0]
check("hysteresis loop", abs(gap - 2 * p.w_n * p.r[0]) < 0.05 * 2 * p.w_n * p.r[0],
      f"branch gap {gap:.3f} mV vs 2 w k_H {2 * p.w_n * p.r[0]:.3f} mV")
check("residual memory after unload", abs(H[-1] - p.w_n) < 1e-9, f"H_end {H[-1]:.3f} == w {p.w_n:.3f}")

# 4. Thermal step: S reaches 63.2 % of the step after tau seconds.
T = np.r_[np.full(20, 25.0), np.full(n - 20, 45.0)]
S = thermal_state(T, t, p.tau_s, 25.0)
k_tau = 19 + int(round(p.tau_s / dt))
frac = (S[k_tau] - 25.0) / 20.0
check("thermal lag time constant", abs(frac - (1 - np.exp(-1))) < 0.01, f"fraction at t=tau {frac:.4f}")

# 5. Irregular sampling: a 3-sample gap uses the elapsed time, matching the dense recursion.
T = np.full(n, 45.0)
S_dense = thermal_state(T, t, p.tau_s, 25.0)
keep = np.ones(n, bool)
keep[50:53] = False
S_gap = thermal_state(T[keep], t[keep], p.tau_s, 25.0)
check("gap-aware recurrence", np.allclose(S_gap, S_dense[keep], atol=1e-12), "constant-T gap identical to dense")

# 6. Combined force & temperature: interaction term present.
F = np.full(n, 15.0)
T = np.full(n, 50.0)
Yc = observe(p, F, T, play_operator(F, p.w_n, 15.0 - p.w_n))
Yl = (p.b + p.a_f * 15.0 + p.a_t * 25.0 + p.r * (15.0 - p.w_n))
check("interaction term", np.allclose(Yc[0] - Yl, p.q * 15.0 * 25.0), f"delta {np.round(Yc[0] - Yl, 3)}")

# 7. Ablations on a realistic calibration-like trajectory: each effect must change the
#    data by many noise standard deviations.
fb = Builder(0.0)
tb = Builder(25.0)
for pk, tgt in ((12, 50), (20, 14), (6, 35), (18, 55)):
    fb.ramp(pk, 15).hold(30).ramp(pk * 0.4, 15).hold(10).ramp(0, 15).hold(30)
    tb.ramp(tgt, 10).hold(105)
F, T = fb.array(), tb.array()
m = min(F.size, T.size)
F, T = F[:m], T[:m]
tt = np.arange(m) * dt
S = thermal_state(T, tt, p.tau_s, 25.0)
H = play_operator(F, p.w_n, 0.0)
full = observe(p, F, S, H)
sig = NOISE_MV[None, :]


def snr(alt):
    return float(np.sqrt(np.mean(((full - alt) / sig) ** 2)))


p_nox = sample_device("val", np.random.default_rng(11), tau=4.0, w=2.0)
p_nox.q = np.zeros(4)
p_nodev = sample_device("other", np.random.default_rng(99), tau=6.0, w=1.2)
cases = {
    "no cross-sensitivity (k_FT=0)": observe(p_nox, F, S, H),
    "no hysteresis (H=F)": observe(p, F, S, F),
    "no thermal lag (S=T)": observe(p, F, T, H),
    "other device parameters": observe(p_nodev, F, thermal_state(T, tt, 6.0, 25.0), play_operator(F, 1.2, 0.0)),
}
for name, alt in cases.items():
    v = snr(alt)
    check(f"ablation {name}", v > 10.0, f"RMS change = {v:.1f} sigma")

sys.exit(1 if FAILS else 0)
