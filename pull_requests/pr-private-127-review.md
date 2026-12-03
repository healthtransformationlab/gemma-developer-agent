---
pr: 127
branch: docs/124-find-show-eval
title: "000 DOCS26: find.py --show fails its mechanism check on recorded runs"
author: jcbowyer
reviewed_at: 2026-11-23
reviewer: in-session checklist (findings traced against the script, the CSV and the replay output by the authoring agent)
verdict: approve
---

# PR Review: find.py --show fails its mechanism check on recorded runs

Closes #124. Files: `analysis/find_show_eval.py` (new), `analysis/find_show_eval.csv` (new),
`tests/test_find_show_eval.py` (new), `docs/findings.md` (finding 21), `analysis/ideas.csv` (batched-reads),
`analysis/steering.csv`, `tests/test_research_ledger.py`, rebuilt `README.md`, `analysis/ideas.xlsx`, `analysis/ideas.html`.

| Check | Result |
|---|---|
| Tests first: the 5 pure-function tests failed (module missing) before the script existed | ok |
| The replay uses the agent's own names from its first find.py call, at each task's base commit (git archive) | ok |
| Labelled "CPU estimate from recorded runs, not a run of the change"; skipped task (httpx_3672) and the unreplayed hard36 set are stated | ok |
| The acceptance mark is ADR 0004's (1.5 reads saved a run; harm no worse than the top-3 file miss rate), written before the run | ok |
| A negative result is recorded as such: batched-reads gets verdict down; the steering direction moves to early-first-patch | ok |
| The windows variant is described as a scratch estimate, not committed | ok |
| No secrets: spans are read from a local export; credentials stay in the environment | ok |
| `python -m pytest -q tests`: 288 passed, 3 skipped | ok |

## Findings, not blocking

- Public PR 207 (`--show`, `--read`) should not go into the stack; `--read` alone is unmeasured.
- The covered-read threshold (75% of a read's lines) is a choice; at 50% the count rises only slightly, since most
  first reads land in other parts of the shown files (1.41 reads a run in a shown file, 0.21 inside the shown code).

## Verdict

Approve. Merge when CI is green.
