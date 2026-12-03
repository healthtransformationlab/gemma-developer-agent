# PR 2 (private repository) review: 31B-public was submitted as ref 58448837 (#1)

Reviewed by the author session against `AGENTS.md`, `.conventions/AGENTS-common.md` and the submission rules
(`docs/rulebook-notes.md`).

**Which PR 2.** This is pull request 2 of `healthtransformationlab/gemma-developer-agent-private`, whose issues and pull
requests are numbered from 1 (the repository was created on November 16, 2026). `pr-2-review.md` beside this file is
the review of the public repository's PR 2 (the licence) and is a record, so it is left as written and this review
takes another name. The issue is #1 of the private repository; `#126`, `#174` and the other numbers in the plan and
its tests are the public repository's.

| Check | Result |
|---|---|
| Branch `docs/1-31b-public-submitted`, `Closes #1`, issue with its four parts before the first commit | ok |
| Test first: the two changed tests failed on main's plan (2 failed, 16 passed), then `python -m pytest -q tests` gave 101 passed, 1 skipped (`google.adk` is not installed here) | ok |
| The diff of `docs/leaderboard-plan.md` is two cells of one row: Ref empty to `58448837`, last cell `queued` to `submitted 2026-11-17 00:05 UTC, pending` (word diff: one addition, one replacement) | ok |
| No row ends in `queued`; the prose that says 31B-public "goes next" is left, as the record of the decision | ok |
| No number presented as a result that isn't one: the entry is pending and the row says so; no score is written | ok |
| The pending text follows the form the 31B-d2-5m row used (`submitted 2026-11-16 00:08 UTC, pending`) | ok |
| `python docs/build_decks.py --check`, which a change under `docs/` starts in CI: `decks up to date: pitch` | ok |
| The ref and the time are checked at the source | **not done**: see the first finding |
| Secrets, data, claims | none |

## Findings

None blocking.

- **Risk, accepted: the ref and the time are not read from Kaggle here.** Ref 58448837 and 00:05 UTC on November 17 are
  as given by the session that made the submission. This session's task was this repository only, and it did not read
  Kaggle's submission list. The session that records the score should check the ref against the list when it does.
- **Open, for the owner: how this repository's reviews are named.** Every review file from `pr-2-review.md` to
  `pr-175-review.md` is the public repository's, and the private repository's pull requests will take the same numbers
  again. This file is named `pr-private-2-review.md` so that no record is overwritten; that is a stopgap, not a rule.
  A rule (a prefix, a folder, or moving the public records aside) is a decision and belongs in an ADR.
- **Open, not ours here: the public repository's plan.** Its `main` is at the same commit as this repository's was
  (`7252868`), so its plan still reads `queued` for 31B-public. This PR was told to touch one repository; a session that
  reads the order from the public page would still see the entry as queued. Kaggle refuses a second submission while one
  is pending, which limits the harm until the score arrives.
- **Nit, left as is.** The last-cell check accepts a score of the form `**0.NN**` only, the form every scored row uses.
  `test_31b_b_takes_the_second_slot_and_the_5_minute_31b_is_held` keeps its name though its first line now checks that
  nothing is queued.

## Verdict

Approve. It starts no GPU run, changes no setting and publishes nothing outside this repository. Merging it makes this
repository's plan say what happened, so a session reading it does not queue 31B-public again. Merge when the checks are
green.
