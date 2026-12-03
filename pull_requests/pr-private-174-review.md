---
pr: 174
branch: docs/173-slot-a-e4b-pub
title: "000 DOCS: record slot A (E4B-pub draw 1, ref 58959264) and E4B-all's 0.06"
author: jcbowyer
reviewed_at: 2026-11-26
reviewer: in-session checklist (the Superpowers review skills are not installed in this session, so the session agent ran the rubric itself; figures checked against the Kaggle submissions list)
verdict: approve
---

# PR Review: record slot A and E4B-all's 0.06

## Summary

Closes #173. It records two things:
- **E4B-all's score:** 0.06 (L14, ref 58890353).
- **The slot A entry:** E4B-pub draw 1 (L15, ref 58959264). The scheduled check submitted it under the approved slot plan's rule (#156): below 0.07 goes to the published config.

It also writes down why Kaggle refused the first upload (the file name), and it corrects E20's "outside cancel" to the runner's 45-minute kernel limit. Docs and a test only. Approve.

## Checks

- **Scores and refs:** the Kaggle submissions list read at 2026-11-26T17:41Z shows 58890353 complete at 0.06, and 58959264 pending, submitted 2026-11-26 17:40:19 UTC, named `submission.zip`.
- **The rule was followed:** `tools/submit_plan_nov26.py` `decide()` returned "slot A: E4B-all scored 0.06, so the published config". The zip's sha256 starts `5de17be106d03d0e`, as the plan requires.
- **The 400:**
  - the first call uploaded `sub_e4bpub.zip` and got HTTP 400 at CreateSubmission;
  - the same bytes renamed to `submission.zip` were accepted on the next call;
  - every earlier entry was named `submission.zip`.
- **Secrets:** none.
- **Test first:** `tests/test_slot_a_record.py` failed before the edits (no L15) and passes after.

## Findings

- 🔵 The rule says "at 0.05 or less" goes to E4B-pub, and 0.06 sits between the two thresholds. The script's cutoff (0.065) and the trigger's "otherwise" both send it to E4B-pub, which matches the plan's intent: a second draw of E4B-all only at 0.07 or more.

## Verdict

approve
