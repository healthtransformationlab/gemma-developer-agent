---
pr: 171
branch: feat/170-e4b-vote-full
title: "000 US: E4B-vote-full, three full E4B-pub attempts and a vote; cut at 8 tasks, no slot"
author: jcbowyer
reviewed_at: 2026-11-26
reviewer: in-session checklist (the Superpowers review skills are not installed in this session, so the session agent ran the rubric itself; figures traced to the run's files and the CPU grades)
verdict: approve
---

# PR Review: E4B-vote-full, three full E4B-pub attempts and a vote

## Summary

Closes #170. It adds E4B-vote-full, three of E4B-pub's own attempts per task with the budget to fit them, and the
result of its Kaggle run. Kaggle cut the run at 8 of 23 tasks (the runner's 45-minute kernel limit, fixed in
health-transformation-lab-nlp PR 976). On those 8, the vote ran in 6, missing the 90% mark set before the run, and
picked the wrong attempt on the one task where a perfect pick would have gained. The PR records that the idea takes no
slot. Nothing here submits or starts a run. Approve.

## Scope of Change

- **`agents/e4b_vote_full/`:** `build.py` and the package. It is a copy of E4B-vote with:
  - E4B-pub's prompt and sampling for each attempt;
  - a thinking-0 control config;
  - 100 calls, 9 minutes and 300 turns a task;
  - cutoffs of 170 and 330 s.
- **`analysis/e4b_vote_full_k_run.csv`.** The 8 finished tasks, with each attempt and the vote's pick graded on CPU.
- **Records.** Finding 28's second addendum, the ideas row `e4b-vote-full` and its renders, and
  `docs/leaderboard-plan.md`.
- **Tests.** `tests/test_e4b_vote_full.py`, `tests/test_e4b_vote_full_k_run.py`, `tests/test_research_ledger.py`.

## CI Status

`conventions`, `check` and `review-file` run on the head commit; the merge waits for them.

## Secrets, Results and Claims Scan

- **Secrets:** none.
- **Results:** every figure names its run.
  - 2 of 8 solved, 6 of 8 votes and 261 s come from `devset-e4b-vote-full-k`, whose table is committed in
    health-transformation-lab-nlp `data/tasks/official_agent_runs/`.
  - The per-attempt grades come from `verify_task` on CPU, which reproduces the run's verdict on all 8 submitted
    patches.
  - The cut is stated wherever the 8 is quoted: 15 tasks were not reached, and no resolve rate is claimed for the 23.
- **Organization claims:** none.

## Strengths

- The decision reads the marks set before the run, and says plainly that one mark (time) was met and another
  (vote run) missed.
- It stops spending once the outcome was settled. The remaining 15 tasks would have cost about 2.3 GPU hours to
  confirm a missed mark.
- It names the one real signal, that full attempts differ, and the open question it leaves (picking among
  attempts that disagree), without overclaiming from 8 tasks.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- 8 tasks are a small sample for "a perfect pick solves 3 against 2", and the finding says so by naming the one task.
- An attempt has no time cap of its own: attempt 2 can run until the task's 9 minutes end. That is what stopped the
  vote in 2 tasks. A future version would need a per-attempt stop, which declarative YAML can't give the solver
  directly.

## Repo-Rule Compliance

| Rule | Result |
|---|---|
| No secrets | Pass |
| No fabricated results | Pass: each figure names its run; the cut is stated |
| No organization claims without citation | Pass |
| Test first | Pass: the package and the quoted numbers each have tests |
| Competition rules win | Pass: YAML, md and py only; no symlinks; one model; budgets within the defaults (100 calls, 60 minutes); the compiler accepts the built zip |
| GPU / paid compute | Pass: one Kaggle run on the owner's explicit yes in this session (2026-11-26), quota read before (18.49 used) and after (20.00) |
| Ideas ledger | Pass: the row has the change, the target and the result |
| Cross-set cells | Pass: the 8-task cells say 8, never 23 |
| Spec for big changes | Not required: an agent package and its measurement |
| Commits | Pass |
| Configuration | No settings change in this repository |
| Secrets register | No credential made or used |

## Test Coverage

`python -m pytest -q tests`: 409 passed, 5 skipped (system Python, as CI). In the competition's evaluator
environment, the package tests pass including the compile (18 passed with E4B-vote's).

## Verdict

Approve. Merge when CI is green.
