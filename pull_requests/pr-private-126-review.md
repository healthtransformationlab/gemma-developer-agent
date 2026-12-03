---
pr: 126
branch: docs/125-first-wrong-decision
title: "000 DOCS31: first wrong decision in failed 31B runs, rules checked by mechanism"
author: jcbowyer
reviewed_at: 2026-11-23
reviewer: in-session checklist (no reviewer subagent available in this session; findings traced against the code and data by the authoring agent)
verdict: approve-with-nits
---

# PR Review: first wrong decision in failed 31B runs, rules checked by mechanism

## Summary

Adds `analysis/first_wrong_decision.py`. For each of the 216 failed runs among the 294 recorded 31B runs, it names
the first decision that made success unlikely, using tool spans, the final patch and the innermost functions the
reference fix changes. It then checks one drafted rule for each of the top two categories by mechanism and by harm.
Kept searching after seeing the fix lines leads (56 failed, 33 on passable tasks), then wrong file (37 and 26).
Both rules are rejected: the edit-next rule changes 29 failures and interrupts 39 solved runs, and the
create-missing-module rule changes 3 and interrupts 0. Every number is labelled as a CPU estimate from recorded
runs, and no prompt, agent package or GPU run is touched. Approve with nits.

## Scope of Change

- Files changed: 8 (+1,804 / -1, including this review)
- Areas touched: analysis (script, two CSVs, ideas row, ideas.xlsx), docs (finding 20), tests
- Commits: `a6c808f` 000 DOCS31: first wrong decision in failed 31B runs, rules checked by mechanism (#125);
  `0c0f7ef` 000 DOCS31: test the open-navigator mapping, shorten evidence, add PR 126 review.
- Range reviewed: `origin/main..HEAD`

## CI Status

| Check | Status |
|---|---|
| conventions / check | success on `a6c808f` |
| check (tests) | success on `a6c808f` |
| review-file | failed on `a6c808f` (no review yet); passes once this file is on the branch |

## Secrets, Results and Claims Scan

- Secrets: clean. The scan's only hits are fastapi class names (`SecretStr`, `SecretBytes`) in the reference-unit
  lists. No token, warehouse credential or `.env` content is anywhere in the diff. The SQL names the warehouse id,
  which is already public in findings 14 and 18.
- Fabricated results: clean. Every count in finding 20, the ideas row and the PR body comes from
  `python analysis/first_wrong_decision.py` on the committed runs table and names its runs. The section sits under
  "CPU estimate from recorded runs, not a run of the change". Neither rule was run as an agent change, and the
  text says so.
- Organization claims: clean.

## Strengths

- The categories are read in the run's order and only count decisions the run never undid. A wrong-file edit that
  is later fixed is not counted, and a scratch script left in `/workspace` is not counted as a library change.
- The reference units come from the AST, not hunk headers. On the 67 overlapping failed runs this agrees with PR
  39's stage on 55; the 12 that differ were traced (for example rich_3521 and fastapi_14258, where the agent edited
  the very function the fix changes, which the hunk header did not show).
- The mechanism and harm checks use the same "saw a fix line" and "looks after" measures, so they compare like with
  like. The rejection of the first rule is informative: solved runs also read on after seeing the fix lines (65 of
  77). The finding records the real separation: 10 or more reads, 48 of 56 failures against 7 of 77 solved runs.
- The open-navigator workspace mapping is a tested function (`to_workspace`). Its output was checked to be identical
  to the mapping used for the build (165 of 165 task records equal).

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- `analysis/ideas.csv` row `failure-derived-prompt` keeps `priority_count` 94, so the row stays first among
  untested agent changes (`tests/test_research_ledger.py` asserts it). Only `evidence_text` was in scope. With both
  rules rejected, the owner may want to lower or park it. This is flagged in the PR body.
- For the hard36 open-navigator tasks, which files the workspace holds comes from the runs' own listings and reads,
  which are sometimes cut short (`find /` output). A file the workspace did hold could be missed, which would make a
  run look like wrong file. Only the 16 open-navigator tasks are affected. The 9 new-module wrong-file runs do not
  depend on this, because their fix files are files the fix creates.
- A read "sees" a fix line when it comes within 5 lines of one (`READ_WINDOW`), so a 150-line read counts even if
  skimmed. Both groups use the same rule, so the mechanism and harm counts stay comparable, but the absolute "first
  saw at call 5" is an upper bound on attention.
- Ruff (global config) reports style lints: implicit string concatenation inside the `RULES` dict and `dict()`
  calls in the test. The existing analysis scripts have the same lints, and there is no repository ruff config.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| No secrets | yes | scan above |
| No fabricated results | yes | CPU estimate label; counts reproduce from the committed runs table |
| No organization claims without citation | yes | |
| Test first | yes | `tests/test_first_wrong_decision.py` was written before the script and failed on the missing module first; it covers each category, the thresholds, both rules' predicates and the tables (23 tests) |
| Competition rules win | n/a | no submission files touched |
| GPU / paid compute | yes | CPU only; warehouse queries read existing spans (about 5 MB) |
| Ideas ledger | yes | `evidence_text` updated, `outcome_kind_code` stays `none`; `research_ledger.py` run |
| Spec for big changes | n/a | analysis and docs only; issue #125 has the four parts |
| Commits | yes | imperative subject, body says why, trailers present |
| Configuration / secrets register | n/a | no settings or credentials |

## Test Coverage

`python -m pytest -q tests`: 283 passed, 3 skipped. `python analysis/first_wrong_decision.py` rebuilds
`analysis/first_wrong_decision.csv` from `analysis/first_wrong_decision_runs.csv` with no network. `--build` needs
the span, metadata, reference and patch downloads; their formats are in the module docstring and the query is
`spans_sql()`, which was checked against the warehouse with `limit 3`. Not covered by tests: the download of
reference sources from the upstream repositories, which the docstring says is not scripted.

## Verdict

approve-with-nits. Merge when CI is green on the latest commit, including **review-file**. The nits are ledger
choices and documented approximations, not defects.
