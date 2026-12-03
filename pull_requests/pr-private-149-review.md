---
pr: 149
branch: docs/148-lean-practice-result
title: "000 DOCS41: record 31B-lean on practice (devset-lean-c1..c4) in E17"
author: jcbowyer
reviewed_at: 2026-11-23
reviewer: in-session checklist (each number recomputed by the authoring agent from the saved tables and one Unity Catalog query)
verdict: approve
---

# PR Review: record 31B-lean on practice (devset-lean-c1..c4) in E17

## Summary

Closes #148. The PR saves the four graded practice tables and their settings and fills E17's practice result. 31B-lean
solved 32 of 129 practice tasks against 31B-e8-fix's 36 (2 gained, 6 lost, p = 0.29), with the same counts on the 76
passable tasks. Together with our 25 that's 47 against 50 over 154 tasks (3 gained, 6 lost, p = 0.51). The status cell
now says all five runs finished.

## Numbers checked

- `analysis/runs/..._devset-lean-c{1..4}.csv`: 33, 32, 32 and 32 rows, with 9, 9, 8 and 6 `is_resolved` True. The ids
  and order match `RUN_k_lean_c1..c4`, which are `devset-c31be8fix-c1..c4`'s ids. Every row's `gpu_name` is NVIDIA RTX
  PRO 6000 Blackwell Server Edition. The mean `agent_seconds` is 207.5, and 7 rows are at or above 420 s.
- `devset-c31be8fix-c1..c4` from `coding_agent_trace_metadata` (`tags['run_label']`, `tags['instance_id']`,
  `tags['is_resolved']`): 33, 32, 32 and 32 traces with 11, 10, 7 and 8 resolved. Every lean task has a baseline row.
  Paired, the chunks give (gained, lost) of (0, 2), (0, 1), (2, 1) and (0, 2). The exact two-sided McNemar p values
  are 0.50, 1.00, 1.00 and 0.50, and 0.29 for the total of (2, 6).
- The 76 passable tasks are the 74 whose reference passes in `devset_controls.csv` plus requests_7309 and
  requests_7315: rich 42, fastapi 31 and requests 3, as finding 2 gives. Neither run solved any of the other 53.
- Combined with our 25 (gained 1, lost 0, from #142/#143), the totals are 47 against 50 with (3, 6), and p = 0.51.
- The baseline's GPU comes from each `jcblearning/htlnlp-colab-official-devset-c31be8fix-cN` `working/result.json`
  (`gpus_seen`): NVIDIA A100-SXM4-40GB. That differs from lean's, so the PR compares no times.
- The cross-reference to E10 checks out against E10's row: it gained fastapi_14873, rich_3506, rich_3052, rich_3480,
  rich_3676 and rich_3718, and lost fastapi_14419. Five of the 8 tasks that changed here are among those.

## Findings

- Blocking: none.
- `analysis/run_scoreboard.csv` still says "GPU not recorded" for `devset-c31be8fix-c1..c4`, though their
  `result.json` names an A100-SXM4-40GB. That's outside this PR's scope; the ledger names the GPU.
- The saved files hold ids, verdicts, counts, the runner's settings and short harness error lines (a timeout, a
  context-window error). They contain no task text and no credentials, and a scan found no secret shapes.

## Checks

- `pytest -q tests`: 351 passed, 3 skipped.
- Unity Catalog: `devset-lean-c1..c4` have 33, 32, 32 and 32 traces, with as many distinct `trace_key`s and instance
  ids, and every trace has spans.

## Verdict

**approve**
