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