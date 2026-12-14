"""Regression tests for the local review tools, outside the submitted task."""

import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import inspect_job
import probe_verifier
from verifier_cases import collected_cases


class JobInspectionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.job = Path(tmp.name)
        self.logs = self.job / "trial" / "verifier"
        self.logs.mkdir(parents=True)
        self.cases = list(collected_cases().elements())
        (self.job / "result.json").write_text(json.dumps({
            "finished_at": "done", "n_total_trials": 1,
            "stats": {"n_completed_trials": 1, "n_errored_trials": 0},
        }))

    def write_trial(self, cases, status="PASSED"):
        reward = int(status == "PASSED")
        (self.logs.parent / "result.json").write_text(json.dumps({
            "finished_at": "done", "task_checksum": "example",
            "verifier_result": {"rewards": {"reward": reward}},
        }))
        (self.logs / "reward.txt").write_text(str(reward))
        (self.logs / "test-stdout.txt").write_text("".join(f"{status} {case}\n" for case in cases))
        tests = [{"name": case.partition("[")[0], "status": "passed" if reward else "failed"}
                 for case in cases]
        summary = {"tests": len(tests), "passed": reward * len(tests),
                   "failed": (1 - reward) * len(tests), "skipped": 0}
        (self.logs / "ctrf.json").write_text(json.dumps({"results": {"tests": tests, "summary": summary}}))

    def inspect(self, reward=1):
        with contextlib.redirect_stdout(io.StringIO()):
            return inspect_job.main(self.job, reward, 1, "example")

    def test_full_oracle_and_nop(self):
        self.write_trial(self.cases)
        self.assertEqual(self.inspect(), 0)
        self.write_trial(self.cases, "ERROR")
        self.assertEqual(self.inspect(0), 0)

    def test_consistent_but_partial_evidence(self):
        self.write_trial(self.cases[:1])
        self.assertEqual(self.inspect(), 1)

    def test_duplicate_parameter_replacing_another(self):
        cases = self.cases.copy()
        positions = [i for i, name in enumerate(cases) if "::test_identified_dynamics[" in name]
        cases[positions[0]] = cases[positions[1]]
        self.write_trial(cases)
        self.assertEqual(self.inspect(), 1)

    def test_wrong_ctrf_name_with_same_totals(self):
        self.write_trial(self.cases)
        path = self.logs / "ctrf.json"
        report = json.loads(path.read_text())
        report["results"]["tests"][0]["name"] = "unrelated"
        path.write_text(json.dumps(report))
        self.assertEqual(self.inspect(), 1)

    def test_missing_log(self):
        self.write_trial(self.cases)
        (self.logs / "test-stdout.txt").unlink()
        self.assertEqual(self.inspect(), 1)

    def test_partial_probe_cannot_count_as_rejection_or_success(self):
        for rc, status in [(0, "PASSED"), (1, "FAILED")]:
            with self.subTest(status=status), patch("probe_verifier.subprocess.run") as run:
                run.return_value.returncode = rc
                run.return_value.stdout = f"{status} {self.cases[0]}\n"
                with self.assertRaisesRegex(RuntimeError, "Incomplete verifier run"):
                    probe_verifier.run_pytest(self.job)


if __name__ == "__main__":
    unittest.main()
