# PR 81 review: patch_* scorers always record zero

Closes #80. Reviewed by the author's session; no second reviewer.

## Findings

Nothing blocking.

- **Root cause:** Unity Catalog can return the root span's `outputs` as JSON text. `_root_outputs` only accepted a dict, so `patch_size_s` always saw an empty patch and recorded `0.0` for added, removed and file counts (evidence: `fastapi_14786`).
- **Fix:** parse through `_attr` (same path as #29 for attributes). `SCORER_VERSION` is `2026-11-21.1` so a later rescore can replace the zeros; this PR does not re-score or write to Databricks.
- **Regression:** `test_patch_scorers_read_root_outputs_given_as_json_text` failed first with `(0, 0, 0)`, then passed.

## Compliance

| Check | Result |
|---|---|
| Branch `fix/80-patch-scorers-zero`, `Closes #80`; issue has Problem, Done when, Contract, Read first | ok |
| Failing test before the fix | ok |
| No rescore, no Databricks write | ok |
| No push to `claude/*` | ok |

## Checks

- `pytest -q tests`: 167 passed, 5 skipped.

## Verdict

Ready to merge when the owner says so.
