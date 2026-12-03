## Summary

We entered a Gemma 4 coding agent at two sizes: **Gemma 4 31B** (4-bit, one agent) and **Gemma 4 E4B** (the small model). Our best public score was **0.17** with the 31B and **0.06** with E4B. One task on the public board is about 0.017, so that is roughly 10 and 3 or 4 of 58 tasks.

The more useful result is what did *not* work. We kept a ledger of 71 ideas. Of the 40 we measured, **3 moved a measured outcome up, 15 moved it down or failed a check set in advance, and 22 showed no clear move.** This write-up is mostly about why.

Everything here is a count from a recorded run. These are personal learning projects, not affiliated with any employer or organisation.

## The agent

- Declarative YAML only, one base model, one agent (no sub-agents in the scored entries).
- **Two fixed first calls:** install a small skill, then run `find.py` with names from the issue. It ranks source files and leaves test code out.
- **An edit fallback** (`edit.py`): when `edit_file` fails on a copy error, the same change is retried through a search-and-replace that tolerates escapes and spacing.
- **A patch-first rule:** have a real edit in place early, then spend the remaining calls testing it.
- The prompt says what the grader strips (test files, runner config), so the agent fixes library code.

## Leaderboard entries (public score)

| Entry | Model | What it was | Score |
|---|---|---|---|
| 1 | E4B | one agent, 4.5 minutes | 0.05 |
| 3 | E4B | lean prompt, no `submit_patch` | 0.03 |
| 4 | E4B | localize-first prompt | 0.05 |
| 31B-d2-5m | 31B | our stack at 5 minutes | 0.12 |
| 31B-public | 31B | the public Budget-Fit bundle, unchanged (our baseline) | 0.15 |
| **31B-e8** | 31B | our agent, 8 minutes, 36 calls | **0.17** |
| 31B-e8, repeat | 31B | the same files again | timed out |
| 31B-e8, 50 calls | 31B | call cap 36 to 50 | timed out |
| 31B-e8-fix-c32t6 | 31B | scratch-file fix, 32 calls, 6 minutes | 0.12 |
| 31B-c32t6-locator | 31B | plus a `find.py` fallback for thin issues | 0.15 |
| 31B-c36t6-locator | 31B | the same at 36 calls | 0.12 |
| **E4B-all** | E4B | our stack: edit fallback, short anchors, fixed first calls | **0.06** |
| E4B-pub | E4B | a published 0.08 E4B config, as published | 0.05 |
| E4B-mobius-max | E4B | a published study's largest scaffold, output capped at 8,192 | 0.01 |

## What we learned

**1. The board is noisier than most changes are big.** Ten public draws of the same Budget-Fit bundle averaged 0.166 and ranged from 0.13 to 0.18. Our own 31B-e8 scored 0.17 once and timed out on its repeat. A published 0.08 E4B config scored 0.05 for us. So a one- or two-task gain on one entry is not evidence.

**2. Budget is a time-limit problem first.** At 8 minutes and 36 calls the entry finished once and ran out of the scorer's time once. At 50 calls it timed out. 32 calls and 6 minutes always finished. On the competition's 4×L4 hardware, a 31B turn's time follows what the model *writes* (about 29 s per 1,000 output tokens), not what it reads.

**3. The size of the real fix decides most outcomes.** On the 76 practice tasks whose reference patch passes, fixes of 5 added lines or fewer were solved 54 of 84 times; fixes of 16 to 40 lines, 0 of 24. Which agent ran carried almost no weight.

**4. Only 74 of the 129 practice tasks pass with their own reference patch** in the competition's verifier. Scores on the practice set should be read against 76 passable tasks, not 129.

**5. A passing self-check often misleads.** Of 84 unsolved runs, 44 had just seen their own check pass, and 34 of those were the agent's own script. Ending on an existing repository test did better (19 of 29 solved) than ending on the agent's own script (38 of 72).

**6. The small model has a ceiling we could not move.** Twelve E4B runs on the same 23 tasks, across every setup we tried, solved a stable core of 4 and a rotating fringe of 5; 14 tasks were never solved. No E4B entry we could find, ours or another team's, scored above 0.08.

**7. Context arithmetic matters.** The server's window is 32,768 tokens and the output cap is reserved from it. At a 16,384 cap, E4B prompts (up to about 15,700 tokens) overflowed; at 8,192 the same package ran clean.

## Ideas that failed their checks

We set a pass mark before measuring, on recorded traces and CPU, before spending a GPU run or a submission.

- **Compile check after each small-model edit:** caught 61 of 193 broken patches (32%; mark 60%).
- **Retry when the repository's own tests break:** flagged 44% of failing patches but also 9 of 67 solved ones.
- **Voting over three attempts:** 4.7 of 23 against 4.0 for one run; no attempt solved a task the submitted patch missed.
- **Routing "big fix" issues to a plan:** the switch flagged 7 of 48 big fixes (mark 70%).
- **Forcing a test before submit:** 35 of 76 against 36.
- **Halving the thinking budget, an import-path hint, a twin-function checker, showing code in the finder:** each down or no move.
- **Restoring an earlier patch from the same run:** of 48 earlier patches, the verifier passed 0. Agents do not have a passing patch and then lose it.

## What did help

- **Leaving test code out of the file ranking:** the right file reached the top 10 on 7 tasks only with tests left out and 0 the other way (p = 0.016).
- **8 minutes instead of 5 on unseen code:** 17 of 25 against 12 of 25 on tasks from our own repository.
- **Keeping scratch files out of the workspace:** refused writes fell from 113 to 24.

## How we worked

- Every run is a row. Agent traces went to a tracing store, and failures were sorted by their first wrong decision. The most common one: to keep reading after the lines to change were already on screen.
- Development runs were used for a mechanism (failed edits, cap endings), never to compare resolve counts: six runs on the same 23 tasks resolved 3 or 4 each.
- Because the hidden tasks come from private repositories, we built a second task set from our own repositories as a closer proxy for unseen code.

## Limits

One model family, one account, and mostly one draw per entry. The practice counts describe what happened; they were read after the runs and do not prove a cause. Hardware differed between development runs (Colab A100, Kaggle 4×L4), and we do not compare times across them.

## Code

Apache 2.0. The agent's configuration and the analysis behind each number are in the linked repository.
