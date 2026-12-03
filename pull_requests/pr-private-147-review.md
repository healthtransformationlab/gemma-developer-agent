---
pr: 147
branch: docs/146-big-fix-precheck
title: "000 DOCS40: big-fix routing pre-check fails all three marks; idea stopped"
author: jcbowyer
reviewed_at: 2026-11-23
reviewer: in-session checklist against .claude/review-rubric.md (no reviewer subagent available; findings traced against the code and data by the session agent)
verdict: approve-with-nits
---

# PR Review: big-fix routing pre-check

## Summary

Closes #146. This PR adds `analysis/big_fix_precheck.py`, which runs the three CPU checks that `docs/next-big-fix.md`
asks for before any GPU run. It commits the two tables the script writes and records the result: finding 25, row
E-next and the idea row `big-fix-plan-route`. All three checks miss the marks fixed in the issue before anything was
measured, so the idea is recorded as stopped.

## Scans

- **Secrets:** none. The diff was scanned, `*.xlsx` left out, for Databricks, GitHub, Hugging Face, AWS, Slack and
  Kaggle token shapes and for `password=`, `secret=`, `token=` and `api_key=`. The script reads `DATABRICKS_HOST` and
  `DATABRICKS_TOKEN` from the environment and never prints or writes them.
- **Fabricated results:** none.
  - Every number in finding 25, E-next, the ideas row and `next-big-fix.md` comes from the script's output on the
    named runs (`devset-c31be8-c1..c4`, `devset-c31be8fix-c1..c4`, warehouse `20e58799ac61f0da`) or from the committed
    CSVs.
  - The finding is labelled "CPU check on recorded runs, not a run of the change". The after-the-fact
    "any one cue" count is labelled as not judged against the mark.
- **Organization claims:** none.

## Checks traced

- **The marks were fixed before the run.**
  - Issue #146 was created at 2026-11-23T14:58:31Z with the cue rules, the definitions and the marks.
  - The ideas row was committed before the script existed (b987631).
  - The cue thresholds in the code (`CUE_*`) and the marks (`SWITCH_*`, `LIST_MIN_SHARE`, `BUDGET_MIN_SHARE`,
    `ROOM_*`) match the issue's text.
- **The inputs reproduce known numbers.**
  - Sizes match `dim_task_judged`'s `fix_added_line_count` on all 129 tasks: 48 big fixes, as finding 3 has.
  - The 258 final patches from the root spans equal the earlier `first_wrong_decision` download run for run.
  - On big fixes, the classifier reproduces next-big-fix.md's 31B-e8 column exactly (2 / 20 / 12 / 5 / 9).
- **The verdict holds under the variants.**
  - Step 2 counted with the two unchecked httpx_3672 runs as hits gives 21 of 44 (48%), still below 50%.
  - Step 3 with `submit_patch` and `get_status` counted as free calls gives 13 of 44 again.
  - Step 1's recall is 15% against a mark of 70%. Even any single cue (not judged) catches only 22 of 48.
- **Reproducible.** A second run of the final code gave byte-identical CSVs and console output.
- **Tests.** `python -m pytest -q tests`: 351 passed, 3 skipped. The new tests were written first and cover the cue,
  the classifier, the size, the budget reading and the marks.
- **Ledger.** `python analysis/research_ledger.py` regenerated `README.md`, `analysis/ideas.html` and
  `analysis/ideas.xlsx`. `tests/test_research_ledger.py` lists the new idea's verdict (`down`), the same way failed CPU
  checks were recorded before (`twin-checker`, `failure-derived-prompt`).
- **Decks.** `python docs/build_decks.py --check`: up to date.

## Compliance

| Rule | Result |
|---|---|
| No secrets | pass |
| No fabricated results | pass |
| No organization claims | pass |
| Test first | pass: `tests/test_big_fix_precheck.py` |
| Competition rules | not touched: no submission files change |
| GPU / paid compute | pass: CPU and warehouse reads only |
| Ideas ledger | pass: the row names the change, the failure it targets (partial big fixes) and, through #146, the marks that would stop it |
| Spec for big changes | not needed: analysis and docs, with no change to a dataset, metric or workflow |
| Commits | pass: imperative subjects, bodies say why, co-author trailers |
| Configuration / secrets register | no new setting or credential |

## Findings

- 🔴 Blocking: none.
- 🔵 Nit: the C3 path cue counts template text as its pre-registered rule reads: `CHANGELOG.md` and `CONTRIBUTORS.md`
  in rich's PR template, and `</details>` tags in fastapi's. This adds small-fix flags but does not change the step 1
  verdict, which fails on recall. The finding says so. A later switch should strip HTML tags and template checklists
  before counting.
- 🔵 Nit: the step 2 names come from the whole problem statement, as in finding 16, while the cue reads the prose
  only. Both choices are stated in the issue, so this is consistent with the pre-registration.

## Verdict

**approve-with-nits**
