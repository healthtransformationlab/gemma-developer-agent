# PR 107 review: find.py behavior fallback (#106)

Closes #106. Reviewed by the author's session; no second reviewer.

## Findings

Nothing blocking.

- **Pass mark:** 18 of 50 top-10 misses move into the top 5; 3 regressions on
  today's hits; mean +1.87 s a call (`analysis/find_ranks_behavior.csv`).
- **Method:** literals and stemmed behavior words only; no reference-patch-tuned
  lists. Miss list in `analysis/find_top10_misses.csv` (35 of 50 with ≤2 ids).
- **Scope:** CPU only; no GPU / Colab / Kaggle. Public twin is PR 205 (#204).

## Compliance

| Check | Result |
|---|---|
| Branch `feat/106-find-behavior-fallback`, `Closes #106` | ok |
| Tests first; 26 find tests green | ok |
| Finding labelled "CPU estimate on practice tasks" | ok |
| No secrets; no push to `claude/*` | ok |

## Checks

- `.venv/bin/python -m pytest -q tests/test_find.py tests/test_find_behavior.py`: 26 passed.
- `analysis/find_behavior_eval.py`: PASS.

## Verdict

Ready to merge when the owner says so.
