# Changes banner, reviewer decision and evidence bundle (Milestone 3)

## What this check is

Milestone 3 closes the review. It has three parts. None of them is a gate; the reviewer decision never changes a gate.

1. **Changes banner.** When you re-upload, the platform compares the new upload with the latest earlier upload of the **same task name**: files added, removed or changed, tests removed or added (by test function name), and instruction length. It is **amber when a test was removed**.
2. **Reviewer decision.** A reviewer reads the Review Report, the Failure Analysis and every advisory finding, and records a decision. It records the ruling on a contested cluster.
3. **Evidence bundle.** One evidence file is exported with the task. It holds the Docker build log, the Static Checks and Rubric Check reports, the run limits, the verifier reports, the pass@k table and the stage results (local paths redacted), a filled-in summary (nothing in it is a placeholder), the cost per stage, and the Oracle, Cheat Trial, Answer Exposure, Fresh Build and Image Contents results. The reviewer signs off against it.

| Evidence check | Pass condition |
|---|---|
| Run limits | Present, and the agent timeout is 28800 s (a warning appears otherwise) |
| Checksum | One task checksum across the Oracle, the Nop and every agent trial (the Cheat Trial, the Fresh Build Oracle and Codex-baked trials are left out by design) |
| Verifier reports | Present for every trial that ran |
| Zip entries | `zip_entries.json` is present and lists no symlink in `environment/` (a symlink or odd file date is also an Answer Exposure finding) |
| Sign-off | The reviewer decision is recorded |

## Why it fails or gets flagged

| What you see | Likely cause |
|---|---|
| Amber changes banner | A test was removed between uploads, and the README does not explain it |
| `check-task-changelog` fails (folder 05) | An existing task was changed but no new Change Log bullet was added, or the version is not `X.Y.Z` |
| Red checksum banner | Runs came from different uploads, or the task folder changed between runs. Every upload is a new submission; do not mix runs |
| Warning about the agent timeout | `[agent] timeout_sec` is unset or below 28800 s |
| Symlink or odd date in the zip entries | A link or a late edit in `environment/` |
| README placeholder or mismatch | `REPLACE_WITH_` left in, or Task Metadata differs from `task.toml` |
| A finding with no explanation | A warning or advisory finding was neither fixed nor explained in the README |

## How to fix it

1. Add a one-sentence bullet under `## Change Log` in the README for **every** edit to an existing task, as a **new** line, with the new version. Bump the version in `task.toml` (`X.Y.Z`).
2. Explain **every test you removed**: why it was wrong, redundant or replaced. Do not remove a test just to make a trial pass.
3. Make one change type per submission where you can, so the banner is easy to read.
4. Keep one frozen task folder for all runs of a submission. If you change anything, re-upload and let every stage run again on the new upload.
5. Set the agent timeout to `28800.0` and end `instruction.md` with the exact closing sentence using the same number N.
6. Replace symlinks with real files and do not touch file dates after you finish.
7. Explain in the README every warning you chose not to fix, and say if some `environment/` data files carry no canary.

## How it passes

- The changes banner is explained: every removed test has a README line.
- The evidence bundle is complete: one checksum, run limits, verifier reports.
- The reviewer decision is recorded.

## After the fix, re-check

- Folder 05 (`check-task-changelog`, `check-task-fields`) and folder 09 (metadata mismatch, placeholders).
- Every earlier gate on the new upload: Build, Oracle, Nop, Sufficiency.
- The final submission checklist in Section 10 of the guidelines.

## When it is not the author's fault

Codex-baked trials show as "not comparable" for the checksum by design. A changed checksum caused by the platform's own temporary task copy (for example `network_mode = "public"` or the flat timeout) is expected and left out of the comparison.
