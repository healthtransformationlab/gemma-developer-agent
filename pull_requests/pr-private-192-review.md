---
pr: 192
branch: feat/183-e4b-mobius-max
title: "000 US: E4B-mobius-max, the Mobius study's max scaffold on the competition E4B, for slot B"
author: jcbowyer
reviewed_at: 2026-11-27
reviewer: in-session checklist (the Superpowers review skills are not installed in this session, so the session agent ran the rubric itself; both run tables read row by row, the output-cap change checked against the 298 recorded calls)
verdict: approve
---

# PR Review: E4B-mobius-max for slot B

## Summary

Closes #183. It adds the package, two Kaggle safety runs and the records of slot B. The first run failed its error
mark. The fix is one number with a measured reason, and the second run passed both marks on the exact files to be
submitted. Approve.

## Checks

- **The marks were set before either run** (#183's Done when), and the PR reports the failure as a failure (E21). The
  fix is not a re-reading of the mark: it removes the cause (an output cap that left half the context), and the changed
  package was run again under the same marks (E22).
- **The fix is grounded in the traces:**
  - the largest answer was 5,124 tokens, so 8192 never cuts one;
  - the largest prompt was 15,710, so 24,576 leaves room;
  - `test_the_output_cap_leaves_room_for_every_recorded_prompt_and_answer` keeps both facts;
  - E22's settings file shows `generation_used.max_output_tokens: 8192`.
- **Faithfulness is stated:** `NOTICE.md` names the one change from the study, and the licence (Apache-2.0) allows it
  with attribution.
- **No overclaiming:** 6 of 23 is reported with E21's 4 and the p = 1.0 note from ADR 0007, and the ideas row is "no
  clear move" until the leaderboard reads it.
- **Compute is recorded:** both runs carry quota before and after (1.84 and 1.63 GPU hours), both are under ADR 0011
  with more than 10 hours left, and one ran at a time.
- **Slot change is traceable:** the owner's words and dates are quoted in `docs/leaderboard-plan.md`, #183 and the
  scheduled check's prompt. The script's 10 decision cases cover slot B, a pending slot B, a high, low or missing
  Mobius score in slot C, slot D, and the end.
- **Generated files** (README section, `ideas.xlsx`, `ideas.html`) were rebuilt by `analysis/research_ledger.py`, not
  edited by hand. The ledger test's expected verdicts include the new idea.
- **Full suite:** 549 passed, 9 skipped.

## Nits (not blocking)

- `tools/submit_plan_nov26.py` lives in the session's scratchpad, not in the repository, as the slot scripts before it
  did. The PR describes its rule, and the scheduled check's prompt says how to rebuild it.
- The E21 run table's `fastapi_15280` row keeps its 194 KB patch size: that is the failed run's record and stays as
  written.

## Verdict

approve
