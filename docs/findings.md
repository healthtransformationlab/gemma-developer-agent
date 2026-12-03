# Findings

What the runs found, newest first. Each number names the run or table it comes from. Unless a line says "planned
test", these are counts of what happened, read after the runs: they describe, they do not prove. Development-set
runs are the competition's 129 public practice tasks; the leaderboard scores about 58 hidden tasks. The analysis
session's page, with its charts and tables, is at https://claude.ai/artifact/3pUApgvhJyhgjB2wbuxZEU (private to the
owner).

Findings are in two parts. **For the leaderboard** holds what bears on what we enter: what the hidden tasks are
like, how entries compare, and which agent changes are worth an entry. **Backlog** holds what is true of the practice
set or our own tooling but does not change an entry; it waits until the leaderboard work leaves room. A finding moves
up only with a reason it applies to the hidden tasks.

## For the leaderboard

### From leaderboard entries and safety runs, November 27

**30. An answer cap reserves context: at `max_output_tokens` 16384 the competition's 32,768-token server leaves a
prompt only 16,384 tokens, and E4B prompts reach 15,700.** (#183; E21 and E22, Kaggle 4xL4.)
- **What happened.** The Mobius study's max scaffold, as published, asks for 16,384 output tokens. In its safety run
  (E21) fastapi_15280 ended in `ContextWindowExceededError` ("you requested 16384 output tokens and your prompt contains
  at least 16385 input tokens"). In that run's 298 calls, 17 of 23 tasks had a prompt within 2,000 tokens of the limit
  (largest 15,710), two solved ones among them. No answer was longer than 5,124 tokens.
- **The fix held.** At 8192 the same package ran 23 tasks with no error (E22). The scorer compacts at 14,336 tokens, but a
  single long tool output can carry a prompt past it before compaction runs.
- **The rule.** A package's cap plus the largest prompt it meets must stay under 32,768. Every E4B package here asks
  for 8,192 (24,576 left for the prompt); the two 31B packages ask for 12,288 (20,480 left). Check this before any
  package with a bigger cap takes a slot.

**29. No E4B entry on record, ours or another team's, scored above 0.08 (they range from 0.01 to 0.08), and the
published 0.08 config drew 0.05 for us.** (Kaggle submissions list; `analysis/e4b_public_notebooks.csv`.)
- **Ours:** 0.05, 0.03, 0.05 (L1 to L3), 0.06 (E4B-all, L14), 0.05 (E4B-pub, L15).
- **Others, as their authors report them:** the published config 0.08 for its author, and 0.01 to 0.06 for every
  structural change the author tried; nissandutta's Budget-Aware v2 bundle 0.01; dheerajpiduru's v7 0.08 then
  0.06 unchanged, and six E4B entries from 0.05 to 0.08; Arn2011 0.06 then 0.03 on identical reruns; Muhammad Akhtar
  Quddus 0.08, then 0.05 with a changed prompt.
- **What it means.** One task is about 0.017. Plain configs land between 0.03 and 0.08, a band about three tasks wide, and the same files move
  within it from draw to draw. The small board's top, 0.12, is two tasks above the best draw on record. Unless a
  team has an unpublished mechanism, the bonus goes to a high draw among configs with the same mean. So final
  picks are read by the mean over draws, not by one entry's best score, and a new config takes a pick only on more
  than one draw or on outside evidence.


### CPU estimate on practice tasks

**16. Behavior/literal fallback in `find.py` for issues with ≤2 code identifiers.**
On all 129 practice tasks (`analysis/find_behavior_eval.py`, clones at each task's base commit; CPU only), today's
identifier ranking left the reference file out of the top 10 on **50** tasks (35 of those name ≤2 usable
identifiers; list: [`analysis/find_top10_misses.csv`](../analysis/find_top10_misses.csv)). With the fallback
(`rank_for_issue`: quoted/error literals plus stemmed behavior words against module and function names, docstrings,
comments and option names; ≤8 files each with best function and a one-line reason; no word list tuned on reference
patches):

| Slice | Old top-1 / 5 / 10 | New top-1 / 5 / 10 |
|---|---|---|
| Overall (129) | 39 / 69 / 79 | **41 / 88 / 99** |
| Old misses (50) | 0 / 0 / 0 | 5 / **18** / 23 |
| Old hits (79) | 39 / 69 / 79 | 36 / 70 / 76 |

**18 of the 50 misses** move into the top 5; **3 regressions** on today's hits (new rank missing or >10). Mean added
time **1.87 s** a call (`added_seconds` in [`analysis/find_ranks_behavior.csv`](../analysis/find_ranks_behavior.csv)).
Pass mark for a GPU trial (≥15 rescued to top 5, ≤3 regressions) is met. The fallback is for offline check and for
`--issue` / `rank_for_issue`; it does not change the usual `find.py NAME...` path when the agent passes more than two
identifiers.

### CPU estimate from recorded runs, not a run of the change

**28. On recorded E4B runs, an agreement vote over 3 attempts solves 4.7 of 23 against 4.0 for one run; and our
thinking-off test (E19) also switched off thoughts, so zero thinking was never tested cleanly.** (#168; CPU only, from
recorded results.)
- **The vote.** For every 3-run subset of the 5 E4B runs with patches on disk (`devset-e4b-all-k`, `-colab-l4`,
  `-max-output-8192`, `-prompt98-out8192`, `-tests`), each task gets the patch E4B-vote's own `choose()` would apply:
  the largest group of matching source changes, ties to the smallest change. The vote solves **4.70** on average
  against **4.00** for one run, and beats the mean of its own three members in 8 of 10 subsets (1 tie, 1 loss). A
  perfect pick of the three would solve 5.6. A second attempt only when the first left no source patch would add 0.3.
  Table: [`analysis/e4b_vote_simulation.csv`](../analysis/e4b_vote_simulation.csv); script
  `analysis/e4b_vote_simulation.py`.
- **What this doesn't show.** The recorded runs are full-length single attempts. E4B-vote's attempts are shorter, so the
  vote's gain on a real run can be smaller. A development run measures that.
- **Zero thinking.** E19 set `thinking_budget: 0` and `include_thoughts: false`. Another team reports the second setting
  raised malformed tool arguments from 3 to 132, and that zero thinking with thoughts kept solved 16 of 114 against 10
  at 4,096 (forum topic 760014, their local runs). E19 had the most runs with a failed edit of any E4B setup (11 of 23).
- **Edits are not the bottleneck.** On the same records, 53 of 149 failed E4B runs had a failed edit_file call. But
  E4B-all, which carries the edit fallback and copyfix, has fewer such runs (5 and 6 of 23) and solves the same 4 or 5.
- **Location matters on 3 tasks.** Of the 95 failed runs in those 5 runs, 50 edited a file the reference fix changes,
  27 edited only other files and 18 left no source patch. On small-fix tasks the wrong-file runs gather on fastapi_14492,
  rich_4076 and rich_3944. The last two have issues of two or three words and a link, so no search can find the place.
- **Addendum, November 26: the development run adds nothing.** `devset-e4b-vote3` (the owner's Colab L4, 23 tasks,
  package at commit 8460c5a) solved **4 of 23**, as single E4B runs do (4 of 23 on the same L4 with E4B-all, 4 of 23
  with thinking off, 4 of 20 for E4B-pub on Kaggle). Each attempt's diff, which the vote printed, was graded on CPU with
  the competition's own `verify_task`; that grader gives the run's own verdict on all 23 submitted patches. **No
  attempt solved a task the submitted patch missed**, so a perfect pick of the attempts also solves 4, and the vote's
  pick solves every task one of its attempts solved (3 of the 13 it could be graded on). Short attempts that share one
  task's budget (42 calls, 9 minutes) solve the same tasks or fail on the same tasks: fastapi_14463 is the only task
  where attempts disagreed (attempt 3 alone solved it). The vote ran in **16 of 23** tasks (in 7, the attempts used
  every call or the time first), and a task took **299 s** on average, against 173 s for E4B-all on the same GPU. Two
  of the three stop marks set before the run were hit (vote run in under 90% of tasks; time), so E4B-vote takes no
  slot. Separately, the voter called `vote.py` and `submit_patch` in one turn, so the two raced: of the 4 tasks where
  the vote's pick differs from the last attempt, the patch taken was the last attempt's in 1, the pick's in 2 and
  neither in 1. Commit dcb44de submits in a separate last agent.
  Table: [`analysis/e4b_vote_dev_run.csv`](../analysis/e4b_vote_dev_run.csv).
- **Addendum, November 26: full attempts vary, but the vote can't find the right one.** E4B-vote-full (#170) runs
  three of E4B-pub's own attempts per task (thinking 4,096) with 100 calls and 9 minutes. It ran on Kaggle's 4×L4
  (`devset-e4b-vote-full-k`, owner yes). Kaggle cancelled the kernel at the runner's 45-minute default limit, after
  8 of 23 tasks (health-transformation-lab-nlp #975). On those 8, graded on CPU:
  - **Solves.** The submitted patch solves 2 and a perfect pick of the attempts solves 3. On fastapi_14492 only
    attempt 2 solved it, and the vote picked attempt 1: the two attempts with a source change disagreed, and the
    tie went to the smaller change.
  - **Stop marks.** The vote ran in **6 of 8** (in 2, the 9 minutes ran out during attempt 2) and a task took
    **261 s** on average. The 90% mark allows 2 misses in 23, and both were spent in 8, so the idea takes no slot.
    The remaining 15 tasks were not rerun.
  - **What it shows.** Full attempts do differ, where short ones did not. A picker that can tell the right attempt
    from the wrong one (a vote needs two that agree) is the open question.
  - **Cost.** 1.5 Kaggle GPU hours.
  - Table: [`analysis/e4b_vote_full_k_run.csv`](../analysis/e4b_vote_full_k_run.csv).
- **Addendum, November 26: three different setups solve the same four tasks.**
  - **The CPU check.** On the 6 recorded full E4B runs, with 6 different setups, one run solves 4.00 of 23, a vote over 3
    runs 5.10, a pick that prefers the run whose last test passed 5.35, and a perfect pick 5.90
    (`analysis/e4b_vote_picker_check.py`; CPU only, from recorded results). The test signal adds little: of 24 solving
    runs, only 3 ended on a passing test.
  - **The run.** E4B-vote-diverse (#172) runs E4B-pub, then E4B-all (its copyfix adapter and edit-fallback skill), then
    E4B-pub without thinking, and votes, leaving out attempts that don't compile. It ran on Kaggle's 4×L4
    (`devset-e4b-vote-diverse-k`, owner yes, 1 kernel, not cut).
  - **What it solved.** 4 of 23: fastapi_14301, fastapi_14463, fastapi_14492 and rich_3905, the stable core every E4B
    run solves (finding 27). Graded on CPU, attempt 1 solves 3, attempt 2 solves 3, attempt 3 solves 2, and a perfect
    pick 4, the same four. The vote picked a solving attempt every time one existed. No setup reached a fringe task.
  - **Stop marks.** The vote ran in 21 of 23 (91%, mark 80%) and it solved 4 (mark 4). A task took **306 s** on
    average, over the 280 s mark: inside the package E4B-pub has no 28-call cap of its own, so attempt 1 often ran
    past the 170 s cutoff. 9 tasks got all three attempts, 6 got two and 8 got one. At 306 s plus set-up, 120 tasks need
    about 11 of the 12 hours. It takes no slot.
  - **Cost.** 4.6 Kaggle GPU hours.
  - Table: [`analysis/e4b_vote_diverse_k_run.csv`](../analysis/e4b_vote_diverse_k_run.csv).

**27. Twelve E4B runs on the same 23 tasks solve a stable core of 4 and a rotating fringe of 5; 9 of the 23 have
ever been solved, 14 never.** (#162; CPU only, from recorded results.) Every E4B run since November 10 used the same 23
development tasks: 12 runs across every setup we tried (thinking at 4,096 or off, output caps, prompts, the
edit-fallback skill, the copyfix adapter, one L4, an A100 or Kaggle's 4xL4, and the published 0.08 config, E4B-pub).
Table: [`analysis/e4b_solve_matrix.csv`](../analysis/e4b_solve_matrix.csv), one row per task, one column per run;
each run's source is in [`analysis/e4b_solve_matrix_sources.csv`](../analysis/e4b_solve_matrix_sources.csv).
E19 (`devset-e4b-nothink`) and E20 (`devset-e4b-pub-k`) were loaded into the Unity Catalog trace tables on 2026-11-25
(23 and 20 traces), so all 72 recorded runs, 1,940 task traces, are now there.

- **Every run solves 3 to 5 of the 23** (mean 3.9). No setup moved that.
- **The core:** fastapi_14301 in 12 of 12 runs, rich_3454 in 10 of 11, rich_3905 in 8 of 12, fastapi_14463 in 7 of 12.
- **The fringe:** fastapi_14873 (4 of 12), rich_3518 (3), fastapi_13537, fastapi_14492 and rich_3535 (1 each). Which
  fringe tasks a run gets changes from run to run, whatever the setup.
- **14 of the 23 have never been solved** by any E4B run.
- **What it means for the plan.** A setup difference of one task on these 23 is the fringe, not the setup, so
  development runs can't choose between E4B-all and E4B-pub. Leaderboard draws of either are chances at the fringe
  around the same mean, which is what slots B to D buy (#156). An E4B idea aimed at the 14 never-solved tasks has no
  run behind it.
- **The ceiling for several attempts per task.** If each task got several attempts and the solving one were always
  picked, 9 of the 23 would be solved, against about 4 for one attempt. That needs a way to tell a solving attempt
  from a failing one without the hidden tests; finding 26 found the agent's own test signals too weak for that, so the
  idea isn't a slot candidate unless a new signal passes a CPU check first.

**26. For the small model (E4B), a compile-and-import check after each edit fails its mark (32% of broken patches
caught, mark 60%), and a retry on the repository's existing tests fails its mark (13% false alarms on solved patches,
mark 10%). Both ideas are stopped as specified.** CPU check on recorded runs, not a run of the change. The marks were
fixed in #152 before anything was measured. No GPU, Colab, Kaggle kernel or submission; downloads of recorded kernel
output and dataset versions only.

- **Runs.** Every recorded E4B run with a verdict from the competition's own `verify_task`: 19 runs, 1,010 task-runs, 737
  with a non-empty patch. These are 12 Kaggle kernel runs (our 93 tasks: the 21-task run, `statement`, `graph`, `report`,
  `kaggle-e4b-statement`; practice: `devset` (40 tasks), `devset-prompt97`, `-max-output-8192`, `-pr60`, `-pr107`,
  `-prompt98-out8192`, `devset-e4b-all-k`) and 7 Colab dataset versions (`colab-statement`, `-statement-l4`, `-graph`,
  `-graph-l4`, `-report`, `devset-e4b-all`, `devset-e4b-tests`). `devset-e4b-colab-l4` (UC only) has patches and
  solved or not, but no exit codes, so it is in B only. `colab-skill` has no verdicts (its kernel had no tests) and
  is left out. Every patch's size matches its verdict CSV where it has one (0 mismatches).
- **Tasks.** Only tasks where the reference patch passes and an empty patch fails in the same harness: the 23 practice
  tasks of `devset_controls.csv` and our 93 (`context_run_controls.csv`). On the other practice tasks the reference
  errors too, for want of libraries in the sandbox. That leaves out 12 `devset` runs with exit code 2. B's table holds
  742 runs on 109 tasks (721, plus 21 of `devset-e4b-colab-l4`): 661 failing and 81 solved.
- **Files.** Script `analysis/e4b_failure_checks.py` (tests `tests/test_e4b_failure_checks.py`); tables
  [`analysis/e4b_broken_patches.csv`](../analysis/e4b_broken_patches.csv) (one row per broken run),
  [`analysis/e4b_self_check_runs.csv`](../analysis/e4b_self_check_runs.csv) (one row per run with a verdict and a
  patch), [`analysis/e4b_reference_control.csv`](../analysis/e4b_reference_control.csv) (one row per task, added after
  B for description) and [`analysis/e4b_public_notebooks.csv`](../analysis/e4b_public_notebooks.csv) (C). Venvs: Python
  3.12, one per practice task from its base commit's own requirements, one for our tasks.

| Mark | Measured | Mark | Verdict |
|---|---|---|---|
| A. A compile or import check after the edit catches a broken patch (exit code 2) | **61 of 193** (32%): 37 no longer compile, 24 no longer import | at least 60%, across at least 8 | **fail** |
| B. Existing tests flag a failing patch | **207 of 474** checkable failing runs (44%) | at least 30% | pass |
| B. ...and not a solved one | **9 of 67** checkable solved runs (13%) | at most 10% | **fail** |

**A, by cause.** Exit code 2 means pytest stopped before any test ran. In most of these runs the patch was not broken.
The task's tests import a name or file that the patch never adds. On those tasks an empty patch also exits 2.

| Broken runs | Caught |
|---|---|
| The empty patch exits 1: the patch itself stopped the tests collecting | **32 of 35** (91%) |
| The empty patch exits 2 too: the tests need a name the patch never adds | 29 of 158 (18%) |
| Practice tasks / our tasks | 9 of 25 / 52 of 168 |

The 24 import catches were checked by hand from their error lines. All are breaks the patch made: a name used but never
defined (`NameError`), an `__init__.py` importing a module the patch never wrote, or an argument order Python refuses.
Of the 132 runs not caught, 65 changed a module that imports both before and after the patch. Of the other 67, 23 had no
`.py` change left once test files were stripped, 22 changed only scripts outside a package, and 22 only created new
files (compile-checked, but not import-checked, as specified). No changed module failed to import at the base commit,
so our venvs did not hide a catch. Even if every new-file run counted as caught, A would reach 83 of 193 (43%).

**A, by edit tool** (from each broken run's trace). 140 of the 193 runs changed files with `edit_file` (296 edits) and
52 with `write_file` alone (171 writes over 79 runs in all). One ran the skill's `edit.py` (`devset-e4b-all-k`
`rich_3930`), and it was not caught. Only 8 broken runs are from the skill-era runs (`devset-e4b-all`, `-all-k`,
`-tests`). So `edit.py`'s own compile check had almost nothing to act on. The 61 caught runs all went through
`edit_file` (52) or `write_file` (9).

**B, by task set.** Practice: 28 of 125 failing flagged and 0 of 32 solved. Our tasks: 179 of 349 failing and 9 of 35
solved. By exit code of the failing runs: 1: 159 of 373, 2: 43 of 72, 124: 3 of 16. Two flags are timeouts. 187 of the
661 failing runs and 14 of the 81 solved could not be checked: the task's `test_patch` changes no existing test file
and no test file is named for a changed module (186), or the patch did not apply (1). On 4 tasks (`fastapi_14301`,
`fastapi_14492`, `fastapi_14873`, `htlnlp_187`; 32 runs) no test passed at the base commit in our venvs, so those runs
count as checkable but cannot flag. Without them: failing 207 of 462 and solved 9 of 47 (19%), and the verdict is the
same.

**B, the reference control (description; added after B was measured, #152).** Each task's own reference patch was run
against the same existing tests. It breaks one on **26 of 77** checkable tasks (practice 2 of 18, ours 24 of 59): the
fix changes behaviour an old test asserts. All 9 flagged solved runs are on those tasks (9 of 9). Where the reference
keeps the tests green, 92 of 281 failing runs flag (33%) and 0 of 58 solved. So the signal is clean only on tasks the
agent cannot pick out without the reference. A retry on any broken existing test would undo correct patches on about a
third of tasks. A narrower trigger needs its own marks.

**Idle budget.** 469 of 644 failing runs (73%) ended with 10 or more calls and 150 or more seconds left; the median
failing run had 31 calls and 203 seconds left. Of the flagged failing runs, 141 of 205 had that much left. (17 runs
of `devset-e4b-colab-l4` have no recorded budget.) The budget for a second attempt is there. The two signals tested
here are too weak or too noisy to start one.

**C. Look outward** (public notebooks and forum topics read 2026-11-23, 8:40 PM UTC; listed in
`analysis/e4b_public_notebooks.csv`; their code was not run). The small-model board that day: top 0.12 (2 teams),
31 at 0.10, `jcblearning` 825th of 1,338 at 0.05.

- No public notebook or post we found claims 0.10 or more for an E4B entry. The 0.10+ titles (`lucifer19/black-cat-swe-agent-pack-instinct`,
  `nihilisticneuralnet/0-10-gemma-4-developer-agent-submission`) run the 31B. The 33 teams at 0.10 or above have
  published nothing we could match to them.
- The best published E4B scores are 0.08. `kawh1111/g4-e4b-v10` got 0.08 with an untouched config; tools, budget,
  thinking, output cap and a condensed prompt each scored lower. `dheerajpiduru/gemma-4-e4b-what-moved-the-score-and-what-didn-t`
  got 0.08 and then 0.06 unchanged. Discussion 758969 got 0.08 and then 0.05 with a test-loop prompt.
- Thinking. In discussion 760014 (Japan OpenData Lab, 1,800+ local E4B trials), the organizer baseline solved 16 of 114
  with zero thinking and 10 of 114 with a 4,096-token budget. Their best custom system used 768 to 1,024. Cutting
  output to 2,560 tokens doubled failed edits. Our E4B entries think at 4,096.
- Compile, import and one related test after each edit (discussion 760595, v39) cut broken edits from 12 to 7. Locally it
  solved 11 against 8 of 91 (p about 0.45). On the board it scored 0.03 against 0.06. This is A's mechanism, and it
  is just as small there.
- Existing tests mislead both ways (760014). The visible suite already passed on 65.7% of their tasks, and on 34.3% old
  tests asserted the bug. Our reference control finds the same share (26 of 77). Their rule: judge only the
  before-and-after change.
- A lean single agent with six tools, a Budget-Aware prompt, 28 calls and 8 minutes (`dheerajpiduru`, `kawh1111`).
  No graph tools, no sub-agent, no adapter.
- Adapters did not help. A 31B-distilled LoRA did worse on held-out tasks (3 of 87 against 6 of 87, `dheerajpiduru`).
  SFT and DPO lost to the base model (760014). A copyfix LoRA scored 0.06, the same as without it, in one run (760595).
- E4B submits early with its budget unused: median 91 s and 11 of 80 calls (760595), 7 to 20 calls in under 3 minutes
  (`dheerajpiduru`). Forcing it to work longer without a reason scored 0.01 (758969). Our runs agree: 73% of failing runs
  stop with 10 or more calls and 150 or more seconds left.

**25. Big-fix routing fails all three steps of its pre-check: the switch, the list and the budget. The idea is
stopped.** CPU check on recorded runs, not a run of the change. The idea is E-next
([next-big-fix.md](next-big-fix.md)): send issues that read as big fixes to a plan of every file and function, then one
multi-file edit. Its pass marks and cue rules were fixed in #146 before anything was measured.

- **Data.** The 129 practice tasks: 48 big fixes, whose reference adds 16 or more lines in non-test, non-doc files
  (finding 3), and 81 small. Our 93 tasks are a second set: 70 big, 23 small. Runs: the 258 31B-e8 practice runs,
  `devset-c31be8-c1..c4` and `devset-c31be8fix-c1..c4` (warehouse `20e58799ac61f0da`; 191 failed).
- **Final patches.** Every final patch came from the root span's outputs (258 of 258). They match the earlier download
  run for run.
- **find.py.** The public repository's `find.py` at main `18ae602`.
- **Files.** Script `analysis/big_fix_precheck.py`; tables [`analysis/big_fix_cue.csv`](../analysis/big_fix_cue.csv)
  (one row per task) and [`analysis/big_fix_precheck_runs.csv`](../analysis/big_fix_precheck_runs.csv) (one row per
  run).

| Step | Measured | Mark | Verdict |
|---|---|---|---|
| 1. The switch: practice tasks flagged | big **7 of 48 (15%)**, small 15 of 81 (19%); precision 7 of 22 | big at least 70%, small at most 20% | **fail** |
| 2. The list: a missed reference file in `find.py --issue`'s top 5 | **19 of 42** partial-fix runs (45%) | at least 50% | **fail** |
| 3. The budget: final with 4 or more calls and 60 or more seconds left | **13 of 44** partial-fix runs (30%) | at least 50% | **fail** |

**The switch.** The rule fires on 2 or more of five cues, computed from the issue's prose (code blocks removed):

- 5 or more code identifiers;
- 3 or more bullet or numbered items;
- 2 or more file paths;
- a request for a new public name;
- 2 or more "also"-type words.

On our 93 tasks it flags 64 of 70 big fixes and 14 of 23 small ones (precision 82%). That is only a description: our
issues use the four-part template, whose bullets, paths and Contract names make most of them fire.

| Cue alone (big flagged / small flagged) | Practice (48 / 81) | Our 93 (70 / 23) |
|---|---|---|
| 5 or more identifiers | 10 / 26 | 63 / 19 |
| 3 or more list items | 5 / 3 | 50 / 10 |
| 2 or more file paths | 8 / 19 | 61 / 12 |
| Asks for a new public name | 10 / 7 | 5 / 0 |
| 2 or more "also"-type words | 4 / 2 | 0 / 0 |

After the fact, not against the mark: even firing on any one cue catches 22 of 48 big practice fixes and also 40 of
81 small ones, so no threshold on these cues reaches the mark. Half the big-fix practice statements have 42 words or
fewer, template text included (24 of 48). Some are little more than a pull-request title: a fix whose reference adds
525 lines has the statement "✨ Add support for Server Sent Events", repeated, and one sentence about the release.
Plain cues cannot read the size of the job from that. The judged scope field of finding 9 can, but it is not
available on hidden tasks. The path cue also counted template text, as its rule reads: `CHANGELOG.md` and
`CONTRIBUTORS.md` in 16 rich statements, and `</details>` in 9 fastapi ones.

**The list.** 44 failed runs changed some, not all, of the reference's non-test `.py` files. They are on 26 tasks, and
39 of them are on big fixes. On big fixes the classifier reproduces next-big-fix.md's 31B-e8 column exactly: 2 solved,
20 partial, 12 all files, 5 other files, 9 no patch.

- **Not checked.** 2 runs, both httpx_3672, whose base commit is not in the clone. Counted as hits, the share would be
  21 of 44 (48%), still below the mark.
- **Names.** The first 5 identifiers of the issue, as in finding 16.
- **Variants.** Both were named before the run but not judged. Plain `find.py NAMES` puts a missed file in its top 5
  in 16 of 42 runs. `--issue` with every identifier does in 23 of 42 (55%).
- **Created files.** In 1 run every missed file is one the reference creates, which find.py cannot rank.

**The budget.** Calls run out, not time.

- **Calls.** The median partial-fix run made its patch final with 0 calls left, and only 16 of 44 had 4 or more.
- **Seconds.** 37 of 44 had 60 or more seconds left (median 204 s).
- **Endings.** 24 hit the call cap, 15 ended themselves, 4 hit the time cap and 1 errored; 39 called `submit_patch`.
- **Free submits.** If `submit_patch` and `get_status` are not counted as calls, the count is still 13 of 44.

**Subsets, for description.** Partial-fix runs on big-fix tasks: list 19 of 37, budget 10 of 39. On tasks where the
switch fires: list 6 of 10, budget 0 of 10.

**Verdict: stopped.** No step reaches its mark, so the idea does not go to a GPU run on this evidence. Not tested
here: a one-line self-assessment by the model as the switch (next-big-fix.md names it as an option). It would need
its own pre-check, with fresh marks. Counts after the runs, not a planned test of the change.

**24. On Kaggle's 4xL4 a 31B turn's time follows what the model writes, not what it reads; about 96 s of a 253 s
task is visible narration.** Over 978 model turns of `k-c31be8-hard36` (31B-e8 on the competition's hardware), a turn's
seconds correlate 0.93 with its output tokens and -0.02 with its input tokens; the slope is about 29 s per 1,000
output tokens (median 107 output tokens a turn, p90 483). Splitting the output (`analysis/turn_output_tokens.py`,
`analysis/turn_output_tokens.csv`; the 294 31B runs of findings 18-23):

| Hardware | Turns a task | Output tokens a turn | Visible message | Code copied into messages | Seconds a turn |
|---|---|---|---|---|---|
| Kaggle 4xL4 (36 tasks) | 24.2 | 217 | 136 | 33 | 7.44 |
| Colab A100 (258 runs) | 26.8 | 276 | 191 | 59 | 7.65 |

On Kaggle that is about 5,250 output tokens a task, of which about 3,300 are visible message text (about 96 s at 29 s
per 1,000) and about 800 are code the model copied back from what it had read (about 23 s); the rest, about 1,950, is
thinking and tool-call arguments. Reading less (finding 14) and compaction (finding 18) act on input tokens, which do
not set a turn's time here. A one-sentence message before each tool call would save about 80 s a task if the model
follows it; whether the narration also carries reasoning the model needs is not known from traces. Character counts
are converted at 3.6 characters a token, so the split is approximate. The package also carried parts no run used:
`search_similar_code` was called 0 times in the 294 runs, the pipeline-doctor skill was never loaded, and the
analyzer sub-agent has been off since 31B-c. The `lean-context-bundle` idea (#132, `agents/31b_lean/`) removes them,
adds the one-sentence rule and spends part of the saving on 34 calls and 7 minutes.

**23. Capped runs make their first edit late. A twin checker would rarely have named the place a failed patch
missed, and it fails its mechanism check.**
Same 294 recorded 31B runs as findings 18 and 20 (`devset-c31be8-c1..c4`, `devset-c31be8fix-c1..c4`,
`k-c31be8-hard36`; 78 solved, 216 failed; warehouse `20e58799ac61f0da`). Definitions:

- The first edit is the first `edit_file` the run tried.
- A call number is a tool span's position in the run, leaving out the `run_skill_script` helper install.
- Half the budget is 240 of the 8 minutes.

Script and table: `analysis/early_first_patch.py`, `analysis/early_first_patch.csv` (#128).

| First `edit_file` at call | Runs | Solved |
|---|---|---|
| 1-10 | 89 | 44 (49%) |
| 11-20 | 83 | 23 (28%) |
| 21+ | 74 | 8 (11%) |
| never | 48 | 3 (6%) |

| Ending | Runs | No edit by call 10 | No edit by 240 s | No edit by half the run's own time |
|---|---|---|---|---|
| time_cap | 22 | 19 (86%) | 16 (73%) | 16 (73%) |
| call_cap | 105 | 90 (86%) | 42 (40%) | 77 (73%) |

Solved runs made their first edit at a median call 9 (69 s), failed runs at call 16 (143 s). Of the 216 failed runs,
111 first edited after call 20 or never.

- **Harm of a forced deadline.** 34 of the 78 solved runs made their first edit after call 10, and 8 after 240 s. A
  deadline at call 10 would have cut into 34 solving paths; finding 20's draft mark allows 2.
- **Unsubmitted edits.** Nine runs made a successful edit and never called `submit_patch` (7 time_cap, 2 error).
  Eight of them still have a patch recorded and one solved, so lost submissions are not a lever.
- **PR 101.** These counts replace that PR's unmerged ones. Its buckets counted the install call; the solve rates
  agree within 2 points.

No pass mark was set for early-first-patch, so it stays untested.

**The twin checker.** `analysis/twins.py` lists the unchanged twins of the functions a change touched. A twin is:

- a sync/async pair: `read`/`aread`, or the same name in classes `C` and `AsyncC`;
- a same-named method, not a dunder, in a class that shares a direct base;
- a function sharing at least 70% of its parameter names (Jaccard, at least 3 names each).

The rules were fixed in #128 before the run and tested on synthetic files. The check ran on the 256 practice runs, at
each task's base commit; httpx_3672 is skipped, and hard36 has no reference patch here. The agent's changed functions
come from its final patch, or from its successful edits when it left no patch. The reference's come from the task's
patch, used only to measure. Script and table: `analysis/twins_eval.py`, `analysis/twins_eval.csv`.

| Library | Runs | Failed | Failed that changed a function / missed one the fix changes | Fires on failed | Hits | Solved | Fires on solved | False alarms on solved |
|---|---|---|---|---|---|---|---|---|
| fastapi | 134 | 98 | 61 / 26 | 18 | 2 | 36 | 0 | 0 |
| rich | 96 | 67 | 38 / 27 | 4 | 0 | 29 | 4 | 4 |
| requests | 26 | 24 | 18 / 0 | 0 | 0 | 2 | 0 | 0 |
| httpx | 0 | 0 | 0 / 0 | 0 | 0 | 0 | 0 | 0 |
| All | 256 | 189 | 117 / 53 | 22 | **2** | 67 | 4 | **4** |

- **Hits.** A hit is a failed run where a listed twin is one the reference changed and the agent did not. Both hits
  are fastapi_14609 (the pydantic v1/v2 helpers in `fastapi/_compat`).
- **False alarms.** A false alarm is a listed twin the reference left alone. Every firing on a solved run was one: 4
  of 4 (rich_2725 `Inspect._render`; rich_3905 `Live.stop`, `Status.stop`). Over all runs, 25 of 26 firings were.

**Verdict against the mark set in #128 (at least 8 hits, and false alarms on at most 25% of the solved runs where it
fires): fail** on both counts.

- **Looser settings** (a scratch check, not committed) find more hits but never fewer alarms. At a share of 0.5 and 2
  names: 6 hits, alarms on 18 of 18 solved firings. At 0.5 and 1 name: 12 hits, alarms on 33 of 33.
- **The missed places are nearby, not twins.** 53 failed runs changed a function and missed one the reference
  changed; 34 of them missed one in a file they had edited.
- **Finding 20's "some places" runs:** 37, of which 35 are on practice tasks. The checker fires on 6 and hits 1.
- **PR 101** counted 8 in-file twins without reference patches. With the reference patches, a missed twin explains 2
  failures.

Counts after the runs, not a planned test.

**22. Rule version 2 (edit after N reads past the fix location) fails its check at every N set beforehand.**
Same 294 runs as finding 20: `devset-c31be8fix-c1..c4`, `devset-c31be8-c1..c4` and `k-c31be8-hard36`, with 78
solved and 216 failed, 56 of which kept searching. Hard36 is included, using PR 126's reference files. Finding 20's
clue was 10 or more reads after the fix lines were first on screen, in 48 of the 56 kept-searching failures against 7
of the 77 solved runs. Rule version 2 turns that clue into a count the agent can keep. A read is a `read_file` call or
a read-only command (grep, cat, sed -n, find.py and the like). The rule fires at the N-th read since an anchor with no
edit in between, and the agent's next call must then be an edit. There are three anchors:

- **Fix lines:** the first read that showed a line the reference fix changes. This is finding 20's measure, with the
  reference standing in for "the lines you plan to change".
- **Own edit lines:** the first read that showed code the run later tries to edit.
- **File open:** the first read of the file the run first tries to edit. The count restarts at each edit.

26 of the 56 kept-searching runs never tried a library edit. The two anchors that look at the agent's own edits fall
back to the fix lines for those runs.

A failure counts as **changed** when it is a kept-searching failure and the rule fires with a call still to come
before its first lasting edit, or before the end if it never made one. A solved run counts as **interrupted** when the
rule fires with a call still to come before its first edit in the solving patch. The two fastapi_14851 runs that an
empty patch solved have no such edit, so they are left out. Counting them would add 2 to every cell.

The pass mark was set before the run (ADR 0004): 8 or more changed and 2 or fewer interrupted, at some N in 6, 8, 10
or 12. Table: [`analysis/read_after_fix_rule.csv`](../analysis/read_after_fix_rule.csv). Per-run calls:
`analysis/read_after_fix_rule_runs.csv`. Script: `analysis/read_after_fix_rule.py` (#129).

| Anchor (changed failures / interrupted solved runs) | N = 6 | N = 8 | N = 10 | N = 12 | Verdict |
|---|---|---|---|---|---|
| Fix lines | 50 / 14 | 48 / 6 | 47 / 5 | 46 / 4 | reject |
| Own edit lines | 50 / 14 | 48 / 8 | 48 / 5 | 46 / 4 | reject |
| File open, restarting at each edit | 50 / 17 | 49 / 11 | 48 / 6 | 48 / 6 | reject |

The rule finds the failures: 46 to 50 of the 56 (28 to 30 of the 33 on passable tasks). It still cuts 4 or more
solved runs at every N. The rule text, drafted at N = 12 (the closest cell): "Count every read or search (read_file, cat,
sed -n, grep, find.py) from the first one that showed the lines you plan to change; once that count reaches 12
without an edit, stop and make the smallest change to those lines. After that, read again only to fix a test that
fails or to reach another place the issue itself names."

Every anchor interrupts the same four solved runs at N = 12: fastapi_14301 (`devset-c31be8-c1`), fastapi_14419
(`devset-c31be8-c3`), fastapi_14616 (`devset-c31be8-c1`) and onavhub_10_user_agent (hard36). Each read on 14 to 20
times after first seeing a fix line and then solved. Two of them made their first solving edit at call 29 and call 34
of 36. Finding 20's 7 solved runs at N = 10 are these four, rich_3676 and the two fastapi_14851 runs. The fix-lines
row at N = 10 also accounts for finding 20's 48 failures: it has 47, and the missing run, fastapi_13713, fires on the
call just before its edit, so nothing is cut.

**Time.** At N = 12 the fix-lines and own-edit-lines rules fire at a median call of 20. They would cut an average of
10.1 reads per changed failure, which is 77.4 s at the failed runs' mean of 7.69 s per model turn (7,365 turns,
warehouse `20e58799ac61f0da`; one read is one model turn). That is an upper bound, since the agent may read again
after the forced edit. Spread over all 216 failed runs, it comes to 2.1 reads, about 16.5 s, per run. At N = 6 it is
15.0 reads (115 s) per changed failure.

**After the fact, not against the pass mark.** Harm first falls to 2 or fewer at N = 16, for the own-edit-lines and
file-open anchors: 39 changed, 1 interrupted (onavhub_10_user_agent). The fix-lines anchor gets there at N = 18, with
31 changed. At N = 16 the rule fires at a median call of 22 to 24 of the 36-call budget, leaving 11 to 13 calls. About
half of the changed runs (20 or 21) never tried an edit, so their anchor is the reference stand-in. N = 16 was picked
after seeing this table on these same runs. That makes it a lead for a check on fresh runs, not a pass. These are
counts after the runs, not a planned test.

**21. `find.py --show` would rarely have saved a read: it fails its mechanism check.** Public PR 207 adds `--show`,
which prints the code of the top 3 functions find.py ranks (40 lines each) in the call that finds them. Replayed at
each task's base commit with the names the agent passed to its first `find.py` call, on the 245 recorded 31B
practice runs that called find.py (`devset-c31be8-c1..c4`, `devset-c31be8fix-c1..c4`; httpx_3672 skipped, its base
commit is not in the clone; the hard36 tasks are our own repositories and were not replayed;
`analysis/find_show_eval.py`, `analysis/find_show_eval.csv`, #124):

| | Runs | Covered first reads per run | Runs with 1+ covered | First reads in a shown file per run |
|---|---|---|---|---|
| All | 245 | 0.21 | 47 | 1.41 |
| Solved | 64 | 0.17 | 10 | 1.58 |
| Unsolved | 181 | 0.22 | 37 | 1.35 |

A first read counts as covered when at least 75% of its lines are inside the shown code. The agent's first 3 reads
land in a file `--show` would have shown 1.41 times a run, but inside the shown 40-line windows only 0.21 times: it
reads the right files, other parts of them. 43 runs would have shown no function at all. Harm check: in 98 of 245
runs every shown function is outside the files the reference patch changes, against 81 runs where today's top-3 files
miss them, so the shown code is a worse pointer than the file list. Windows around find.py's listed match lines
instead of whole functions did no better (0.24 to 0.33 covered reads a run, misses in 87 to 101 runs; scratch
variant, not committed). **Verdict against ADR 0004's mark (1.5 reads saved a run, harm no worse than the top-3 miss
rate): fail.** The finding-18 upper bound of about 14 calls a task assumed the agent knew its reads in advance; it
doesn't. `--read` (several ranges the agent chooses, in one call) is not measured here and stays untested.

**20. The most common first wrong decision is to keep reading after the lines the fix changes are on screen;
neither drafted rule passes its check.**
Same 294 runs as findings 14 and 18 (`devset-c31be8fix-c1..c4`, `devset-c31be8-c1..c4`, `k-c31be8-hard36`; 78
solved, 216 failed; warehouse `20e58799ac61f0da`). Each failed run is given the first decision that made success
unlikely and that the run never undid, read in the run's order from its tool spans, its final patch, and the
places the reference fix changes (the innermost function or class around each changed line, with tests and
import-only lines left out). For the open-navigator tasks, the fix's files are mapped into the task's workspace,
which holds only a few of the files plus any the fix creates. Passable tasks are PR 39's 74 practice tasks plus all
36 hard36 tasks. On the 67 failed runs that PR 39 also labelled, the patch-level stage agrees on 55. The other 12
differ because this analysis uses the innermost function and PR 39 used the hunk header. Table:
[`analysis/first_wrong_decision.csv`](../analysis/first_wrong_decision.csv) (one row per failed run, with its
evidence). Script: `analysis/first_wrong_decision.py`, per-run inputs in `analysis/first_wrong_decision_runs.csv`
(#125).

| First wrong decision | Failed runs | On passable tasks |
|---|---|---|
| Kept searching after seeing the lines the fix changes | **56** | **33** |
| Wrong file (never worked in a file the fix changes or creates) | 37 | 26 |
| Patch reaches some of the places the fix changes, not all | 37 | 20 |
| Right file, wrong function | 18 | 7 |
| First edit after half the run's calls on a capped run, the fix lines not seen by then | 7 | 4 |
| Edit failed and was never redone | 3 | 0 |
| Other: mostly a patch that reaches every fix function and still fails (42 on tasks that cannot pass) | 58 | 16 |

| Run label | Kept searching | Wrong file | Some places | Wrong function | Too late | Edit failed | Other |
|---|---|---|---|---|---|---|---|
| devset-c31be8fix-c1 | 2 | 6 | 7 | 2 | 2 | 1 | 2 |
| devset-c31be8fix-c2 | 7 | 3 | 2 | 1 | 1 | 0 | 8 |
| devset-c31be8fix-c3 | 9 | 2 | 3 | 2 | 1 | 1 | 7 |
| devset-c31be8fix-c4 | 9 | 2 | 4 | 3 | 0 | 0 | 6 |
| devset-c31be8-c1 | 5 | 6 | 7 | 2 | 2 | 0 | 2 |
| devset-c31be8-c2 | 8 | 3 | 4 | 2 | 0 | 0 | 6 |
| devset-c31be8-c3 | 3 | 3 | 3 | 3 | 0 | 1 | 12 |
| devset-c31be8-c4 | 6 | 2 | 6 | 2 | 1 | 0 | 9 |
| k-c31be8-hard36 | 7 | 10 | 1 | 1 | 0 | 0 | 6 |

The kept-searching runs first saw a line the fix changes at a median of call 5, and solved runs at call 4. After
that, the failed runs made a median of 20 more reads or searches before any lasting edit, and the solved runs 3.
Of the 56, 30 never changed library code and 55 ended on a cap. Wrong-file and "some places" tie at 37, and
wrong-file is second on passable tasks (26 against 20). The wrong-file runs almost never opened a file the fix
changes (34 of 37). Their first `find.py` list put a fix file in its top five once and lower twice, left it out
12 times, and gave no list 22 times. On hard36, 9 of the 10 are tasks whose fix creates a module that the tests
import. On the practice set they are mostly thin issues (median 10 words on passable tasks).

Two rules, one per top category, written in the prompt's voice. Mechanism: failures in that category, on a passable
task, whose run shows the rule's trigger. Harm: solved runs whose path the rule would have changed. A rule is kept
with at least 8 failures changed and at most 2 solved runs interrupted (ADR 0004 draft, #122).

| Rule (verbatim) | Failures changed | Solved runs interrupted | Verdict |
|---|---|---|---|
| "Once a read shows the lines that produce the behaviour in the issue, your next call edits them: make the smallest change there before reading callers, base classes or other files. Read on only to fix a test that fails after that edit, or for another place the issue itself names." | 29 | 39 | reject |
| "When `find.py` and one grep of the whole repository cannot find a module, function or class that the issue names, it does not exist yet and is part of the fix: create it where the issue or the neighbouring package puts it, instead of searching other folders for it." | 3 | 0 | reject |

The first rule's 29 runs are on 23 tasks: fastapi_14258 (x2), fastapi_14306 (x2), fastapi_14419, fastapi_14873,
fastapi_15093, fastapi_15589, fastapi_16414, fastapi_16734, fastapi_16739, onav_7e1fe55c_prices_peak, rich_3061,
rich_3063, rich_3180 (x2), rich_3468, rich_3470, rich_3506, rich_3521, rich_3772, rich_3782 (x2), rich_3930,
rich_3938 (x2), rich_3942 and rich_4079 (x2). Each run looked at least 3 more times after first seeing a fix line,
and then read those lines again or later edited a fix function. The rule fires at the right moment, but it does not
pick out failing runs: 65 of the 77 solved runs that saw a fix line also read on before editing, and 39 of them read
on 3 or more times. The difference is how long they read on. Ten or more reads after seeing a fix line: 48 of the
56 kept-searching failures, 7 of the 77 solved runs. A rule that works would have to cut that long tail without
naming a call number.

The second rule changes only onav_b150a401_channel_type_normalize, onav_b44fd4d9_prompt_version and
onav_fad08b04_meeting_jurisdiction. These are the hard36 runs that searched for the very module the fix creates. Of
the other six new-module runs, five searched for files the issue names that the trimmed workspace does not hold, so
the rule would have had them create the wrong module, and one created the module at the wrong path. Its trigger
also fires on 17 failed runs that searched for a name the reference fix never defines. The harm check counts only
solved runs, so those 17 are not in it. Neither rule goes to a GPU run on this
evidence. Counts after the runs, not a planned test.

**18. Compaction, batched reads and answer length on the same 294 31B runs.**
Same warehouse and labels as finding 14 (`20e58799ac61f0da`; `devset-c31be8fix-c1..c4`, `devset-c31be8-c1..c4`,
`k-c31be8-hard36`). No dedicated compaction or summarization span appears in the OTEL table; compaction is scored
as an input-token drop > 1 500 between successive model turns (same rule as `analysis/mlflow_scorers.py`). Visible
tokens are chars(message)/4; thinking is `max(0, output − visible)` when a message is recorded. Batched-read
savings count consecutive `read_file` / read-only commands (`cat`, `sed -n`, `grep`, …) with no edit between;
model turns between tools do not break a batch (ADK always inserts one).

| Group | n | Tasks with ≥1 compaction | Mean count / turn | Sec at drop / before / after | Mean tokens dropped | Cached at drop |
|---|---|---|---|---|---|---|
| Solved | 78 | 55 | 1.10 / 19.3 | 24.4 / 10.0 / 4.9 | 7 787 | 0 |
| Unsolved | 216 | 199 | 2.03 / 21.1 | 26.6 / 9.6 / 5.6 | 7 923 | 0 |

The turn at the drop is about 2.5× slower than the turn before it (~26 s vs ~10 s), then the next turn is faster
(~5–6 s). `cached_token_count` is 0 on every drop turn, so these traces do not show prefix-cache reuse after a
compact (they also never show it elsewhere; finding 14).

| Group | Mean calls a “read several ranges” helper would save | Mean tool seconds saved | call_cap runs freeing ≥3 calls |
|---|---|---|---|
| Solved | 9.2 | 0.5 | 14 / 14 |
| Unsolved | 16.1 | 1.7 | 90 / 91 |
| All | 14.2 | 1.4 | 104 / 105 |

Wall-clock save on the tool itself is small (~1 s); the call-budget save is large on call_cap ends (almost every
call_cap run would free three or more paid calls).

| Group | Model turns | Output p50 / p95 / p99 / max | Visible p50 / p99 | Thinking p50 / p99 | Mean tokens a p99 cap would cut |
|---|---|---|---|---|---|
| Solved | 2 260 | 101 / 802 / 1 781 / 5 104 | 37 / 1 386 | 47 / 701 | 12.0 |
| Unsolved | 7 170 | 113 / 1 061 / 2 713 / 8 576 | 49 / 2 213 | 49 / 723 | 10.7 |

A p99 output cap barely moves the mean (~11–12 tokens/turn). Long tails are mostly visible text, not thinking.

**`eval_config` and compaction.** Public `docs/rulebook-notes.md` and `docs/dataset-format.md` (HARNESS summaries)
list `eval_config.yaml` → `evaluation:` budgets only (`timeout_seconds`, `max_tool_calls`, `max_time_minutes`,
`max_turns`). They do **not** document `events_compaction` / `compaction_interval` / `token_threshold` /
`event_retention_size` as submission knobs. The starter notebook notes that event compaction is on in the
evaluator (every 15 events, keep 5); run `_settings.json` from `swegemma` records `events_compaction` at a
14 336-token threshold with 5 events kept (`paper/sources.md`). Local harness does not compact. Table:
[`analysis/compaction_batch_answer.csv`](../analysis/compaction_batch_answer.csv). Script:
`analysis/compaction_batch_answer.py` (#108).

**15. By-name function replace plus `ast.parse` restore: what it would catch on 31B-e8 edits.**
On 707 `edit_file` calls across `devset-c31be8fix-c*`, `devset-c31be8-c*`, and `k-c31be8-hard36` (Unity Catalog
`ops_agent_trace`), **144 failed** (20%): 35 `not_found`, 20 `ambiguous` (text found more than once), 89 `other`
(27 budget-exhausted, 61 missing mandatory tool arguments, 1 empty `old_string`). **193** edits sit inside a single
function; only **1** of those functions is over 80 lines (retype risk). A by-name whole-function replace could avoid
**34** of the failures (17 not_found, 8 ambiguous, 9 other) — every failed edit that was single-function and ≤80
lines. An `ast.parse` check after a successful edit would catch **2** syntax-breaking applies (both seen by replaying
`old→new` on the last `read_file` of that path; next-command SyntaxError signals were not the source here). Of 246
task-runs that made an edit, **40 (16%)** had a first failed edit never followed by a successful one. Background only:
the public E4B fallback replay (`docs/fallback-scripts-study.md`) saw 43 failures with rare recovery — a different
agent and run set. Tables: [`analysis/by_name_edit_ast_check.csv`](../analysis/by_name_edit_ast_check.csv),
[`analysis/by_name_edit_ast_check_tasks.csv`](../analysis/by_name_edit_ast_check_tasks.csv). Script:
`analysis/by_name_edit_ast_check.py` (#94).

**14. Function-scoped reads and restart-after-edit: estimated peak and time savings.**
On 294 recorded task-runs (`devset-c31be8fix-c1..c4`, `devset-c31be8-c1..c4`, `k-c31be8-hard36`; Unity Catalog
`ops_agent_trace`, warehouse `20e58799ac61f0da`), model-turn input tokens average about 9.9k (peak per task about
14–15k; max observed 20 394). A pooled fit of turn seconds on input tokens gives **0.20 seconds per 1 000 input
tokens** (9 430 turns). Span attributes hold token counts on model turns and tool args/outputs on tool spans; model
turns do not store the prompt (`mlflow.spanInputs` absent); `cached_token_count` is always 0 here.

Reconstructed shares of a late turn's input (chars/4 on recorded tool text and prior model messages; can over-count
relative to the meter): on solved tasks, read_file ~0.31, run_command ~0.11, prior thoughts ~0.37; on unsolved,
~0.56 / ~0.17 / ~0.57. Growth of recorded input tokens matches “prior output + new tools” on only **36 of 294**
tasks, so earlier thoughts are usually not fully re-sent each turn (or the history is compacted another way).

| Group | n | Peak in → after (1) fn-read / (2) restart | Mean seconds saved (1) / (2) |
|---|---|---|---|
| Solved | 78 | 14 365 → 12 963 / 6 925 | 7.5 / 18.7 |
| Unsolved | 216 | 15 236 → 12 642 / 10 796 | 14.6 / 12.6 |

Four runs ended with `ContextWindowExceededError` / “maximum context length” (prompt + 12 288 max output vs 32 768).
Their recorded model-turn peaks are 13–15k, so the failing request itself is not on a successful turn span;
**overflow runs avoided is not estimable from recorded turn peaks** (do not treat either change as proven to clear
those four). Table: [`analysis/context_time_two_changes.csv`](../analysis/context_time_two_changes.csv). Script:
`analysis/context_time_two_changes.py` (#92).

### What the hidden tasks are like

**10. The hidden set differs from the practice set.** The host (forum): "the test set draws from private repositories
not available publicly"; "none of the repos in the training tasks are present in the test set"; the test tasks were
reviewed and edited, and "a failing test case for the frontier model's patch was something it could have gotten
correct with the information given". So the practice set's unpassable and thin-issue groups probably have no
counterpart there, and our own repositories are the nearer proxy for unseen code.

**Leaderboard: the 31B entry scored 0.12** (ref 58406723; 31B-d2-5m), against 0.05 for our best E4B entry. Ten public
draws of the Budget-Fit bundle average 0.166 (0.13 to 0.18), so one task of 58 is 0.017 and identical files have
scored up to six tasks apart. The public bundle, as published, was entered on November 17 as our baseline (ref
58448837, pending). Source: `docs/leaderboard-plan.md`.

### How to read practice-set numbers

**19. Same agent, same hard36 tasks: Colab A100 and Kaggle 4xL4 solve the same count; Kaggle is slower.**
`c31be8-hard36` (Colab A100) and `k-c31be8-hard36` (Kaggle 4xL4) both solved **11 of 36**. Mean task time
207.1 s on A100 against 252.8 s on 4xL4; p90 373.5 s against 480.9 s
(`analysis/run_hardware.csv`, warehouse `20e58799ac61f0da`). Solve agreement does not make the clocks equal:
time-limit decisions must use Kaggle 4xL4 seconds. Per-idea cells that compare task sets live on
`analysis/ideas.csv` (`practice_result_text`, `nlp25_result_text`, `hard36_result_text`,
`leaderboard_result_text`, `is_consistent_code`); rebuild with `analysis/run_hardware.py --ideas`.

**2. The reference fix passes on only 74 of the 129 practice tasks.**
The competition's verifier, on a Kaggle CPU, with the reference patch and with an empty patch on every task:

| Repository | Reference passes | Tasks |
|---|---|---|
| fastapi | 31 | 67 |
| rich | 42 | 48 |
| requests | 1 | 13 |
| httpx | 0 | 1 |

The empty patch passes 3 (fastapi_14077, fastapi_14851, requests_6644). The kernel's sandbox differs from the one our
agents ran in: our 31B solved requests_7309 and requests_7315 on Modal although the reference fails in the kernel. So
"passable" is read as reference passes in the kernel, or some recorded run solved it. That gives 76 passable tasks (rich 42, fastapi 31,
requests 3). On those, ours solves 32 (42%) and the public bundle 36 (47%), and the low requests rate on all 129 is
mostly a test setup that cannot run. Of the 53 tasks that cannot pass, 25 are big fixes, 15 thin-issue small fixes
and 13 small fixes with a fuller issue. The host says the
hidden tasks were filtered so every gold patch passes (forum topic 744259), so the leaderboard has no such tasks.
Source: health-transformation-lab-nlp `data/tasks/official_agent_runs/devset_controls.csv` (issue #853).

Missing test libraries cause 21 of the 55 failures (#164, CPU only):
- **The cause.** Those tasks' hidden tests import `inline_snapshot` or `dirty_equals`, and the grader has neither. Its
  fast path loads only the image's packages and the 124-wheel folder; neither library is in either. A scan of every
  import in the 129 hidden test patches finds no other missing library.
- **The record.** The 21 are all fastapi tasks, 21 of fastapi's 36 failures. They were solved 0 times in 142 recorded
  task runs, against 257 of 866 on the other 108 tasks.
- **The table:** [`analysis/missing_test_library_tasks.csv`](../analysis/missing_test_library_tasks.csv).
- **Development sets.** None of the 21 is in the 23-task E4B development set.

The agent's sandbox lacks the two libraries as well, so a test the agent runs can stop on the import even where the
hidden tests don't need them. Runs that hit that error on such tasks still solved at about the usual rate. The public
env-fix skill, which installs stand-ins in the agent's sandbox, can't change a grade: the grader verifies each patch in a
fresh sandbox (HARNESS_README section 8.2), and the hidden tasks have no such failures. Idea `envfix-test-libraries`.

**12. On the Colab A100, a practice run repeats exactly at the level of solved or not.** The public bundle ran the
same 64 tasks twice (`devset-cpub-c2`, `-c3` and their second pass `devset-cpub-r2-c2`, `-r2-c3`): the same 18 tasks
solved both times, none flipped either way, and 5 no-patch endings each time. They were real reruns: every task's
time and call count differ between passes, and only the solved tasks gave the same patch twice. So one pass of a
variant against a recorded pass on the same tasks is a fair comparison, and a solve that appears or disappears is
very unlikely to be rerun noise, for this bundle at temperature 0.2 on this machine. Which tasks are drawn still
limits any comparison (32 against 36 is p = 0.39), and the leaderboard's own noise (identical files up to six tasks
apart) is a different machine. Source: the analysis session's MLflow run "analysis | root cause 2026-11-17",
`tables/noise_pairs.csv`.

**14. Most failures edit the wrong function, and many ask for a name the issue never gives.** Every failed patch
on the 74 passable practice tasks (130 patches with a diff, five agent versions), labelled by the competition's own
verifier, which agreed with the kernel on all 130 (`analysis/failure_trace/`, issue 38).

| Where the patch landed (functions, from hunk headers) | Failed runs |
|---|---|
| No function the reference fix changes | 72 |
| Some of those functions, not all | 44 |
| No patch | 37 |
| Every one of those functions, still failing | 13 |

| What the failing tests say (130 patches) | Patches |
|---|---|
| Wrong value (an assertion) | 76 |
| A name the tests import or call does not exist (import, attribute, keyword) | 18 |
| The tests could not import or collect | 14 |
| The right exception, the wrong message | 7 |
| Ran out of memory | 5 |
| The library raised an exception | 4 |
| Other | 6 |

Of 40 names the tests asked for and the patch never created, 2 appear in the issue. Of 59 `raise` lines that
reference fixes add (13 tasks), the exception class is in the issue 0 times, and the message 0 of 10 times. So
"copy the exception from the issue" has nothing to copy. The missing-name failures (about a quarter) may have no
counterpart in the hidden set, whose tests were checked to be passable from the information given (finding 10).
Which agent ran the task adds almost nothing to predicting a solve (out-of-task AUC 0.70 from task facts, 0.71 with
the agent, 0.85 with the agent's behaviour), and refused `/tmp` writes carry no weight (`attrib_runs.csv`).

### Which agent to build on

**1. The 31B candidate solves 32 of the 129 practice tasks; the public Budget-Fit bundle solves 36.**
Both agents on the same 129 tasks; paired, both solve 28, only ours 4, only the public bundle 8 (exact McNemar
p = 0.39, so no difference detected). Ours ends with no patch on 31 tasks, the public bundle on 9.

| Agent | Tasks | Solved | No patch | Mean seconds a task |
|---|---|---|---|---|
| 31B-e (ours: 5 minutes, 36 calls) | 129 | 32 | 31 | 235 |
| Public Budget-Fit bundle (8 minutes, 28 calls) | 129 | 36 | 9 | 202 |

Sources: health-transformation-lab-nlp `data/tasks/official_agent_runs/gemma-4-31b-it-qat-w4a16-ct_swegemma_devset-m31be-c1.csv`
to `-c4.csv` (PR 852); the public bundle's results datasets `jcblearning/htlnlp-colab-official-devset-cpub-c1` to
`-c4`; the paired count from the analysis session's MLflow run "analysis | root cause 2026-11-17".

**4. The public bundle's edge is reaching a patch sooner, not extra minutes.**
Where ours hit the 5-minute cap (46 runs, the harness's own timeout flag), the public bundle solved 9 of those tasks
and 8 of the 9 in under 300 seconds. Over all 129 it ran past 300 seconds 20 times and solved 2 of those. Where ours
did not hit the cap the two are level (28 against 27). The only clean test of time alone is 31B-e at 8 minutes
(`devset-c31be8-c1` to `-c4`, queued on Colab). Source: as for 3.

### Where failures come from, on tasks the hidden set also has

**3. The size of the real fix decides most outcomes; the agent rarely changes that.**
On the 76 passable tasks, runs of both agents solved fixes of 5 added lines or fewer 54 of 84 times, 6 to 15 lines
10 of 22, 16 to 40 lines 0 of 24, 41 or more 4 of 22. On passable runs, task facts alone predict solved with AUC 0.80
(0.70 to 0.88); adding the agent's behaviour gives 0.83 (0.74 to 0.90); which agent it was carries no weight.

| Kind of task (passable, both agents) | Runs solved | Of the 84 failures |
|---|---|---|
| Small fix (15 lines or fewer), fuller issue | 48 of 58 (83%) | 10 |
| Small fix, thin issue (60 words or fewer) | 16 of 48 (33%) | 32 |
| Big fix (16 lines or more) | 4 of 46 (9%) | 42 |

The easy group is nearly used up. Of what is left, big fixes also exist in the hidden set; the thin-issue group
probably does not (finding 10), so big fixes are where an entry can gain.
Source: the analysis session's MLflow run "analysis | root cause 2026-11-17", `tables/numbers.json`,
`tables/task_passable.csv`.

**9. The issue text alone can tell a big fix in advance, and how clear the issue is.** A pilot, not a planned test:
a larger model than the entry's read only the 129 problem statements and filled typed fields. Its scope guess tells a
big fix with AUC 0.88 (word count: 0.49); "several places" was right 33 of 38 times and caught 33 of the 48 big
fixes. On passable runs, predicting solved out of sample: counted visible fields 0.73, judged fields 0.82, both 0.82,
counted plus the hidden fix facts 0.79. Clarity 1: 1 of 26 runs solved; clarity 5: 26 of 32. "Needs a new public
name": 1 of 12 against 67 of 140. The practice statements are pull-request descriptions, which often describe the fix.
Source: `tables/profile/dim_task_judged.csv`.

**6. Compaction goes with failure.**
31B-e's 129 runs, counting a drop of more than 1,500 prompt tokens between calls as a compaction: none, 12 tasks,
6 solved; one, 59 tasks, 19 solved; two or more, 58 tasks, 7 solved and 19 of the 31 no-patch endings. Harder tasks
run longer, so this is partly a symptom. Source: the traces in `jcblearning/htlnlp-colab-official-devset-m31be-c1`
to `-c4`.

**5. A passing self-check before submitting often misleads, mostly when it is the agent's own script.**
Both 31B agents' runs on the 76 passable tasks (152 runs, 68 solved), by the last check before submitting:

| Last check before submitting | Runs solved |
|---|---|
| An existing repository test, passed | 19 of 29 |
| An existing repository test, failed | 4 of 7 |
| The agent's own script, passed | 38 of 72 |
| The agent's own script, failed | 4 of 21 |
| No check | 3 of 23 |

Of the 84 unsolved runs, 44 had just seen their check pass, and 34 of those 44 were the agent's own scripts. Ours ran
an existing test last in 28 of 76 runs (19 solved); the public bundle in 8 of 76 (4 solved), leaning on its own scripts
(55 of 76, 30 solved). Counts after the runs, not a planned test. Source: the analysis session's code scorers
(private repo `analysis/mlflow_scorers.py`, scorer version 2026-11-17.1; MLflow run `48e680a490b74dc882ca6f358793ff90`),
`tables/selfcheck_split.csv`.

**8. Agents do not have a passing patch and then lose it.**
`submit_patch` records only the patch's size, so earlier submissions were rebuilt instead: each run's edits replayed
from its trace, kept only where the rebuilt final patch equals the saved one (82 of 128 runs for ours, 49 of 128 for
the public bundle). Their unsolved runs held 48 earlier, different patches on 14 tasks whose reference passes; the
competition's verifier passed **none of the 48** (41 ran the tests and failed, 5 could not start, 2 timed out). So
"keep or restore an earlier version" has nothing to restore in what we can check: the failures are misunderstanding
the task or coding it wrong. Source: health-transformation-lab-nlp `data/tasks/official_agent_runs/devset_patch_checks.csv`
(#853, PR 854).

**11. On our own repository the same law holds, lower.** Eight recorded E4B runs on our 93 NLP tasks (672 task-runs):
fixes of 15 lines or fewer solved 36 of 162 times, 16 lines or more 0 of 510. The 31B has not yet run on those small
fixes (23 tasks; queued on Colab). Source: health-transformation-lab-nlp `data/tasks/official_agent_runs/`.

**What this rules out, for now:** a forced test-before-submit step (another team: 4 tasks gained, 10 lost), restoring an earlier patch (finding 8), raising
the time limit as the main lever (finding 4), capping long answers (64 of 68 solved runs also have an answer over 400
tokens), and forcing None or empty guards (guards are mostly a big-fix pattern: 35 of 48).

**What is being tested next, on Colab:** for the leaderboard: our 31B and the public bundle on 25 small-fix tasks from our own NLP
repository (`cpub-nlp25`, `c31be-nlp25`; 23 of the 25 are small fixes), the nearer proxy for unseen code; 31B-e at 8 minutes; a rule for tasks that
ask for several things, on the public bundle (`devset-cpubbig-48`: 28 big-fix tasks and 20 no-harm tasks).

**13. Public notebooks, read one change at a time.** Four notebooks, read 2026-11-18T22:15:00Z. An author's public
draw is not our score. A notebook that changes one thing is one row; a notebook that changes several things is a
bundle, and the draw belongs to the bundle. On one author's own incumbent (0.22), a later status policy drew 0.17,
a larger output ceiling drew 0.12, and an extra verification paragraph drew 0.12; all three were dropped. Raising
the call cap from 28 to 40, alone, is still unscored. The rows, with the leaderboard-plan entry each one already
matches, are in [`analysis/public_notebook_ideas.csv`](../analysis/public_notebook_ideas.csv). The policy they kept is built, in our own words, by `agents/repair_incumbent/build.py`. The three they dropped, and the still-unscored jump to 40 calls, are not in it.

The pool those rows feed, and the rest of the ideas, is [`analysis/ideas.csv`](../analysis/ideas.csv). The README section "Ideas" and [`analysis/ideas.xlsx`](../analysis/ideas.xlsx) are generated from it. A verdict there uses our runs. A notebook's draw stays a draw.

## Backlog

Not relevant to an entry now; kept so the work is not lost or redone.

**7. A "show the existing tests" helper is worth about one leaderboard task at most.**
A CPU sizing on the 39 practice tasks with a small fix and a thin issue: an existing hidden-test file names a
function the fix touches in 7 of 25 that could be checked, and starting from tests adds 3 tasks of localisation over
`find.py`. Built anyway as a mechanism check (issue 3, PR 4, draft); one Colab pass reads whether the agent opens the
right test file (on passable thin-issue tasks that have one, ours opened it in 8 of 19 runs; both agents solved 5 of
11 runs that opened it against 7 of 27 that did not) and runs a test after editing. It gets no leaderboard slot of its own, and its target group (thin issues) probably has no counterpart in the hidden
set (finding 10), so its Colab pass (`devset-c31bt-thin39`) goes to the end of the queue.

**Off Kaggle, one agent command could end a whole run.** rich_4006's check of its own bug allocated until a 32 GiB
Modal container thrashed, twice. Fixed by an 8 GiB address-space cap on each command the evaluator starts
(health-transformation-lab-nlp #834, PR 835). The scorer's own sandbox caps each container at 4 GiB, so entries were
never at risk.

Open-navigator is kept apart, as an aid, in [open-navigator-aid.md](open-navigator-aid.md): it is never a finding
here and never evidence for one.
