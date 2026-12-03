---
pr: 175
branch: feat/172-e4b-vote-diverse
title: "000 US: E4B-vote-diverse, three different small-model setups and a vote; same 4 tasks, no slot"
author: jcbowyer
reviewed_at: 2026-11-26
reviewer: in-session checklist (the Superpowers review skills are not installed in this session, so the session agent ran the rubric itself; figures traced to the run's files and the CPU grades)
verdict: approve
---

# PR Review: E4B-vote-diverse, three different small-model setups and a vote

## Summary

Closes #172. It adds E4B-vote-diverse and the result of its Kaggle run:
- the run solved 4 of 23, the stable core;
- graded on CPU, a perfect pick of its attempts solves the same 4;
- it took 306 s a task, over the 280 s mark set before the run.

The PR records that the idea takes no slot. It also adds the CPU check that motivated it, and notes that the check's gain didn't hold on Kaggle. Nothing here submits or starts a run. Approve.

## Checks

- **Results name their run:**
  - 4 of 23, 21 of 23 votes, 306 s, and 9/6/8 tasks with three/two/one attempts come from `devset-e4b-vote-diverse-k` (per task in `analysis/e4b_vote_diverse_k_run.csv`; `tests/test_e4b_vote_diverse_k_run.py` checks them);
  - the per-attempt grades come from `verify_task` on CPU, which gives the run's own verdict on all 23 submitted patches;
  - the CPU check's 4.00 / 5.10 / 5.35 / 5.90 are labelled CPU only, from recorded results.
- **A miscount caught before commit:** the first draft said 7 and 9 tasks got three and one attempts. The table says 9 and 8, and the finding and the test use the table's numbers.
- **GPU:** one Kaggle run on the owner's explicit yes in this session. The quota was read before (20.0 used) and after (24.6), and the cost is in the finding and the PR.
- **Competition rules:** YAML, md, py, json and safetensors only; no symlinks; 3.5 MB; one base model, with a per-agent adapter as E4B-all already used; the compiler accepts the built zip.
- **Secrets:** none.

## Findings

- 🔵 **The CPU check's gain came from six runs with six setups on 23 tasks, and it didn't hold on Kaggle.** The finding gives the likely reasons: the attempts ran longer inside the package, so fewer of them happened, and the solved set is the same stable core. That is fair, and it closes the voting line of ideas for this competition.

## Verdict

approve
