# Oracle

## What this check is

Oracle (stage 2\) runs the reference solution (`solution/solve.sh`) and then the verifier. It must score **1**. The platform runs it N times (default 3), one after another, keeps every run, and the gate needs every run to score 1\. Each run shows time used against its limit, peak memory, platform, agent and verifier user, and tests passed. Oracle proves that the task can be solved and that the tests accept a correct solution.

## Why it fails

There are two places it can break:

- **The solution itself failed.** `solve.sh` crashed or exited with an error before the verifier ran.  
- **The solution ran, but the verifier gave 0\.** One or more tests failed. Check which tests failed and how many ran.

| What the log shows | Likely cause |
| :---- | :---- |
| `solve.sh` errors on a command, a missing file or a missing package | The solution depends on something the environment does not have |
| `pip`, `npm` or `apt-get` install in `solve.sh` | Not allowed: `solve.sh` must not download or install at run time. Bake packages and data into the image (cad-model, PR \#2010) |
| A test fails and the solution output looks right | The test is too strict or wrong (for example it demands an exact string, order or format that the instruction does not ask for) |
| A test fails and the solution output looks wrong | The solution is incomplete |
| Passes sometimes, fails other times | Flakiness: randomness, timing, race conditions, network use, wall-clock assertions, directory scans. The platform flags a mix of 1 and 0 as flaky |
| A run's test count differs from the passing runs | The tests are not deterministic. The platform flags it |
| Verifier timeout | The solution is slow, or a math library uses too many threads (PR \#1995) |
| Out of memory kill (exit code 137\) | The task needs more memory than the machine has |
| Reward 0 but all tests pass | The `test.sh` reward logic is wrong |
| Tests cannot find the output file | The solution and the test use different paths, or the path is missing from `artifacts` or its folder is not created with `RUN mkdir -p` in `tests/Dockerfile` (upload error) |
| The verifier cannot find a package or data file the task promised | The verifier environment does not match the agent environment (PR \#2034) |
| Permission error | Locked folders stop a low-permission user from reaching a file it needs. If you set `[agent] user`, the Oracle must pass as that user |
| Passes on one architecture and fails on the other | An architecture-specific binary or download. The platform uses one architecture, so the other is only caught by your local run |

## How to fix it

1. Read the Oracle log. Decide whether the solution failed or the verifier gave 0\.  
2. Reproduce locally, on both architectures: `DOCKER_DEFAULT_PLATFORM=linux/arm64 harbor run -p tasks/<task-name> --agent oracle -k 3` `DOCKER_DEFAULT_PLATFORM=linux/amd64 harbor run -p tasks/<task-name> --agent oracle -k 3` If you get `EnvironmentStartTimeoutError` with `-k 3`, run the attempts one after another.  
3. Check `ctrf.json` in the job folder: every test must be `passed`, with the same number of tests each time.  
4. Fix the right thing:  
   - Solution wrong: fix `solve.sh`. It must reach the answer by real computation, not by echoing or copying the final answer, and must not read from `tests/`. Keep long code (about 20+ lines) in its own file such as `solve.py`.  
   - Test wrong: fix the test. Do not change the instruction to match a bad test.  
   - Environment missing something: fix the Dockerfile.  
5. For timeouts: check the timeout in `task.toml` and the CPU setting. Pin `OMP_NUM_THREADS`, `MKL_NUM_THREADS`, `OPENBLAS_NUM_THREADS` to the task's `cpus`. Do not call bare `nproc`. Keep verifier time under 80% of its limit.  
6. For flakiness: fix seeds, remove wall-clock assertions and fragile directory scans, handle `FileNotFoundError`, avoid network calls in the solution and tests.  
7. Never make Oracle pass by weakening the tests until anything passes. Nop catches exactly that.

## How it passes

- `solve.sh` finishes without error on every run.  
- The verifier writes reward 1 on every run, and exactly 0 or 1\.  
- The same number of tests runs every time, and none are skipped.

## After the fix, re-check

- Oracle scores 1 on every run, on both architectures.  
- Nop still scores 0\.  
- The static checks still pass if you changed files.  
- If you changed tests, the README Change Log explains any test you removed.

## When it is not the author's fault

A timeout, DNS error, rate limit or Docker orchestration message is an infrastructure problem: re-run. Out-of-memory kills are not on the platform's retry list, so one can look like a task failure when the machine is simply too small. Check the host memory first.