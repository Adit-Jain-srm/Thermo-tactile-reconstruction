"""Authoring-side trajectory designer: device parameters and session profiles."""

from __future__ import annotations

import numpy as np

from ttmodel import CHANNELS, T_REF_C, Builder, DeviceParams

FS_HZ = 20.0
DT_NS = 50_000_000

# Channel noise (1-sigma, mV) -- published in hardware_spec.json.
NOISE_MV = np.array([0.15, 0.15, 0.25, 0.12])

# Nominal coefficients per channel (pz_a, pz_b, th, cap).
NOM_B = np.array([152.0, 118.0, 405.0, 247.0])
NOM_AF = np.array([11.5, 7.8, 0.65, 4.9])
NOM_AT = np.array([0.85, -1.25, 9.2, 2.1])
NOM_Q = np.array([0.032, -0.021, 0.012, 0.016])
NOM_R = np.array([9.8, 4.1, 0.55, 6.6])

TAU_BOUNDS = (1.0, 12.0)
W_BOUNDS = (0.2, 4.0)

# Band edges used to keep reference trajectories away from event thresholds.
COLD_LEVELS = (11.0, 14.0)
WARM_LEVELS = (26.0, 32.0)
HOT_LEVELS = (47.0, 57.0)


def sample_device(device_id: str, rng: np.random.Generator, tau=None, w=None, q_scale=1.0) -> DeviceParams:
    def jitter(nom, rel):
        return nom * (1.0 + rng.uniform(-rel, rel, size=nom.shape))

    return DeviceParams(
        device_id=device_id,
        tau_s=float(tau if tau is not None else rng.uniform(2.5, 6.5)),
        w_n=float(w if w is not None else rng.uniform(1.5, 3.0)),
        b=NOM_B + rng.uniform(-25.0, 25.0, size=4),
        a_f=jitter(NOM_AF, 0.25),
        a_t=jitter(NOM_AT, 0.25),
        q=jitter(NOM_Q, 0.30) * q_scale,
        r=jitter(NOM_R, 0.30),
    )


def sec(x: float) -> int:
    return max(int(round(x * FS_HZ)), 1)


# ---------------------------------------------------------------------------
# Force primitives
# ---------------------------------------------------------------------------

def press(fb: Builder, rng, peak, up_s, hold_s, down_s, minor_loop=False, wobble=0.15):
    fb.ramp(peak, sec(up_s))
    fb.hold(sec(hold_s), wobble=wobble * peak / 10.0, rng=rng)
    if minor_loop:
        low = peak * rng.uniform(0.3, 0.65)
        fb.ramp(low, sec(rng.uniform(0.4, 1.2)))
        fb.hold(sec(rng.uniform(0.3, 1.0)))
        fb.ramp(peak * rng.uniform(0.75, 1.05), sec(rng.uniform(0.4, 1.2)))
        fb.hold(sec(rng.uniform(0.3, 1.0)), wobble=wobble * peak / 10.0, rng=rng)
    fb.ramp(0.0, sec(down_s))


def rest(fb: Builder, n: int):
    fb.hold(n)


def level(rng, band):
    lo, hi = band
    return float(rng.uniform(lo, hi))


def align(a: Builder, b: Builder, rng=None, wobble=0.0):
    """Pad the shorter builder with a hold so both have equal length."""
    na, nb = len(a.vals), len(b.vals)
    if na < nb:
        a.hold(nb - na, wobble=wobble, rng=rng)
    elif nb < na:
        b.hold(na - nb, wobble=wobble, rng=rng)


# ---------------------------------------------------------------------------
# Calibration sessions (labelled; start: F0 = 0, S0 = T0, H0 = 0)
# ---------------------------------------------------------------------------

def cal_force_sweep(rng):
    t0 = rng.uniform(24.0, 26.5)
    fb, tb = Builder(0.0), Builder(t0)
    rest(fb, sec(2.0))
    peaks = rng.permutation([3.0, 6.0, 9.5, 13.0, 17.0, 21.0, 24.0])
    for i, pk in enumerate(peaks):
        press(fb, rng, pk * rng.uniform(0.93, 1.0), rng.uniform(0.5, 2.0), rng.uniform(0.8, 2.5),
              rng.uniform(0.5, 2.0), minor_loop=(i % 2 == 0))
        rest(fb, sec(rng.uniform(1.0, 2.5)))
    tb.hold(len(fb.vals) - 1, wobble=0.6, rng=rng, period=400.0)
    return fb.array(), tb.array()


def cal_thermal_sweep(rng):
    t0 = rng.uniform(22.0, 27.0)
    fb, tb = Builder(0.0), Builder(t0)
    tb.hold(sec(3.0))
    targets = [level(rng, HOT_LEVELS), level(rng, WARM_LEVELS), level(rng, COLD_LEVELS),
               level(rng, WARM_LEVELS), level(rng, HOT_LEVELS), level(rng, COLD_LEVELS),
               level(rng, WARM_LEVELS)]
    durations = rng.permutation([0.3, 0.6, 1.5, 3.0, 5.0, 8.0, 12.0])
    for tgt, d in zip(targets, durations):
        tb.ramp(tgt, sec(d))
        tb.hold(sec(rng.uniform(8.0, 12.0)), wobble=0.3, rng=rng, period=300.0)
    fb.hold(len(tb.vals) - 1)
    return fb.array(), tb.array()


def cal_combined(rng):
    t0 = rng.uniform(23.0, 27.0)
    fb, tb = Builder(0.0), Builder(t0)
    rest(fb, sec(2.0))
    tb.hold(sec(2.0))
    for band in (COLD_LEVELS, HOT_LEVELS, WARM_LEVELS, HOT_LEVELS, COLD_LEVELS):
        tb.ramp(level(rng, band), sec(rng.uniform(1.0, 4.0)))
        tb.hold(sec(9.0), wobble=0.3, rng=rng, period=250.0)
        fb.hold(len(tb.vals) - len(fb.vals) - sec(5.0))
        for _ in range(2):
            press(fb, rng, rng.uniform(4.0, 24.0), rng.uniform(0.4, 1.2), rng.uniform(0.3, 0.8),
                  rng.uniform(0.4, 1.2), minor_loop=bool(rng.random() < 0.5))
            rest(fb, sec(0.3))
        align(fb, tb)
    align(fb, tb)
    return fb.array(), tb.array()


def cal_mixed(rng):
    t0 = rng.uniform(23.0, 27.0)
    fb, tb = Builder(0.0), Builder(t0)
    rest(fb, sec(2.0))
    tb.hold(sec(2.0))
    while len(tb.vals) < sec(70.0):
        band = (COLD_LEVELS, WARM_LEVELS, HOT_LEVELS)[int(rng.integers(0, 3))]
        start = len(tb.vals)
        tb.ramp(level(rng, band), sec(rng.uniform(0.4, 3.0)))
        tb.hold(sec(rng.uniform(4.0, 9.0)), wobble=0.4, rng=rng, period=200.0)
        fb.hold(max(start - len(fb.vals), 0) + sec(rng.uniform(0.0, 1.0)))
        press(fb, rng, rng.uniform(2.5, 24.0), rng.uniform(0.3, 1.5), rng.uniform(0.5, 2.0),
              rng.uniform(0.3, 1.5), minor_loop=bool(rng.random() < 0.6))
        align(fb, tb)
    align(fb, tb)
    return fb.array(), tb.array()


CAL_DESIGNS = (
    ("force_sweep", cal_force_sweep),
    ("thermal_sweep", cal_thermal_sweep),
    ("combined", cal_combined),
    ("mixed", cal_mixed),
)


# ---------------------------------------------------------------------------
# Field (evaluation) sessions (unlabelled; start: F0 = 0, >= 1.5 s no contact,
# T flat for the first 2 s, S0 != T0, H0 in [0, w])
# ---------------------------------------------------------------------------

def field_hot_grasp(rng):
    t0 = rng.uniform(26.0, 32.0)
    fb, tb = Builder(0.0), Builder(t0)
    rest(fb, sec(2.5))
    tb.hold(sec(2.5))
    for _ in range(4):
        # grasp a hot object: force and temperature rise together
        peak = rng.uniform(5.0, 23.0)
        hot = level(rng, HOT_LEVELS)
        up = rng.uniform(0.25, 0.8)
        hold = rng.uniform(3.0, 6.0)
        tb.ramp(hot, sec(rng.uniform(0.2, 0.7)))
        press(fb, rng, peak, up, hold, rng.uniform(0.3, 1.0), minor_loop=bool(rng.random() < 0.5))
        align(fb, tb, rng=rng, wobble=0.0)
        tb.ramp(level(rng, WARM_LEVELS), sec(rng.uniform(0.4, 2.5)))
        tb.hold(sec(rng.uniform(5.0, 8.0)), wobble=0.3, rng=rng, period=250.0)
        align(fb, tb)
    return fb.array(), tb.array()


def field_cold_handling(rng):
    t0 = rng.uniform(25.0, 31.0)
    fb, tb = Builder(0.0), Builder(t0)
    rest(fb, sec(2.0))
    tb.hold(sec(2.0))
    for i in range(4):
        cold = level(rng, COLD_LEVELS)
        tb.ramp(cold, sec(rng.uniform(0.3, 1.5)))
        tb.hold(sec(rng.uniform(4.0, 7.0)), wobble=0.3, rng=rng, period=200.0)
        fb.hold(max(len(tb.vals) - len(fb.vals) - sec(4.0), 0))
        press(fb, rng, rng.uniform(3.0, 22.0), rng.uniform(0.3, 1.0), rng.uniform(1.0, 2.5),
              rng.uniform(0.6, 2.0), minor_loop=True)
        align(fb, tb)
        tb.ramp(level(rng, WARM_LEVELS), sec(rng.uniform(0.8, 2.5)))
        tb.hold(sec(rng.uniform(3.0, 5.0)))
        align(fb, tb)
        rest(fb, sec(rng.uniform(1.0, 2.0)))
        align(fb, tb)
    return fb.array(), tb.array()


def field_mixed(rng):
    t0 = rng.uniform(24.0, 33.0)
    fb, tb = Builder(0.0), Builder(t0)
    rest(fb, sec(2.0))
    tb.hold(sec(2.0))
    order = [HOT_LEVELS, COLD_LEVELS, WARM_LEVELS, HOT_LEVELS, WARM_LEVELS, COLD_LEVELS, WARM_LEVELS]
    for band in order:
        tb.ramp(level(rng, band), sec(rng.uniform(0.25, 2.0)))
        tb.hold(sec(rng.uniform(3.5, 6.0)), wobble=0.3, rng=rng, period=200.0)
        if rng.random() < 0.75:
            fb.hold(max(len(tb.vals) - len(fb.vals) - sec(3.5), 0))
            press(fb, rng, rng.uniform(2.5, 24.0), rng.uniform(0.25, 1.2), rng.uniform(0.5, 1.5),
                  rng.uniform(0.25, 1.2), minor_loop=bool(rng.random() < 0.5))
        align(fb, tb)
    return fb.array(), tb.array()


FIELD_DESIGNS = (
    ("hot_grasp", field_hot_grasp),
    ("cold_handling", field_cold_handling),
    ("mixed", field_mixed),
)


def make_timestamps(n_nominal: int, rng, n_bursts=(5, 9), max_burst=6, jitter_ns=150_000):
    """Return (kept_indices, timestamps_ns) on a nominal 20 Hz grid with dropped bursts."""
    keep = np.ones(n_nominal, dtype=bool)
    for _ in range(int(rng.integers(n_bursts[0], n_bursts[1] + 1))):
        start = int(rng.integers(sec(3.0), n_nominal - 10))
        keep[start:start + int(rng.integers(1, max_burst + 1))] = False
    idx = np.flatnonzero(keep)
    t0 = int(1_761_000_000_000_000_000 + rng.integers(0, 4_000_000) * 1_000_000_000)
    jitter = rng.integers(-jitter_ns, jitter_ns + 1, size=n_nominal)
    jitter[0] = 0
    ts = t0 + np.arange(n_nominal, dtype=np.int64) * DT_NS + jitter
    return idx, ts[idx]


__all__ = [
    "CAL_DESIGNS", "FIELD_DESIGNS", "NOISE_MV", "CHANNELS", "T_REF_C", "TAU_BOUNDS", "W_BOUNDS",
    "sample_device", "make_timestamps", "FS_HZ",
]
