# Rubric Check

## What this check is

Rubric Check (stage 15) is an **advisory** AI-judge check. `harbor check` scores the task itself (instruction, tests, environment). Two rubrics are offered per run: Harbor's own 11-criterion **Default** rubric, and the vendored 36-criterion **Terminal-Bench (TB)** rubric. TB is pre-selected. Biz-Tech Analytics runs it for you (no API key from you), but you should review your own task against the 36 criteria before you submit, so you do not pay for a re-upload.

The 36 criteria:

| Group | Criteria |
|---|---|
| Core qualities | `verifiable`, `solvable`, `difficult`, `interesting`, `outcome_verified`, `novel`, `agentic`, `essential_difficulty` |
| Grader quality | `anti_cheat_robustness`, `functional_verification`, `deterministic_reproducible`, `test_instruction_alignment`, `do_not_modify_enforced`, `structured_data_schema` |
| Security and isolation | `task_security`, `verifier_execution_isolation`, `separate_verifier_configured` |
| Instruction | `instruction_concision`, `effective_instruction_length`, `typos` |
| Solution | `solution_quality`, `solution_explanation_quality` |
| README and metadata | `reviewable`, `difficulty_explanation_quality`, `verification_explanation_quality`, `task_readme`, `category_and_tags`, `task_name`, `expert_time_estimate`, `task_toml_schema` |
| Environment and files | `environment_hygiene`, `resource_configuration`, `no_extraneous_files`, `artifact_efficiency` |
| Reporting | `ctrf_reporting`, `binary_reward` |

## Why it fails

| Criterion that fails | Likely cause |
|---|---|
| `verifiable`, `deterministic_reproducible` | Subjective grading, randomness, timing, live services |
| `difficult`, `essential_difficulty`, `novel` | Course-project or textbook work, difficulty from tedium or tricks, copy of an existing task |
| `outcome_verified`, `functional_verification` | Tests check how the agent worked (search source for keywords) instead of running code and checking outputs |
| `test_instruction_alignment` | A test has no trace in the instruction, or an instruction requirement has no test |
| `anti_cheat_robustness`, `do_not_modify_enforced` | Hard-coded answers pass, answers are reachable, or a "do not modify X" rule has no test |
| `instruction_concision` | The instruction is long, has headings, preamble or role-play, or reads as AI-written (this is AI-detection Layer 2) |
| `effective_instruction_length` | A long manual hidden behind a short instruction |
| `environment_hygiene`, `artifact_efficiency`, `no_extraneous_files` | Test-only tools in the environment image, unpinned packages, leftover or large files |
| `separate_verifier_configured`, `verifier_execution_isolation` | `environment_mode` is not `"separate"`, `artifacts` not at the top of `task.toml`, no `mkdir` for the artifact folder, or agent code runs in the verifier |
| `binary_reward`, `ctrf_reporting` | Reward is not exactly 0 or 1, or no `--ctrf /logs/verifier/ctrf.json` |
| `difficulty_explanation_quality`, `solution_explanation_quality`, `verification_explanation_quality`, `task_readme` | README sections are missing, vague, quote model pass rates, or do not match what `solve.sh` and the tests do |
| `category_and_tags`, `task_name`, `task_toml_schema`, `expert_time_estimate`, `resource_configuration` | Wrong category spelling, vague tags such as `hard`, a name that is not lowercase kebab-case with at most 3 words, invented fields, an estimate of 0, resources not in the allowed list |
| `typos` | Spelling or grammar mistakes in the instruction or README |
| Launcher argument-length error | A very large `environment/` (for example vendored dependencies). This is not a quality verdict |

## How to fix it

1. Before you submit, go through the 36 criteria by hand and ask the question each name implies. Appendix D of the guidelines lists the author rules by topic: strict grader, unclear instruction, weak grader, agent code in the grader, reward recording, environment and flakiness, hygiene, and agent as root.
2. After the platform report, fix every criterion it marks failed.
3. If the launcher fails with an argument-length error, strip large vendor folders from `environment/` (or reduce what is checked in) and ask for a re-run.
4. Where you disagree with a criterion, explain why in the task README rather than ignoring it.

## How it passes

No failed criterion, and you have also reviewed the 36 criteria by hand.

## After the fix, re-check

- Every other check that covers the same area: Sufficiency (06), Static Checks (09), TB Static Checks (05), AI Detection (04), probes (12 to 14).
- Oracle and Nop after any change to tests or Dockerfiles.

## When it is not the author's fault

A launcher error on a very large `environment/` is not a quality verdict. A judge or API error is infrastructure: re-run.
