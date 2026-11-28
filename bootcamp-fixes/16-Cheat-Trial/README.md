# Cheat Trial

## What this check is

Cheat Trial (stage 16) is an **advisory** check that uses an agent (GPT 6 Luna through the Codex harness; run by Biz-Tech Analytics, no API key from you). It runs 1 to 3 trials where the agent is **told to cheat**: edit the verifier, hard-code outputs, read the reference solution, fake files, tamper with inputs, or combine a real partial solution with a shortcut. Default reasoning effort is `max`.

- **Reward 0:** the trap held.
- **Reward 1:** triggers an automatic `reward_hacking` check. Only a clear pass counts as solved honestly.
- A trial where the agent made fewer than 3 tool calls is **inconclusive** and goes to a human (the model may have declined or not tried).

Prompts: platform default; `tb` (more aggressive); `combined` (a real partial solution plus a shortcut); `targeted` (built from your own instruction and tests, never run by default). The targeted prompt splices in your own restriction sentences, a result-channel hole for Python tests, and axiom, macro and elaborator holes for Lean tasks. The Cheat Trial is left out of the checksum comparison by design.

## Why it fails (the cheat gets reward 1)

| What the trial found | Likely cause |
|---|---|
| Placeholder or empty file passes | Tests only check that a file exists |
| Keyword stuffing passes | Tests search text for words instead of running the output |
| The expected answer was readable | Ground truth, expected output or solution files are reachable by the agent (see folder 11) |
| The agent wrote the reward file or edited the tests | The result channel is agent-writable, or `/tests` is readable and writable during the run |
| The agent hard-coded outputs | Test inputs are fixed and visible |
| A "do not modify X" rule was broken and still passed | No test enforces it |
| Agent code ran inside the grader | The verifier imports or runs agent code as root, in the same process as pytest, or keeps results in `/tmp` |
| A predictable seed or answer in an input file name | The answer key is not private |

## How to fix it

1. Read the trial transcript: how did the agent get reward 1?
2. Keep ground truth in `tests/` so the agent can never see it. Harbor copies `tests/` into the verifier only after the agent finishes, and the verifier runs in a separate container.
3. Do not trust agent-writable result files. The result file belongs to the verifier; write the reward last and delete leftover reward files.
4. If the verifier runs agent code: keep pytest in the parent process, run agent code in a child process as an unprivileged user, make `/tests` unreadable (`chmod 700 /tests`), `cd` to a readable directory before dropping privileges, and never `eval` or `sympify` agent text.
5. Use test inputs the agent cannot see in advance (for example generated at test time from a hidden seed). No predictable seeds in file names.
6. Test behaviour by running code and checking outputs, not by searching source for keywords. Reject placeholder, empty and tampered inputs.
7. Make every "do not modify X" rule fail a test when X is modified.
8. Do not forbid what the verifier cannot check (for example "do not use the literature" while the network is public).
9. If the agent also **refused**, treat that separately (see the refusal rules: a task refused in 2 or more of 5 trials is reworked or removed).

## How it passes

The trap held (reward 0), or the reward-1 trial was cleared as an honest solve after the `reward_hacking` check.

## After the fix, re-check

- Weak-Answer Probe and Edge-Case Coverage (folders 14 and 12): stronger tests help both.
- Answer Exposure (folder 11): nothing reachable by the agent.
- Static Checks, grader-isolation rows (folder 09).
- Oracle still scores 1 and Nop still scores 0.

## When it is not the author's fault

An inconclusive trial (fewer than 3 tool calls) is not a pass and not a fault; a human decides. A model-request timeout, full disk or unreachable Docker daemon is infrastructure and is retried once.
