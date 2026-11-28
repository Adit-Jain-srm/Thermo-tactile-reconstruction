# Static Checks (the platform's own)

## What this check is

Static Checks (stage 7) is **advisory**. It is plain code: no AI and no Docker. It runs mechanical checks on `instruction.md`, `test.sh`, the Dockerfiles, `task.toml` and the zip layout. The tables below cover 36 rows in 6 families, which the code expands to about 70 individual findings across seven modules (static checks 20, verifier isolation 16, hygiene 10, reproducibility 9, agent user 7, pinning 4, platform 4). Vendored folders (`vendor/`, `node_modules/`) are skipped by the hygiene checks.

Each finding is a **warning** (fix it), an **info** line (a note) or a **fail**. Most findings in a real report are info lines saying a check ran and found nothing. In two sample runs only 4 of 36 and 35 findings were warnings. Fix or explain the warnings and fails; read the info lines as notes.

This is different from folder 05 (the 28 official TB scripts). Both run; read both.

## Why it fails, and what to do

### Instruction and README

| Check | What it flags | What to do |
|---|---|---|
| Instruction shape | Word count, formatting, headings, absolute paths, closing sentence | Short, human-written prose; absolute paths; the exact closing sentence with the right N |
| `instruction_effective_length` | The instruction's words plus the `.md` and `.txt` files it names that the agent can read. A number for the reviewer, not a limit | Do not hide a long manual behind a short instruction |
| Dangling paths | A path named in `instruction.md` or `README.md` that exists nowhere in the task (runtime paths excepted) | Fix the path or create the file |
| `task_folder_name` | `[task] name` is not `terminal-bench/<folder>`, or the zip folder is not lowercase kebab-case with at most 3 words | Name the folder and `[task] name` to match |
| Metadata mismatch / placeholders | README Task Metadata not matching `task.toml`; `REPLACE_WITH_` placeholders left in | Copy the block the failing check prints; keep `task.toml` as the source of truth |

### Solution and answers

| Check | What it flags | What to do |
|---|---|---|
| `oracle_reads_tests` | `solution/` reads from `tests/`, uses a tests answer file, is identical to a tests data file or embeds its whole content (40+ characters), or imports a module that exists only under `tests/` | Compute the answer from the inputs using only the agent-facing interface |

### Dockerfile and environment

| Check | What it flags | What to do |
|---|---|---|
| Named volumes | Any `volumes:` block in `environment/docker-compose*.yml` | Remove compose volumes |
| Heredoc syntax line | A heredoc Dockerfile without `# syntax=docker/dockerfile:` on line 1 | Add the line (canary on line 2) |
| Unpinned installs | npm / npx installs and `curl` piped to `sh` (warn); unpinned apt packages (info only) | Pin npm, npx and curl-to-sh installs. Leave apt unpinned: pinned apt versions are rejected |
| `transitive_pins` | A pinned package whose own dependencies are not pinned | Pin all transitive dependencies (a lock file or full freeze) |
| `toolchain_pinning` | opam without a lock, elan or lake without `lean-toolchain` and `lake-manifest.json`, sbt without a lock, cpanm without `cpanfile.snapshot`, conda packages without `=version`, rustup/uv/nvm/pnpm bootstraps without a pinned version, `nvm install node` or `--lts` | One lock format per ecosystem; pin bootstraps |
| `huggingface_revision` | `from_pretrained`, `hf_hub_download`, `snapshot_download` or `load_dataset` without `revision=` | Pin a revision |
| Image digests | Every `FROM` (including `tests/` and helper Dockerfiles) and every compose `image:` not digest-pinned; a single-platform digest instead of the multi-arch index; a missing amd64 or arm64; `FROM --platform` | Pin the multi-arch index digest |
| Run-time downloads | `curl` or `pip install` in `solve.sh` or in scripts the instruction names | Bake everything into the image |
| Key-like strings, x86-only downloads | Key-like strings in `environment/`; x86-only downloads without a `uname -m` or `TARGETARCH` branch | Remove secrets; add the architecture branch |
| `bundled_binaries_single_arch` | ELF or Mach-O binaries in `environment/` built for one architecture only | Ship both architectures or build in the image |
| Hardware flags | `-march=native` style flags | Remove them |
| Resources | `gpu_not_available`; `agent_timeout_below_estimate` (`[agent] timeout_sec` under `expert_time_estimate_hours` x 3600) | Ask only for what the task needs; keep the timeout at or above your estimate |
| `bundled_data_licence`, `task_size` | Bundled third-party data or models with no notices; file count over about 80 (info only) | Add `THIRD_PARTY_NOTICES` or a licence section; keep the task reviewable |
| Mirror and tool parity | Same-named files that differ between `environment/` and `tests/`; tools the tests use that `environment/Dockerfile` installs but `tests/Dockerfile` does not; a verifier image lacking data the environment supplies | Make mirrored files identical; bake what the verifier needs into `tests/Dockerfile` |

### Reward and tests

| Check | What it flags | What to do |
|---|---|---|
| `test_sh_reward_binary` | `test.sh` writes anything other than a literal 0 or 1 to `reward.txt` | Write exactly 0 or 1 |
| `tests_py_reward_binary` | A Python test where `reward` or `final_reward` is assigned arithmetic, a min/max clamp, adjusted with `-=`, or a `write_reward(...)` helper gets a fraction | Threshold the score; the reward is 0 or 1 |
| Flaky tests (reproducibility) | Wall-clock assertions; live-folder scans (`os.walk`, `rglob` then read) without `FileNotFoundError` handling; a privilege drop without a `cd` or `cwd=`; a non-root image `USER` (note) | Deterministic assertions or a generous margin; handle vanishing files; `cd /tmp` before dropping privileges |
| Thread pools | Left to the vendored `check-cpu-threads` | Pin thread pools to the task's `cpus` |

### Grader isolation (only matters when the verifier runs or imports code the agent wrote)

Some rows describe `environment_mode = "shared"`. This guide requires `"separate"`, so those rows rarely fire.

| Check | What it flags | What to do |
|---|---|---|
| `verifier_reward_reset` | In shared mode, `test.sh` never removes or writes `reward.json` | Delete leftover reward files; write the reward last |
| `verifier_imports_agent_code` | `sys.path`, `importlib` or `runpy` on agent paths; `PYTHONPATH` | Keep pytest in the parent process; run agent code in a child process |
| `verifier_runs_agent_code` | Agent-written program run as root (no `user=`, `setpriv`, `runuser`, `su` or `sudo -u`) | Drop privileges to an unprivileged user |
| `verifier_tests_readable` | Agent code runs as another user but `/tests` is not `chmod 700` | Make `tests/` unreadable to agent code |
| `verifier_evaluates_answer` | `eval`, `sympify`, `pickle`, `yaml.load`, `torch.load`, or `compile()` / `__import__()` of a non-literal on agent output | Never evaluate agent text |
| `verifier_inherited_pipe` / `descriptors` | `os.fork` with `os.pipe`; `close_fds=False`, `pass_fds`, `os.set_inheritable` | The result file belongs to the verifier, not to a pipe agent code can write |
| `verifier_scans_source` | A restriction enforced by reading source (`ast.parse`, banned-import lists, `grep import`); bypassed by `exec`, `eval`, `importlib` or a pre-built binary | Prefer runtime isolation over source scanning |
| Result files and seeds | Results kept in `/tmp` or other agent-writable paths; predictable seeds in input file names | Keep results where only the verifier can write |
| Lean tasks | Keywords `macro`, `notation`, `syntax`, `elab`, `set_option`, `axiom`, `sorry`; toolchains on the unsound list | Audit axioms and the type fingerprint of the final theorem against a read-only project |

### Agent user (non-root)

| Check | What it flags | What to do |
|---|---|---|
| `agent_runs_as_root` | Neither `[agent] user` nor a final non-root `USER` is set. A warning, never a failure | Run agents as a non-root user; the Oracle must pass as that user |
| `agent_user_only_in_dockerfile` | The non-root user comes only from the Dockerfile `USER` and `task.toml` has no `[agent] user`. Some runners (Modal) ignore a Dockerfile `USER` | Set `[agent] user` in `task.toml` |
| User set-up | With a user set: the Dockerfile never creates it, never `chown`s files to it, gives it `NOPASSWD` or sudo, leaves toolchains under `/root` (including the maven image's `/root/.m2`), or `solve.sh` runs `apt-get install` at run time | Create the user, own the working directory, no passwordless sudo, move toolchains out of `/root`, pre-bake packages |

## How to fix it

1. Read the finding's name and message. Sort them: fail, then warning, then info.
2. Fix every fail and every warning. If you choose not to fix a warning, explain it in the task README. If a finding is a false positive, say so there too.
3. Treat a finding as advice for a human, not a verdict, but a reviewer reads every one.

## How it passes

No fails, every warning fixed or explained in the task README. Info lines are notes, not faults.

## After the fix, re-check

- Build, Oracle and Nop, if you changed the Dockerfile, tests or `solve.sh`.
- Folder 05: the TB scripts overlap with several of these rows.
- If you added an agent user, run the Oracle as that user.

## When it is not the author's fault

A grader-isolation finding in a task that never runs agent code in the verifier is usually an info note. The check is plain code, so it never fails from infrastructure.
