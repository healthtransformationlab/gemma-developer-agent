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