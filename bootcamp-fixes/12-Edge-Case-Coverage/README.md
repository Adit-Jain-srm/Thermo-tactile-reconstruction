# Edge-Case Coverage

## What this check is

Edge-Case Coverage (stage 12) is an **advisory** grader-quality check that uses an AI judge (run by Biz-Tech Analytics, no API key needed from you). It works in two steps:

1. One AI call reads `instruction.md` alone (and up to 3 agent-visible spec or format files it names) and lists up to 16 edge cases an expert would handle.
2. A second call marks each case as covered or not covered by your tests, and says whether the Oracle itself handles it.

The optional check-and-run step then breaks the Oracle's answer on each uncovered case and runs it through the real verifier. `slipped_through` confirms the gap (the broken answer still passed). `caught` removes the case. An uncovered case makes the stage fail and goes to a human.

## Why it fails

| What the report shows | Likely cause |
|---|---|
| An uncovered edge case an expert would expect | No test exercises it: empty input, one item, duplicates, ties, boundary values, unusual formats, units, ordering, encoding, missing data |
| `slipped_through` | A deliberately broken answer for that case still scored 1: the tests are too weak |
| An edge case the Oracle itself does not handle | The reference solution does not cover every option the format or spec allows |
| An edge case drawn from a format file | A format or spec file the instruction names allows options that no test covers |
| A case the instruction does not mention | The judge reads the instruction alone, so something an expert would consider obvious but you never stated may show up. Decide whether to state it (and test it) or explain why it is out of scope |

## How to fix it

1. Read the list of uncovered cases. For each one decide:
   - **Real edge case:** add a test that fails when the case is handled wrongly, and make sure the Oracle handles it.
   - **Not in scope:** say so in the task README (and, if it affects what an agent must do, in the instruction).
2. Cover the obvious cases yourself before submitting: empty and unchanged output, single item, boundary values, duplicates, ties, both directions of every constraint (a required value is measured, and a forbidden one is rejected).
3. Put per-item bounds next to aggregate metrics and check every output per item, so a half fix cannot pass.
4. Do not use fixed, visible test inputs that an agent can hard-code against.
5. Every new test must trace back to something in the instruction, and every requirement in the instruction must be tested. Give each test a docstring.
6. Every option the format file allows should be handled by the Oracle and covered by the tests.
7. Keep tests readable (around 100 lines is a good guide) and deterministic.

## How it passes

Every edge case an expert would expect has a test, or you explained why it is out of scope. No `slipped_through` result.

## After the fix, re-check

- Oracle still scores 1 (new tests must not reject a correct solution) and Nop still scores 0, on both architectures.
- Valid-Variant Probe (folder 13): new tests must not be so strict that valid forms of the answer fail.
- Sufficiency (folder 06): a new test that checks something the instruction does not state creates a new gap. Add the rule to the instruction.
- The README Change Log, and the `## Verification explanation` section if the test set changed. If you removed a test, explain why (folder 17).

## When it is not the author's fault

A judge call can fail from a platform error. Re-run before changing the task. The judge can also invent edge cases that need domain knowledge; explain those in the README.
