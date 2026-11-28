# Weak-Answer Probe

## What this check is

Weak-Answer Probe (stage 14) is an **advisory** AI-judge check. It needs an Oracle pass first. The AI proposes up to 6 edits to `solution/`, each **breaking exactly one rule the instruction states**: corrupt k of n outputs, blank a field, embed a forbidden library or pre-built artifact, drive X/Z/NaN values. Each broken answer is run through your verifier and must score **0**.

A broken answer that scores 1 is `slipped_through` and fails the stage. It means a rule in your instruction has no test that fails when the rule is broken.

## Why it fails

| What the report shows | Likely cause |
|---|---|
| Corrupting k of n outputs still passes | The test checks an aggregate (a count, an average) or a sample, not every item |
| A blank field still passes | The test does not check every field, or only checks that the key exists |
| A forbidden library or pre-built artifact still passes | A "do not use X" or "do not modify X" rule in the instruction has no test that enforces it |
| X/Z/NaN values still pass (simulation tasks) | The grader does not fail on unknown or invalid values |
| An unchanged or empty answer passes | The test accepts empty output or the starting state |
| A half fix passes | The test covers only one path where the bug exists |
| A tolerance is too loose | Tolerating 5 to 20 wrong replies is too loose |

## How to fix it

1. Read which rule was broken and which edit slipped through.
2. For every rule in the instruction (MUST, MUST NOT, keep, rather-than, "only", every "do not modify X"), write a test that fails when the rule is broken. Every stated restriction is outcome-based and verifier-enforced, or removed from the instruction.
3. Test the real outcome, not a proxy or a modelled shortcut. Test every path where the bug exists, and test constraints in both directions (a required value is measured, and a forbidden one is rejected).
4. Put per-item bounds next to aggregate metrics, and check every output per item. Justify any tolerance.
5. A test must not pass on empty or unchanged output. A skipped test must fail, not pass.
6. Verify protected declarations, not only their types. Scan parsed structure, not raw text, and prefer runtime isolation over source scanning (an AST scanner is bypassed with `exec` or `eval`). Simulation graders must fail on X/Z outputs. Proof tasks audit the axioms and the type fingerprint of the final theorem against a read-only project.
7. If you cannot test a rule, remove it from the instruction. Do not write a rule that no test can enforce (for example "do not use the internet", since the network is public).
8. Run the check yourself: revert one hunk of `solve.sh`, blank one field, corrupt a few outputs, and confirm the verifier gives 0 each time.

## How it passes

Every broken answer scores 0. No `slipped_through`.

## After the fix, re-check

- Oracle still scores 1 and Nop still scores 0.
- Valid-Variant Probe (folder 13): stricter tests must still accept every allowed form.
- Edge-Case Coverage (folder 12) and Cheat Trial (folder 16), which probe the same weakness from other sides.
- Sufficiency (folder 06): tags `[coverage]`, `[loose]`, `[trust]`, `[fixed-input]`.

## When it is not the author's fault

The probe needs an Oracle pass first. A broken answer that does not really break a stated rule is a judge error; explain it in the README. A platform error in the judge call is infrastructure: re-run.
