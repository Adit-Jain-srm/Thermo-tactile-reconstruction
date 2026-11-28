"""Measure the shipped defects: run the agent-visible package with chosen fixes applied.

usage: python defects.py            # every single-fix / single-defect configuration
"""

from __future__ import annotations

import contextlib
import importlib
import io as _io
import shutil
import sys
import tempfile
from pathlib import Path

import score
from generate_dataset import TASK

SRC = TASK / "environment" / "src" / "thermotactile"

FIXES = {
    "D1_grouping": [
        ("io.py", 'groups: dict[str, list[dict]] = {}', 'groups: dict[tuple[str, str], list[dict]] = {}'),
        ("io.py", 'groups.setdefault(row["session_id"], []).append(row)',
         'groups.setdefault((row["device_id"], row["session_id"]), []).append(row)'),
        ("io.py", "for session_id in sorted(groups):\n        members = groups[session_id]",
         "for key in sorted(groups):\n        session_id = key[1]\n        members = groups[key]"),
    ],
    "D2_time_axis": [("preprocessing.py",
                      "return np.arange(session.n, dtype=np.float64) / config.sampling_rate_hz",
                      "return (session.timestamp_ns - session.timestamp_ns[0]).astype(np.float64) * 1e-9")],
    "D3_play_unload": [("dynamics.py", "        return force - half_width\n    return h_prev",
                        "        return force + half_width\n    return h_prev")],
    "D4_interaction": [
        ("reconstruction.py", "kft * force * element + kh * hyst", "kft * force * (element - t_ref) + kh * hyst"),
        ("reconstruction.py", "j_f = (kf + kft * element) * weights",
         "j_f = (kf + kft * (element - model.t_ref_c)) * weights"),
    ],
}


def run(fixes: list[str], tag: str):
    tmp = Path(tempfile.mkdtemp())
    pkg = tmp / "thermotactile"
    shutil.copytree(SRC, pkg)
    for name in fixes:
        for fname, old, new in FIXES[name]:
            p = pkg / fname
            txt = p.read_text(encoding="utf-8")
            assert txt.count(old) == 1, (name, fname, old)
            p.write_text(txt.replace(old, new), encoding="utf-8")
    sys.path.insert(0, str(tmp))
    for m in [m for m in sys.modules if m.startswith("thermotactile")]:
        del sys.modules[m]
    pipeline = importlib.import_module("thermotactile.pipeline")
    out = TASK.parents[1] / "authoring_notes" / "dev_runs" / f"def_{tag}"
    with contextlib.redirect_stdout(_io.StringIO()):
        pipeline.main(["--data-dir", str(TASK / "environment/data"), "--spec-dir",
                       str(TASK / "environment/specs"), "--out-dir", str(out)])
    sys.path.remove(str(tmp))
    shutil.rmtree(tmp, ignore_errors=True)
    r = score.score(out)
    devF = max(v for k, v in r.items() if k.startswith("F_TTS"))
    devT = max(v for k, v in r.items() if k.startswith("T_TTS"))
    rr = max(max(v) for k, v in r.items() if k.startswith("resid_ratio"))
    taus = [round(v, 1) for k, v in r.items() if k.startswith("tau_err")]
    ws = [round(v, 1) for k, v in r.items() if k.startswith("w_err")]
    print(f"{tag:28s} miss={r['missing']:4d} F={r['F_all']:.2f} T={r['T_all']:.2f} devF={devF:.2f} devT={devT:.2f} "
          f"sesF={r['F_session_max']:.2f} sesT={r['T_session_max']:.2f} Fload={r['F_loading']:.2f} "
          f"Funl={r['F_unloading']:.2f} evmis={len(r['event_count_mismatch'])} resid={rr:.1f} tau%={taus} w%={ws}",
          flush=True)


if __name__ == "__main__":
    allf = list(FIXES)
    run([], "all_defects")
    for f in allf:
        run([f], f"only_fix_{f}")
    for f in allf:
        run([g for g in allf if g != f], f"only_defect_{f}")
    run(allf, "all_fixed_superficial")
