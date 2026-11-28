# Nop

## What this check is

Nop means "no operation" (stage 3). The verifier runs on the untouched starting environment, with no agent action and no solution. It must score **0**. If it scores 1, a task that does nothing passes, so the task is broken. Nop is a gating stage. A run with no reward at all (build failure, crash, timeout) is not a Nop pass.

## Why it fails (Nop scores 1 when it should score 0)

1. **The answer is already in the starting environment.**
   - The Dockerfile copies in the output file, the fixed config or the built binary.
   - Files from `solution/` or `tests/` ended up in the image.
2. **The tests are too weak.** They check something that is already true at the start.
   - Examples: "file exists", "the service starts", "the folder is there", or a check that compares a value with itself.
3. **The verifier fails open.** It gives 1 when something goes wrong.
   - Examples: skipped tests count as passes, a missing test file means "no failures", or the script exits 0 with zero tests run.
4. **The reward logic is wrong.**
   - Examples: the script ignores pytest's exit code, writes 1 by default, or a stale `reward.txt` from an earlier run is left in place.
5. **The test checks the wrong place.** It looks at the wrong path, or the check passes on an empty result.

## How to fix it

1. Open the Nop run log and check the verifier output. See which tests passed and how many ran.
2. In a fresh container, list what is in the starting environment: `harbor tasks start-env -p tasks/<task-name> -e docker -a -i`. Check whether the output the tests look for is already there.
3. Run each test by hand on the starting state. The test that passes is the one to fix.
4. Fixes by cause:
   - Remove the answer from the environment. Keep the answer only in `solution/` and the hidden tests only in `tests/`. Never copy `tests/` or `solution/` into the environment image.
   - Test the real result: check content, not only that a file exists. Add checks that fail before the work is done and pass only after.
   - Make `test.sh` fail closed: the reward is `0` unless pytest ran and exited cleanly. Use the simple pattern: `if python3 -m pytest ...; then reward=1; else reward=0; fi`, then write `$reward` to `/logs/verifier/reward.txt`. Count skipped tests as failures.
   - Delete old reward files at the start of `test.sh`.
   - Point the tests at the exact output path in the instruction and assert the result is not empty.
5. "Break the answer" check: remove the expected output and confirm the verifier now gives 0.
6. Run it yourself: `harbor run -p tasks/<task-name> --agent nop` must give reward 0.

## How it passes

- The verifier reports reward **0** on the untouched environment.
- It reports 0 because tests really failed (not because they did not run).

## After the fix, re-check

- Nop scores 0.
- **Oracle still scores 1.** If Oracle drops, the fix made the tests too strict or removed something the solution needs.
- Re-run the static checks if you changed the Dockerfile or tests.
- Folder 14 (Weak-Answer Probe) and folder 12 (Edge-Case Coverage): a test that rejects empty output helps there too.
