# PR 103 review: record the exp025 vs e8-fix paired result (#84)

Closes #84. Reviewed by the author's session; no second reviewer. Supersedes #85.

## Findings

Nothing blocking.

- **Facts:** On chunks 2 and 3 (64 paired practice tasks), exp025 solved 15 and 31B-e8-fix
  solved 17; gained 0, lost 2 (`fastapi_9753`, `rich_3052`); exact McNemar p = 0.5; mean
  agent time 271 s against about 267. Chunk 1 dropped; chunk 4 still open. Verdict recorded
  as no gain, not adopted.
- **Ledger:** E16 matches the idea row; `clear_direction_code` is `no_clear_move`; the
  exp025 steering direction is gone; `--next` names `forced-test-before-submit`.
- **Hashes / secrets:** archive sha256 prefix and source URLs match the queued idea; no
  token or other secret is in the diff.

## Compliance

| Check | Result |
|---|---|
| Branch `docs/84-exp025-paired-result`, `Closes #84` | ok |
| Idea outcome `paired_test`, p `0.5`, `no_clear_move`; steering direction removed | ok |
| Experiment ledger E16; `research_ledger.py` rebuild | ok |
| Tests updated for the recorded verdict; full `tests` green | ok |
| No push to `claude/*` | ok |

## Checks

- `.venv/bin/python -m pytest -q tests`: 178 passed, 5 skipped.
- `.venv/bin/python analysis/research_ledger.py --next`: `forced-test-before-submit`.

## Verdict

Ready to merge when the owner says so.
