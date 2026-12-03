---
pr: 196
branch: docs/195-slot-a-score-slot-b-entry
title: "000 DOCS1: slot A scored 0.05; slot B is E4B-mobius-max, ref 59019104"
author: jcbowyer
reviewed_at: 2026-11-27
reviewer: in-session checklist (the Superpowers review skills are not installed in this session, so the session agent ran the rubric itself; scores and refs checked against Kaggle's submissions list)
verdict: approve
---

# PR Review: slot A scored 0.05; slot B is E4B-mobius-max, ref 59019104

## Summary

Closes #195. It records one score and one submission, and says what the next slot will read. Approve.

## Checks

- **Against the source:** Kaggle's list shows 58959264 COMPLETE at 0.05, and 59019104 PENDING, submitted at
  2026-11-27T20:55:43Z with the E4B-mobius-max description. The refreshed `leaderboard_entry.csv` matches it.
- **Slot B followed its rule:** the script submitted the zip whose sha256 starts `32953b43cf22b654`, the one E22 ran
  and PR 192 records.
- **Slot C's reading is verified, not paraphrased:** `decide()` run on a Mobius score of 0.07, 0.06, 0.03 and none
  gives Mobius draw 2, then E4B-all draw 2 three times. The tie behaviour (first listed package) is stated as the
  script's, not as a rule anyone chose.
- **No overclaiming:** 0.05 is one task under 0.06, and the row names the other draws of the same files.
- **Full suite:** 549 passed, 9 skipped.

## Nits (not blocking)

- The tie between E4B-all and a Mobius 0.06 goes to E4B-all only because of package order. If that matters to the
  owner, it is a rule to decide explicitly before slot C, not something to change silently.

## Verdict

approve
