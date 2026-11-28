# Sufficiency (Instruction Sufficiency)

## What this check is

Sufficiency is gate 4\. An AI judge reads `instruction.md`, `solution/` and the files that really reach the agent's container, and asks one question: **can an agent work out every requirement the hidden tests check, using only the visible instruction and the files it can see?**

The tests are hidden from the agent. So everything a test checks must be inferable from `instruction.md` and the environment files. If a test demands something the instruction never says, an agent can do the work correctly and still fail. That is an unfair task.

The guide's rule for this stage: name every output file and format, give exact schemas, and state every requirement the tests check.

The judge runs 1 to 3 times (later runs see the sections in a different order). The majority decides and any split is shown as disagreement. Each gap starts with a tag (the 18 tags are below).

Contributors do not run this check themselves. It needs an API key, so Biz-Tech Analytics runs it on the platform. Use the tags below as a checklist while you write the instruction.

## Why it fails

| What the judge reports | Likely cause |
| :---- | :---- |
| An output file name or path is not stated | The tests read a file the instruction never names |
| A format or schema is not given | The tests expect specific keys, columns, field order, units or number formatting that the instruction does not describe |
| A threshold or tolerance is hidden | The tests check a value (for example "within 1%", "at least 0.95", "under 2 seconds") that the instruction never gives |
| A specific value or identifier is demanded | A test requires one exact string or ID when the instruction allows several correct answers (for example PR \#2042, where one evidence reference was required) |
| A step or convention is not inferable | The instruction leaves out a rule or convention that the tests assume, and the visible files do not reveal it |
| The instruction and tests disagree | The instruction says one thing, and the tests check another (a promised behavior has no test, or a tested behavior is never promised) |
| A rule lives only in README.md, `solution/`, `tests/` or a build-stage-only file | The agent never receives it |
| The judge says information is missing, but it is there | The task text is very long. The judge reads at most 150,000 characters per file and 500,000 in all, and treats the rest as missing |
| A false alarm | The judge lacks domain knowledge to see that a step is derivable from the data (see "Deliberately unstated steps" below) |

## The 18 tags

| Tag | The judge asks | Your fix |
| :---- | :---- | :---- |
| `[reverse]` | Is every allowed value or option accepted by some test? | Make the verifier accept everything the instruction allows |
| `[reading]` | Are several readings of the instruction defensible? | Rule out all but one in the instruction |
| `[hidden-rule]` | Is a tie-break, ordering or de-duplication rule stated only in the tests? | State it in the instruction |
| `[stale]` | Do numbers in the instruction disagree with the data? | Keep the instruction in sync with the data |
| `[source]` | Is an expected value not justified by any line in the spec or data? | Trace every expected value to a line |
| `[oracle]` | Does the solution copy the answer instead of computing it? | Compute it |
| `[coverage]` | Does every MUST / MUST NOT rule have a test that fails when it is broken? | Add the missing test |
| `[loose]` | How many wrong outputs still pass? Does any test pass on empty output? | Tighten the tolerance; reject empty output |
| `[trust]` | Does a test read results from a file the agent can write, or measure a modelled shortcut instead of the real outcome? | Read results the agent cannot write; test the real outcome |
| `[fixed-input]` | Would hard-coded answers pass because test inputs are fixed and visible? | Use inputs the agent cannot see in advance |
| `[fields]` | For every output field a test checks: what does the instruction say and what does the test compute? | Define every checked field |
| `[docstring]` | Do comments or docstrings in agent-visible files contradict the tests? (They count as part of the instruction) | Fix the contradiction |
| `[numbers]` | Is every tolerance, threshold or count the tests enforce stated? | State it |
| `[identifier]` | Do accessions, versions and coordinate systems agree with the data? Simple derived values are recomputed | Validate against the real reference; never reuse a real identifier for modified data |
| `[admitted]` | Does a test's own comment say something is not stated, not specified or implicit? (A plain regex finds up to 25 such lines under `tests/`) | Remove the gap rather than the comment |
| `[ground-truth]` | Are the expected values independent, or the reference's own output? Is anything graded by agreement with the reference? | Never grade against the reference's outputs |
| `[formula]` | Is a formula the answer depends on missing from the instruction? | State the formula |
| `[invisible]` | Does a rule appear only in README.md, `solution/`, `tests/` or a build-stage-only file the agent never receives? | Move it into `instruction.md` or a file copied into the final image |

## How to fix it

1. Read the judge's output. For each missing item, find the test that checks it.  
2. Make a list of everything the tests check: every output path, file format, key name, unit, tolerance, ordering rule and special case.  
3. For each item, choose one fix:  
   - **State it in the instruction.** Add the file name, format, schema, tolerance or rule. This is the usual fix.  
   - **Show it in a visible file.** An example input and output file in the environment can define a format better than a sentence. The file must be copied into the final image (see folder 07).  
   - **Loosen the test.** If the test demands more than the instruction should reasonably ask (an exact ID, a particular route), change the test to accept every correct answer.  
4. Check each instruction rule the other way round: every "must", "never" and "preserve" sentence should have a test. A rule with no test is a separate gap (PR \#2073).  
5. Do not give away the solution. State **what** the result must look like, not **how** to produce it. The difficulty should come from the reasoning, not from guessing hidden requirements.  
6. If the text is very long, put the key requirements first, or make the task files shorter, so nothing is cut off.  
7. Rules that appear only inside a PDF or an image are not read by the judge. State them in `instruction.md`.  
8. After editing the instruction, re-run the later stages. The tests and the instruction must still agree.

## Deliberately unstated steps (a special case)

Sometimes a step is left out of the instruction on purpose, because finding it is the skill being tested (for example the correction in PR \#2076, which was derivable from the data). The judge may flag this as a hidden requirement.

If this is your case:

- Check that the step really can be derived from the data or files you provide.  
- Tell the reviewer in the submission notes and the task README: what the step is, which provided data lets an expert derive it, and what a naive answer would give.  
- This note is a recommended practice from our review work, not an official guide rule yet. A person with domain knowledge makes the final call.

## How it passes

- The judge finds that every requirement the tests check can be worked out from the instruction and visible files.  
- Or a reviewer accepts your explanation for a deliberately unstated step.

## After the fix, re-check

- **Agent Trials** (the next gate): a clearer instruction often changes the pass rate. Make sure the task is still hard enough for the reasons you intend.  
- **Oracle** still scores 1 and **Nop** still scores 0, if you changed any test.  
- The static checks still pass, including the README Change Log rules, if you edited files.  
- If you edited the instruction, run the AI Detection check again on the new text.  
- The instruction still ends with the exact closing sentence and the right N.

## When it is not the author's fault

A judge call can fail from a platform error (for example an API or credential problem). That is an infrastructure issue. Re-run the evaluation before changing the task.