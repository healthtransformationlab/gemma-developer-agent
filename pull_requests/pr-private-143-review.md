---
pr: 143
branch: docs/142-lean-nlp25-result
title: "000 DOCS38: record 31B-lean on our 25 (lean-nlp25) in E17"
author: jcbowyer
reviewed_at: 2026-11-23
reviewer: in-session checklist (each number recomputed by the authoring agent from the saved table and one Unity Catalog query)
verdict: approve
---

# PR Review: record 31B-lean on our 25 (lean-nlp25) in E17

## Summary

Closes #142. It saves the graded `lean-nlp25` table and settings and fills E17's result for our 25 tasks: 31B-lean
15 of 25 against 31B-e8-fix's 14 of 25, 1 gained and 0 lost (p = 1.00). The practice chunks are still pending.

## Numbers checked

- `analysis/runs/..._lean-nlp25.csv`: 25 rows, 15 with `is_resolved` True; mean `agent_seconds` 226.2; 2 rows at or
  above 419 s (the 7-minute cap); `gpu_name` is NVIDIA RTX PRO 6000 Blackwell Server Edition on every row.
- `e8fix-nlp25` from `coding_agent_trace_metadata` (`tags['run_label']`, `tags['is_resolved']`): 25 traces, 14
  resolved. Paired with lean: lean gained `htlnlp_pr37` and lost none. Exact McNemar on 1 discordant pair gives
  p = 1.00.
- `e8fix-nlp25`'s 261 s mean and missing GPU come from `analysis/run_scoreboard.csv`.

## Findings

- Blocking: none.
- The two runs are on different GPUs, so the entry gives no time comparison; it says so.
- The saved files hold ids, verdicts, counts and the runner's settings (model limits, no credentials); there's no task
  text.

## Checks

- `pytest tests`: 324 passed, 3 skipped.

## Verdict

**approve**
