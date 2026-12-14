"""Weak-answer probe: run the real verifier on corrupted / weak outputs; every one must fail.

Generate the comparison outputs with variants.py and defects.py, then run this
script with the same project Python.
"""

from __future__ import annotations

import csv
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from generate_dataset import TASK
from verifier_cases import TESTS, case_results, coverage_error

ROOT = TASK.parents[1]
RUNS = ROOT / "authoring_notes" / "dev_runs"
GOOD = RUNS / "var_oracle"


def run_pytest(out_dir: Path) -> tuple[int, int, list[str]]:
    env = dict(os.environ, TT_OUTPUT_DIR=str(out_dir.resolve()), PYTHONDONTWRITEBYTECODE="1",
               PYTEST_ADDOPTS="", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
    p = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                        "--color=no", "-rA", "."], cwd=TESTS, capture_output=True, text=True, env=env)
    observed = case_results(p.stdout)
    failed = [case for case, outcome in observed if outcome == "failed"]
    last = p.stdout.strip().splitlines()[-1] if p.stdout.strip() else p.stderr[-200:]
    mismatch = coverage_error(observed)
    if mismatch:
        raise RuntimeError(f"Incomplete verifier run for {out_dir}: {mismatch}. {last}")
    return p.returncode, len(failed), [f.split("::")[-1] for f in failed][:6] + [last]


def read_rows():
    with open(GOOD / "estimates.csv", newline="", encoding="utf-8") as fh:
        return list(csv.reader(fh))


def write_rows(d, rows):
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerows(rows)
    (d / "estimates.csv").write_text(buf.getvalue(), encoding="utf-8")


def mut_rows(fn):
    def apply(d):
        rows = read_rows()
        rows = fn(rows) or rows
        write_rows(d, rows)
    return apply


def mut_json(name, fn):
    def apply(d):
        doc = json.loads((GOOD / name).read_text(encoding="utf-8"))
        doc = fn(doc) or doc
        (d / name).write_text(json.dumps(doc), encoding="utf-8")
    return apply


def set_cell(r, col, v):
    r[col] = v
    return r


def corrupt_states(rows):
    # flip a mid-session sample whose force is far from both thresholds
    for r in rows[200:]:
        if float(r[4]) > 5:
            r[6] = "no_contact"
            return rows


def pool_revision(doc):
    # Both pads are B2. Reusing the first pad's model should spoil the second pad's fit.
    first, second = doc["devices"][:2]
    for key in ("coefficients", "thermal_time_constant_s", "hysteresis_half_width_n"):
        second[key] = first[key]
    return doc


def drop_zero_count(doc):
    entry = doc["devices"][0]
    with (TASK / "environment/data/calibration.csv").open(newline="", encoding="utf-8") as stream:
        entry["calibration_samples"] = sum(
            row["device_id"] == entry["device_id"] and float(row["ref_force_n"]) != 0
            for row in csv.DictReader(stream)
        )


def unequal_opening_temperature(rows):
    rows[1][5] = f"{float(rows[1][5]) + 0.01:.6f}"
    return rows


MUTATIONS = {
    "missing_estimates": lambda d: (d / "estimates.csv").unlink(),
    "missing_events": lambda d: (d / "events.json").unlink(),
    "missing_validation": lambda d: (d / "validation.json").unlink(),
    "empty_estimates": lambda d: (d / "estimates.csv").write_text("", encoding="utf-8"),
    "header_only": mut_rows(lambda rows: rows[:1]),
    "nan_force": mut_rows(lambda rows: set_cell(rows[50], 4, "nan") and rows),
    "inf_temp": mut_rows(lambda rows: set_cell(rows[60], 5, "inf") and rows),
    "drop_row": mut_rows(lambda rows: rows[:100] + rows[101:]),
    "duplicate_row": mut_rows(lambda rows: rows[:100] + [rows[100]] + rows[100:]),
    "constant_force": mut_rows(lambda rows: [rows[0]] + [set_cell(r, 4, "5.0") for r in rows[1:]]),
    "constant_temp": mut_rows(lambda rows: [rows[0]] + [set_cell(r, 5, "30.0") for r in rows[1:]]),
    "wrong_device": mut_rows(lambda rows: [rows[0]] + [set_cell(r, 1, "TTS-117") if r[1] == "TTS-104" else r
                                                      for r in rows[1:]]),
    "nonzero_field_start": mut_rows(lambda rows: set_cell(rows[1], 4, "0.05") and rows),
    "unequal_opening_temperature": mut_rows(unequal_opening_temperature),
    "unsorted_rows": mut_rows(lambda rows: [rows[0]] + rows[1:][::-1]),
    "float_timestamps": mut_rows(lambda rows: [rows[0]] + [set_cell(r, 3, str(int(float(r[3])))) for r in rows[1:]]),
    "negative_force": mut_rows(lambda rows: set_cell(rows[10], 4, "-0.010000") and rows),
    "temp_out_of_range": mut_rows(lambda rows: set_cell(rows[10], 5, "60.500000") and rows),
    "bad_state_word": mut_rows(lambda rows: set_cell(rows[10], 7, "neutral") and rows),
    "state_rule_broken": mut_rows(corrupt_states),
    "events_drop_one": mut_json("events.json", lambda doc: doc["events"].pop(3) and doc),
    "events_float_ts": mut_json("events.json", lambda doc: [e.update(start_timestamp_ns=float(e["start_timestamp_ns"]))
                                                            for e in doc["events"]] and doc),
    "events_extra_key": mut_json("events.json", lambda doc: doc["events"][0].update(note="x") or doc),
    "validation_count_off": mut_json("validation.json",
                                     lambda doc: doc["devices"][0].update(evaluation_samples=doc["devices"][0]["evaluation_samples"] + 1) or doc),
    "validation_totals_off": mut_json("validation.json",
                                      lambda doc: doc["totals"].update(contact_events=doc["totals"]["contact_events"] + 1) or doc),
    "validation_tau_off": mut_json("validation.json",
                                   lambda doc: doc["devices"][2].update(thermal_time_constant_s=doc["devices"][2]["thermal_time_constant_s"] * 1.08) or doc),
    "validation_residual_fake": mut_json("validation.json",
                                         lambda doc: doc["devices"][1]["calibration_residual_rms_mv"].update(th=0.20) or doc),
    "validation_bool_count": mut_json("validation.json", lambda doc: doc["totals"].update(thermal_events=True) or doc),
    "revision_pooled_model": mut_json("validation.json", pool_revision),
    "invented_evaluation_metric": mut_json("validation.json", lambda doc: doc["totals"].update(evaluation_nrmse=0)),
    "evaluation_reference_column": mut_rows(lambda rows: [rows[0] + ["ref_force_n"]] + [r + ["0"] for r in rows[1:]]),
    "channel_missing": mut_json("validation.json", lambda doc: doc["devices"][0]["coefficients"].pop("cap") and doc),
    "zero_force_rows_dropped": mut_json("validation.json", drop_zero_count),
    "validation_coef_zeroed": mut_json("validation.json",
                                       lambda doc: doc["devices"][3]["coefficients"]["pz_a"].update(interaction_gain=0.0) or doc),
}

DIR_VARIANTS = ["var_naive", "var_lag_ignored", "var_h0_zero", "var_abs_interaction", "var_lagged_h", "var_sign_bug",
                "var_no_hyst", "var_nominal_dt", "var_dt_ms", "var_savgol21", "def_all_defects", "def_all_fixed_superficial",
                "def_only_defect_D1_grouping", "def_only_defect_D2_time_axis", "def_only_defect_D3_play_unload",
                "def_only_defect_D4_interaction"]
OPENING_VIOLATIONS = ["var_kalman_rts", "var_ma11"]
GOOD_VARIANTS = ["var_oracle", "var_tik_0.25", "var_tik_1.0", "var_tik_2.0", "var_savgol_timed"]

if __name__ == "__main__":
    for variant in GOOD_VARIANTS + DIR_VARIANTS + OPENING_VIOLATIONS:
        for name in ("estimates.csv", "events.json", "validation.json"):
            if not (RUNS / variant / name).is_file():
                raise SystemExit(f"Missing {variant}/{name}. Generate the outputs with variants.py and defects.py.")
    slipped = []
    print("== must PASS (Oracle and numeric comparisons)")
    for v in GOOD_VARIANTS:
        rc, nf, info = run_pytest(RUNS / v)
        print(f"  {'PASS' if rc == 0 else 'FAIL'} {v}: {info[-1]} {info[:-1]}")
        if rc != 0:
            slipped.append(("valid rejected", v))
    print("== must FAIL (weak variants and T_0 != T_1)")
    for v in DIR_VARIANTS + OPENING_VIOLATIONS:
        rc, nf, info = run_pytest(RUNS / v)
        print(f"  {'ok  ' if rc == 1 and nf else 'FAIL'} {v}: {info[-1]} {info[:-1]}")
        if rc != 1 or not nf:
            slipped.append(("weak variant did not produce a test failure", v))
    print("== must FAIL (corruptions of the Oracle output)")
    for name, fn in MUTATIONS.items():
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            for f in ("estimates.csv", "events.json", "validation.json"):
                shutil.copy(GOOD / f, d / f)
            fn(d)
            rc, nf, info = run_pytest(d)
        print(f"  {'ok  ' if rc == 1 and nf else 'FAIL'} {name}: {info[-1]} {info[:-1]}")
        if rc != 1 or not nf:
            slipped.append(("corruption did not produce a test failure", name))
    print("SUMMARY:", "all probes behaved" if not slipped else slipped)
    sys.exit(1 if slipped else 0)
