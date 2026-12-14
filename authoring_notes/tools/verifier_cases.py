"""Compare local pytest and Harbor logs with the cases collected from the task."""

from collections import Counter
from functools import lru_cache
import os
from pathlib import Path
import re
import subprocess
import sys


TESTS = Path(__file__).resolve().parents[2] / "tasks/thermotactile-reconstruction/tests"


@lru_cache(maxsize=1)
def collected_cases() -> Counter[str]:
    env = dict(os.environ, PYTEST_ADDOPTS="", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
    run = subprocess.run(
        [sys.executable, "-B", "-m", "pytest", "-p", "no:cacheprovider", "--color=no",
         "--collect-only", "-q", "."],
        cwd=TESTS, env=env, capture_output=True, text=True,
    )
    cases = Counter(line for line in run.stdout.splitlines() if line.startswith("test_") and "::" in line)
    if run.returncode or not cases:
        raise RuntimeError(f"Could not collect verifier cases: {run.stdout[-500:]} {run.stderr[-500:]}")
    return cases


def case_results(output: str) -> Counter[tuple[str, str]]:
    """Keep parameter IDs from pytest's -rA summary. CTRF omits these IDs."""
    rows = re.findall(r"^(PASSED|FAILED|ERROR) (test_\S+::\S+)", output, re.MULTILINE)
    return Counter((name, "passed" if status == "PASSED" else "failed") for status, name in rows)


def coverage_error(observed: Counter[tuple[str, str]]) -> str:
    expected = collected_cases()
    actual = Counter()
    for (case, _), count in observed.items():
        actual[case] += count
    if actual == expected:
        return ""
    return (f"expected {expected.total()} cases, found {actual.total()}, "
            f"missing={list((expected - actual).elements())[:3]}, "
            f"unexpected={list((actual - expected).elements())[:3]}")
