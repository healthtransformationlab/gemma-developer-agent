---
pr: 186
branch: feat/181-001-scout-promote
title: "001 US3: scouted leads reach steering (as proposals) and the daily brief"
author: jcbowyer
reviewed_at: 2026-11-27
reviewer: in-session checklist (the Superpowers review skills are not installed in this session, so the session agent ran the rubric itself; promotion run on the real scan and its output read)
verdict: approve
---

# PR Review: scouted leads reach steering (as proposals) and the daily brief

## Summary

Closes #181 (spec 001, US3). `idea_scout.py promote` turns the scan's flagged notebooks into leads: one row each in
`analysis/scout_leads.csv`, plus a proposed steering direction. The daily brief now carries a scout line. Approve.

## Checks

- **Test first:** `tests/test_scout_promote.py` was written before the code and failed on the missing `promote` and
  `scout_line`. Its 4 tests now pass. The full suite gives 524 passed, 8 skipped.
- **A lead never starts a round by itself.** Each direction is written with `rounds_left_count` 0, and a test checks
  that `next_round` still returns the existing direction. This is the right call: `next_round` follows the newest
  direction that has rounds left. The change is recorded on #181 as a dated line, and the original text is not
  rewritten.
- **The ledger stays reviewed.** No rows go into `ideas.csv` or `public_notebook_ideas.csv`. Leads have their own
  file, so `test_research_ledger.py`'s coverage rule is untouched.
- **Idempotent.** A second promote adds nothing (tested), existing steering rows keep their order, and leads merge by
  `lead_id`.
- **Dry run** writes neither file (tested).
- **Claims stay claims.** `claimed_score_ratio` is the notebook's own number. The PR flags the two implausible ones:
  an E4B claim of 0.29, against a small board whose top score is 0.12, and a 0.41 claim on the notebook's own
  72-task subset.
- **Data names:** typed suffixes throughout (`_id _ref _url _code _ratio _text _ts`; `is_compiled`). The bare
  `notebook_ref` follows the scan's existing column.
- **No secrets, no execution of downloaded code:** promote reads only the local CSVs the scan wrote.

## Nits (not blocking)

- `settings_text` reads "settings not read" for 7 of the 12 leads. The scan's parser misses two notebook write styles
  (a `write()` helper and `files[...] =`). Track this as an action item rather than in this PR.

## Verdict

approve
