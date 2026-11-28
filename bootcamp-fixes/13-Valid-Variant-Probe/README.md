# Valid-Variant Probe

## What this check is

Valid-Variant Probe (stage 13) is an **advisory** AI-judge check. It needs an Oracle pass first. The AI reads `instruction.md` and `solution/` (never `tests/`) and proposes up to 4 edits that change only the **form** of the answer, not its meaning. Each proposal must quote an instruction sentence that allows it (for example `11800.0` vs `11800.00`, `px` vs `rem`, a different ordering, extra whitespace, a different case or notation). Each variant is run through your verifier as an Oracle trial.

A **rejected variant** means your grader may accept fewer forms than the instruction allows: a correct agent could fail for a formatting reason.

## Why it fails

| What the report shows | Likely cause |
|---|---|
| A numeric variant rejected (`11800.0` vs `11800.00`, `1e4` vs `10000`) | The test compares strings, not numbers |
| A unit or notation variant rejected (`2rem` vs `32px`) | The test compares literal strings instead of computed values |
| An ordering or whitespace variant rejected | The test wants one exact order or exact whitespace that the instruction does not require |
| A case variant rejected | The test is case-sensitive but the instruction does not say so |
| An equivalent construction rejected (a determinant in another notation, a valid chord voicing, a different build method) | The grader checks one artifact instead of the outcome |
| The test compares against the Oracle's exact artifact | A stored golden file or exact string is used as ground truth |

## How to fix it

1. Read which variant was rejected and which instruction sentence it quotes.
2. Try these variants yourself first: take the Oracle output, change one allowed form at a time, and run the verifier.
3. Fix the test:
   - Accept every value, option, wording, notation and format the instruction lists as allowed, including equivalent constructions.
   - Compare numbers and strings tolerantly (11800.0 vs 11800.00, ordering, whitespace, case).
   - Compare computed values with a tolerance, never literal strings.
   - Never compare against the Oracle's exact artifact, a stored golden file or an exact string, and never grade against the reference's own outputs.
4. If the domain can be argued (a chord, an equation, a legal rule), cite your source in the README. If only a human can make the reference, say so and get independent expert verification.
5. If the instruction is what is too loose (it allows a form you do not want), tighten the instruction instead and keep the test strict.
6. In the `## Verification explanation` section of the README, say why other correct methods also pass.

## How it passes

Every variant that the instruction allows is accepted by the verifier (reward 1).

## After the fix, re-check

- Oracle still scores 1 and Nop still scores 0.
- Weak-Answer Probe (folder 14): loosening a test must not let a broken answer pass.
- Sufficiency (folder 06): tags `[reverse]` and `[ground-truth]`.
- The Failure Analysis note "possible over-strict grader" (several trials failing the same single check while the rest pass) is the same problem seen in the agent trials.

## When it is not the author's fault

The probe needs an Oracle pass first. If the Oracle did not pass, fix that before this check. A variant that the AI proposes but that the instruction does not really allow is a judge error; explain it in the README.
