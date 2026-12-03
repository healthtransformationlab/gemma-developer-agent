---
pr: 50
branch: chore/47-trace-counts-31b
title: "000 CHORE: add trace_counts_31b analysis tables and script"
author: jcbowyer
reviewed_at: 2026-11-23
reviewer: original review (2026-11-19) plus an in-session check (2026-11-23)
verdict: approve-with-nits
---

# PR 50 review: trace_counts_31b analysis tables

Closes #47. Reviewed against `.conventions/AGENTS-common.md` and `AGENTS.md`.

- **Change:** adds `analysis/trace_counts_31b.py`, `.csv`, and `.md` only.
- **Test first:** script parses; tables are the script's documented output, not a new agent run.
- **Submission:** no `agent.yaml` / prompts / skills / configs change.
- **Model:** not run with the model; analysis artifact only.
- **Rules:** no GPU, no submission, no Colab queue. Draft until the owner merges.

Nothing blocking for a draft.

## Update 2026-11-23: checked and brought up to date with main

The owner approved landing this PR (session of 2026-11-23). `main` was merged in without conflicts; history was not
rewritten.

- The summary page agrees with its own CSV for both runs: c31be8 129 task-runs, 31 solved, 19 with no patch, endings
  55 / 7 / 67; m31be 129, 32 solved, 31 with no patch, endings 35 / 44 / 50; compaction buckets as listed.
- `analysis/trace_counts_31b.py` parses; `pytest -q tests` on the merged branch: 334 passed, 3 skipped.
- Nit: the script has no test of its own, and its tables can't be regenerated here (they need the downloaded Colab run
  folders). They are counts from recorded runs, labelled as such, and "solved" is each run's own verifier, which the
  script's docstring says.
