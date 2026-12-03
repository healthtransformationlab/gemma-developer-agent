---
pr: 135
branch: docs/134-lean-runs-ledger
title: "000 DOCS34: ledger rows for the 31B-lean runs (Colab our 25 and practice; Kaggle 4xL4 hard36)"
author: jcbowyer
reviewed_at: 2026-11-23
reviewer: in-session checklist (no reviewer subagent tool in this session; each claim checked by the authoring agent against the build logs, the uploaded batch files and the Kaggle kernel status)
verdict: approve
---

# PR Review: ledger rows for the 31B-lean runs

## Summary

Closes #134. Docs only. The PR adds two rows to `docs/experiments.md` for the 31B-lean package (PR 133, commit
22e9d73, zip sha256 `8aa6ec51…`):

- **E17 (Colab A100, queued):** `lean-nlp25` and `devset-lean-c1..c4`. They pair with `e8fix-nlp25` and
  `devset-c31be8fix-c1..c4`.
- **E18 (Kaggle 4xL4, running):** `k-lean-hard36`. It pairs with `k-c31be8-hard36`.

It also adds a line defining 31B-lean and updates "Where runs stand". No result is filled in, as the ledger's rule
requires.

Verdict: approve.

## Scope of Change

- Files changed: 2 (`docs/experiments.md`, this review).
- Areas touched: docs only. No agent package, prompt, config, analysis script or submission file.
- Commits: 4f138d3 (the rows before the Kaggle run started), then the E18 update with its kernel, start time and
  quota, together with this file.

## Checks against the rows' claims

| Claim | Checked against | Result |
|---|---|---|
| Same 25 tasks and order as `e8fix-nlp25` | `official_batch.json` of `jcblearning/htlnlp-official-lean-nlp25` against `-e8fix-nlp25` | same order, seed 20261110, deadline 250, telemetry on |
| Same 129 practice tasks, chunks, order and seed as `devset-c31be8fix-c1..c4` | `official_batch.json` of each `devset-lean-c<n>` against `devset-c31be8fix-c<n>` | all four the same; deadline 300, telemetry on |
| The packed agent is 31B-lean | each bundle's `submission/` against the unzipped `submission.zip` (sha256 `8aa6ec51…`) | identical, all six bundles |
| `lean-nlp25` is next on A100 | `kaggle/colab_status.py --branch data/849-028-colab-public-bundle --gpu A100` after queue commit 0b0cfa83 | "next on A100: lean-nlp25" |
| hard36 tasks are the ones `k-c31be8-hard36` ran | `jcblearning/htlnlp-hard36-graded` against that run's sealed bundle, unsealed | 36 of 36 identical (task row and snapshot); no graphs or embeddings in either |
| hard36 order and settings | `official_batch.json` of `k-lean-hard36` against `k-c31be8-hard36` | same order, seed 20261110, deadline 360 |
| Kernel running; quota before | `kaggle kernels status`; `kaggle/gpu_quota.py` at 04:05:15Z | RUNNING at 04:06:40Z; 48.09 of 60.00 hours left |

## Rules

- Ledger rule ("a new run gets its row before it is queued"): the rows were pushed and the PR opened before the
  Kaggle kernel was pushed. The Colab queue commit went in a few minutes before the rows did. That is a small
  ordering slip, and it is recorded here.
- Kaggle GPU rules (AGENTS.md): the owner gave an explicit yes for this one run in session on 2026-11-23. No other
  Kaggle GPU kernel of the account was running (checked over the 25 most recently run). The quota was read before
  the run, and the after reading is left for when it ends.
- No secrets, keys or real data. The keyed kernel files were deleted after upload by the runner itself. The old
  run's key, used once to unseal and compare, was read in memory and its file deleted.

## CI Status

| Check | Status |
|---|---|
| `PR review file` | this file, verdict approve |
| `Check the branch name and issue link` | branch `docs/134-lean-runs-ledger`, `Closes #134` |
| GitHub checks on the head commit | read before merge |

## Findings

None blocking. The results of E17 and E18 are filled in from the saved results once the runs finish, in a later PR.
