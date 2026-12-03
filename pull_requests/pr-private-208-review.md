---
pr: 208
branch: chore/187-001-scout-20261202
title: "001 CHORE1: scout reading of 2026-12-02, the last one"
author: jcbowyer
reviewed_at: 2026-12-02
reviewer: in-session checklist (the Superpowers review skills are not installed in this session, so the session agent ran .claude/review-rubric.md itself; one re-versioned notebook read as text, never run)
verdict: approve
---

# PR Review: scout reading of 2026-12-02, the last one

## Summary

Refs #187. It records the last daily scout reading: two leaderboard-line rows, twelve notebook rows, and the last
entry's score from Kaggle's list. Every number was written by the scout or the entry tool. Approve.

## Scope of Change

- Files changed: 3, all under `analysis/`.
- Commit: `001 CHORE1: scout reading of 2026-12-02, the last one`.
- Range reviewed: `main..chore/187-001-scout-20261202`.

## Checks

- **Numbers come from a run.** The line rows are the scan's own output (main board at 2026-12-02T15:24Z: top 0.25
  with 1 team, line 0.20, us 0.17 at rank 3,344 of 7,225; small board from the host's output of 2026-12-01: top 0.12,
  line 0.08, us 0.06 at rank 704 of 1,765). The entry row (59188520 at 0.12) matches Kaggle's submissions list read
  the same hour, which shows no error for it and nothing pending.
- **No new lead, and the flagged rows are accounted for.** The scout proposed nothing. The three rows flagged above
  our best are new versions of notebooks read for PRs 206 and 207:
  - `flexonafft/gemma-4-budget-aware-short-prompt` changed its prompt, so it was read again as text: its 0.18 is
    its base submission's score and it says this version was not scored;
  - the other two keep the prompt hash of the versions already read, and the PR says they were not read again.
- **Rows are written, not edited.** The scout and the entry tool wrote them; the one changed line is 59188520 going
  from pending to its score.
- **The gap is named.** The PR says the last entry's row in `docs/experiments.md` and `docs/leaderboard-plan.md`
  is still to be written under #204, and does not write another issue's record.
- **No secrets, no organisation claims.** CSV rows of public leaderboard and notebook metadata only.
- **No compute, no submission.** Read-only Kaggle calls.
- **Tests:** `python3 -m pytest -q`: 554 passed, 9 skipped.

## Findings

- **Blocking:** none.
- **Should fix:** none.
- **Nits:** none.

## Verdict

approve
