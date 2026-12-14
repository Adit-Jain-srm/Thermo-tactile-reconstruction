"""Check the complete shipped recordings against the manifest and verifier fixtures."""

import csv
import json
import math
from collections import Counter
from itertools import pairwise
from pathlib import Path

import numpy as np


def check_recordings(task: Path) -> None:
    data = task / "environment" / "data"
    fixtures = task / "tests" / "fixtures"
    manifest = json.loads((data / "devices.json").read_text("utf-8"))
    hardware = json.loads((task / "environment/specs/hardware_spec.json").read_text("utf-8"))
    channels = hardware["channels"]
    if ([c["name"] for c in channels] != manifest["channels"]
            or hardware["nominal_sampling_rate_hz"] != manifest["nominal_sampling_rate_hz"]):
        raise ValueError("devices.json channels or nominal sampling rate disagree with hardware_spec.json")

    for kind in ("calibration", "evaluation"):
        path = data / f"{kind}.csv"
        fields = [c["csv_column"] for c in channels]
        if kind == "calibration":
            fields += ["ref_force_n", "ref_surface_temp_c"]
        expected_header = ["device_id", "session_id", "sample_index", "timestamp_ns", *fields]
        samples = {}
        with path.open(newline="", encoding="utf-8") as stream:
            reader = csv.DictReader(stream, strict=True)
            if reader.fieldnames != expected_header:
                raise ValueError(f"{path.name}: unexpected header {reader.fieldnames}")
            for row in reader:
                try:
                    missing = [name for name in expected_header if row[name] in (None, "")]
                    if missing:
                        raise ValueError(f"missing {', '.join(missing)}")
                    key = (row["device_id"], row["session_id"], int(row["sample_index"]))
                    timestamp = int(row["timestamp_ns"])
                    if key[2] < 0 or not -(2**63) <= timestamp < 2**63:
                        raise ValueError("invalid sample index or int64 nanosecond timestamp")
                    if None in row or not all(math.isfinite(float(row[f])) for f in fields):
                        raise ValueError("unexpected or non-finite field")
                    if key in samples:
                        raise ValueError(f"duplicate sample {key}")
                except (TypeError, ValueError) as exc:
                    raise ValueError(f"{path.name} line {reader.line_num}: {exc}") from exc
                samples[key] = timestamp
        ordered = sorted(samples)
        for prev, cur in pairwise(ordered):
            if prev[:2] == cur[:2] and samples[cur] <= samples[prev]:
                raise ValueError(f"{path.name}: timestamps must increase between {prev} and {cur}")
        declared = {(d["device_id"], sid) for d in manifest["devices"] for sid in d[f"{kind}_sessions"]}
        counts = Counter(key[:2] for key in samples)
        if set(counts) != declared:
            raise ValueError(f"{path.name}: device/session pairs disagree with devices.json")
        expected_count = 30_220 if kind == "calibration" else 17_213
        if len(samples) != expected_count:
            raise ValueError(f"{path.name}: expected {expected_count} rows, found {len(samples)}")
        if kind == "calibration":
            if path.read_bytes() != (fixtures / path.name).read_bytes():
                raise ValueError("calibration.csv differs between the agent and verifier")
            continue

        device_truth = json.loads((fixtures / "device_truth.json").read_text("utf-8"))
        recorded_counts = {(device, s["session_id"]): s["samples"]
                           for device, model in device_truth.items() for s in model["field_sessions"]}
        if counts != recorded_counts:
            raise ValueError("device_truth.json recording counts differ from evaluation.csv")
        with (fixtures / "ground_truth.csv").open(newline="", encoding="utf-8") as stream:
            keys = [(r["device_id"], r["session_id"], int(r["sample_index"])) for r in csv.DictReader(stream)]
        if sorted(keys) != ordered:
            raise ValueError("ground_truth.csv keys differ from evaluation.csv")
        expected = np.array([samples[k] for k in ordered], dtype=np.int64)
        recorded = np.load(fixtures / "eval_timestamps.npy", allow_pickle=False)
        if recorded.dtype != np.int64 or not np.array_equal(recorded, expected):
            raise ValueError("eval_timestamps.npy differs from evaluation.csv in sorted sample order")
