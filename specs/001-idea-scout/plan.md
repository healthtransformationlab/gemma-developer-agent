# 001 plan

## Shape

Two standard-library modules in `analysis/`, each with its own CLI and tests. Kaggle calls go through a small client
interface, so the tests use a fake client and recorded fixtures and never reach the network.

| Piece | File | Story |
|---|---|---|
| Scout: boards, notebooks, flags | `analysis/idea_scout.py` (`scan`, later `promote`) | US1, US3 |
| Settings: our best per model, the board notebook, our team | `analysis/scout_settings.yaml` | US1 |
| Board series | `analysis/leaderboard_line.csv` | US1 |
| Notebook rows | `analysis/scouted_notebooks.csv` | US1 (US2 fills `is_compiled`) |
| Package and CPU test | `analysis/idea_package.py` | US2 |
| Packages | `agents/public/<slug>/package/`, `build.py`, `SOURCE.md` | US2 |
| Steering and outside-read rows | `analysis/steering.csv`, `analysis/public_notebook_ideas.csv` | US3 |
| Brief line | `analysis/daily_brief.py` (`scout_line`) | US3 |

## Names (copied to each issue's Contract)

- `leaderboard_line.csv`: one row per board per reading. Key (`board_code`, `read_at_ts`). Columns:
  - `board_code`, one of `small` and `main`;
  - `read_at_ts`;
  - `top_score_ratio`, `top_team_count`;
  - `line_10pct_score_ratio`;
  - `our_score_ratio`, `our_rank_num`;
  - `team_count`.
- `scouted_notebooks.csv`: one row per notebook version. Key (`notebook_ref`, `version_num`). Columns:
  - `notebook_ref`, `version_num`, `last_run_ts`;
  - `model_code`, one of `e4b`, `e2b`, `31b` and `unknown`;
  - `max_tool_calls_count`, `max_time_minutes`, `thinking_budget_count`, `temperature_ratio`;
  - `prompt_sha256`;
  - `claimed_score_text`, `claimed_score_ratio`;
  - `licence_name`;
  - `is_new_config`, `is_above_our_best`, `is_compiled`;
  - `read_at_ts`.
- Functions: `parse_claimed_score(text)`, `extract_settings(notebook_json)`, `line_10pct(rows)`, `extract_files(notebook_json)`, `write_package(files, slug)`, `check_package(path)` and `daily_brief.scout_line(line_rows, scouted_rows)`.

## How the notebooks are read

Public notebooks write their submission in one of two ways seen so far:
- **An embedded `FILES` JSON dict:** `FILES = json.loads('{"agent.yaml": ...}')`, as `kawh1111/g4-e4b-v3b` does.
- **`write_text` calls:** `(AGENT_DIR / 'configs' / 'sampling.yaml').write_text('''...''')`, as
  `robinamirbahar/gemma-4-e4b-loop-breaker-developer-agent` does.

The extractor reads both patterns from the notebook's code cells as text and never executes a cell. A notebook it
can't read is recorded with `model_code` `unknown` and a reason, and is not packaged.

## Claims

A claimed score is taken only from the notebook's own text or outputs, by fixed patterns: "scored 0.08", "LB 0.10",
"0.12 public", "public score 0.10". A number with no such cue is ignored. The claim is a lead; our slot is the test.

## Safety

- Downloads go to `untrusted_*` folders. The scout parses JSON and text and executes nothing it downloads.
- Writes are idempotent: rows are keyed and merged, so a second scan adds nothing.
- A missing `KAGGLE_API_TOKEN` stops the command at once, naming it.
- No submission and no GPU run: the scout and the packager only read and write files in this repository.

## Tests

`tests/test_idea_scout.py` and `tests/test_idea_package.py`, both on fixtures under `tests/fixtures/scout/`. They cover
claims, settings from both patterns, the new-config and above-best flags, idempotence, the top-10% line, package
extraction for both patterns, an unsupported notebook, allowed files, a byte-identical build, and the compiler where
`adk_submission` is installed. US3 adds promotion, its idempotence, and the brief's line.
