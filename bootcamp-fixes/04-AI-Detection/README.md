# AI Detection

## What this check is

AI Detection is stage 11 on the platform. It is **advisory**, not gating: a failure does not block later stages, but it goes into the review report and a reviewer can reject the task because of it. It is the third of three AI-detection layers:

1. **The contributor policy.** Write the instruction and the solution yourself. It is a rule, not code, so nothing runs for it.
2. **The rubric criterion `instruction_concision`.** One criterion inside the Rubric Check (folder 15): an AI judge's opinion on writing style.
3. **GPTZero (this stage).** A real third-party score on `instruction.md` and `solution/solve.sh`. A file at or above **70%** completely AI-generated fails.

The platform does not merge the layers into one verdict. A clean GPTZero score does not clear a Layer 2 finding, and the other way round. Without a key the stage is shown as **skipped**, which is different from a clean pass.

The README is also meant to be written completely by a human. GPTZero does not scan it, but the rubric and the reviewer read it.

## Why it fails

- The text is smooth, generic and evenly structured, with filler words ("comprehensive", "robust", "seamless") and generic openers.
- The text has no concrete detail from the real task: no file names, values, edge cases or things that went wrong.
- `solve.sh` was pasted from an AI answer.
- It can also be a **false positive**. Detectors sometimes flag text a person really wrote, especially:
  - very short text,
  - highly technical or formulaic wording (specs, lists of requirements, commands),
  - text written by non-native English writers.

## How to fix it

1. Read the result: which file was flagged and how high the score is. A borderline score on short technical text is weaker evidence than a high score across a whole file.
2. Rewrite the flagged text yourself, in your own words:
   - State the real situation: what is in the environment, what you actually checked.
   - Use concrete details: file names, values, edge cases.
   - Use short, direct sentences. Drop generic openers and filler.
   - Keep your own voice. Cut paragraphs that say nothing specific.
   - Follow the instruction rules: no Markdown headings, no preamble, no role-play, absolute paths, 2 to 3 paragraphs, and the exact closing sentence.
3. Do **not** run the text through a paraphrasing or "humanizer" tool to lower the score. That hides AI use instead of fixing it, and a reviewer can still tell.
4. Do not change the meaning of the instruction while rewriting.
5. If it is a false positive, tell the reviewer in the submission notes and the task README: which file was flagged, that you wrote it yourself, and what evidence you can show (drafts, notes). The reviewer decides.

## How it passes

Both scanned files must score below 70% for the measurement to pass. A reviewer can accept an explanation separately. Keep the measured result and the reviewer's decision as distinct entries in the evidence.

## After the fix, re-check

If you edited the instruction or solution:
- The tests still match it (Oracle still scores 1, Nop still scores 0).
- The static checks still pass, including `check-instruction-headings`, the closing sentence, and the README Change Log rules.
- Sufficiency (folder 06): every requirement the tests enforce is still stated.
- The instruction still states the exact closing sentence with the right N.

## When it is not the author's fault

If the stage shows "skipped", no key was available on the platform. That is not a pass and not a fault: ask Biz-Tech Analytics to re-run it.
