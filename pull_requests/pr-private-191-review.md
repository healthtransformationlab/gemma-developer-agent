---
pr: 191
branch: fix/188-001-scout-parse
title: "001 BUG1: read two more notebook write styles; drop scores that are not the entry's own"
author: jcbowyer
reviewed_at: 2026-11-27
reviewer: in-session checklist (the Superpowers review skills are not installed in this session, so the session agent ran the rubric itself; the fixed parser run on six real notebooks and on the stored scan)
verdict: approve
---

# PR Review: read two more notebook write styles; drop scores that are not the entry's own

## Summary

Closes #188. The scout's first promotion surfaced a false E4B lead (0.29, which was a quote of the board's top) and
read no settings from seven leads. Both causes are fixed, a `reflag` command corrects the stored rows without a
download, and `promote` withdraws leads that no longer qualify. Approve.

## Checks

- **Regression tests first:** 13 new tests, all seen failing before the code. The fixtures are synthetic notebooks
  written in the test, so none is copied from another author's work.
- **Still parse-only:** the new reads are `ast` nodes:
  - subscript assignments;
  - `.replace` and `chr` on known text;
  - helper calls named like write, save, put, dump or emit.
  Nothing is executed. A helper must name a submission path, so `print("agent.yaml", ...)` and `write("notes.txt",
  ...)` are ignored (tested).
- **The claim checks are conservative:**
  - The context filter only skips a cue that follows a word about the board. "my v7 files scored 0.08" after "The top
    LB is 0.24" still counts (tested).
  - The board-top ceiling rests on a fact: the board lists every entry's public score, so a claim above its top is
    not that entry's own. The words are kept, and `reflag` restores the ratio if the board later reaches it (tested).
- **`reflag` is narrow and idempotent:** it rewrites only `claimed_score_ratio` and `is_above_our_best` (tested:
  `is_new_config` unchanged). A second run changes nothing, which was checked on the real file too.
- **Leads follow their rows:** only `proposed` leads are synced, so a lead the owner has acted on keeps its state.
  `withdrawn` is a new `lead_state_code` value, with no schema change.
- **Real data:** two claims were cleared and two leads withdrawn, both checked by reading the notebooks themselves.
- **Full suite:** 544 passed, 8 skipped.

## Nits (not blocking)

- Settings for `ranjeet258` and `mathleteutd` are now readable, but their stored rows keep "no agent.yaml", because
  `scan` reads only new versions. They will update when those notebooks next run, or with a later `--since` re-scan.
- The 25-character context window is a heuristic. A false skip costs a missed claim, not a false lead, which is the
  safer failure for the brief.

## Verdict

approve
