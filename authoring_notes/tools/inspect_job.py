"""Summarise a Harbor job folder: reward, per-test CTRF results and timing for every trial.

usage: python inspect_job.py <job_dir>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def main(job: Path) -> int:
    trials = sorted(p for p in job.iterdir() if p.is_dir())
    ok = True
    counts = set()
    for t in trials:
        reward_file = t / "verifier" / "reward.txt"
        ctrf_file = t / "verifier" / "ctrf.json"
        reward = reward_file.read_text().strip() if reward_file.exists() else "MISSING"
        if not ctrf_file.exists():
            print(f"{t.name}: reward={reward} ctrf.json MISSING")
            ok = False
            continue
        ctrf = json.loads(ctrf_file.read_text(encoding="utf-8"))
        tests = ctrf["results"]["tests"]
        summary = ctrf["results"]["summary"]
        status = {}
        for x in tests:
            status[x["status"]] = status.get(x["status"], 0) + 1
        counts.add(len(tests))
        result = json.loads((t / "result.json").read_text(encoding="utf-8")) if (t / "result.json").exists() else {}
        agent_exec = result.get("agent_execution") or {}
        print(f"{t.name}: reward={reward} tests={len(tests)} status={status} "
              f"summary(passed={summary.get('passed')}, failed={summary.get('failed')}, skipped={summary.get('skipped')}) "
              f"agent={agent_exec.get('started_at', '')[:19]}..{agent_exec.get('finished_at', '')[:19]}")
        failed = [x["name"] for x in tests if x["status"] != "passed"]
        if failed or reward != "1":
            ok = False
            print("   not passed:", failed[:10])
    print(f"trials={len(trials)} distinct test counts={sorted(counts)} ALL_OK={ok and len(counts) == 1}")
    return 0 if ok and len(counts) == 1 else 1


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
