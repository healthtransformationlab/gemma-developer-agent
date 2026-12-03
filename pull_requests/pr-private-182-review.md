---
pr: 182
branch: spec/179-001-idea-scout
title: "001 SPEC: ResearchForge finds, packages and tests outside ideas every day"
author: jcbowyer
reviewed_at: 2026-11-26
reviewer: in-session checklist (the Superpowers review skills are not installed in this session, so the session agent ran the rubric itself)
verdict: approve
---

# PR Review: spec 001, ResearchForge finds, packages and tests outside ideas every day

## Summary

Spec, plan and tasks for the owner's request of 2026-11-26. They add an outward step to ResearchForge, which today only
keeps and steers our own ideas. There are three stories, each with its own issue (#179, #180 and #181), carrying the
four parts and copying the plan's names into its Contract. Spec only. Approve.

## Checks

- **The workflow rule:** a change to a workflow gets a spec first (AGENTS-common), and this is the repo's first
  `specs/NNN-*/` entry.
- **Competition and GPU rules hold:**
  - the scout and the packager submit nothing and start no run;
  - the live test of a public config is a leaderboard draw that only the owner approves;
  - another team's score stays a lead, not a verdict (AGENTS.md).
- **Safety:** downloads go to untrusted folders, the scout parses and never executes downloaded notebooks, writes are
  keyed and idempotent, and a missing token stops the command at once.
- **Data names:** the two CSVs follow the typed-suffix rules (`_ts`, `_ratio`, `_count`, `_num`, `_code`, `_sha256`,
  `is_`) with stated grain and keys.
- **Scope:** the Kaggle forum has no CLI API, so forum reads stay research. That is stated, not hidden.

## Findings

- 🔵 The claimed-score patterns will miss some phrasings. The plan keeps a claim a lead only, so a miss costs a late
  read, not a wrong decision.

## Verdict

approve
