# Can an open model on one GPU redo a cloud agent's work?

A Gemma 4 coding agent for the Gemma 4 Developer Agent Competition, the paper on what it did, and where each number
comes from (repository `gemma-developer-agent`).

<a href="https://healthtransformationlab.org/gemma-developer-agent/architecture/"><img src="docs/img/view_architecture_button.svg" alt="View the architecture diagram: a page with two tabs, Context and Side by side" width="640"></a>

**Which model.** The agent on `main` and the paper run Gemma 4 E4B, the small model (the entry for the small-model
bonus). The leaderboard entries since November 16 run Gemma 4 31B as one agent, from the
branches in [the leaderboard plan](docs/leaderboard-plan.md): 31B parameters, served 4-bit on one GPU (an A100 in our
Colab runs). So "small" in the paper's title is about E4B.

> **Personal learning project.** Built on my own time: not affiliated with or endorsed by any employer, institution or
> vendor, and nothing here is any organization's plan, study or finding. Every patient record in the source repository
> is synthetic.

<a href="docs/img/coding_agent_architecture.png"><img src="docs/img/coding_agent_architecture.png" alt="The developer coding agent and the three projects it runs on. Left: Health Transformation Lab (93 tasks from 197 real code changes), Open Navigator (150 of the 255 tasks in a wider check of the search and edit skills) and the competition's development set (129 tasks). Centre: the agent, Gemma 4 E4B with a read-only helper agent, two skills, a five-minute budget and its tools; below it, how it is watched and scored: traces, the competition's evaluator, an AI screen of the tasks and a pre-registered experiment; it runs on Hugging Face, Kaggle, Colab and Databricks, with Snowflake and dbt in the design phase. Bottom left: finding the cause from traces, where a function names the stage at which each run stopped. Right: what the runs showed, as in Results at a glance below."></a>

**The picture in five lines** (the source is [`docs/img/coding_agent_architecture.drawio`](docs/img/coding_agent_architecture.drawio)):

- **Three projects.** Two of ours, [health-transformation-lab-nlp](https://github.com/healthtransformationlab/health-transformation-lab-nlp) and [open-navigator](https://github.com/getcommunityone/open-navigator), and the competition's development set: [where the task set comes from](#what-has-been-run-and-what-it-cost), [the wider check](docs/leaderboard-plan.md).
- **The agent.** One open model (the picture shows E4B, as on `main`), one configuration file: [`agent.yaml`](agent.yaml), [the agent, file by file](docs/agent_walkthrough.md).
- **Finding the cause.** A function reads each run's trace and names the stage where it stopped: never read a file the fix changes, no edit went through, an empty patch, a patch on the wrong file, or a patch on the right file whose tests still fail: [`analysis/failure_stages.py`](analysis/failure_stages.py), [the study of the two helper scripts it led to](docs/fallback-scripts-study.md). The agent also carries the [pipeline-doctor](https://github.com/healthtransformationlab/pipeline-doctor) method as a skill, and no run so far has called it ([`skills/pipeline-doctor/`](skills/pipeline-doctor/SKILL.md)).
- **Watched and scored.** Every step traced, every patch scored by the competition's own evaluator, in an experiment planned in advance: [every run and what it cost](#what-has-been-run-and-what-it-cost).
- **What it showed.** [Results at a glance](#results-at-a-glance), each number with its run and interval.

**Paper Track submission:** [Can a small local agent redo a cloud agent's work?](https://kaggle.com/competitions/gemma-4-developer-agent-paper/writeups/can-a-small-local-agent-redo-a-cloud-agents-work)
· [the paper as a PDF](paper/small-local-agent-redo-cloud-agent-work.pdf)
· [as a Word file, for review](paper/small-local-agent-redo-cloud-agent-work.docx)
· [the paper as submitted (release)](https://github.com/healthtransformationlab/gemma-developer-agent/releases/latest)
· [the 93 tasks on Kaggle](https://www.kaggle.com/datasets/jcblearning/health-transformation-lab-coding-agent-tasks)

In fifteen days, one person in the loop with a cloud coding agent took a health-data repository from nothing to 960
commits and 2,269 tests, without typing code. This repository asks how much of that work an open model that runs
on a single GPU can redo by itself. It holds a coding agent for the Gemma 4 Developer Agent Competition, the
paper on what that agent did, and where each number in the paper comes from.

<a href="https://healthtransformationlab.org/gemma-developer-agent/pitch/deck.html"><img src="docs/img/pitch_deck_cover.png" alt="Can a small local agent redo a cloud agent's work? Play the slides." width="480"></a>

**[Play the slides](https://healthtransformationlab.org/gemma-developer-agent/pitch/deck.html)** · [read them with speaker notes](docs/pitch/full_text_and_notes.md) · [as a PDF](docs/pitch/deck.pdf)

<details>
<summary><b>See the 12 slides here</b> (tap to open)</summary>

![Slide 1: Can a small local agent redo a cloud agent's work?](docs/pitch/img/01-cover.png)

![Slide 2: Built for people who build and test AI coding agents](docs/pitch/img/02-audience.png)

![Slide 3: Tests for AI coding agents use a few popular libraries. Health-data code fails in a different way.](docs/pitch/img/03-problem.png)

![Slide 4: 197 real code changes became 93 test tasks, each checked by the competition's own scoring program](docs/pitch/img/04-solution.png)

![Slide 5: Alone, the model fixed 5 of 48 tasks. In a planned experiment, extra help showed no reliable improvement.](docs/pitch/img/05-results.png)

![Slide 6: The model fixed 8 of the 17 clearly described tasks, and only 1 of the other 76](docs/pitch/img/06-finding.png)

![Slide 7: A full run of the 93 tasks took about 2 GPU-hours on one A100. One GPU was enough.](docs/pitch/img/07-cost.png)

![Slide 8: Use the 93 tasks. Report scores on the 17 clearly described ones.](docs/pitch/img/08-ask.png)

![Slide 9: Drill-down](docs/pitch/img/09-drill.png)

![Slide 10: What this does not show](docs/pitch/img/10-limits.png)

![Slide 11: In 76 of our 93 tasks the tests need something the description never gives. In the competition's: 14 of 40.](docs/pitch/img/11-competition.png)

![Slide 12: How you can check every number](docs/pitch/img/12-evidence.png)

Each slide with its speaker notes: [the pitch, slide by slide](docs/pitch/full_text_and_notes.md).

</details>

## Results at a glance

The model is Gemma 4 E4B, small enough to run on one GPU. The 93 tasks are real changes from that repository, each
checked by the competition's own scoring program (its evaluator). A task counts as **fixed** when its hidden tests
pass with the model's change; the paper says "resolved".

**1. Working alone, the model fixed 5 of 48 tasks.**
That is 10.4% (95% CI 4.5–22.2), on free T4 GPUs, and all five were small fixes. It ran the cheapest tasks first
under a cap on GPU hours, so this is not a rate for all 93.

**2. Extra help showed no reliable improvement.**
In an experiment planned in advance (pre-registered), the model tried all 93 tasks three ways on one A100 GPU:

| What the model was given | Tasks fixed, of 93 |
|---|---|
| Only the task, as published | 4 |
| The task and a list of code to look at (graph retrieval) | 6 |
| The task and the report of a failing test | 4 |

Differences this small could be chance: no difference detected (exact McNemar p = 0.5 and 1.0). The failing test's
report comes from the hidden test, so a benchmark would not give it.

**3. It fixed the clearly described tasks, and almost none of the others.**
A task is "clearly described" when its description says what its tests check. An AI screen of all 93 found 17 of
them (the paper's core split). Tasks fixed at least once, in the three planned runs above and in all five runs (two
more came from an unplanned second session):

| Kind of task | Planned three | All five |
|---|---|---|
| Clearly described | 6 of 17 | 8 of 17 |
| All the others | 0 of 76 | 1 of 76 |

These are counts of what happened, not a planned test.

**The clearly described tasks are also the smaller ones.** Their fixes change 2 files at the median; the others'
change 10.5. So the same count was made for small fixes only: 5 files or fewer, since no task with a larger fix was
fixed in any run.

| Kind of task, small fixes only | Fixed at least once, all five runs |
|---|---|
| Clearly described | 8 of 12 |
| All the others | 1 of 28 |

The gap is still there among small tasks. This check was made after the runs, so it describes them and tests nothing.

**4. One GPU ran all 93 tasks in about 2 GPU-hours.**
That was one A100; rented, an estimated 3.50 to 3.76 US dollars for the run.
[What it cost, and what that means for decisions](#cost-and-what-it-means-for-decisions).

One model, one repository, and an AI screen that a person checked in part:
[what this does not show](paper/small-local-agent-redo-cloud-agent-work.md#7-limitations). Each run, with its
hardware, interval and cost, is in [the table below](#what-has-been-run-and-what-it-cost).

## Latest findings (November 16-17, 2026)

From the 31B runs on all 129 practice tasks; details, sources and what they rule out are in
[docs/findings.md](docs/findings.md).

1. **Our 31B solves 32 of 129 practice tasks, the public Budget-Fit bundle 36**, a difference that could be chance
   (p = 0.39). Ours more often ends with no patch (31 against 9).
2. **Only 76 of the 129 practice tasks can pass at all** (the reference fix passes in the competition's verifier on
   74, and an agent solved 2 more). On those, ours solves 42% and the public bundle 47%.
3. **The size of the real fix decides most outcomes:** fixes of 16 lines or more are almost never solved, by any
   agent.

<!-- ideas:start -->

## Ideas

What we might change, what a run of ours did to the measured outcome, and what has no run yet. The rows are [`analysis/ideas.csv`](analysis/ideas.csv). The workbook, with the verdict as a formula, is [`analysis/ideas.xlsx`](analysis/ideas.xlsx). The filterable cross-set view is [`analysis/ideas.html`](analysis/ideas.html). `python analysis/research_ledger.py` rewrites this section, the workbook, and the HTML from the csv.

A leaderboard verdict of up or down takes two of our draws and a gap of more than two tasks. One task on the public score is 1/58. One draw stays in the table of scores that do not decide. A public notebook's number stays in "Reported by others". The notebooks in [`analysis/public_notebook_ideas.csv`](analysis/public_notebook_ideas.csv) were read at 10:15 PM UTC on November 18, 2026 (4:15 PM Central), and the repeat draws at 7:52 PM UTC on November 21, 2026 (1:52 PM Central).

**3** moved the measured outcome up. **15** moved it down. **33** have a measurement that does not decide. **20** are untested. **9** carry someone else's directional draw.

### Across task sets

Each idea below shows Practice 129 | Our 25 | Hard 36 | Leaderboard when a run exists. ↑ up, → level (within 2 tasks), ↓ down. `analysis/ideas.html` has hardware badges, filters, and the Hardware panel. Source columns are on `analysis/ideas.csv`; timings on `analysis/run_hardware.csv`.

#### Helped

| Idea | Practice 129 | Our 25 | Hard 36 | Leaderboard | Repeats? |
|---|---|---|---|---|---|
| Keep writes inside /workspace | 31/129 -> 36/129 ↑ | 17/25 -> 14/25 ↓ | — | pending | Mixed |
| Give our 31B 8 minutes on the practice set | 32/129 -> 31/129 → | 12/25 -> 17/25 ↑ | — | 0.12 -> 0.17 ↑ | Mixed |

#### No difference shown

| Idea | Practice 129 | Our 25 | Hard 36 | Leaderboard | Repeats? |
|---|---|---|---|---|---|
| Compare our 31B with the public bundle on the practice set | 31/129 -> 36/129 ↑ | 17/25 -> 12/25 ↓ | 11/36 -> 12/36 → | 0.17 -> 0.15 → | Mixed |
| Raise the 31B-e8 call cap from 36 to 50 on the harder set | — | 17/25 -> 16/25 → | 11/36 -> 14/36 ↑ | timed out | Mixed |
| The Mobius study's max scaffold on the competition E4B | 6 of 23 capped at 8192 | — | — | slot B, pending | — |
| Compare the Patchsmith exp025 bundle with 31B-e8-fix on the 129 practice tasks | 25/96 -> 23/96 → | unfinished (8 of 25 | — | — | One set only |
| Tell the agent to localize before editing | 3/23 -> 4/23 → | — | — | 0.05 -> 0.05 → | Yes |
| Run the same agent twice on the same tasks | 29/97 -> 28/97 → | — | — | 0.17 then timed out | Mixed |
| Cut the 31B wall clock to 6 minutes with state on disk | — | unfinished (7 of 25 | — | — | One set only |
| Three short E4B attempts with an agreement vote over their patches, at zero thinking | 4 of 23 | — | — | — | — |
| Three full attempts with three different proven E4B setups, then a vote | 4 of 23 | — | — | — | — |
| Three full E4B-pub attempts with an agreement vote, with the task budget to fit them | 2 of 8 | — | — | — | — |
| Rank functions in find.py (top names first) | — | 14/25 -> 14/25 → | — | — | One set only |
| Screen: reproduce first / fast exit / context survival | screen24: k-screen-1 3/24; k-screen-2 4/24; k-screen-3 3/24; k-screen-4 3/24 | — | — | — | — |
| Add a rule for tasks that ask for several things | 14/48 -> 14/48 → | — | — | — | One set only |
| Point the agent at the existing test file | 7/39 -> 9/39 → | — | — | — | One set only |
| Pick call and minute budgets that finish inside 12 hours | — | — | — | 0.17 then timed out | One set only |

#### Didn't help

| Idea | Practice 129 | Our 25 | Hard 36 | Leaderboard | Repeats? |
|---|---|---|---|---|---|
| Force a test before submit | 36/129 -> 35/129 → | — | — | — | One set only |
| Add an import-path hint to the prompt | — | 17/25 -> 12/25 ↓ | — | — | One set only |
| Halve the 31B thinking budget to 2048 tokens | — | 17/25 -> 15/25 → | — | — | One set only |

### Moves the needle up

The measured outcome is named in the row. Localization and the leaderboard are different outcomes.

| Idea | What our run measured | Source |
|---|---|---|
| Give our 31B 8 minutes on the practice set | solved 17 of 25 vs baseline 12 of 25 (c31be8-nlp25 against the 5-minute pass), same machine yes. not comparable. | docs/findings.md |
| Keep writes inside /workspace | Helped, adopted. The /tmp scratch fix: refused writes 113 to 24; practice 31 to 36 (E10). | docs/experiments.md |
| Leave test code out of the file ranking | On 124 development tasks, the right file is in the top 10 for 7 tasks only when tests are left out, and for 0 the other way (exact McNemar p = 0.016). | docs/localization-study.md |

### Moves the needle down

| Idea | What our run measured | Source |
|---|---|---|
| Add an import-path hint to the prompt | solved 12 of 25 vs baseline 17 of 25 (c31be8-imp-nlp25). | docs/findings.md |
| Add one prompt rule per top first-wrong-decision cause | Rule version 2 fails its check (finding 22, #129). Edit after N reads past the fix location: it changes 46 to 50 of the 56 kept-searching failures, but interrupts 4 to 17 solved runs at every N in 6, 8, 10, 12 (mark: 8 or more changed, 2 or fewer interrupted). Rule version 1 failed too (finding 20). | analysis/failure_trace |
| Batch file reads so the call cap is not spent on one-at-a-time opens | find.py --show fails its mechanism check (finding 21): 0.21 of the agent's first 3 reads a run fall inside the shown code (mark 1.5); shown code misses the reference files in 98 of 245 runs against 81 for the top-3 file list. --read (agent-chosen ranges) untested. | docs/findings.md |
| Before submitting, run the repository's own tests for the changed module and retry on a break | Stopped: fails its CPU mark on false alarms (finding 26, #152). Existing tests (the test_patch files as they are at the base commit) flag 207 of 474 checkable failing E4B patches (44%, mark 30%: pass) but also 9 of 67 solved ones (13%, mark 10%: fail). All 9 are on tasks whose own reference patch breaks an existing test (26 of 77 tasks). On the others, failing 92 of 281 and solved 0 of 58, but the agent cannot tell the two kinds apart without the reference. | docs/findings.md |
| Cap answers over 400 tokens | Closed as a duplicate of answer-length-cap (down). Typical answers ~100 tokens; a p99 cap saves about 12 tokens a turn (finding 18). | docs/findings.md |
| Cap model answers so long thoughts stop crowding the window | Closed. Typical answers are about 100 tokens; a p99 cap saves about 12 tokens a turn (PR 109 / finding 18). Too little to move the window or the score. | docs/findings.md |
| Compile and import the changed files after every E4B edit | Stopped: fails its CPU mark (finding 26, #152). A compile or import check after the edit catches 61 of 193 recorded E4B runs whose patch errored before any test ran (32%; 37 compile, 24 import; mark 60% across at least 8). It catches 32 of 35 where the patch itself stopped collection, and 29 of 158 where the tests need a name the patch never adds. | docs/findings.md |
| Edit twin functions when one side of a pair changes | Fails its mechanism check (finding 23, #128): 2 hits against a mark of 8; false alarms on 4 of 4 solved runs where it fires (25 of 26 over all runs), mark 25%. | docs/findings.md |
| Force a test before submit | solved 35 of 76 vs baseline 36 of 76 on the passable practice set with 31B-e8 (forced test before submit), same machine yes. not comparable. | docs/findings.md |
| Halve the 31B thinking budget to 2048 tokens | solved 15 of 25 vs baseline 17 of 25 (c31be8-nlp25), same machine yes. not comparable. | jcblearning/htlnlp-colab-official-c31be8-think2k-nlp25 |
| Raise or retune the 14,336-token compaction threshold | Closed. Not a submission setting: the harness fixes events_compaction at 14,336 tokens (keep 5). Compaction speeds later turns (~5.5 s against ~10 s) for a one-off cost of about 16 s at the drop; eval_config cannot retune it. | docs/findings.md |
| Restore an earlier patch from the same run | Of 48 earlier, different patches on tasks whose reference passes, the competition's verifier passed 0 (41 failed the tests, 5 could not start, 2 timed out). | docs/findings.md |
| Route issues that read as big fixes to a plan of every place, then one multi-file edit | Stopped: fails all three marks of its CPU pre-check (finding 25, #146). Switch: 7 of 48 big practice fixes flagged (mark 70%), 15 of 81 small (mark at most 20%). List: a missed reference file in find.py --issue top 5 in 19 of 42 partial-fix runs (mark 50%). Budget: 13 of 44 partial-fix runs final with 4 or more calls and 60 s left (mark 50%). | docs/next-big-fix.md |
| Sample several candidate patches and keep the best | Rejected: doubles or triples model time on the same task budget. | docs/findings.md |
| Stop the context window from wiping the run | Closed. Only 4 of 294 recorded 31B runs hit the context limit (finding 14). | docs/findings.md |

### Measured, and the score does not decide

| Idea | Verdict | What was measured | Source |
|---|---|---|---|
| Add a rule for tasks that ask for several things | no clear move | solved 14 of 48 vs baseline 14 of 48 (devset-cpubbig-48), same machine yes. not comparable. | docs/findings.md |
| Compare our 31B with the public bundle on the practice set | no clear move | Solved 32 against 36 (exact McNemar p = 0.39). Both solve 28, only ours 4, only the bundle 8. No patch at the end: 31 against 9. | docs/findings.md |
| Compare the Patchsmith exp025 bundle with 31B-e8-fix on the 129 practice tasks | no clear move | On the 64 paired practice tasks of chunks 2 and 3 (devset-exp025-c2/-c3 against devset-c31be8fix-c2/-c3), exp025 solved 15 and 31B-e8-fix solved 17; exp025 gained 0 and lost 2 (fastapi_9753, rich_3052); exact McNemar p = 0.5. Mean agent time 271 s a task against about 267. Chunk 1 is dropped (its tab stopped); chunk 4's dataset jcblearning/htlnlp-colab-official-devset-exp025-c4 is not in the trace tables yet, so its numbers are not added. | docs/experiments.md |
| Cut the 31B wall clock to 6 minutes with state on disk | no clear move | unfinished: 3 of 7 on c31bg-nlp25. | docs/leaderboard-plan.md |
| Delete scratch files and raise the output cap to 12288 | no clear move | 4 of 23 development tasks, the same count as main. No scratch files in the patches, no cut-off answers, no context-window endings. | docs/leaderboard-plan.md |
| Drop the code-analyzer sub-agent on the 31B | no clear move | On the 294 recorded 31B runs the code_analyzer sub-agent took 0 calls and 0.0 s a task. | docs/leaderboard-plan.md |
| Expand the search along the code graph | no clear move | Top-10 file on 124 development tasks: graph expansion finds 7 tasks regex misses and misses 13 regex finds (p = 0.26). Fusing regex with the graph: 3 tasks only regex finds, 5 only the fusion finds (p = 0.73). | docs/localization-study.md |
| Expand the search with embeddings | no clear move | Top-10 file: 11 tasks only regex finds, 12 only the embedding finds (p = 1.0). Fusing them was 8 only regex and 8 only the fusion (p = 1.0). | docs/localization-study.md |
| Forty calls, a one-word reply, and the issue pinned at the end | no clear move | Covered by calls-36-to-50-hard36 (14 of 36 against 11), then the 50-call leaderboard entry timed out as ref 58622854. | analysis/public_notebook_ideas.csv |
| Hand the agent a graph-retrieval list | no clear move | On one Colab A100 the graph arm resolved 6 of 93 and the baseline 4 (exact McNemar p = 0.5). | README.md |
| Hand the agent the failing test's report | no clear move | On one Colab A100 the report arm resolved 4 of 93 and the baseline 4 (exact McNemar p = 1.0). | README.md |
| Install the edit-fallback skill and run find.py first | no clear move | 5 of 23 resolved, against 3 or 4 in each earlier run on the same tasks. 23 of 23 tasks called the skill, then find.py. | docs/leaderboard-plan.md |
| Keep the Patchsmith-style repair policy | no clear move | Merged into exp025-vs-e8fix-practice: Patchsmith repair policy is that row. | jcblearning/htlnlp-colab-official-repair-nlp25 |
| Make the two missing test libraries importable in the agent's sandbox | no clear move | Ruled out on CPU (#164). The 21 practice tasks whose hidden tests import the libraries were solved 0 of 142 times and all fail the reference fix; runs that hit the import error on other tasks solved at about the usual rate. | analysis/public_notebook_ideas.csv |
| Point the agent at the existing test file | no clear move | solved 9 of 39 vs baseline 7 of 39 (devset-c31bt-thin39); within 2 tasks (noise). same machine yes. not comparable. | docs/findings.md |
| Raise the 31B-e8 call cap from 36 to 50 on the harder set | no clear move | solved 14 of 36 vs baseline 11 of 36 (k-c31be8-hard36), same machine yes. not comparable. | k-c31be8-calls50-hard36 |
| Raise the paid-call cap from 28 to 40 | no clear move | Covered by calls-36-to-50-hard36 (14 of 36 against 11), then the 50-call leaderboard entry timed out as ref 58622854. | analysis/public_notebook_ideas.csv |
| Raise the share of runs whose edits all apply | no clear move | On 294 recorded 31B runs, 61 had a failed edit and solved 6; 69 of 185 clean runs solved. Worth 1-2 hidden tasks at most. | docs/findings.md |
| Rank functions in find.py (top names first) | no clear move | solved 14 of 25 vs baseline 14 of 25 (e8fix-nlp25), same machine yes. not comparable. | jcblearning/htlnlp-colab-official-e8fn-nlp25 |
| Run both agents on 25 small fixes from our repository | no clear move | ours 12, public bundle 12 of 25 (c31be-nlp25 against cpub-nlp25). No clear move. | docs/findings.md |
| Run the same agent twice on the same tasks | no clear move | Practice: public bundle r2 vs first pass (paired chunks). Leaderboard: 58486057 then timed out 58575084. | docs/findings.md |
| Screen: reproduce first / fast exit / context survival | no clear move | Screening stage-1: k-screen-1 3/24, k-screen-2 4/24, k-screen-3 3/24, k-screen-4 3/24. | analysis/screening-stage1/README.md |
| Stop runs that stop themselves with no patch | no clear move | Closed. Duplicate of early-first-patch (no-patch / gave-up endings are the late-or-never first-edit slice). | docs/findings.md |
| Tell the agent to localize before editing | no clear move | 4 of 23 development tasks against 3 (p = 1.0). The public score was 0.05 (entry 4), the same as entry 1 (ref 58290615). | docs/leaderboard-plan.md |
| The Mobius study's max scaffold on the competition E4B | no clear move | Kaggle 4xL4 safety runs on the 23 development tasks: 4 of 23 at the study's 16384 output cap, which failed the error mark on one task (context overflow, E21); 6 of 23 capped at 8192, no errors, mean 86.5 s a task (E22). Thirteen earlier E4B runs solved 2 to 5; two runs don't rank configs. Slot B of the November 26 plan (#183). | Mobius study |
| Three full E4B-pub attempts with an agreement vote, with the task budget to fit them | no clear move | Kaggle 4xL4 run devset-e4b-vote-full-k (owner yes) was cut by the runner's 45-minute kernel limit after 8 of 23 tasks (nlp #975). On those 8: 2 solved, a perfect pick of the attempts 3, the vote 2 (it picked the wrong attempt on fastapi_14492); the vote ran in 6 of 8 and a task took 261 s. The 90% mark was already missed, so no slot (finding 28, #170). | docs/findings.md |
| Three full attempts with three different proven E4B setups, then a vote | no clear move | Kaggle 4xL4 run devset-e4b-vote-diverse-k (owner yes): 4 of 23, the stable core; graded on CPU a perfect pick of its attempts also solves 4. 306 s a task against the 280 s mark (attempt 1 had no call cap of its own); vote ran in 21 of 23. CPU check on 6 recorded runs had said vote 5.10, picker 5.35, single 4.00 (finding 28, #172). | docs/findings.md |
| Three short E4B attempts with an agreement vote over their patches, at zero thinking | no clear move | Development run devset-e4b-vote3 (Colab L4, 23 tasks): 4 of 23, as single E4B runs. Graded on CPU, no attempt solved a task the submitted patch missed, so the vote cannot add a solve here; it ran in 16 of 23 tasks and took 299 s a task (173 s for E4B-all on the same GPU). Two stop marks hit, so no slot (finding 28, #168). | docs/findings.md |
| Shorten the prompt and drop submit_patch | one draw | Public score 0.03 (ref 58333590) against 0.05 (ref 58290615). One draw. | docs/leaderboard-plan.md |
| Submit 31B-e8 at 36 calls and 8 minutes | one draw | Public score 0.17 (ref 58486057); the same files timed out as ref 58575084. | docs/leaderboard-plan.md |
| Submit the 31B-d2 stack at 5 minutes | one draw | Public score 0.12 (ref 58406723). There is no earlier 31B score on our account to subtract, and the stack is more than one change. | docs/leaderboard-plan.md |
| Submit the public Budget-Fit bundle unchanged | one draw | Public score 0.15 (ref 58448837). One draw. | docs/leaderboard-plan.md |
| Pick call and minute budgets that finish inside 12 hours | waiting on a score | 8 minutes and 36 calls timed out as ref 58575084; 50 calls timed out as ref 58622854; 32 calls and 6 minutes is ref 58685342 (pending). | docs/leaderboard-plan.md |

### Untested

The queue number is the share of failed runs that idea could fix, highest first, after a direction in [`analysis/steering.csv`](analysis/steering.csv) and after anything pinned. A blank queue number is a run we still owe that is not an agent change.

| Queue | Idea | What would change | Their draw | Needs a GPU |
|---|---|---|---|---|
| 100 | Context discipline: one short sentence a turn, no copied code, unused tools and skills removed | On the 31B-c32t6-locator package (ref 58752620): drop search_similar_code, the pipeline-doctor skill and the analyzer files; one short sentence before each tool call and never copy read code into a message; 34 calls and 7 minutes. Package agents/31b_lean (zip sha256 8aa6ec51820dbaf3). | — | yes |
| 74 | Locate by observed behaviour when find.py misses the file | When find.py does not name the reference file, search from failing behaviour (stack, import error, or a short repro) before the first edit. | — | yes |
| 30 | Stop commands from timing out | from traces | — | yes |
| 20 | Add a paragraph on verifying a new file | One prompt paragraph, Repair Lab exp024, on their 0.22 incumbent. | 0.12, against their 0.22 incumbent. They dropped it. | yes |
| 19 | Raise the output-token ceiling on the repair policy | Repair Lab exp023. The notebook does not state the new number. The prompt otherwise matches their 0.22 incumbent. | 0.12, against their 0.22 incumbent. They dropped it. | yes |
| 12 | Swap copyfix for a distilled rank-16 LoRA | Entry 5c. omallo's Apache 2.0 adapter, rank 16, in place of copyfix. | Its card says 9.7 to 19.7 of 47 locally. Write-ups 92175, 89814 and 93591 found distilled adapters loop and score lower. | yes |
| 9 | Score the copyfix adapter on its own | Entry 5. A training-free rank-128 LoRA for the QAT model's copying defect. | Another team: 0.05, then 0.10, then 0.05 on a repeat (write-up 92175). | yes |
| — | Bound the searches, read a caller or a test, and recover a failed edit | Added to a SuperAgent adaptation. Limits stay 28 calls, 8 minutes and 240-second commands. | The cell said the candidate was unscored when packed. The page badge on version 10 was 0.22, and a prior adaptation drew 0.18. | yes |
| — | Replace a whole function by name and restore on bad parse | edit_file applies a by-name whole-function replace when the edit sits in one function of 80 lines or fewer, and runs ast.parse after a successful apply to restore on syntax break. | — | — |
| — | Judge changes only on the 76 practice tasks whose reference fix passes | Not an agent change: score development comparisons on the 76 passable practice tasks; leave the 53 that cannot pass out of the paired count. | — | — |
| — | Submit the E4B stack | copyfix, the edit-fallback skill, no graph tools, short anchors, scratch cleanup, 12288 output tokens, and the skill install as the first calls. | — | yes |
| — | Force an earlier first edit | Require the first edit_file by a fixed call or wall-time budget, with a short localise-then-edit prompt. Absorbs from-traces-no-patch-gave-up (runs that stop with no patch). | — | yes |
| — | Force None or empty guards into the patch | A standing instruction to add those guards. | — | yes |
| — | Run the same tasks on one GPU and on four | The same software, one GPU against four. | — | yes |
| — | Finish the withheld baseline arm | The pre-registered experiment's baseline for the 72 of our 93 tasks that never ran on Kaggle. | — | yes |
| — | Compare the agent with and without the pipeline-doctor skill | The same agent on the development set and on our 93 tasks, with the skill and without it. | — | yes |
| — | Restart the agent after the first edit with a short handover | After the first successful edit_file, restart the agent with a handover of about 150 words and keep the working tree. | — | — |
| — | Use edit anchors of one to three plain lines | Entry 7. One retry, and a neighbouring line when the anchor matches more than once. | — | yes |
| — | Send the model less to read on each turn | Shorter tool output and a tighter history. | — | — |
| — | Adopt the later status policy | The status-policy trial Repair Lab ran on its 0.22 incumbent. | 0.17, against their 0.22 incumbent. They dropped it. | yes |

### Reported by others

Their draw is the number they published. The verdict column is ours.

| Idea | Their draw | Our verdict | Source |
|---|---|---|---|
| The Mobius study's max scaffold on the competition E4B | 15.4% against 10.0% for its min level on 104 public tasks, 5 seeds, QAT q4_0 E4B (the study's preregistered test) | no clear move | Mobius study |
| Make the two missing test libraries importable in the agent's sandbox | 0.20 three times on the 31B (refs 58485496, 58531526, 58642247) against their base's mean of 9.41 of 58 over 13 entries. | no clear move | analysis/public_notebook_ideas.csv |
| Force a test before submit | Another team: 4 tasks gained and 10 lost. | down | docs/findings.md |
| Rank functions in find.py (top names first) |  | no clear move | jcblearning/htlnlp-colab-official-e8fn-nlp25 |
| Keep the Patchsmith-style repair policy | 0.22 on their account. They call it an observation, not a paired estimate. Another account rebuilt the exp021/V5 files and reports a latest draw of 0.17 and a best of 0.20 (evgendvorkin, read 2026-11-21). | no clear move | jcblearning/htlnlp-colab-official-repair-nlp25 |
| Raise the output-token ceiling on the repair policy | 0.12, against their 0.22 incumbent. They dropped it. | untested | analysis/public_notebook_ideas.csv |
| Add a paragraph on verifying a new file | 0.12, against their 0.22 incumbent. They dropped it. | untested | analysis/public_notebook_ideas.csv |
| Adopt the later status policy | 0.17, against their 0.22 incumbent. They dropped it. | untested | analysis/public_notebook_ideas.csv |
| Halve the 31B thinking budget to 2048 tokens |  | down | jcblearning/htlnlp-colab-official-c31be8-think2k-nlp25 |

### What the next round would do

Follow **Context discipline bundle (31B-lean): leaderboard entry in the 2026-11-24 slot** (`lean-context-bundle`). A Kaggle GPU run stays queued when hours left are at or below the weekly reserve floor (ADR 0011), or when this command would start one without reading the quota. Colab is the default; this command does not start a run.

<!-- ideas:end -->

## Where to go next

| For | Go to |
|---|---|
| **Executives** (8 slides, 5 minutes, plus backup) | [play the slides](https://healthtransformationlab.org/gemma-developer-agent/pitch/deck.html) · [read the pitch with speaker notes](docs/pitch/full_text_and_notes.md) · [slides as a PDF](docs/pitch/deck.pdf) |
| **Scientists** | [the paper](paper/small-local-agent-redo-cloud-agent-work.pdf) ([as text](paper/small-local-agent-redo-cloud-agent-work.md), [as a Word file with line numbers](paper/small-local-agent-redo-cloud-agent-work.docx)), [where each number comes from](paper/sources.md), [the paper against the competition's rules](paper/rules_check.md), [every run and what it cost](#what-has-been-run-and-what-it-cost), [the experiment's plan, addenda and tables](https://github.com/healthtransformationlab/health-transformation-lab-nlp/blob/526ea08c75e063ba8d288883ccf47144ea367386/data/tasks/official_agent_runs/README.md) |
| **What the latest runs found** | [findings, newest first, with sources](docs/findings.md) |
| **What public notebooks changed** | [one row per change, author's draw separate from ours](analysis/public_notebook_ideas.csv) |
| **Which ideas moved the outcome, and which are untested** | [the list](#ideas) · [the sheet](analysis/ideas.xlsx) |
| **Engineers** | [the agent, file by file](docs/agent_walkthrough.md), [the competition's rules as read here](docs/rulebook-notes.md), [the dataset's format](docs/dataset-format.md), [the starter notebook](docs/starter-notebook-notes.md), [how we work](AGENTS.md) |

## The question behind the agent

**Does a well-run data repo make a small AI coding agent better at fixing bugs?**

The idea is that five things a well-run repo has do part of the agent's thinking for it. What has been measured and
run is a baseline (below); the comparison with and without them has not been run.

| Ingredient | In one line |
|---|---|
| Metadata-driven | The pipelines, runs, lineage and runbook are tables, not logs |
| Conventions | Typed names; every change traced to an issue |
| Configuration management | One place per setting; credentials and dependencies with expiry dates |
| Telemetry | Every call records timing and cost: [what the runs cost](#cost-and-what-it-means-for-decisions) |
| Forecasting | Because of the four above, failures are predicted with a date |

Licence: [Apache 2.0](LICENSE), the licence type the competition names for winning submissions.

## Cost, and what it means for decisions

Every run recorded its own GPU time. This is one full run of all 93 tasks, under the competition's evaluator, on
each machine it ran on. Rental is an estimate, in US dollars.

| Machine | GPU-hours | Rental, whole run | Rental, each task fixed |
|---|---|---|---|
| One A100 | 1.9–2.0 | 3.50–3.76 | 0.58–0.94 |
| One L4 | 3.3–3.6 | 2.74–3.01 | 0.34–0.60 |
| Four L4s | 7.7–9.0 | 6.37–7.50 | 1.50–1.59 |

Four L4s are the competition's own setup, run on Kaggle. The A100 and the single L4 were Colab sessions, and the
single L4 was the unplanned second session.

The rental figures are estimates, not money spent: the GPU time at a median on-demand price (0.83 US dollars an
L4-hour, 1.87 an A100-hour). Kaggle's GPUs were free within a weekly allowance of about 30 hours, and Colab is a
subscription. Each machine ran in its own session, with its own software versions, once for each arm, and a run
fixed between 4 and 8 tasks, so the cost of a fix moves a lot from run to run. Where the figures come from:
[the `_gpu.csv` table beside each run](https://github.com/healthtransformationlab/health-transformation-lab-nlp/tree/526ea08c75e063ba8d288883ccf47144ea367386/data/tasks/official_agent_runs)
and [the prices](https://github.com/healthtransformationlab/health-transformation-lab-nlp/blob/526ea08c75e063ba8d288883ccf47144ea367386/ops/cost_settings.yaml).

**What this means when choosing how to run it**

- **Rent one GPU, not four.** On these runs four L4s finished a task about as fast as one A100 (1.2 to 1.5 minutes
  against 1.2 to 1.3) and used about four times the GPU time. For a run of your own, one L4 was the cheapest here and one A100
  the quickest. The competition scores entries on four L4s; the last row is what that setup cost here.
- **Check the task descriptions before paying to run them.** On the first baseline the 13 clearly described tasks
  took 17% of the agent's time and gave 4 of its 5 fixes: 0.38 hours of agent time a fix, against 1.80 over all 48.
- **Handing the model a list of code to look at cost nothing extra.** Time and tokens for a task were the same or a
  little lower with it (the list is made beforehand). That choice can rest on results alone, and the results showed
  no reliable improvement.
- **Speed up the model's own calls first.** In the three Kaggle arms they took 66–83% of a task's time. Summarising
  older turns took another 14–15%, the graph tools under 0.1%, and 45 of 207 runs ended when the conversation
  outgrew the model's context window. For one task the model reads about 100 to 125 thousand tokens and writes about 5 to 7 thousand.

**Next: performance work.** None of this has been done or measured yet.

- Send the model less to read on each turn (shorter tool output, a tighter history): it reads roughly twenty times
  what it writes.
- Tune or replace the summarising of older turns, which takes 14–15% of a task's time and still leaves runs ending
  at the context window.
- Run the same tasks on one GPU and on four under the same software, to confirm that one is enough.
- Try more than one task at a time on a GPU, where tasks can be kept apart.
- Record tokens a second and how long each model call waits, so that the next change is judged by the same tables.

## What has been run, and what it cost

Gemma 4 E4B on the 93 tasks built from
[`health-transformation-lab-nlp`](https://github.com/healthtransformationlab/health-transformation-lab-nlp)'s history.
One row per run. Time and tokens are averages for one task, from each run's own log.

| Run | Hardware and budget | Resolved | Agent time a task | Tokens a task |
|---|---|---|---|---|
| Local harness, cheapest tasks first | 2 × T4 on Kaggle; 2,048 output tokens a turn | **5 of 48** (10.4%, 95% CI 4.5–22.2) | 11.3 min | 112k in, 4.4k out |
| The same, larger budget | 1 × L4 on Colab; 16,384 output tokens a turn, thinking on | 2 of the 23 cheapest (2 before) | 5.4 min | not logged |
| The competition's own evaluator, end to end | 4 × L4 on Kaggle; the competition's 5-minute budget | 0 of a random 20 (95% CI 0–16.1) | 1.7 min, plus 5.9 min to load the model | 124k in, 6.7k out |
| The competition's development set, same evaluator | 4 × L4 on Kaggle; the same 5-minute budget; a seeded 40 of its 129 tasks | 3 of the 23 a Kaggle notebook can verify (95% CI 4.5–32.1) | 1.8 min | 121k in, 6.9k out |
| Pre-registered experiment: as published (the baseline arm) | 4 × L4 on Kaggle; the same 5-minute budget; all 93 tasks | 0 of the 21 tasks run before its model server failed; 72 not run | 1.7 min | 125k in, 6.2k out |
| The same, with graph retrieval done for the agent | the same | **4 of 93** (95% CI 1.7–10.5) | 1.2 min | 103k in, 4.7k out |
| The same, with the failing test's report (from the hidden test: not a benchmark condition) | the same | **5 of 93** (95% CI 2.3–12) | 1.5 min | 101k in, 4.9k out |
| The experiment again on Colab: as published | 1 × A100 on Colab; the same 5-minute budget; all 93 tasks | **4 of 93** (95% CI 1.7–10.5) | 1.3 min | 108k in, 5.4k out |
| The same, with graph retrieval | the same notebook session | **6 of 93** (95% CI 3–13.4) | 1.2 min | 103k in, 4.9k out |
| The same, with the failing test's report (from the hidden test) | the same notebook session | **4 of 93** (95% CI 1.7–10.5) | 1.3 min | 108k in, 5.2k out |
| As published again, by a second session at the same time (unplanned) | 1 × L4 on Colab; the same budget; all 93 tasks | 5 of 93 (95% CI 2.3–12) | 2.3 min | 110k in, 5.0k out |
| That session's graph-retrieval arm | the same L4 session | 8 of 93 (95% CI 4.4–16.1) | 2.1 min | 103k in, 4.7k out |

- **Controls.** On the published files the competition's evaluator resolves 93 of 93 reference patches and 0 of
  93 empty patches, and gives the same verdict as the local harness on all 48 agent patches compared: 25 saved
  from the baseline run, on the first release, and 23 from a rerun, on the corrected release (the two rows of the
  table in the paper's Section 5).
- **Cost of a fix.** 1.80 hours of agent time a fix across the 48. The 13 attempted tasks whose statements say
  what their tests check (an AI screen of all 93; a person checked 42 of its verdicts in summary, the core split's 17 among them) gave 4 of the 5 fixes for 17% of that
  time: 0.38 hours a fix.
- **With more context.** A pre-registered experiment gave the agent graph retrieval, or a failing test's report,
  on all 93 tasks. On Kaggle its baseline arm lost its model server after 21 tasks, none of which any arm resolved,
  and the weekly GPU allowance ran out before the rerun the plan allows
  ([the rerun](https://github.com/healthtransformationlab/health-transformation-lab-nlp/issues/681) is owed).
  So all three arms ran again on one Colab A100, under addenda hashed before each started
  ([issue 687](https://github.com/healthtransformationlab/health-transformation-lab-nlp/issues/687)).
  There the baseline resolved 4 tasks, graph retrieval those 4 and 2 more (exact McNemar
  p = 0.5), and the report 3 of them and 1 more (p = 1.0): no difference is claimed, and none is ruled out.
  A second, unplanned session ran the first two arms on an L4 at the same time and resolved 5 and 8
  (p = 0.375, described only):
  two runs of the baseline differed on 3 tasks. Of the 17-task core split
  (statements that an AI screen finds say what their tests check), 8 tasks were resolved in at least one of
  the five Colab runs, and 1 of the other 76 tasks; counting each task once in each run (task-runs),
  26 of 85 and 1 of 380. Where the retrieval listed a function the fix edits (41 tasks), 5 of the
  core split's 7 were resolved in some Colab run and none of the other 34 (12 of 35 task-runs and 0 of 170): a comparison
  made after the runs, described and not tested.
  Colab's network was open to the agent's commands, where Kaggle's kernels have none:
  3 of the five runs' 687 commands ran an installer, in tasks no run resolved.
- **Where the time went.** The kernels kept OpenTelemetry spans (names, counts and seconds). In the experiment's
  three Kaggle arms, 66–83% of a task's time was model calls, 14–15% context compaction and under 0.1% the
  graph tools; 45 of 207 runs ended when a prompt passed the model's context window. A task took 297–419
  GPU-seconds on the four L4s and 4.8–6.7 Wh. A fix cost 1.9 L4 GPU-hours
  with graph retrieval and 1.8 with the report: about 1.59 and 1.50 US dollars at a median rental of 0.83 an L4
  GPU-hour (an estimate; Kaggle's GPUs were free).
  On the one Colab A100 a task took 72–78 GPU-seconds, and a fix
  0.31–0.50 GPU-hours: about 0.58–0.94 US dollars at a median rental of 1.87 an A100
  GPU-hour (an estimate; Colab is a paid subscription, charged in compute units).
- **Tests.** The source repository had 2,269 tests in 126 files on November 8, when its 960 commits end, and 2,355
  in 133 at the commit the paper's analyses use; CI runs them on every pull request.
- **What the graph could tell it.** By name, call edge or embedding search (first ten results), the code graph
  leads from statement to fix in 42 of the 51 tasks that edit existing code. The model asked a graph tool in 20 of
  its 473 tool calls, and a paired rerun of 23 tasks resolved 2 with the graph tools and 2 without.

Sources, at the commits the paper used: the [local harness](https://github.com/healthtransformationlab/health-transformation-lab-nlp/blob/254c44c4a19fae5ffae1fb9661692aa2f390e034/data/tasks/agent_runs/gemma-4-e4b-it_kaggle.csv)
table (its 48 rows of published tasks; tokens over the 46 that logged them), the
[larger budget](https://github.com/healthtransformationlab/health-transformation-lab-nlp/blob/254c44c4a19fae5ffae1fb9661692aa2f390e034/data/tasks/agent_reruns/gemma-4-e4b-it_larger_budget.csv),
[first official-evaluator sample](https://github.com/healthtransformationlab/health-transformation-lab-nlp/blob/254c44c4a19fae5ffae1fb9661692aa2f390e034/data/tasks/official_agent_runs/gemma-4-e4b-it-qat-w4a16-ct_swegemma.csv) (the 20 in
its sample), [development-set](https://github.com/healthtransformationlab/health-transformation-lab-nlp/blob/4ce2170983add8aabe15ad1cf7cc303ad300bf04/data/tasks/official_agent_runs/gemma-4-e4b-it-qat-w4a16-ct_swegemma_devset.csv), [pre-registered experiment](https://github.com/healthtransformationlab/health-transformation-lab-nlp/blob/526ea08c75e063ba8d288883ccf47144ea367386/data/tasks/official_agent_runs/README.md) and [routing](https://github.com/healthtransformationlab/health-transformation-lab-nlp/blob/254c44c4a19fae5ffae1fb9661692aa2f390e034/data/tasks/screening/screen_routing.csv) tables. The Kaggle kernels run with
internet off, so they send no telemetry: each task's timing, tokens and tool calls are written into these
tables, and the evaluator's kernels keep their spans in a file that is rolled up beside them. The source repo's pipelines send theirs to Azure Application Insights
([`docs/telemetry.md`](https://github.com/healthtransformationlab/health-transformation-lab-nlp/blob/254c44c4a19fae5ffae1fb9661692aa2f390e034/docs/telemetry.md)). Every number in the paper is traced in
[`paper/sources.md`](paper/sources.md).

## Run it

```bash
pip install pypdf && python paper/check_rules.py --check   # the paper against the competition's rules
node paper/build_pdf.js                 # rebuild the paper's PDF and Figure 1 (needs Playwright and pandoc)
python docs/build_decks.py              # rebuild the deck from docs/pitch/slides/
node docs/render_slides.js              # redraw the slide images, the cover and deck.pdf (needs Playwright)
python docs/build_decks.py --check      # the deck is up to date, and each number on a slide appears in the paper or the README
```

The agent itself runs under the competition's evaluator, in a Kaggle notebook; the runner and the harness are in
the source repository ([the agent, file by file](docs/agent_walkthrough.md#running-it)).

<details>
<summary><b>What's in this repo</b></summary>

| Folder | What |
|---|---|
| `agent.yaml`, `prompts/`, `sub_agents/`, `configs/`, `eval_config.yaml` | the competition entry (`submission.zip` layout): a coder agent and a read-only analyzer, on Gemma 4 E4B for the small-model bonus; to be rebased on the dataset's `sample_submission/` |
| `skills/pipeline-doctor/` | the [pipeline-doctor](https://github.com/healthtransformationlab/pipeline-doctor) method as a skill: classify the issue from the repo's tables before reading code |
| `tasks/` | a note on the task set: 93 tasks in the competition's format, each verified with the competition's own evaluator, built from a real repo's history. The tasks themselves are [on Kaggle](https://www.kaggle.com/datasets/jcblearning/health-transformation-lab-coding-agent-tasks); the builders and run tables are in [health-transformation-lab-nlp](https://github.com/healthtransformationlab/health-transformation-lab-nlp) (`data/tasks/`) |
| `paper/` | the paper-track writeup ([`small-local-agent-redo-cloud-agent-work.md`](paper/small-local-agent-redo-cloud-agent-work.md), under 3,000 words, due November 12, 2026), the same text laid out as a paper ([`small-local-agent-redo-cloud-agent-work.pdf`](paper/small-local-agent-redo-cloud-agent-work.pdf), rebuilt with `node paper/build_pdf.js`) where each of its numbers comes from ([`sources.md`](paper/sources.md)), and how it meets each competition rule ([`rules_check.md`](paper/rules_check.md), written by `python paper/check_rules.py`, checked in CI) |
| `docs/` | what the rules, the dataset format and the starter notebook tell us; the agent, file by file ([`agent_walkthrough.md`](docs/agent_walkthrough.md)); and the pitch deck ([`pitch/`](docs/pitch/): its slides, the built deck, each slide as an image with its notes, and a PDF, made by `python docs/build_decks.py` and `node docs/render_slides.js`) |

</details>

<details>
<summary><b>The plan, and what is still to run</b></summary>

The plan is the same agent on two task sets, with and without the pipeline-doctor skill: the competition's
development set (129 tasks) and this task set (93). This task set has been run under two harnesses (above): a
local re-implementation of the competition's documented harness, and the competition's own evaluator, end to end.
The development set has been run on a seeded 40 of its tasks under that evaluator.
The comparison with and without the skill has not been run: in the evaluator's run the skill was available and the
model never called it, so this repo does not yet say whether the skill, or a well-run repo, helps. Ten more
attempts were on tasks since left out of the published set. Details and limits:
[`paper/small-local-agent-redo-cloud-agent-work.md`](paper/small-local-agent-redo-cloud-agent-work.md).

The offline switch-off test in pipeline-doctor is not evidence for the ingredients above: its rules were written
from the nine incidents it is scored on, and its "no conventions" condition blanks five data columns.

</details>

<details>
<summary><b>Where the task set comes from</b></summary>

The source repo's own history: every merged change that touched code and tests (the competition's own
mining rule). 116 candidates; 114 pass both gates; 93 are published, the ones whose reference patch the
competition's own evaluator resolves. Each candidate carries a fidelity tier for its
problem statement: A, from an
issue (49); B, from a PR description (45); C, from a commit message (22). Every one is now traced to an
issue; 67 of those issues are backfilled records that quote the original text verbatim and say so. Format:
[`docs/dataset-format.md`](docs/dataset-format.md).

</details>

<details>
<summary><b>Status and dates</b></summary>

- **Run:** the task set (built, gated, verified with the competition's evaluator, published), the harness controls, and Gemma 4 E4B on 58 tasks, 28 of them twice and 23 a third time with a larger budget. Every number
  is in `paper/sources.md` with the file it came from.
- **Run under the competition's own evaluator:** this `agent.yaml`, end to end, on a seeded sample of 20 published tasks
  (0 resolved). The analyzer sub-agent and the skill were available there; the model called the sub-agent 3 times and
  the skill never. Then a seeded 40 of the competition's development tasks (3 resolved of the 23 a Kaggle notebook can
  verify), and a pre-registered experiment on all 93 with two kinds of added context (above), whose baseline arm ran
  21 tasks.
- **Not run:** the experiment's baseline for the other 72 tasks ([issue 681](https://github.com/healthtransformationlab/health-transformation-lab-nlp/issues/681));
  the other 89 development tasks; a comparison with and without the pipeline-doctor skill.
- **Dates:** paper deadline November 12, 2026; entry deadline November 25; final submission December 2.

</details>

Ground rules: no secrets and no real data; a number is a result only when a run produced it; anything simulated or
sampled is labelled as such ([AGENTS.md](AGENTS.md)). Owner John Bowyer · Apache 2.0 licence.
