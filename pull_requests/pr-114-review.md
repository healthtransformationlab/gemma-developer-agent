# PR 114 review: per-set idea results and run hardware (#114)

| Check | Result |
|---|---|
| Branch `docs/114-idea-set-hardware`, `Closes #114`, issue with Done when first | ok |
| Test first: `tests/test_run_hardware.py` failed (no module), then passed (9 tests) | ok |
| `analysis/run_hardware.csv` one row per label; hardware never guessed (`unknown` when no evidence) | ok |
| `ideas.csv` set columns + `is_consistent_code` for the listed pairs | ok |
| Hard36 A100 vs 4xL4: both 11/36; Kaggle slower; finding 19 says use 4xL4 seconds for time limits | ok |
| Patchsmith exp025-c2/-c3/-c4 present in UC (c2 deduped to 32 tasks) | ok |
| No GPU / Colab / Kaggle eval; no submission | ok |
| Secrets, real data | none |

## Findings

- Minor: many Colab practice labels stay `unknown` in UC (no nvidia tag); only labels with log evidence or
  conventions are coded.
- Minor: exp025-c1 unfinished (2 tasks) is not loaded; Patchsmith practice cell uses c2–c4 (96 tasks).

## Verdict

Nothing blocking. Merge when CI is green.
