# PR 91 review: experiment ledger with c32t6 and the two timeouts

Closes #87. Reviewed by the author's session; no second reviewer.

## Findings

Nothing blocking.

- **Scope:** new `docs/experiments.md` only. Body is the #35 draft with L9–L11
  added for refs 58575084, 58622854 (both timed out) and 58685342 (pending).
- **Sources:** every new status cites the Kaggle submissions list / leaderboard
  plan; no chat-only numbers.
- **Out of scope (as in the issue):** `docs/next-big-fix.md` and README links
  stay for #35 / PR 36.

## Compliance

| Check | Result |
|---|---|
| Branch `docs/87-experiments-c32t6`, `Closes #87` | ok |
| L11 names zip `e532e35a…`, submission sha256 `6f7ff699…`, 32 calls / 6.0 minutes | ok |
| No secrets | ok |

## Checks

- Manual: the three refs and both timeout / pending statuses are in the file.

## Verdict

Ready to merge when the owner says so.
