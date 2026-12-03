---
pr: 131
branch: docs/128-early-edit-and-twins
title: "000 DOCS32: early first edit timing, and a twin checker that fails its check"
author: jcbowyer
reviewed_at: 2026-11-23
reviewer: in-session checklist (no reviewer subagent tool in this session; findings traced against the scripts, the CSVs and the run output by the authoring agent)
verdict: approve
---

# PR Review: early first edit timing, and a twin checker that fails its check

## Summary

Closes #128. This PR checks two untested ideas on CPU, from recorded runs, as ADR 0004 asks.

- **early-first-patch.** The first `edit_file` is timed on the 294 recorded 31B runs.
- **twin-checker.** A new checker, `analysis/twins.py`, was written test-first and replayed at each practice task's base commit against the reference patches.
- **Results.** The early-edit numbers are descriptive; no pass mark was set for that idea, so it stays untested. The twin checker misses both marks that #128 fixed before the run: 2 hits against 8, and false alarms on 4 of 4 solved firings against at most 25%. Its verdict goes down.
- **The finding** is labelled "CPU estimate from recorded runs, not a run of the change". It was renumbered to 23 after PR 130 took 22.

Verdict: approve.

## Scope of Change

- Files changed: 15 (new: 3 scripts, 2 CSVs, 3 test files, this review; edited: findings, ideas.csv, the
  generated README section, ideas.html, ideas.xlsx, test_research_ledger.py)
- Areas touched: analysis / docs / tests. No agent package, prompt, config or submission file.
- Commits:
  - 2f98ed2 000 DOCS32: early first edit timing, and a twin checker that fails its check (#128)
  - 9c3f433 Merge origin/main: renumber the early-edit and twin finding to 23
- Range reviewed: `d5e23c6..9c3f433`, plus this file.

## CI Status

| Check | Status |
|---|---|
| Local `python -m pytest -q tests` after the merge | 320 passed, 3 skipped |
| `python analysis/research_ledger.py` | wrote 62 ideas; `--next` still follows early-first-patch (steering) |
| GitHub checks on the head commit | read before merge |

## Secrets, Results and Claims Scan

- **Secrets: clean.** The scripts read local exports. The warehouse credential stays in the environment and appears in no file. A grep of the new files and CSVs for token shapes found nothing.
- **Fabricated results: clean.** Every number names its run labels (`devset-c31be8-c1..c4`, `devset-c31be8fix-c1..c4`, `k-c31be8-hard36`), the warehouse and the CSV it comes from. The looser twin settings are marked as a scratch check, not committed.
- **Organization claims: none.**

## Strengths

- **The pass marks came first.** They were written in issue #128 before the measurement ran. The twin rules were not tuned on reference patches, and the sensitivity check is reported only as a robustness check.
- **Reference patches stay in the measurement.** Only `twins_eval.py` reads them; `twins.py` takes a checkout and a change.
- **PR 101's numbers are explained, not just replaced.** Counting every tool span, the install call included, reproduces PR 101's buckets (81/84/81/48) exactly. That was checked before the finding said so.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

- **The steering direction is now done but still live.** `analysis/steering.csv` still points `--next` at the CPU check this PR finishes (`early-first-patch`, rounds left 1). This PR leaves the owner's queue alone. Spending or replacing the direction is the owner's call, and doing so changes the next-round test.
- **PR 101 is superseded but still open.** It was left open for the owner to close (#100).

### 🔵 Nits / suggestions (Minor)

- **Only function-level changes count.** `changed_functions` counts methods and module-level functions. Changes in a class body or at module level are not units, so 30 of 256 practice runs have a reference with no function. This matches the twin question, since twins are functions, but it is narrower than finding 20's units.
- **Call numbers are approximate.** A call number leaves out `run_skill_script`. The harness's own `tool_call_count` differs on some runs, so call numbers can sit 1 to 2 off the cap's own count.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| No secrets | yes | scan above |
| No fabricated results | yes | runs and CSVs named; scratch check labelled |
| No organization claims without citation | yes | none |
| Test first | yes | the 20 new tests failed at collection (modules missing) before the scripts existed |
| Competition rules win | yes | no submission file touched |
| GPU / paid compute | yes | CPU only; no Colab, Kaggle or GPU run started |
| Ideas ledger | yes | twin-checker set to down with the failed marks; early-first-patch stays untested with new evidence |
| Cross-set cells | n/a | none changed |
| Spec for big changes | n/a | analysis and a finding, no dataset, metric, rule or workflow change |
| Commits | yes | imperative subjects, bodies say why, co-author and session trailers |
| Configuration | n/a | no settings changed |
| Secrets register | n/a | no credential made or newly used |

## Test Coverage

- **`tests/test_twins.py`**: the sync/async pair (`read`/`aread`, `aiter_bytes`/`iter_bytes`); the `Client`/`AsyncClient` class pair; the mirrored signature `FastAPI.get`/`APIRouter.get` in another file; sibling classes with a shared base, with dunders left out; non-twins; the parameter share as a setting; test files left out of the index; and `changed_functions`, including appended body lines and a new function.
- **`tests/test_early_first_patch.py`**: call numbering without the install call, failed edits, buckets, and the summary.
- **`tests/test_twins_eval.py`**: hit and false-alarm scoring, the pass mark, and replay of successful edits.

## Verdict

Approve. Merge when CI is green.
