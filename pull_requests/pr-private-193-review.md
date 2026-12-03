---
pr: 193
branch: chore/187-001-scout-20261127
title: "001 CHORE1: scout reading of 2026-11-27"
author: jcbowyer
reviewed_at: 2026-11-27
reviewer: in-session checklist (the Superpowers review skills are not installed in this session, so the session agent ran the rubric itself; each changed lead's notebook read as data)
verdict: approve
---

# PR Review: scout reading of 2026-11-27

## Summary

Refs #187. This is the daily scan, reflag, promote and entry refresh. The data is written by the tools, apart from one
hand edit, which is explained and checked against the notebook. Approve.

## Checks

- **Written by the tools:**
  - `leaderboard_line.csv` gains one main-board row (rank 3,190 of 6,950). The small board is not re-recorded, because
    its host output is unchanged since 2026-11-25.
  - `scouted_notebooks.csv` gains 9 rows.
  - `steering.csv` gains one proposed direction, with rounds_left_count 0, so it starts nothing.
- **The hand edit is justified:** `scout_leads.csv` marks the dheerajpiduru lead `withdrawn` with no claim. The notebook
  shows the matched "LB 0.24" is a quoted config name with a measured mean of 9.33 of 58, and lists the author's own
  scores. promote only syncs `proposed` leads, so the edit holds. The parser gap is filed as #194.
- **No overclaiming:** flexonafft's 0.18 is reported as a 31B base score within noise of ours, and it takes no slot
  under ADR 0005. No E4B lead is above 0.08.
- **Untrusted content handled as data:** both notebooks were pulled into their own folders and read as text, never
  run.
- **Full suite:** 549 passed, 9 skipped.

## Verdict

approve
