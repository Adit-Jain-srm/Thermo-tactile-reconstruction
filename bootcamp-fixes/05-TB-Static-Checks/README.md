# TB Static Checks

## What this check is

TB Static Checks is stage 8. It runs Terminal-Bench's own official `check-*.sh` scripts, vendored verbatim: **28 scripts** at upstream commit `2e29ca9`. It is **advisory**, so a failure does not block the gates, but it goes into the review report and reviewers expect it clean. Upstream CI runs the same kind of checks, so a task that fails here would likely fail there too.

You can and should run these yourself before you submit (no API key needed):

```
uv tool install harbor==0.23.0
git clone https://github.com/harbor-framework/terminal-bench
cd terminal-bench
git checkout 2e29ca9 -- scripts/checks
command -v dockerfile-pin        # must print a path
for check in scripts/checks/check-*.sh; do bash "$check" tasks/<task-name>; done
```

Pass when no output line starts with `FAIL`. On Windows use Git Bash, not a bare `bash` in PowerShell (it can resolve to WSL).

## Why it fails

Each failure is usually a small, mechanical problem named in the log. The log shows the script name (for example `check-canary`) and a message, usually with the file and line.

| Check | What it wants | Why it fails |
| :---- | :---- | :---- |
| `check-canary` | The canary GUID in every text file, inside a comment (`#` in toml, Dockerfile, .sh, .py; `<!-- -->` in .md) | A file is missing it. Data files under `environment/` that the agent reads as input should **not** carry it: the platform shows a failure that points only at those as CONTESTED, so say in the README that they are data. The rule is under discussion in #2200 |
| `check-compose-volumes` | No `volumes:` blocks (named or host) in compose files | A compose file uses a volume. Bake the shared files into the images instead |
| `check-task-changelog` | A new bullet under `## Change Log` when you change an existing task; version `X.Y.Z` | The bullet is missing, edited instead of added, or the version is not `X.Y.Z`. Follow the script's message exactly |
| `check-task-fields` | Required `task.toml` fields, valid category and subcategory, a valid `author_github`, five README sections including `## Task Metadata`, README matching `task.toml` | A field or section is missing, a `REPLACE_WITH_` placeholder is left in, or the README bullets differ from `task.toml`. The failure output prints the full expected block: copy it |
| `check-task-package-name` / `-slug` / `-timeout` | `[task] name = terminal-bench/<folder>`; folder is lowercase kebab-case, at most 3 words; agent and verifier timeouts at most 28800 s | The generated `BTA/<name>` was left in, or the folder name is too long |
| `check-pip-pinning` / `check-pytest-version` | All pip and uv installs pinned with `==`; `pytest==9.1.1` and `pytest-json-ctrf==0.5.2` | A `pip install` has no `==` version, or another pytest version is used |
| `check-image-digests` | Every base image pinned by digest in every Dockerfile | A `FROM` has no `@sha256:` digest, or the `dockerfile-pin` CLI is not installed (the check then does not run; on the platform it shows as "skipped", typically 27 passed and 1 skipped). A skip is not a pass |
| `check-dockerfile-platform` / `-references` / `-sanity` | No `FROM --platform`; Dockerfiles do not copy `solution/` or `tests/`; no pinned apt versions; `apt-get update` plus cleanup | One of those is present |
| `check-instruction-headings` / `-suffix` | No Markdown headings; exact closing sentence with the right N | A `#` heading, a missing blank line before the sentence, or N does not match `[agent] timeout_sec` |
| `check-task-absolute-path` | Instruction uses absolute paths | A relative path such as `data.csv` |
| `check-test-file-references` | Output files used by tests and solution are named in the instruction | A test reads a file the instruction never names |
| `check-separate-verifier` | `environment_mode = "separate"`, `artifacts` at the top of `task.toml`, `tests/Dockerfile` with `COPY . /tests/`, and `RUN mkdir -p` for each artifact folder | `artifacts` placed inside a section (silently ignored), or the `mkdir` is missing |
| `check-test-sh-sanity` / `check-trial-network-fetch` / `check-verifier-tooling-baked` | `test.sh` uses an isolated Python environment, does not fetch from the internet or install pytest at verify time | `curl \| sh`, `pip install pytest` or `git clone` in `test.sh` |
| `check-allow-internet` / `check-no-allow-internet-true` | `allow_internet` is not set at all | The deprecated field is present, as `true` or `false` |
| `check-cpu-threads` / `check-nproc` | Thread pools match the task's `cpus`; no bare `nproc` | A script uses the host's CPU count |
| `check-resource-sizes` / `check-gpu-types` | cpus 1, 2, 4, 8 or 16; memory 1024 to 32768 MB; GPU type is an allowed name (such as `H100`) | A value outside the list |
| `check-no-cheat-dir` | No top-level `cheat/` folder | The folder exists |

The scripts are the final authority. Read the message and the script name, since it tells you the rule.

## How to fix it

1. Find which check failed and read its message.
2. Fix only what the check names:
   - Canary: add the canary string to the flagged file (but not to agent-input data files).
   - Compose volumes: remove the `volumes:` block and bake the files into the images.
   - Change Log: add it as a **new** line, not an edit of an old one.
   - Task fields: fill the missing fields and make the README metadata identical to `task.toml`. Leave fields Harbor generates as they are, and do not invent fields.
   - Pip pinning: pin every install with `==`, and pin transitive dependencies.
   - Digests: pin the multi-arch index digest (`docker buildx imagetools inspect image:tag`).
   - nproc: use the task's configured CPU count.
3. Do not add `|| true`, remove the check's target, or delete the flagged file just to silence it.
4. If you edited the Dockerfile or tests, re-check that Build, Oracle and Nop still pass.

## If you think the check is wrong

- The message may be a real rule that is hard to satisfy, such as the canary on fixture files. Ask the reviewer rather than working around it.
- Our copy of the checks is pinned to one commit and can be older or newer than upstream's. If our platform fails something upstream accepts, or the reverse, tell the platform team. The official repository wins if they differ.

## How it passes

All 28 checks show PASSED, or only the failures a reviewer has agreed to accept (for example a CONTESTED canary on data files that you explained in the README).

## After the fix, re-check

- Build, Oracle and Nop, if you touched the Dockerfile or tests.
- Folder 09 (Static Checks): it repeats some of the same rules in its own way (`task_folder_name`, pinning, metadata).
