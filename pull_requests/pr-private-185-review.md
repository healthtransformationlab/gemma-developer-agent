---
pr: 185
branch: feat/179-001-idea-scout
title: "001 US1: ResearchForge scouts both leaderboards and new public notebooks every day"
author: jcbowyer
reviewed_at: 2026-11-26
reviewer: in-session checklist (the Superpowers review skills are not installed in this session, so the session agent ran the rubric itself; safety points read in the code; first scan's figures checked against the manual reads)
verdict: approve
---

# PR Review: ResearchForge scouts both leaderboards and new public notebooks every day

## Summary

Closes #179 (spec 001, US1). `analysis/idea_scout.py scan` gives ResearchForge the outward step it lacked: a dated
series of both boards' lines, and a row per public notebook version with its settings, prompt hash, cued claim,
licence and flags. Approve.

## Checks

- **Downloaded notebooks are parsed, not run.** The Kaggle CLI is called with argument lists, never a shell string.
  Notebook JSON is read as text, and the settings are pulled from `FILES` literals and `write_text` strings.
- **Settings checked first:** a missing `KAGGLE_API_TOKEN` stops the command at once, naming it.
- **Idempotent:** rows merge by key, and an unchanged main board isn't re-recorded. A test covers a second scan.
- **The first scan agrees with the hand reads:**
  - the small board (0.12, 2 teams; us 0.05 at rank 892 of 1,515) matches the manual read at 10:54 PM UTC;
  - the main board (top 0.24, line 0.20, our 0.17) matches the plan's last reading.
- **The flags are honest:** the 12 above-best claims are recorded as claims, and the PR names the E4B one as quoting
  the board's top. A claim is a lead, per the spec.
- **Data names:** typed suffixes on both CSVs. `extract_reason_text` is a sensible addition for unreadable notebooks.
- **Test first:** 41 tests, written before the module.

## Findings

- 🔵 Two notebook write styles aren't read yet (a `write()` helper and `files[...] =`). Those rows are kept as
  `unknown` with a reason, and the PR files the fix under US3.
- 🔵 `version_num` is the run time as digits, because the CLI's metadata has no version. It is stable enough for the
  key.

## Verdict

approve
