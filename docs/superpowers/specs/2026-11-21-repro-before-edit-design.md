# Design: reproduce the bug in `/tmp/repro.py` before the first edit (#73)

Packable side candidate only. `main` is unchanged. No Colab, Kaggle, or GPU run.

## Goal

A submission zip that is **31B-e8-fix-c32t6** plus one behaviour: the agent writes and runs
`/tmp/repro.py` from the issue before the first edit, re-runs it after each edit, and submits when
that script prints PASS or when less than a quarter of the time remains.

## Base (fixed)

1. **31B-e8-fix** — `agents/e8_scratch/build.py` (#31, PR 32) applied to gemma-developer-agent
   `af1e006`. The known package zip prefix is `e532e35a…`.
2. **c32t6 budgets** — same as leaderboard entry **58685342** (31B-e8-fix-c32t6). Only
   `eval_config.yaml` differs from 31B-e8-fix:

   ```yaml
   evaluation:
     timeout_seconds: 120
     max_tool_calls: 32
     max_time_minutes: 6.0
     max_turns: 80
   ```

Issue #73’s earlier 50 / 5.0 / 112 figures are **not** used.

## What the repro pack adds (only these)

Relative to a c32t6 build, the zip differs in **exactly two places**:

1. **`prompts/system.md`** — rules that:
   - Before the first library edit, write `/tmp/repro.py` with `run_command` and a heredoc
     (`cat > /tmp/repro.py <<'EOF' … EOF`). Never `write_file` for `/tmp` (it refuses paths
     outside `/workspace`).
   - Run the script (via the runner below); on FAIL, edit; after each edit, run it again.
   - `submit_patch` when the runner prints PASS, or when `get_status` shows less than a quarter
     of the time remains (same quarter-time escape as other candidates).
2. **`skills/edit-fallback/scripts/run_repro.py`** — new file only. It runs `/tmp/repro.py` and
   prints `PASS` or `FAIL` (and a non-zero exit on FAIL). No scaffolding, no template, no install
   change: `install.py`, `agent.yaml`, `SKILL.md`, and every other byte match c32t6. The prompt
   invokes it with `run_skill_script` (`skill_name` `edit-fallback`, `file_path`
   `scripts/run_repro.py`, no `args`), so it need not live under `/tmp/h/`.

## Build shape

`agents/repro_before_edit/build.py`:

1. Call `e8_scratch.build(e8_dir, staging)` (or accept an already-built 31B-e8-fix tree).
2. Write the c32t6 `eval_config.yaml`.
3. Inject the prompt rules into `prompts/system.md` (refuse if anchors are missing or already present).
4. Copy `agents/repro_before_edit/run_repro.py` to
   `skills/edit-fallback/scripts/run_repro.py` in the out dir.

Helper for tests: a pure function that builds the c32t6 tree alone, so the diff contract is
checkable without a real zip.

## Tests (first)

- Runner: a failing `/tmp/repro.py` → stdout `FAIL` and non-zero exit; a passing one → `PASS` and 0.
- Prompt rules: built prompt names `run_command`, the heredoc path `/tmp/repro.py`, re-run after
  edit, and quarter-time `submit_patch`.
- **Diff contract:** after building c32t6 and the repro pack from the same base, every file is
  byte-identical except `prompts/system.md` and `skills/edit-fallback/scripts/run_repro.py`.
  `eval_config.yaml` matches the c32t6 values above.

## Out of scope

- Changing `main` or the public submission without this build.
- GPU / Colab / Kaggle / leaderboard submit.
- Preferring repository tests over `/tmp/repro.py` (finding 5 says own-scripts often mislead; this
  pack exists to measure that pattern under the c32t6 budget, not to put it on `main`).
- Changing `install.py` or registering a second skill in `agent.yaml`.
