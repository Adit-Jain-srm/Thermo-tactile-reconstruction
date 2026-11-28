# Leakage Scan

## What this check is

Leakage Scan (stage 9) is **advisory** and plain code (no AI, no Docker). It searches the task files for unedited AI chat artifacts left in them: pasted assistant replies, "Sure, here is...", "As an AI language model", leftover prompt or conversation text, and similar traces. A reviewer reads every finding.

It sits next to the three AI-detection layers (folder 04) but is a different check: it looks for obvious leftovers, not for a writing-style score.

## Why it fails

| What it finds | Likely cause |
|---|---|
| Assistant-style opener or closer in `instruction.md`, README, comments or docstrings | Text was pasted from an AI chat without editing |
| Chat markers or prompt text in `solve.sh`, tests or data | A script or comment copied together with the surrounding reply |
| "Here is the updated file" style lines | A whole file was pasted from a chat answer |
| A false positive | A real sentence that happens to match a phrase pattern, for example inside a quoted data file |

## How to fix it

1. Open the finding and find the file and line.
2. Remove the leftover text and write the section yourself, in your own words, with concrete detail from your task (file names, values, edge cases).
3. Check the other files by hand as well: `instruction.md`, README, `task.toml` comments, Dockerfile comments, `solve.sh`, `solve.py`, `test.sh`, test files.
4. Do not just reword the phrase with a paraphrasing tool. Rewrite the passage.
5. If it is a false positive, say so in the task README and name the file.

## How it passes

No finding, or only findings a reviewer accepts as false positives.

## After the fix, re-check

- AI Detection (folder 04) and the `instruction_concision` rubric criterion (folder 15): the same text is read there.
- If you edited the instruction, the tests still match it (Oracle 1, Nop 0), Sufficiency still has no gap, and the closing sentence is intact.
- If you edited a test, add a line to the README Change Log.

## When it is not the author's fault

This is plain code with a fixed pattern list, so it does not fail from infrastructure. A match inside third-party data under `environment/` is likely a false positive; explain it in the README.
