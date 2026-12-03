---
pr: 157
branch: docs/156-slot-plan-nov26
title: "000 DOCS: slot plan for November 26 to December 2 and the rule for the final picks"
author: jcbowyer
reviewed_at: 2026-11-25
reviewer: in-session checklist (dates, scores and the line checked against the Kaggle submissions list and the leaderboard download; tests run)
verdict: approve
---

# PR Review: slot plan for November 26 to December 2 and the rule for the final picks

## Summary

Closes #156. It plans the entries left before December 2, 23:59 UTC, and states how the two final submissions are
picked. It also records 58818327's 0.12 and E4B-all's submission as 58890353. Nothing here submits anything. The plan
holds for the owner's approval before it merges, since it decides leaderboard entries.

## Checks

- **Four safe entries.** 58752620 went in 2026-11-23T01:49Z and had a score by the 2026-11-24T07:40Z check.
  58818327 went in 2026-11-24T07:40Z and had a score by the 2026-11-25T13:39Z check. So about 30 hours each. From
  2026-11-25T13:39Z, four 30-hour entries end about 2026-12-01T20:00Z, and a fifth would end after the deadline. The
  arithmetic holds.
- **The line.** The leaderboard download of 2026-11-25T13:47:16Z has 6,704 teams. Rank 670 is at 0.20, 832 teams are at
  or above 0.20, 3,336 at or above 0.17, and ours is 0.17.
- **Rules set before scores.** Slot A's threshold, 0.07 (4 tasks), is set before E4B-all's score. Its fallback, splitting
  E4B-all with 5b first, is E4B-all's existing kill criterion in the table. Slots B to D name their idea cutoffs
  12 hours before each slot.
- **The final-pick rule** is mechanical: the highest mean over scored draws, with ties going to more draws. Today's
  31B pick follows from the table: 31B-e8 at 0.17, ahead of 0.15 and 0.15.
- **No tweak takes a slot.** The repeats add draws to final candidates (ADR 0002), and new ideas take precedence
  (AGENTS.md).
- `pytest -q tests`: 376 passed, 3 skipped.

## Revision after the owner's steer

Asked to approve the first draft, the owner answered on 2026-11-25: "Do best chance to make difference big enough to
win". The plan was revised on that steer:

- **Every slot goes to the E4B.** The small-model bonus (top 0.12) is the only prize within reach. The 31B's prizes go
  to the top (0.24), and half the field is at our 0.17 or above. The 31B takes a slot only for a new idea whose CPU
  pre-check shows 3 tasks or more.
- **Slot A's fallback** is now the best published E4B config (0.08) in place of the 5b split. The records support it:
  our own E4B changes drew 0.05, 0.03 and 0.05 (L1 to L3), and the published authors' structural changes drew 0.01 to
  0.06.
- **The E4B pick** is the highest public score. The 31B pick is still the highest mean.

The quote is pinned by the test, and `pytest -q tests` still passes: 376 passed, 3 skipped.

## Findings

- Blocking: none.
- Nit: the slot times are estimates from two scoring times. The section says the times move with the scoring.
- Nit: the small-model board figures are from 2026-11-23, since there's no download for it. They're dated as such.

## Verdict

**approve**: revised to the owner's steer of 2026-11-25, which approves the plan that gives the best chance to win.
