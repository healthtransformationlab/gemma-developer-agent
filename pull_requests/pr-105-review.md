# PR 105 review: refresh the ideas ledger and ADR 0003 (#104)

Closes #104. Reviewed by the author's session; no second reviewer.

## Findings

Nothing blocking.

- **Merges:** private PRs 90 and 91 and public PR 203 were already merged. Private
  PR 85 failed submission check (README out of sync with the ledger) and was
  superseded by #103; it stays closed.
- **Ledger:** exp025 stays `no_clear_move` (chunks 2–3; chunk 4 not in the trace
  tables). Stale untested rows are measured. New untested ideas carry
  addressable failed-run counts from warehouse `20e58799ac61f0da`. Steering
  names `behavior-locator`; `--next` matches.
- **ADR 0003:** a final 31B entry must finish twice; cites 58486057 (0.17) and
  58575084 (timeout on the same files). No secrets in the diff.

## Compliance

| Check | Result |
|---|---|
| Branch `docs/104-ideas-ledger-finish-twice`, `Closes #104` | ok |
| `research_ledger.py` rebuild; `--next` is `behavior-locator` | ok |
| ADR 0003 accepted; issue #104 | ok |
| Tests updated for new verdicts; full `tests` green | ok |
| No GPU / Colab / Kaggle run; no push to `claude/*` | ok |

## Checks

- `.venv/bin/python -m pytest -q tests`: 188 passed, 5 skipped.
- `.venv/bin/python analysis/research_ledger.py --next`: `behavior-locator`.

## Verdict

Ready to merge when the owner says so.
