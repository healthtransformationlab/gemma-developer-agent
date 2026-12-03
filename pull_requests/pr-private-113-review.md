---
pr: 113
branch: docs/112-ideas-cpu-untested-locator
title: "000 DOCS30: fix ideas.csv so CPU estimates are untested and --next names behavior-locator"
author: jcbowyer
reviewed_at: 2026-11-23
reviewer: original review by the author's session (2026-11-22) plus an in-session merge check (2026-11-23)
verdict: approve-with-nits
---

# PR 113 review: CPU estimates untested; --next names behavior-locator

Closes #112. Reviewed by the author's session; no second reviewer.

## Findings

Nothing blocking.

- **CPU estimates:** `shorter-tool-output`, `restart-after-first-edit`, `by-name-edit`,
  and `batched-reads` are `outcome_kind_code=none` with empty `clear_direction_code`;
  numbers stay in `evidence_text`. `batched-reads` priority is 91.
- **Insignificant pairs:** `show-existing-tests` (9 vs 7, p = 0.69) and `nlp25-small-fixes`
  (12 vs 12, `c31be-nlp25` against `cpub-nlp25`) are `no_clear_move`.
- **Steering:** `analysis/steering.csv` points at `behavior-locator`; `--next` names it and
  waits for an explicit GPU yes.
- **Parked:** six low-value rows carry `parked: low value before Dec 2` with cleared
  priority. Analyzer zero-use on the 294-run set stays on `single-agent`.

## Compliance

| Check | Result |
|---|---|
| Branch `docs/112-ideas-cpu-untested-locator`, `Closes #112` | ok |
| `EXPECTED` verdicts match the pool | ok |
| No secrets; no GPU / Colab / Kaggle submit | ok |

## Checks

- `.venv/bin/pytest -q tests/test_research_ledger.py`: 15 passed.
- `python analysis/research_ledger.py --next` → behavior-locator.
- Counts after rebuild: helped 3, no difference 25, didn't help 8, untested 22.

## Verdict

Ready to merge when the owner says so.

## Update 2026-11-23: brought up to date with main; steering change dropped

The owner approved landing this PR (session of 2026-11-23). `main` was merged in; history was not rewritten. The file
is renamed to `pr-private-113-review.md`, as the review-file check and `pull_requests/README.md` require.

- **Conflicts:** `main` has changed `analysis/ideas.csv` many times since (63 rows now, five new per-set columns). So
  `main`'s files were taken, and this PR's row corrections were re-applied field by field to `main`'s table, only
  where `main` hadn't changed the same field since this PR's base. That re-applied 19 rows. Two rows `main` had
  updated itself, `show-existing-tests` and `batched-reads`, keep `main`'s newer text.
- **Steering dropped:** `analysis/steering.csv` is `main`'s. `--next` names `lean-context-bundle`, the 2026-11-24
  entry, not behavior-locator; the PR's title describes the steering it no longer carries.
- **Verdicts that change** (EXPECTED in `tests/test_research_ledger.py` updated to match): `nlp25-small-fixes` up to
  no_clear_move; `shorter-tool-output`, `behavior-locator` up to untested; `restart-after-first-edit`, `by-name-edit`
  no_clear_move to untested; `compaction-threshold` no_clear_move to down.
- `python analysis/research_ledger.py` regenerated the README section, `analysis/ideas.xlsx` and
  `analysis/ideas.html` from the table. `pytest -q tests`: 334 passed, 3 skipped.
- **Nit:** `compaction-threshold` as `down` reads oddly for a setting the harness fixes; it is this PR's call, kept as
  written. `behavior-locator` passed its CPU pass mark (finding 16) but has no run of the change, which is why it reads
  untested.
