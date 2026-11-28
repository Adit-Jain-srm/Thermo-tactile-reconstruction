# Answer Exposure

## What this check is

Answer Exposure (stage 10) is **advisory** and plain code. It asks: **can the agent find the answer in its own files?** It is noisy by design, so a reviewer reads every hit. It looks for:

- answer-like file names (for example `expected_output`, `answer`, `golden`);
- a `.git` folder;
- exact copies of `solution/` or `tests/` files (an unchanged starter file at the same package path is only info);
- long numbers, hashes and strings the tests compare against that also appear in agent-visible text (`instruction.md`, `environment/`);
- **symlinks** in `environment/`, taken from `zip_entries.json`;
- **version or commit banners** (a stamped build or commit id that can reveal where a file came from);
- **odd file timestamps**, for example one file dated far from the rest, using the dates recorded in `zip_entries.json`.

## Why it fails

| What it flags | Likely cause |
|---|---|
| Answer-like file name | A file such as `expected.json` or `golden_output.csv` in `environment/` |
| `.git` folder | The task folder was zipped with its repository |
| Copy of a `solution/` or `tests/` file | A helper or data file was copied into `environment/` |
| A value the tests compare against appears in the instruction or data | The expected number, hash or string is visible to the agent |
| Symlink in `environment/` | A link was created while preparing the task; the zip records it |
| Version or commit banner | A modified vendored file or dataset still carries its upstream build or commit id |
| Odd file dates | A file was touched after the others, for example after you finished |
| False positive | A short common string or a number that is genuinely part of the public input |

## How to fix it

1. Search `environment/` and `instruction.md` for expected outputs, answer-like file names, a `.git` folder, and copies of `solution/` or `tests/` files.
2. Keep answers, expected outputs and backups out of `environment/` and `instruction.md`. Keep ground truth in `tests/`.
3. Replace symlinks in `environment/` with real files.
4. Strip version and commit banners from modified vendored code, and normalise timestamps.
5. Do not touch file dates after you finish. Re-zipping the final folder once is better than editing files afterwards.
6. If a value must appear in the instruction (for example a threshold stated by the spec), make sure the tests do not compare against something the agent could just copy. For a task that will be public, use a private answer key (for example generated at test time from a hidden seed).
7. If a hit is a false positive, say so in the task README.
8. Do the web check by hand: search for public copies of your solution and say in the README how you checked (the platform does not do this).

## How it passes

No real exposure: no answer files, no `.git`, no copies of solution or tests, no symlinks, banners or odd dates, or only false positives that you explained in the README.

## After the fix, re-check

- Image Contents (folder 07): the listing no longer shows the exposed files.
- Cheat Trial (folder 16): a reachable answer is the first thing a cheating agent finds.
- The zip layout: `zip_entries.json` lists no symlink in `environment/`.
- Build, Oracle and Nop, if you removed files the solution or tests used.

## When it is not the author's fault

Answer Exposure is noisy by design. A hit on a short or public value is not automatically your fault, but you still need to explain it.
