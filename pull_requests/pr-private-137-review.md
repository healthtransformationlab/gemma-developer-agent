---
pr: 137
branch: docs/136-k-lean-hard36-result
title: "000 DOCS35: record the k-lean-hard36 result in the ledger (E18)"
author: jcbowyer
reviewed_at: 2026-11-23
reviewer: in-session checklist (no reviewer subagent tool in this session; each number recomputed by the authoring agent from the saved table and both kernels' result.json)
verdict: approve
---

# PR Review: record the k-lean-hard36 result in the ledger

## Summary

Closes #136. This PR fills in ledger row E18 from saved results and saves the graded run table those results come
from. It also brings E17 up to date. Docs and data only.

Verdict: approve.

## Scope of Change

- Files changed: 4. `docs/experiments.md`; new `analysis/runs/gemma-4-31b-it-qat-w4a16-ct_swegemma_k-lean-hard36.csv`
  and `_settings.json` (the runner's output, unchanged); this review.
- No agent package, prompt, config, script or submission file.
- Commit: e8fa6e6, plus this file.

## Each number against its source

| Number in E18 | Source | Recomputed |
|---|---|---|
| 11 of 36 (lean) | `is_resolved` in the saved run table | 11 |
| 11 of 36 (31B-e8) | `analysis/compaction_batch_answer.csv`, `k-c31be8-hard36` rows | 11 of 36 rows |
| gained onav_cad22430…, lost onav_2bd6d437… | the two above, paired by `instance_id` | 1 and 1 |
| p = 1.00 | exact two-sided McNemar on 1 against 1 | 1.0 |
| mean 240.3 s, p90 421.1 s (lean); 252.8 s, 480.9 s (31B-e8) | `ended_unix − started_unix` per task, each kernel's `result.json`; p90 by nearest rank | same. The 31B-e8 pair also equals `analysis/run_hardware.csv` |
| time-cap 5 and 5; call-cap 6 and 6 | the same `result.json` files (within 2 s of 420 or 480 s; `tool_call_count` at 34 or 36) | same |
| kernel 2 h 32 min, load 378 s | `started_ts`, `finished_ts`, `load_seconds` in lean's `result.json` | 04:06:36Z to 06:38:35Z |
| 5.07 GPU hours, 43.02 left | `kaggle/gpu_quota.py` at 04:05Z (11.91 used) and 06:39Z (16.98 used) | 16.98 − 11.91 = 5.07 |
| 8.0 hours for 120 tasks | 120 × 240.3 s | 8.01 h; labelled as arithmetic, not a run |

## Rules

- Ledger rule: results come from saved results named in the source cell. The run table now lives in the repo.
- The saved files hold ids, verdicts, counts and settings. They hold no task text, no patches and no secrets: every
  match for "token" is a field name or a task id.
- Kaggle GPU rules: the run had the owner's explicit yes, and its quota was read before and after. No other Kaggle
  GPU run was started. The Kaggle fallback in E17 is written down as approved and **not started**.
- Wording: "No solve difference shown"; the hard36 timing is not presented as a leaderboard result.

## CI Status

| Check | Status |
|---|---|
| `PR review file` | this file, verdict approve |
| `Check the branch name and issue link` | `docs/136-k-lean-hard36-result`, `Closes #136` |
| Local `pytest -q tests` | 299 passed. The one failure, and the two files left out, need `openpyxl`, which this interpreter lacks; none touches the changed files |

## Findings

None blocking.
