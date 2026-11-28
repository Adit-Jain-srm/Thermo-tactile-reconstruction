# Bootcamp fixes

One folder per platform check. Each folder has a `README.md` that answers the same questions: what the check is, why it fails, how to fix it, how it passes, what to re-check afterwards, and when the failure is not the author's fault.

These notes cover every check that does **not** need an agent trial to judge your task: all of Milestone 1 (stages 1 to 16) and the Milestone 3 changes banner and evidence file. The 4 GPT 6 Luna agent trials, Failure Analysis and the Review Report (stages 17 to 19) are not covered here.

| Folder | Stage | Type | Short version |
|---|---|---|---|
| 01-Build | 1 | Gate | Both Docker images must build, on arm64 and amd64. Fix the first error in the log |
| 02-Oracle | 2 | Gate | The reference solution plus verifier must score 1 on every run |
| 03-Nop | 3 | Gate | The untouched environment must score 0 |
| 06-Instruction-Sufficiency | 4 | Gate | Every requirement the tests enforce must be stated in the instruction or a file the agent gets |
| 07-Image-Contents | 5 | Advisory | Everything the agent needs must be in the final image |
| 08-Fresh-Build | 6 | Advisory | The task must still build with no cache and freshly pulled images |
| 09-Static-Checks | 7 | Advisory | The platform's own 36 mechanical checks: fix warnings, or explain them in the README |
| 05-TB-Static-Checks | 8 | Advisory | Fix the exact rule the failing `check-*.sh` script names |
| 10-Leakage-Scan | 9 | Advisory | No unedited AI chat leftovers in any task file |
| 11-Answer-Exposure | 10 | Advisory | The agent must not be able to find the answer in its own files |
| 04-AI-Detection | 11 | Advisory | Write the instruction and solution yourself (GPTZero fails at 70% or more) |
| 12-Edge-Case-Coverage | 12 | Advisory | Add a test for every edge case an expert would expect |
| 13-Valid-Variant-Probe | 13 | Advisory | Accept every form of the answer the instruction allows |
| 14-Weak-Answer-Probe | 14 | Advisory | Every deliberately broken answer must score 0 |
| 15-Rubric-Check | 15 | Advisory | Self-review against the 36 criteria before submitting |
| 16-Cheat-Trial | 16 | Advisory | Tests must not be fooled by an agent told to cheat |
| 17-Changes-and-Evidence | Milestone 3 | Review | Explain every removed test; the evidence bundle must be complete |

Folder numbers 01 to 06 are kept from the earlier version of these notes. Folders 07 to 17 are new. The "Stage" column is the platform stage number from Appendix A.2 of the Bootcamp Guidelines, so folder order and stage order differ for AI Detection, Sufficiency and TB Static Checks.

## Order of work

Fix the gates first: Build, then Oracle, then Nop, then Sufficiency. A later gate cannot run until the earlier one passes. Then fix the hygiene checks (07, 08, 09, 05, 10, 11, 04), then the grader-quality checks (12 to 16). After each fix, re-check the earlier gates: a change that fixes Nop can break Oracle, and a Dockerfile change can break Build.

## Before you submit: what you can run yourself

You need only Harbor 0.23.0 and Docker. No API keys are needed or allowed. Use the check scripts from upstream commit `2e29ca9`, and install the `dockerfile-pin` CLI so `check-image-digests` really runs (without it the platform shows that check as skipped, which is not a pass).

| Step | Command (from the root of the terminal-bench clone) | You must see |
|---|---|---|
| 1. Static checks | `for check in scripts/checks/check-*.sh; do bash "$check" tasks/<task-name>; done` | No line starting with `FAIL` (a canary failure that points only at data files under `environment/` is the one exception) |
| 2. Oracle | `DOCKER_DEFAULT_PLATFORM=linux/arm64 harbor run -p tasks/<task-name> --agent oracle -k 3` and the same with `linux/amd64` | Reward 1.0 on all 3 attempts on both architectures, same number of tests each time |
| 3. Nop | `harbor run -p tasks/<task-name> --agent nop` | Reward 0 |

Everything else (Sufficiency, Image Contents, Fresh Build, platform Static Checks, Leakage Scan, Answer Exposure, AI Detection, the three probes, Rubric Check, Cheat Trial) runs only on the platform. You see the result after you submit, and every upload is a new submission, so walk through the matching folder here by hand first.

## Things the platform does not check for you

A clean report does not prove these. Do them by hand and say so in your task README (Bootcamp Guidelines, Appendix B.3):

- Run the Oracle on both linux/arm64 and linux/amd64.
- Scan archives (zip, tar) for single-architecture binaries.
- Compare your reference with an independent tool (a compiler, a parser) where one exists.
- Search the web for public copies of your solution.
- Look for rules in the instruction that no test can enforce.
- Check that the task works as a non-root user if you set `[agent] user`.
- Put every rule in text: the AI judges do not read PDFs or images.

## About these notes

- Folders 01 to 06 come from the earlier notes, which were based on the Terminal-Bench 4.0 guidelines. They have been corrected against the Bootcamp Guidelines v5.0 (see "What changed from the earlier notes" below).
- Folders 07 to 17 are based on the Terminal-Bench 5.0 Bootcamp Guidelines v5.0 (Sections 3 to 8 and Appendices A, B and D). I have not read the platform source or the vendored check scripts. Where a rule depends on the pinned commit, read the script's own message first.
- If these notes and the platform README disagree about what the platform does, the README wins. For a Terminal-Bench rule, the official check scripts at commit `2e29ca9` decide.
- A timeout, DNS error, rate limit or Docker orchestration message is an infrastructure problem, not a task problem. Re-run before changing the task.

## What changed from the earlier notes

| Folder | Earlier note | Now (Bootcamp Guidelines v5.0) |
|---|---|---|
| 01-Build | Named volumes are allowed; platform default is arm64 | No compose `volumes:` blocks at all (`check-compose-volumes`). The platform uses one architecture, but the task must build and pass on both |
| 04-AI-Detection | Stage 9; scans instruction and README | Stage 11. GPTZero runs on `instruction.md` and `solution/solve.sh`, fails at 70% or more. A skipped stage is not a clean pass. The README must also be human-written |
| 05-TB-Static-Checks | 26 scripts; `check-compose-host-binds` | 28 scripts at commit `2e29ca9`; `check-compose-volumes`; `dockerfile-pin` is needed for `check-image-digests` |
| 06-Instruction-Sufficiency | No tag list | Added the 18 Sufficiency tags |
