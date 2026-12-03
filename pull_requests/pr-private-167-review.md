---
pr: 167
branch: docs/166-both-final-picks-e4b
title: "000 DOCS: both final picks are E4B entries (ADR 0005)"
author: jcbowyer
reviewed_at: 2026-11-25
reviewer: in-session checklist (decision matches the owner's answer; figures checked against their sources; tests run)
verdict: approve
---

# PR Review: both final picks are E4B entries (ADR 0005)

## Summary

Closes #166. It records the owner's 2026-11-25 choice, given in this session in answer to a direct question: select
two E4B entries as the final submissions. The plan's pick section, the ADR index and two tests follow from it.

## Checks

- **The decision is the owner's.** The owner chose "Two E4B entries" from two options, after the trade-off was put to
  them: two chances at the bonus against giving up the 31B pick.
- **The figures.**
  - The small-model standings come from the host's notebook output, `leaderboard.csv` of 2026-11-24 23:56 UTC: 1,419
    teams, 2 at 0.12, 34 at 0.10, 178 at 0.08, 396 at 0.06, and us 858th at 0.05.
  - The same config's 0.08, 0.05 and 0.06 come from `analysis/e4b_public_notebooks.csv`.
  - 31B-e8's 0.17 is ref 58486057.
- **The rule is consistent with the rules.** `docs/rulebook-notes.md` says the bonus must be one of the two selected
  submissions and that the final standings use the other half of the hidden tasks. Nothing there stops both picks
  being E4B.
- **The pick by mean.** The other half's tasks are different, so a high public draw carries little. The section says so
  and still takes the two highest public scores within the chosen candidate, which costs nothing.
- **Test change.** `test_leaderboard_plan.py` pinned the replaced rule's "highest mean"; it now pins "higher mean". The
  date and 58486057 stay pinned.
- `pytest -q tests`: 387 passed, 3 skipped.

## Findings

- Blocking: none.
- Nit: the reminders that carry the rule to December 1 and 2 are scheduled tasks outside the repo. The PR description
  says they were updated.

## Verdict

**approve**
