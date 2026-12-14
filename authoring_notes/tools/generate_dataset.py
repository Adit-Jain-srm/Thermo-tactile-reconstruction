"""Deterministic dataset generator for the thermotactile-reconstruction task.

Writes
  <task>/environment/data/{calibration.csv, evaluation.csv, devices.json}   (agent inputs)
  <task>/tests/fixtures/{ground_truth.csv, eval_timestamps.npy, device_truth.json, calibration.csv}

The private seed below never leaves authoring_notes/. Re-running this script
reproduces byte-identical files.
"""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

from sessions import (CAL_DESIGNS, FIELD_DESIGNS, NOISE_MV, TAU_BOUNDS, W_BOUNDS, make_timestamps,
                      sample_device)
from ttmodel import CHANNELS, T_REF_C, simulate

PRIVATE_SEED = 0x7E4A_91C3_5D20
TASK = Path(__file__).resolve().parents[2] / "tasks" / "thermotactile-reconstruction"

# device id, overrides (characteristic variety), hardware revision
DEVICES = [
    ("TTS-104", dict(), "B2"),
    ("TTS-117", dict(tau=6.8), "B2"),          # slow thermal path (thick encapsulation)
    ("TTS-131", dict(w=3.2), "B3"),            # large hysteresis (soft elastomer batch)
    ("TTS-142", dict(q_scale=1.8), "B3"),      # strong force-temperature interaction
    ("TTS-158", dict(tau=3.0, w=1.6), "C1"),   # fast thermal path, low hysteresis
]

# Evaluation session ids deliberately shared by two devices (ids are unique per device only).
SHARED_RUN_IDS = {("TTS-104", 0): "run_0412", ("TTS-142", 1): "run_0412",
                  ("TTS-117", 2): "run_0587", ("TTS-158", 0): "run_0587"}

F_LIMITS = (0.0, 25.0)
T_LIMITS = (10.0, 60.0)
CONTACT_ON, CONTACT_OFF = 0.5, 0.2
HOT_ON, HOT_OFF, COLD_ON, COLD_OFF = 42.0, 38.0, 18.0, 22.0


def contact_states(force):
    out, cur = [], "no_contact"
    for f in force:
        if f >= CONTACT_ON:
            cur = "contact"
        elif f <= CONTACT_OFF:
            cur = "no_contact"
        out.append(cur)
    return out


def thermal_states(temp):
    out, cur = [], None
    for t in temp:
        if t >= HOT_ON:
            cur = "hot"
        elif t <= COLD_ON:
            cur = "cold"
        elif cur == "hot" and t > HOT_OFF:
            cur = "hot"
        elif cur == "cold" and t < COLD_OFF:
            cur = "cold"
        else:
            cur = "warm"
        out.append(cur)
    return out


def runs(states, active):
    res, start = [], None
    for i, s in enumerate(states + [None]):
        if start is not None and (s != states[start]):
            res.append((start, i - 1, states[start]))
            start = None
        if start is None and s in active:
            start = i
    return res


def design_ok(F, T, t_s, field):
    """Reject designs whose reference trajectories would make events ambiguous."""
    if F.min() < F_LIMITS[0] - 1e-9 or F.max() > 24.6 or T.min() < 10.5 or T.max() > 59.5:
        return False
    if field:
        if np.any(F[: 40] > 0.0) or np.ptp(T[: 40]) > 1e-9:
            return False
    cs, ts = contact_states(F), thermal_states(T)
    for st, act in ((cs, {"contact"}), (ts, {"hot", "cold"})):
        for a, b, _ in runs(st, act):
            if b - a < 10:
                return False
    # neighbouring opposite-state runs must also be long (no flicker in the reference)
    for st in (cs, ts):
        for a, b, _ in runs(st, set(st)):
            if b - a < 6:
                return False
    return True


def build(p, design, rng, field):
    for _ in range(200):
        F, T = design(rng)
        F = np.clip(F, 0.0, None)
        idx, ts = make_timestamps(F.size, rng)
        F, T = F[idx], T[idx]
        t_s = (ts - ts[0]) * 1e-9
        if design_ok(F, T, t_s, field):
            break
    else:
        raise RuntimeError("could not build an acceptable session design")
    if field:
        s0 = T[0] + float(rng.choice([-1.0, 1.0])) * rng.uniform(3.0, 10.0)
        h0 = rng.uniform(0.5, 1.0) * p.w_n
    else:
        s0, h0 = float(T[0]), 0.0
    Y, S, H = simulate(p, F, T, t_s, s0, h0, NOISE_MV, rng)
    return dict(F=F, T=T, S=S, H=H, Y=Y, idx=idx, ts=ts, t_s=t_s, s0=s0, h0=h0)


def slice_flags(s):
    F, T, S, t_s = s["F"], s["T"], s["S"], s["t_s"]
    dF = np.zeros_like(F)
    dF[1:] = np.diff(F) / np.diff(t_s)
    loading = dF > 1.0
    unloading = dF < -1.0
    transient = np.abs(T - S) > 8.0
    combined = transient & (F > 2.0)
    cross = (F > 5.0) & (np.abs(T - T_REF_C) > 15.0)
    return dict(loading=loading, unloading=unloading, thermal_transient=transient,
                combined=combined, cross_sensitive=cross)


def fmt(x, nd):
    return f"{x:.{nd}f}"


def main():
    rng_master = np.random.default_rng(PRIVATE_SEED)
    cal_rows, eval_rows, truth_rows = [], [], []
    devices_meta, device_truth = [], {}
    used_ids = set(SHARED_RUN_IDS.values())

    def fresh_id(prefix):
        while True:
            sid = f"{prefix}_{int(rng_master.integers(100, 9999)):04d}"
            if sid not in used_ids:
                used_ids.add(sid)
                return sid

    for dev_id, overrides, rev in DEVICES:
        rng = np.random.default_rng(rng_master.integers(0, 2**63))
        p = sample_device(dev_id, rng, **overrides)
        cal_ids, eval_ids, fields_truth = [], [], []
        for kind, design in CAL_DESIGNS:
            s = build(p, design, rng, field=False)
            sid = fresh_id("cal")
            cal_ids.append(sid)
            for k in range(s["F"].size):
                cal_rows.append([dev_id, sid, int(s["idx"][k]), int(s["ts"][k]),
                                 *[fmt(v, 4) for v in s["Y"][k]], fmt(s["F"][k], 4), fmt(s["T"][k], 4)])
        for e, (kind, design) in enumerate(FIELD_DESIGNS):
            s = build(p, design, rng, field=True)
            sid = SHARED_RUN_IDS.get((dev_id, e)) or fresh_id("run")
            eval_ids.append(sid)
            flags = slice_flags(s)
            fields_truth.append(dict(session_id=sid, design=kind, s0_c=round(s["s0"], 4),
                                     h0_n=round(s["h0"], 4), samples=int(s["F"].size)))
            for k in range(s["F"].size):
                eval_rows.append([dev_id, sid, int(s["idx"][k]), int(s["ts"][k]),
                                  *[fmt(v, 4) for v in s["Y"][k]]])
                truth_rows.append([dev_id, sid, int(s["idx"][k]), int(s["ts"][k]),
                                   fmt(s["F"][k], 6), fmt(s["T"][k], 6), fmt(s["S"][k], 6),
                                   *[int(flags[n][k]) for n in ("loading", "unloading", "thermal_transient",
                                                                "combined", "cross_sensitive")]])
        devices_meta.append(dict(device_id=dev_id, hardware_revision=rev,
                                 calibration_sessions=sorted(cal_ids), evaluation_sessions=sorted(eval_ids)))
        device_truth[dev_id] = dict(
            thermal_time_constant_s=round(p.tau_s, 6), hysteresis_half_width_n=round(p.w_n, 6),
            coefficients={ch: dict(offset=round(float(p.b[j]), 6), force_gain=round(float(p.a_f[j]), 6),
                                   temp_gain=round(float(p.a_t[j]), 6),
                                   interaction_gain=round(float(p.q[j]), 6),
                                   hysteresis_gain=round(float(p.r[j]), 6))
                          for j, ch in enumerate(CHANNELS)},
            field_sessions=fields_truth,
        )

    perm_c = rng_master.permutation(len(cal_rows))
    perm_e = rng_master.permutation(len(eval_rows))
    raw_cols = [f"raw_{c}" for c in CHANNELS]
    key_cols = ["device_id", "session_id", "sample_index", "timestamp_ns"]

    data = TASK / "environment" / "data"
    fix = TASK / "tests" / "fixtures"
    data.mkdir(parents=True, exist_ok=True)
    fix.mkdir(parents=True, exist_ok=True)

    def write_csv(path, header, rows, order=None):
        with open(path, "w", newline="", encoding="utf-8") as fh:
            wr = csv.writer(fh, lineterminator="\n")
            wr.writerow(header)
            for i in (order if order is not None else range(len(rows))):
                wr.writerow(rows[i])

    write_csv(data / "calibration.csv", key_cols + raw_cols + ["ref_force_n", "ref_surface_temp_c"], cal_rows, perm_c)
    write_csv(data / "evaluation.csv", key_cols + raw_cols, eval_rows, perm_e)
    truth_rows.sort(key=lambda r: (r[0], r[1], r[2]))
    np.save(fix / "eval_timestamps.npy", np.array([r[3] for r in truth_rows], dtype=np.int64))
    write_csv(fix / "ground_truth.csv",
              key_cols[:3] + ["force_n", "surface_temp_c", "sensor_temp_c", "loading", "unloading",
                              "thermal_transient", "combined", "cross_sensitive"],
              [r[:3] + r[4:] for r in truth_rows])
    (fix / "calibration.csv").write_bytes((data / "calibration.csv").read_bytes())

    devices_json = dict(schema_version="1.0", nominal_sampling_rate_hz=20.0,
                        channels=list(CHANNELS), devices=devices_meta)
    (data / "devices.json").write_text(json.dumps(devices_json, indent=2) + "\n", encoding="utf-8", newline="\n")
    (fix / "device_truth.json").write_text(json.dumps(device_truth, indent=2) + "\n", encoding="utf-8", newline="\n")

    for f in [data / "calibration.csv", data / "evaluation.csv", data / "devices.json",
              fix / "ground_truth.csv", fix / "device_truth.json", fix / "eval_timestamps.npy"]:
        print(f"{f.relative_to(TASK)}  {f.stat().st_size:>9d} B  sha256={hashlib.sha256(f.read_bytes()).hexdigest()[:16]}")
    print(f"calibration rows {len(cal_rows)}, evaluation rows {len(eval_rows)}")
    for dev_id, t in device_truth.items():
        print(dev_id, "tau", t["thermal_time_constant_s"], "w", t["hysteresis_half_width_n"])
    print("bounds", TAU_BOUNDS, W_BOUNDS, "T_ref", T_REF_C)


if __name__ == "__main__":
    sys.exit(main())
