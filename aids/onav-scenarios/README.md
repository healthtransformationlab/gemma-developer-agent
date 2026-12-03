# Open-navigator bug scenarios: an aid, not evidence

Ten small bugs of the kinds open-navigator's own commits fixed, rebuilt in `civic_app`, a small FastAPI service written
here that uses only libraries the competition's sandbox ships (fastapi, httpx, requests, rich, pydantic). Open-navigator's
own commits could not become tasks: their tests need that repository's packages, services or crawl data
([docs/open-navigator-aid.md](../../docs/open-navigator-aid.md)).

**An aid only** (the owner's rule, November 17, 2026): a lead-out rider for trying an agent change on code no model has
seen. Results on these tasks are never findings, never cross-referenced with [docs/findings.md](../../docs/findings.md),
and never a reason to enter or hold an entry. The tasks are written by us, so they may be easier or more regular than
real ones.

| Instance | Imitates (open-navigator commit kind) | Fix |
|---|---|---|
| onav_1_iso_dot_dates | dot-separated ISO dates in meeting titles | +1 -1 |
| onav_2_two_digit_years | dot-separated dates with two-digit years | +1 -1 |
| onav_3_retry_dropped_connections | surviving network drops | +1 -1 |
| onav_4_give_up_raises | error handling when retries run out | +1 -1 |
| onav_5_fiscal_year_text | fiscal_year stored as four-character text | +4 |
| onav_6_shared_skip_list | pipeline settings defaults | +2 -4 |
| onav_7_no_date_is_422 | a client error, not a server error | +2 |
| onav_8_missing_amount_dash | a report crashing on a missing value | +1 -1 |
| onav_9_download_timeout | downloads hanging on a stalled server | +1 -1 |
| onav_10_department_not_person | non-person profile URLs | +1 -1 |

Statements are written like commit messages: 12 to 21 words.

    python build_tasks.py --check     # every test fails with its bug and passes with the fix (10 of 10, Nov 17)
    python build_tasks.py --out DIR   # DIR/tasks.jsonl and DIR/snapshots/, the competition's format

`civic_app/` is the correct app; `scenarios.py` holds each bug (the text it replaces), its statement and its test;
`build_tasks.py` builds each task from a one-commit repository with the bug put in, with a fixed author and date, so a
rebuild gives the same base commits.

## The second set: harder kinds (#15)

The ten above are all one- or two-line fixes with statements of 12 to 21 words: the kind both agents already solve on
the practice tasks. `scenarios_hub.py` adds twelve in `civic_hub/`, a second package of the app (same five libraries),
in the kinds they fail: fixes that add a new public name the test calls, fixes across several places or files, and
thin statements. As in the competition's hidden set, a statement names every public name its test uses.

| Instance | Imitates (open-navigator change kind) | Lines added | Files, places | New public name | Statement words |
|---|---|---|---|---|---|
| onavhub_1_paginate_lists | page the jurisdiction and meeting lists | 13 | 1, 3 | `paginate` | 45 |
| onavhub_2_csv_export | CSV download of meetings | 22 | 2, 4 | `to_csv` | 19 |
| onavhub_3_parse_agenda | split agenda text into numbered items | 20 | 1, 2 | `parse_agenda` | 47 |
| onavhub_4_follow_next_pages | fetch every page of a listing | 10 | 1, 1 | | 18 |
| onavhub_5_retry_after_429 | honour Retry-After on rate-limited downloads | 24 | 1, 1 | `retry_after_seconds`, `RateLimited` | 52 |
| onavhub_6_ttl_cache | cache fetched pages for a while | 38 | 1, 1 | `TTLCache`, `cached_get` | 43 |
| onavhub_7_name_search | search jurisdictions by name | 23 | 2, 4 | `normalize_name` | 19 |
| onavhub_8_meetings_table | a console table of meetings | 22 | 1, 2 | `meetings_table`, `render_meetings` | 47 |
| onavhub_9_numeric_fips | keep the leading zero of FIPS codes | 2 | 1, 2 | | 18 |
| onavhub_10_user_agent | send our User-Agent on every request | 2 | 1, 1 | | 19 |
| onavhub_11_website_scheme | store official websites with a scheme | 8 | 1, 1 | | 16 |
| onavhub_12_json_dates | JSON export of dates | 1 | 1, 1 | | 13 |

    python build_tasks.py --set hub --check     # every test fails with its bug and passes with the fix (12 of 12, Nov 17)
    python build_tasks.py --set hub --out DIR   # repo healthtransformationlab/onav-scenarios-hub, ids onavhub_<n>_<slug>

The first set is untouched: its snapshots do not include `civic_hub/`, so its base commits and patches are the same as
before (checked by building both sets from this branch and from main). The 15-line limit is now a per-scenario field,
`max_added_lines` (default 15); a scenario's bug may be a list of edits, `bugs`. Aid labels for packing:
`cpub-onav-big`, `c31be-onav-big`.

**Verifier.** `kaggle/official_verify.py` (swegemma 0.2.11, subprocess sandbox), run locally on November 17 on
`build_tasks.py --set hub --out`: the reference patch resolves **12 of 12**, an empty patch **0 of 12**.

## Checked with the competition's verifier

`kaggle/official_verify.py` (health-transformation-lab-nlp), the evaluator's own `verify_task` from swegemma 0.2.11
in its subprocess sandbox, run locally on November 17 on the files `build_tasks.py --out` writes: the reference
patch resolves **10 of 10**, an empty patch **0 of 10** (every test exits 1). The same check the published NLP task
set passed.

## Packed for an agent run (Colab, aid only)

| Label | Agent |
|---|---|
| `cpub-onav10` | the public Budget-Fit bundle as published |
| `c31be-onav10` | our 31B candidate (31B-e) |

Bundles `jcblearning/htlnlp-official-<label>` (private Kaggle datasets: the scenarios only, our own code). Each
task carries a code graph (`task_graph.build_graph` over `civic_app/`, 15 or 16 nodes) and its embeddings
(`google/embeddinggemma-300m` at the revision `task_graph` pins, the same as the published NLP task set), named
`onav-scenarios_<base_commit>`, so the graph and similar-code tools work as on the other task sets. They run
after the leaderboard runs on the Colab list. Their results stay here, never in `docs/findings.md`.
