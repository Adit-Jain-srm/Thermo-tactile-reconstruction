"""Authoring-side reference forward model for the thermo-tactile sensor.

This module is the single source of truth used by the dataset generator.
It is NOT shipped in the task image and is NOT imported by the Oracle or the
verifier (each of those carries its own independent implementation written
from environment/specs/forward_model.md).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

T_REF_C = 25.0
CHANNELS = ("pz_a", "pz_b", "th", "cap")


@dataclass
class DeviceParams:
    device_id: str
    tau_s: float
    w_n: float
    b: np.ndarray       # offset [mV]
    a_f: np.ndarray     # force gain [mV/N]
    a_t: np.ndarray     # temperature gain [mV/degC]
    q: np.ndarray       # force x temperature interaction [mV/(N degC)]
    r: np.ndarray       # hysteresis-state gain [mV/N]
    extra: dict = field(default_factory=dict)

    def coeff_matrix(self) -> np.ndarray:
        """(5, C) matrix with rows b, a_f, a_t, q, r."""
        return np.vstack([self.b, self.a_f, self.a_t, self.q, self.r])


def play_operator(force: np.ndarray, w: float, h0: float) -> np.ndarray:
    """Backlash/play operator: H_0 = h0, H_k = clip(H_{k-1}, F_k - w, F_k + w)."""
    h = np.empty_like(force, dtype=float)
    prev = float(h0)
    h[0] = prev
    for k in range(1, force.size):
        f = force[k]
        lo, hi = f - w, f + w
        if prev < lo:
            prev = lo
        elif prev > hi:
            prev = hi
        h[k] = prev
    return h


def thermal_state(temp: np.ndarray, t_s: np.ndarray, tau: float, s0: float) -> np.ndarray:
    """S_0 = s0; S_k = a_k S_{k-1} + (1 - a_k) T_k with a_k = exp(-(t_k - t_{k-1}) / tau)."""
    s = np.empty_like(temp, dtype=float)
    s[0] = s0
    dts = np.diff(t_s)
    alphas = np.exp(-dts / tau)
    prev = float(s0)
    for k in range(1, temp.size):
        a = alphas[k - 1]
        prev = a * prev + (1.0 - a) * temp[k]
        s[k] = prev
    return s


def observe(p: DeviceParams, force: np.ndarray, sens: np.ndarray, hyst: np.ndarray) -> np.ndarray:
    """Noise-free channel response, shape (N, C)."""
    ds = sens - T_REF_C
    return (
        p.b[None, :]
        + force[:, None] * p.a_f[None, :]
        + ds[:, None] * p.a_t[None, :]
        + (force * ds)[:, None] * p.q[None, :]
        + hyst[:, None] * p.r[None, :]
    )


def simulate(p: DeviceParams, force, temp, t_s, s0, h0, noise_sd, rng):
    sens = thermal_state(temp, t_s, p.tau_s, s0)
    hyst = play_operator(force, p.w_n, h0)
    y = observe(p, force, sens, hyst)
    y = y + rng.normal(0.0, 1.0, size=y.shape) * np.asarray(noise_sd)[None, :]
    return y, sens, hyst


# ---------------------------------------------------------------------------
# Trajectory primitives
# ---------------------------------------------------------------------------

def smooth_ramp(n: int) -> np.ndarray:
    """Raised-cosine 0->1 profile of n samples (n >= 1), excluding the start value."""
    if n <= 0:
        return np.zeros(0)
    x = np.arange(1, n + 1) / n
    return 0.5 - 0.5 * np.cos(math.pi * x)


class Builder:
    """Accumulates a piecewise-smooth trajectory on the nominal sample grid."""

    def __init__(self, start: float):
        self.vals = [float(start)]

    @property
    def last(self) -> float:
        return self.vals[-1]

    def hold(self, n: int, wobble: float = 0.0, rng=None, period: float = 40.0):
        if n <= 0:
            return self
        base = self.last
        if wobble and rng is not None:
            phase = rng.uniform(0, 2 * math.pi)
            k = np.arange(1, n + 1)
            seg = base + wobble * (np.sin(2 * math.pi * k / period + phase) - math.sin(phase))
        else:
            seg = np.full(n, base)
        self.vals.extend(seg.tolist())
        return self

    def ramp(self, target: float, n: int):
        n = max(int(n), 1)
        start = self.last
        seg = start + (target - start) * smooth_ramp(n)
        self.vals.extend(seg.tolist())
        return self

    def array(self) -> np.ndarray:
        return np.asarray(self.vals, dtype=float)
