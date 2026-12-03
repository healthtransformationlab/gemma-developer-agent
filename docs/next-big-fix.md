# Next experiment: route issues that read as big fixes to a plan-every-place-then-edit path

Moved here on 2026-11-23 from the branch of PR #36 (`docs/35-experiment-ledger`), unchanged, when that PR was closed as superseded (#144). Its counts are from November 17.

Status: **proposed, for the owner's review** (issue 35). Nothing here has run on a GPU. Ledger row: E-next in
[experiments.md](experiments.md).

Update 2026-11-23: **stopped.** The CPU pre-check below ran (#146, [findings.md](findings.md), finding 25) and failed
all three of its marks: the switch flags 7 of 48 big practice fixes; `find.py` lists a missed file for 19 of 42
partial-fix runs; 13 of 44 of those runs had 4 calls and 60 seconds left. The rest of this page is the proposal as it
stood.

## Why big fixes

Big fixes (16 or more added lines in the reference patch) are where an entry can still gain. On the 76 passable
practice tasks, runs of both 31B agents solved small fixes with a fuller issue 48 of 58 times and big fixes 4 of 46
([findings.md](findings.md), finding 3). The hidden set has big fixes too; it probably has no unpassable or thin-issue
tasks (finding 10). No change tried so far was aimed at them: every one treated all tasks the same.

## What failing big-fix runs do (CPU, recorded runs)

Practice tasks with a reference patch of 16 or more added lines, each run's final patch against the reference's files.
Runs: 31B-e at 8 minutes (`devset-c31be8-c1` to `-c4`) and the public bundle (`devset-cpub-c1` to `-c4`), Kaggle
results datasets `jcblearning/htlnlp-colab-official-<label>`, kernel verdicts.

| How the run ended | 31B-e8 | Public bundle |
|---|---|---|
| Solved | 2 | 3 |
| **Changed some, not all, of the files the reference changes** | **20** | **20** |
| Changed all the reference's files, still failed | 12 | 13 |
| Changed only other files | 5 | 6 |
| No patch | 9 | 6 |

In 31 (31B-e8) and 30 (public bundle) of these runs the reference changes more than one file. **The largest group of
failures is a partial fix**: the agent fixed one place and submitted. That is the failure a plan of every place
targets. It does not help the "all files, still wrong" group (understanding) or the "no patch" group (time).

## The change

One agent, one switch, decided once at the start from the issue text:

- **Reads as a big fix** (the issue asks for several things, names several places or a new public name; the
  `dim_task_judged` scope field predicted a big fix with AUC 0.88, finding 9): before the first edit, the agent writes
  a short list of every file and function that must change (from `find.py` and the issue), then edits them in order
  and checks the list off before `submit_patch`. The call budget it already has (36) is spent on more edits, not on
  more reading.
- **Otherwise**: today's 31B-e8 path, unchanged.

The switch must work from the issue alone. On the hidden tasks there is no reference patch and no judged field, so
the agent decides from the issue text with a few plain cues, or a one-line self-assessment as its first message. The
judged field is only used to check the switch offline.

## How to build it inside the rules: ReWOO, LLMCompiler, Plan-and-Execute

The owner suggested these three patterns (November 17). What each would mean here, under the competition's rules
([rulebook-notes.md](rulebook-notes.md): declarative YAML only, no Python entrypoint, one base model for every agent;
`SequentialAgent`, `ParallelAgent` and `LoopAgent` are allowed; skills may ship `.py` scripts that `run_skill_script`
or `run_command` runs in the task's sandbox):

- **ReWOO (plan once, then execute without re-reasoning).** A Python loop in the submission that applies a plan
  without calling the model is not allowed. The allowed form: the agent's first message on a big fix is a JSON plan
  (every file, function and the change), and **one skill script applies all of it in one call**. `edit.py` already
  applies several SEARCH/REPLACE blocks to one file per call. Extending it to take a plan across files makes "edit
  every place" one call instead of one per place, which saves budget for checking. This is the strongest fit and
  the first variant to build.
- **Plan-and-Execute.** It can be done declaratively: a `SequentialAgent` of a planner sub-agent (writes the list)
  and the existing agent as executor (reads the list as its task), both on the same Gemma model. It costs extra
  model calls for the planner, so it is the second variant.
- **LLMCompiler (independent edits in parallel).** A `ParallelAgent` can run sub-agents side by side, but they share
  one checkout and one vLLM server. Parallel edits to one repository risk conflicting writes, and the server's
  throughput, not the agent's turn order, bounds the 8 minutes. Not first.

So the first variant is: a big-fix cue, a JSON plan as the first message, and a multi-file `edit.py --plan` that
applies it in one call. The rest of the run is today's 31B-e8 path.

## The CPU pre-check, before any GPU run

1. **Does the switch fire on the right tasks?** Apply the cues to the 129 practice problem statements and to our 93
   tasks; report how many big fixes it catches and how many small ones it sends down the slow path (precision and
   recall against the reference's size). Worth going on only if it catches most big fixes and sends few small ones.
2. **Would a list have named the missing places?** For the 40 partial-fix runs above, check whether `find.py` on the
   issue's names ranks the reference files it missed in its top five. If it rarely does, a plan built from it cannot
   help, and the idea stops here.
3. **Does the budget allow it?** From the same runs, the calls and seconds left when the partial patch was submitted.
   A run that submitted with calls to spare had room for the missed edit.

## What would justify a GPU run

All three pre-checks pass. Then one paired pass on the owner's Colab, on the practice tasks the switch sends to the
big-fix path plus 20 it does not (to show no harm), against the recorded 31B-e8 runs on the same tasks. A gain shows
as partial fixes turning into full ones; the solve count on 30 to 40 tasks will be noisy, so the number of reference
files changed is read too. It goes to a leaderboard slot only on the owner's yes.

## What it is not

Not a forced test step, not more time, not a longer prompt for every task: those were ruled out (finding 4, the
"rules out" line in findings.md). The 31B's budget is 36 calls and 8 minutes, not the public bundle's 28 calls.
