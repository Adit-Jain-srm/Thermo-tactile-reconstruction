"""Dev-side scorer: prints every metric the verifier grades, for threshold calibration.

usage: python score.py <output_dir> [--json]
"""

from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from generate_dataset import TASK, contact_states, runs, thermal_states
from ttmodel import T_REF_C, play_operator, thermal_state

F_SPAN, T_SPAN = 25.0, 50.0
CH = ("pz_a", "pz_b", "th", "cap")
NOISE = np.array([0.15, 0.15, 0.25, 0.12])
SLICES = ("loading", "unloading", "thermal_transient", "combined", "cross_sensitive")


def load_truth():
    rows = list(csv.DictReader(open(TASK / "tests/fixtures/ground_truth.csv", encoding="utf-8")))
    return rows


def nrmse(a, b, span):
    return float(np.sqrt(np.mean((a - b) ** 2)) / span) * 100


def score(out_dir: Path):
    truth = load_truth()
    est = {(r["device_id"], r["session_id"], int(r["sample_index"])): r
           for r in csv.DictReader(open(out_dir / "estimates.csv", encoding="utf-8"))}
    keys = [(r["device_id"], r["session_id"], int(r["sample_index"])) for r in truth]
    missing = [k for k in keys if k not in est]
    res = {"missing": len(missing), "extra": len(set(est) - set(keys))}
    Ft = np.array([float(r["force_n"]) for r in truth])
    Tt = np.array([float(r["surface_temp_c"]) for r in truth])
    Fe = np.array([float(est[k]["force_n"]) if k in est else np.nan for k in keys])
    Te = np.array([float(est[k]["surface_temp_c"]) if k in est else np.nan for k in keys])
    ok = ~np.isnan(Fe)
    keys = [k for k, o in zip(keys, ok) if o]
    truth = [r for r, o in zip(truth, ok) if o]
    Ft, Tt, Fe, Te = Ft[ok], Tt[ok], Fe[ok], Te[ok]
    dev = np.array([k[0] for k in keys])
    res["F_all"], res["T_all"] = nrmse(Fe, Ft, F_SPAN), nrmse(Te, Tt, T_SPAN)
    for d in sorted(set(dev)):
        m = dev == d
        res[f"F_{d}"], res[f"T_{d}"] = nrmse(Fe[m], Ft[m], F_SPAN), nrmse(Te[m], Tt[m], T_SPAN)
    for sl in SLICES:
        m = np.array([r[sl] == "1" for r in truth])
        res[f"F_{sl}"], res[f"T_{sl}"] = nrmse(Fe[m], Ft[m], F_SPAN), nrmse(Te[m], Tt[m], T_SPAN)
        res[f"n_{sl}"] = int(m.sum())
    sess = sorted(set((k[0], k[1]) for k in keys))
    worst = []
    for s in sess:
        m = np.array([(k[0], k[1]) == s for k in keys])
        worst.append((nrmse(Fe[m], Ft[m], F_SPAN), nrmse(Te[m], Tt[m], T_SPAN), s))
    res["F_session_max"] = max(w[0] for w in worst)
    res["T_session_max"] = max(w[1] for w in worst)

    # events vs truth
    ev = json.load(open(out_dir / "events.json", encoding="utf-8"))["events"]
    by = defaultdict(list)
    for e in ev:
        by[(e["device_id"], e["session_id"], e["event_type"])].append(e)
    offsets, count_mismatch = [], []
    for s in sess:
        m = [i for i, k in enumerate(keys) if (k[0], k[1]) == s]
        idx = [keys[i][2] for i in m]
        for typ, states, act in (("contact", contact_states(Ft[m]), {"contact"}),
                                 ("thermal", thermal_states(Tt[m]), {"hot", "cold"})):
            tr = [(idx[a], idx[b], st) for a, b, st in runs(states, act)]
            ag = sorted((e["start_sample"], e["end_sample"], e["state"]) for e in by[(s[0], s[1], typ)])
            if len(tr) != len(ag) or any(x[2] != y[2] for x, y in zip(tr, ag)):
                count_mismatch.append((s, typ, len(tr), len(ag)))
                continue
            for x, y in zip(tr, ag):
                offsets.append((typ, abs(x[0] - y[0]), abs(x[1] - y[1])))
    res["event_count_mismatch"] = count_mismatch
    for typ in ("contact", "thermal"):
        o = [max(a, b) for t, a, b in offsets if t == typ]
        res[f"ev_{typ}_n"] = len(o)
        res[f"ev_{typ}_max_off"] = max(o) if o else None
        res[f"ev_{typ}_p95_off"] = float(np.percentile(o, 95)) if o else None

    # parameters and recomputed calibration residual
    dt = json.load(open(TASK / "tests/fixtures/device_truth.json", encoding="utf-8"))
    val = json.load(open(out_dir / "validation.json", encoding="utf-8"))
    cal = defaultdict(list)
    for r in csv.DictReader(open(TASK / "environment/data/calibration.csv", encoding="utf-8")):
        cal[(r["device_id"], r["session_id"])].append(r)
    for d in val["devices"]:
        did = d["device_id"]
        res[f"tau_err_{did}"] = 100 * (d["thermal_time_constant_s"] / dt[did]["thermal_time_constant_s"] - 1)
        res[f"w_err_{did}"] = 100 * (d["hysteresis_half_width_n"] / dt[did]["hysteresis_half_width_n"] - 1)
        coef = np.array([[d["coefficients"][c][k] for c in CH] for k in
                         ("offset", "force_gain", "temp_gain", "interaction_gain", "hysteresis_gain")])
        sq, n = np.zeros(4), 0
        for (dd, _), rows in cal.items():
            if dd != did:
                continue
            rows.sort(key=lambda r: int(r["sample_index"]))
            F = np.array([float(r["ref_force_n"]) for r in rows])
            T = np.array([float(r["ref_surface_temp_c"]) for r in rows])
            ts = np.array([int(r["timestamp_ns"]) for r in rows])
            Y = np.array([[float(r[f"raw_{c}"]) for c in CH] for r in rows])
            S = thermal_state(T, (ts - ts[0]) * 1e-9, d["thermal_time_constant_s"], T[0])
            H = play_operator(F, d["hysteresis_half_width_n"], 0.0)
            ds = S - T_REF_C
            X = np.column_stack([np.ones_like(F), F, ds, F * ds, H])
            sq += np.sum((Y - X @ coef) ** 2, axis=0)
            n += F.size
        rms = np.sqrt(sq / n)
        rep = np.array([d["calibration_residual_rms_mv"][c] for c in CH])
        res[f"resid_ratio_{did}"] = np.round(rms / NOISE, 4).tolist()
        res[f"resid_rep_vs_recomp_{did}"] = float(np.max(np.abs(rep / rms - 1)))
    return res


if __name__ == "__main__":
    r = score(Path(sys.argv[1]))
    for k, v in r.items():
        print(f"{k:36s} {v if not isinstance(v, float) else round(v, 4)}")
