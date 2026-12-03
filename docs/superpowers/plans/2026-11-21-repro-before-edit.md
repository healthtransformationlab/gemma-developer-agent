# Repro-before-edit pack (#73) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a packable side candidate that is 31B-e8-fix-c32t6 plus `/tmp/repro.py` before the first edit, with a runner that prints PASS/FAIL.

**Architecture:** `agents/repro_before_edit/build.py` composes `e8_scratch.build`, writes the c32t6 `eval_config.yaml`, injects one prompt step, and copies `run_repro.py` into `skills/edit-fallback/scripts/`. Tests prove the runner, the prompt rules, and a file-by-file diff against a c32t6-only build.

**Tech Stack:** Python 3.8+, pytest, pathlib; no network, no GPU.

## Global Constraints

- Side pack only — do not change the root `agent.yaml` / `prompts/system.md` / `eval_config.yaml` on `main`.
- Budgets are **32 calls / 6.0 minutes / 80 turns / 120s timeout** (entry 58685342), not 50 / 5.0 / 112.
- Base is **31B-e8-fix** via `agents/e8_scratch/build.py` (af1e006 + scratch sentence); zip prefix `e532e35a…`.
- Write `/tmp/repro.py` with **`run_command` heredoc only** — never `write_file` for `/tmp`.
- Runner only runs `/tmp/repro.py` and prints `PASS` or `FAIL`.
- Diff vs c32t6: **only** `prompts/system.md` and `skills/edit-fallback/scripts/run_repro.py`.
- No Colab / Kaggle / GPU. Spec: `docs/superpowers/specs/2026-11-21-repro-before-edit-design.md`.

## File map

| File | Responsibility |
|------|----------------|
| `agents/e8_scratch/build.py` | Bring from PR 32 if missing — 31B-e8-fix sentence swap |
| `agents/e8_scratch` tests | Bring `tests/test_e8_scratch_build.py` with the builder |
| `agents/repro_before_edit/run_repro.py` | Source of the runner (vendored into the pack) |
| `agents/repro_before_edit/build.py` | `build_c32t6`, `build` (repro pack) |
| `tests/test_run_repro.py` | Runner PASS/FAIL |
| `tests/test_repro_before_edit_build.py` | Prompt rules, eval_config, diff vs c32t6 |
| `pull_requests/pr-private-<n>-review.md` | Written when the PR opens |

---

### Task 1: Ensure `e8_scratch` is on the branch

**Files:**
- Create (if absent): `agents/e8_scratch/build.py`
- Create (if absent): `tests/test_e8_scratch_build.py`

**Interfaces:**
- Produces: `agents.e8_scratch.build.build(e8_dir: Path, out_dir: Path) -> None` and constants `OLD`, `NEW` exactly as on `origin/feat/31-e8-scratch-fix`

- [ ] **Step 1: Check whether the files exist**

```bash
test -f agents/e8_scratch/build.py && test -f tests/test_e8_scratch_build.py && echo present || echo missing
```

Expected: `missing` on current `main`-based branch.

- [ ] **Step 2: Copy both files from PR 32’s branch**

```bash
mkdir -p agents/e8_scratch
git show origin/feat/31-e8-scratch-fix:agents/e8_scratch/build.py > agents/e8_scratch/build.py
git show origin/feat/31-e8-scratch-fix:tests/test_e8_scratch_build.py > tests/test_e8_scratch_build.py
```

- [ ] **Step 3: Run the e8_scratch tests**

Run: `pytest tests/test_e8_scratch_build.py -v`  
Expected: PASS

- [ ] **Step 4: Commit**

```bash
git add agents/e8_scratch/build.py tests/test_e8_scratch_build.py
git commit -m "$(cat <<'EOF'
Add e8_scratch builder as the 31B-e8-fix base for #73.

EOF
)"
```

---

### Task 2: Runner script (`run_repro.py`) — TDD

**Files:**
- Create: `tests/test_run_repro.py`
- Create: `agents/repro_before_edit/run_repro.py`

**Interfaces:**
- Produces: module runnable as `python agents/repro_before_edit/run_repro.py` that executes `/tmp/repro.py` (override with env `REPRO_PATH` for tests), prints exactly one line `PASS` or `FAIL` to stdout, exit 0 on PASS and 1 on FAIL (or if the file is missing / raises).

- [ ] **Step 1: Write the failing tests**

```python
"""#73: run_repro.py runs /tmp/repro.py and prints PASS or FAIL."""
import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "agents" / "repro_before_edit" / "run_repro.py"


def _run(repro: Path) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["REPRO_PATH"] = str(repro)
    return subprocess.run(
        [sys.executable, str(RUNNER)],
        capture_output=True,
        text=True,
        env=env,
    )


def test_pass_prints_pass_and_exits_zero(tmp_path):
    repro = tmp_path / "repro.py"
    repro.write_text("raise SystemExit(0)\n")
    r = _run(repro)
    assert r.stdout.strip().splitlines()[-1] == "PASS"
    assert r.returncode == 0


def test_fail_prints_fail_and_exits_one(tmp_path):
    repro = tmp_path / "repro.py"
    repro.write_text("raise SystemExit(1)\n")
    r = _run(repro)
    assert r.stdout.strip().splitlines()[-1] == "FAIL"
    assert r.returncode == 1


def test_missing_file_prints_fail(tmp_path):
    r = _run(tmp_path / "nope.py")
    assert r.stdout.strip().splitlines()[-1] == "FAIL"
    assert r.returncode == 1
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_run_repro.py -v`  
Expected: FAIL (runner missing or import error)

- [ ] **Step 3: Write minimal `run_repro.py`**

```python
"""Run /tmp/repro.py and print PASS or FAIL. Used via run_skill_script (#73)."""
from __future__ import annotations

import os
import runpy
import sys

DEFAULT = "/tmp/repro.py"


def main(argv: list[str] | None = None) -> int:
    path = os.environ.get("REPRO_PATH") or DEFAULT
    try:
        runpy.run_path(path, run_name="__main__")
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
        if code == 0:
            print("PASS")
            return 0
        print("FAIL")
        return 1
    except Exception:
        print("FAIL")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_run_repro.py -v`  
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add tests/test_run_repro.py agents/repro_before_edit/run_repro.py
git commit -m "$(cat <<'EOF'
Add run_repro.py that prints PASS or FAIL for #73.

EOF
)"
```

---

### Task 3: `build_c32t6` + repro `build` — TDD

**Files:**
- Create: `tests/test_repro_before_edit_build.py`
- Create: `agents/repro_before_edit/build.py`

**Interfaces:**
- Consumes: `e8_scratch.build.build`, `OLD`/`NEW`; vendored `RUN_REPRO = Path(__file__).parent / "run_repro.py"`
- Produces:
  - `EVAL_C32T6: str` — exact YAML body for the four budget keys
  - `STEP5_OLD: str` — `5. Reproduce with a one-line ...`
  - `STEP5_NEW: str` — replacement step (heredoc + `run_skill_script` + re-run + quarter-time)
  - `build_c32t6(e8_dir: Path, out_dir: Path) -> None` — e8_scratch then eval_config only
  - `build(e8_dir: Path, out_dir: Path) -> None` — c32t6 + STEP5 swap + copy `run_repro.py`

**Prompt replacement (exact strings for the builder):**

```python
STEP5_OLD = (
    "5. Reproduce with a one-line `python3 -c` under `run_command` when cheap; "
    "otherwise trust the issue text."
)
STEP5_NEW = (
    "5. Before the first library edit, write `/tmp/repro.py` that fails on the issue's bug, "
    "using `run_command` with a heredoc (`cat > /tmp/repro.py <<'EOF'` ... `EOF`), never "
    "`write_file`. Run it with `run_skill_script` (`skill_name` `edit-fallback`, `file_path` "
    "`scripts/run_repro.py`, no other argument, never `args`). On FAIL, make the smallest edit; "
    "after each edit, run `scripts/run_repro.py` the same way. When it prints PASS, or when "
    "`get_status` shows less than a quarter of the time remains, `submit_patch`."
)
EVAL_C32T6 = """# 31B-e8-fix-c32t6 (ref 58685342): 32 calls, 6 minutes.
evaluation:
  timeout_seconds: 120
  max_tool_calls: 32
  max_time_minutes: 6.0
  max_turns: 80
"""
```

- [ ] **Step 1: Write the failing build tests**

```python
"""#73: repro pack = c32t6 + prompt step 5 + run_repro.py only."""
import filecmp
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "repro_build", ROOT / "agents" / "repro_before_edit" / "build.py"
)
rb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rb)

_es = importlib.util.spec_from_file_location(
    "e8_build", ROOT / "agents" / "e8_scratch" / "build.py"
)
eb = importlib.util.module_from_spec(_es)
_es.loader.exec_module(eb)

OLD = eb.OLD  # scratch sentence on af1e006


def _e8(tmp: Path) -> Path:
    d = tmp / "e8"
    scripts = d / "skills" / "edit-fallback" / "scripts"
    scripts.mkdir(parents=True)
    (d / "prompts").mkdir(parents=True)
    (d / "agent.yaml").write_text("name: a\nskills:\n  - skills/edit-fallback\n")
    (d / "eval_config.yaml").write_text(
        "evaluation:\n  timeout_seconds: 120\n  max_tool_calls: 36\n"
        "  max_time_minutes: 8.0\n  max_turns: 80\n"
    )
    (d / "skills" / "edit-fallback" / "SKILL.md").write_text("skill\n")
    (scripts / "install.py").write_text("# install\n")
    (scripts / "find.py").write_text("# find\n")
    (scripts / "edit.py").write_text("# edit\n")
    (d / "prompts" / "system.md").write_text(
        "intro\n" + OLD + "\n\n## Order\n" + rb.STEP5_OLD + "\n6. edit\n"
    )
    return d


def test_c32t6_only_changes_eval_config(tmp_path):
    src = _e8(tmp_path)
    out = tmp_path / "c32t6"
    rb.build_c32t6(src, out)
    eval_text = (out / "eval_config.yaml").read_text()
    assert "max_tool_calls: 32" in eval_text
    assert "max_time_minutes: 6.0" in eval_text
    assert "max_turns: 80" in eval_text
    assert "timeout_seconds: 120" in eval_text
    assert eb.NEW in (out / "prompts" / "system.md").read_text()
    assert rb.STEP5_OLD in (out / "prompts" / "system.md").read_text()
    assert not (out / "skills" / "edit-fallback" / "scripts" / "run_repro.py").exists()


def test_repro_differs_from_c32t6_only_in_prompt_and_runner(tmp_path):
    src = _e8(tmp_path)
    c32 = tmp_path / "c32t6"
    repro = tmp_path / "repro"
    rb.build_c32t6(src, c32)
    rb.build(src, repro)
    c32_files = {p.relative_to(c32) for p in c32.rglob("*") if p.is_file()}
    repro_files = {p.relative_to(repro) for p in repro.rglob("*") if p.is_file()}
    assert repro_files - c32_files == {Path("skills/edit-fallback/scripts/run_repro.py")}
    assert c32_files - repro_files == set()
    for rel in c32_files:
        if rel == Path("prompts/system.md"):
            continue
        assert filecmp.cmp(c32 / rel, repro / rel, shallow=False), rel
    prompt = (repro / "prompts" / "system.md").read_text()
    assert rb.STEP5_OLD not in prompt and rb.STEP5_NEW in prompt
    assert "run_command" in rb.STEP5_NEW and "/tmp/repro.py" in rb.STEP5_NEW
    assert "quarter" in rb.STEP5_NEW and "run_skill_script" in rb.STEP5_NEW
    assert (repro / "skills" / "edit-fallback" / "scripts" / "run_repro.py").read_bytes() == (
        rb.RUN_REPRO.read_bytes()
    )


def test_eval_matches_c32t6_constants():
    assert "max_tool_calls: 32" in rb.EVAL_C32T6
    assert "max_time_minutes: 6.0" in rb.EVAL_C32T6
    assert "max_turns: 80" in rb.EVAL_C32T6
    assert "timeout_seconds: 120" in rb.EVAL_C32T6
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_repro_before_edit_build.py -v`  
Expected: FAIL (build module missing)

- [ ] **Step 3: Write `agents/repro_before_edit/build.py`**

```python
"""Build the #73 repro-before-edit pack on top of 31B-e8-fix-c32t6.

    python agents/e8_scratch/build.py <af1e006 dir> <e8fix dir>   # optional if passing af1e006
    python agents/repro_before_edit/build.py <af1e006-or-e8fix dir> <out dir>

Input may be raw af1e006 (scratch sentence still OLD) or an already-built 31B-e8-fix tree
(NEW already present). build_c32t6 always goes through e8_scratch when OLD is present.
"""
from __future__ import annotations

import importlib.util
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUN_REPRO = HERE / "run_repro.py"

STEP5_OLD = (
    "5. Reproduce with a one-line `python3 -c` under `run_command` when cheap; "
    "otherwise trust the issue text."
)
STEP5_NEW = (
    "5. Before the first library edit, write `/tmp/repro.py` that fails on the issue's bug, "
    "using `run_command` with a heredoc (`cat > /tmp/repro.py <<'EOF'` ... `EOF`), never "
    "`write_file`. Run it with `run_skill_script` (`skill_name` `edit-fallback`, `file_path` "
    "`scripts/run_repro.py`, no other argument, never `args`). On FAIL, make the smallest edit; "
    "after each edit, run `scripts/run_repro.py` the same way. When it prints PASS, or when "
    "`get_status` shows less than a quarter of the time remains, `submit_patch`."
)
EVAL_C32T6 = """# 31B-e8-fix-c32t6 (ref 58685342): 32 calls, 6 minutes.
evaluation:
  timeout_seconds: 120
  max_tool_calls: 32
  max_time_minutes: 6.0
  max_turns: 80
"""


def _e8_scratch():
    path = ROOT / "agents" / "e8_scratch" / "build.py"
    spec = importlib.util.spec_from_file_location("e8_scratch_build", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _ensure_e8_fix(e8_dir: Path, staging: Path) -> Path:
    """Return a 31B-e8-fix tree: run e8_scratch when OLD is present, else copy as-is."""
    eb = _e8_scratch()
    prompt = (Path(e8_dir) / "prompts" / "system.md").read_text()
    if eb.OLD in prompt:
        eb.build(e8_dir, staging)
        return staging
    if eb.NEW not in prompt:
        raise ValueError("prompt is neither af1e006 nor 31B-e8-fix: scratch sentence missing")
    if staging.exists():
        shutil.rmtree(staging)
    shutil.copytree(e8_dir, staging, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    return staging


def build_c32t6(e8_dir: Path, out_dir: Path) -> None:
    e8_dir, out_dir = Path(e8_dir), Path(out_dir)
    staging = out_dir.parent / (out_dir.name + ".e8fix-staging")
    fix = _ensure_e8_fix(e8_dir, staging)
    if out_dir.exists():
        shutil.rmtree(out_dir)
    shutil.copytree(fix, out_dir, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    (out_dir / "eval_config.yaml").write_text(EVAL_C32T6)
    shutil.rmtree(staging, ignore_errors=True)


def build(e8_dir: Path, out_dir: Path) -> None:
    e8_dir, out_dir = Path(e8_dir), Path(out_dir)
    if not RUN_REPRO.is_file():
        raise ValueError(f"vendored run_repro.py missing: {RUN_REPRO}")
    staging = out_dir.parent / (out_dir.name + ".c32t6-staging")
    build_c32t6(e8_dir, staging)
    prompt = (staging / "prompts" / "system.md").read_text()
    if prompt.count(STEP5_OLD) != 1:
        raise ValueError("step 5 reproduce sentence is not in the prompt exactly once")
    if STEP5_NEW in prompt:
        raise ValueError("the repro step is already in the prompt")
    prompt = prompt.replace(STEP5_OLD, STEP5_NEW, 1)
    if out_dir.exists():
        shutil.rmtree(out_dir)
    shutil.copytree(staging, out_dir, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    (out_dir / "prompts" / "system.md").write_text(prompt)
    dest = out_dir / "skills" / "edit-fallback" / "scripts" / "run_repro.py"
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(RUN_REPRO, dest)
    shutil.rmtree(staging, ignore_errors=True)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("python agents/repro_before_edit/build.py <af1e006-or-e8fix dir> <out dir>")
    build(Path(sys.argv[1]), Path(sys.argv[2]))
    print(f"built {sys.argv[2]}")
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_run_repro.py tests/test_repro_before_edit_build.py tests/test_e8_scratch_build.py -v`  
Expected: all PASS

- [ ] **Step 5: Commit**

```bash
git add agents/repro_before_edit/build.py tests/test_repro_before_edit_build.py
git commit -m "$(cat <<'EOF'
Add repro_before_edit build on c32t6 for #73.

EOF
)"
```

---

### Task 4: Open the PR

**Files:**
- Create: `pull_requests/pr-private-<n>-review.md` after `gh pr create`

- [ ] **Step 1: Push and open the PR**

```bash
git push -u origin HEAD
gh pr create --title "000 US: reproduce the bug in /tmp/repro.py before the first edit" --body "$(cat <<'EOF'
## Summary
- Packable candidate on **31B-e8-fix-c32t6** (ref 58685342 budgets: 32 / 6.0 / 80 / 120): prompt step 5 writes `/tmp/repro.py` with `run_command` heredoc; `run_repro.py` prints PASS/FAIL.
- Diff vs c32t6: only `prompts/system.md` and `skills/edit-fallback/scripts/run_repro.py`.
- No Colab / Kaggle / GPU.

Closes #73.

## Test plan
- [x] `pytest tests/test_run_repro.py tests/test_repro_before_edit_build.py tests/test_e8_scratch_build.py`
- [ ] No model run

EOF
)"
```

- [ ] **Step 2: Write `pull_requests/pr-private-<n>-review.md`** with scope, diff contract, and “no GPU” note; commit and push.

---

## Spec coverage (self-review)

| Spec requirement | Task |
|------------------|------|
| Base e8_scratch / e532e35a… | 1, 3 |
| eval 32 / 6.0 / 80 / 120 | 3 |
| heredoc via run_command | 3 (`STEP5_NEW`) |
| runner PASS/FAIL only | 2 |
| invoke via run_skill_script | 3 |
| diff only prompt + run_repro.py | 3 |
| tests first | 2, 3 |
| no GPU / main unchanged | Global + 4 |
