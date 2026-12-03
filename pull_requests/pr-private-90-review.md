# PR 90 review: record c32t6 pending and the two runtime timeouts

Closes #86. Reviewed by the author's session; no second reviewer. Named `pr-private-90`
because `pr-90-review.md` is the public repository's PR 90 (README / slide 6 size-of-fixes).

## Findings

Nothing blocking.

- **Facts:** Kaggle refs 58575084 and 58622854 both ended with "Your submission notebook
  exceeded the allowed runtime"; 58685342 is 31B-e8-fix with `max_tool_calls` 32 and
  `max_time_minutes` 6.0, submitted 2026-11-21T20:11Z. The plan now names all three.
- **Hashes:** the e8-fix package prefix `e532e35a…` and submission sha256 `6f7ff699…`
  match the owner's message; no token or other secret is in the diff.
- **Queue:** one pending entry (c32t6); the queued-order test still expects an empty
  `queued` list.

## Compliance

| Check | Result |
|---|---|
| Branch `docs/86-c32t6-timeouts`, `Closes #86`; issue has Problem, Done when, Contract, Read first | ok |
| Three new entry ids only: `31B-e8-r2`, `31B-e8-50calls`, `31B-e8-fix-c32t6` | ok |
| Tests cover both timeouts and the pending row | ok |
| No push to `claude/*` | ok |

## Checks

- `.venv/bin/pytest -q tests/test_leaderboard_plan.py`: 25 passed.

## Verdict

Ready to merge when the owner says so.
