---
pr: 130
branch: docs/129-read-after-fix-rule
title: "000 DOCS33: rule v2 (edit after N reads past the fix location) fails its check"
author: jcbowyer
reviewed_at: 2026-11-23
reviewer: in-session checklist by the authoring agent (no reviewer subagent available in this session); findings traced against the script, both CSVs and the build output
verdict: approve
---

# PR Review: rule v2 (edit after N reads past the fix location) fails its check

Closes #129. Range: `origin/main` (d5e23c6) to the branch head.

Files:

- new: `analysis/read_after_fix_rule.py`, `analysis/read_after_fix_rule.csv`, `analysis/read_after_fix_rule_runs.csv`, `tests/test_read_after_fix_rule.py`
- changed: `docs/findings.md` (finding 22), `analysis/ideas.csv` (`failure-derived-prompt`), `tests/test_research_ledger.py`
- rebuilt: `README.md`, `analysis/ideas.xlsx`, `analysis/ideas.html`

## Scans

| Scan | Result |
|---|---|
| Secrets (keys, tokens, credentialed URLs) over the text diff | none; the only "token" match is the task id `onav_f2a603c8_diarize_pipeline_token` |
| Fabricated results | none. Every count names its runs (the nine 31B labels, warehouse `20e58799ac61f0da`) and its script and CSV. Finding 22 sits under "CPU estimate from recorded runs, not a run of the change". The N = 16 numbers are marked "after the fact, not against the pass mark". |
| Organization claims | none |

## Compliance

| Rule | Result |
|---|---|
| Issue first, four parts, before the first commit (#129); branch `docs/129-...`; PR body starts `Closes #129` | ok |
| Test first: `tests/test_read_after_fix_rule.py` failed at collection (module missing) before the script existed; 12 pass now | ok |
| Reference patch used only to measure: the rule text names no reference, and the `fix_lines` anchor is labelled as the stand-in | ok |
| Pass mark and N range fixed in the issue before the run; verdict follows them (reject at 6, 8, 10, 12) | ok |
| Rule text: 2 sentences, one number (the read count), no call number for the first edit (tested) | ok |
| Ideas ledger: verdict down, priority cleared, evidence names finding 22; `research_ledger.py` rebuilt README/xlsx/html; ledger tests updated (engine top is now `from-traces-command-timeouts`); `steering.csv` untouched | ok |
| Parallel work: `twin-checker` and `early-first-patch` rows not edited | ok |
| No GPU, Colab, Kaggle run or submission; no agent package or prompt changed | ok |
| Commits: imperative subject, body says why, co-author and session trailers | ok |
| `python -m pytest -q tests`: 300 passed, 3 skipped | ok |

## Correctness, traced

- **Same inputs as PR 126.** `first_wrong_decision.build` rebuilt from the same downloads reproduces `analysis/first_wrong_decision_runs.csv` byte for byte. A test also checks the committed runs table against PR 126's: the fix-lines anchor equals `first_ref_unit_read_num`, failed decisions equal `first_edit_num`, and the categories match. That check covers all 294 runs.
- **Agrees with finding 20.** The fix-lines anchor at N = 10 gives 47 of finding 20's 48 failures. The missing run, fastapi_13713, fires on the call just before its edit, so nothing is cut. It gives 5 of finding 20's 7 solved runs: the other 2 are the fastapi_14851 runs that an empty patch solved, which are left out and stated as such.
- **The results CSV is recomputed in a test** from the runs CSV, so the doc's table and the script cannot drift apart.
- **Mean model turn of 7.69 s.** Queried with `turns_sql()` (7,365 turns over the 216 failed runs) and stored per run in the runs CSV. The brief's 7.4 s is not used; the doc gives the measured figure.

## Fixed during review

- `avg_cut_seconds` was computed from the read average after rounding it. It now uses the unrounded mean, which moves the N = 12 figure from 77.6 s to 77.4 s; the doc, the ideas row and the PR body were updated.
- The rule text listed fewer read kinds than the trigger counts. It now says "every read or search (read_file, cat, sed -n, grep, find.py)".

## Findings, not blocking

- 🔵 About half of the changed failures (20 to 23 of 46 to 50, depending on anchor) never tried a library edit. For them, the two agent-view anchors fall back to the reference stand-in. The doc says so. Any later check of the N = 16 lead should use fresh runs and count those runs apart.
- 🔵 The parallel CPU check (#128) will also take the next finding number and rebuild the same ledger files. Whichever PR merges second renumbers and reruns `research_ledger.py`.
