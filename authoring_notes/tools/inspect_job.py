"""Summarise a Harbor job folder: reward, per-test CTRF results and timing for every trial.

usage: python inspect_job.py <job_dir>
"""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from verifier_cases import case_results, coverage_error


def main(job: Path, expected_reward: int = 1, attempts: int | None = None,
         expected_checksum: str | None = None) -> int:
    job_result = job / "result.json"
    if not job_result.is_file():
        print(f"{job.name}: missing job result")
        return 1
    report = json.loads(job_result.read_text(encoding="utf-8"))
    trials = sorted(p for p in job.iterdir() if p.is_dir())
    ok = bool(trials) and (attempts is None or len(trials) == attempts)
    stats = report.get("stats", {})
    if (not report.get("finished_at") or stats.get("n_completed_trials") != len(trials)
            or report.get("n_total_trials") != len(trials) or stats.get("n_errored_trials") != 0):
        print(f"{job.name}: incomplete job or trial exceptions")
        ok = False
    counts = set()
    checksums = set()
    for t in trials:
        reward_file = t / "verifier" / "reward.txt"
        ctrf_file = t / "verifier" / "ctrf.json"
        stdout_file = t / "verifier" / "test-stdout.txt"
        reward = reward_file.read_text().strip() if reward_file.exists() else "MISSING"
        if not ctrf_file.exists():
            print(f"{t.name}: reward={reward} ctrf.json MISSING")
            ok = False
            continue
        ctrf = json.loads(ctrf_file.read_text(encoding="utf-8"))
        tests = ctrf["results"]["tests"]
        summary = ctrf["results"]["summary"]
        if not stdout_file.is_file():
            print(f"{t.name}: missing pytest log, cannot verify individual cases")
            ok = False
            continue
        observed = case_results(stdout_file.read_text(encoding="utf-8"))
        mismatch = coverage_error(observed)
        if mismatch:
            print(f"{t.name}: {mismatch}")
            ok = False
        reported = Counter((x["name"], "failed" if x["status"] == "error" else x["status"])
                           for x in tests)
        from_log = Counter()
        for (case, outcome), count in observed.items():
            from_log[case.partition("[")[0], outcome] += count
        if reported != from_log:
            print(f"{t.name}: CTRF names or outcomes disagree with the pytest log")
            ok = False
        status = {}
        for x in tests:
            status[x["status"]] = status.get(x["status"], 0) + 1
        counts.add(len(tests))
        result = json.loads((t / "result.json").read_text(encoding="utf-8")) if (t / "result.json").exists() else {}
        checksums.add(result.get("task_checksum"))
        agent_exec = result.get("agent_execution") or {}
        print(f"{t.name}: reward={reward} tests={len(tests)} status={status} "
              f"summary(passed={summary.get('passed')}, failed={summary.get('failed')}, skipped={summary.get('skipped')}) "
              f"agent={agent_exec.get('started_at', '')[:19]}..{agent_exec.get('finished_at', '')[:19]}")
        failed = [x["name"] for x in tests if x["status"] in {"failed", "error"}]
        measured = (result.get("verifier_result") or {}).get("rewards", {}).get("reward")
        ran = (bool(tests) and set(status) <= {"passed", "failed", "error"}
               and summary.get("tests") == len(tests)
               and summary.get("passed") == status.get("passed", 0)
               and summary.get("failed") == len(failed)
               and all(summary.get(k, 0) == 0 for k in ("skipped", "pending", "other")))
        if (not ran or bool(failed) != (expected_reward == 0)
                or reward != str(expected_reward) or measured != expected_reward
                or not result.get("finished_at") or result.get("exception_info")):
            ok = False
            print("   not passed:", failed[:10])
    ok = ok and len(counts) == 1 and len(checksums) == 1 and all(checksums)
    if expected_checksum and checksums != {expected_checksum}:
        print(f"{job.name}: task checksum differs from the preceding job")
        ok = False
    print(f"trials={len(trials)} distinct test counts={sorted(counts)} ALL_OK={ok}")
    return 0 if ok else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("--reward", type=int, choices=(0, 1), default=1)
    parser.add_argument("--attempts", type=int)
    parser.add_argument("--expected-checksum")
    args = parser.parse_args()
    raise SystemExit(main(args.job, args.reward, args.attempts, args.expected_checksum))
