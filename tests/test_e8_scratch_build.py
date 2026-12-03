"""#31: 31B-e8 with one sentence changed: scratch scripts go to /tmp with run_command, since write_file refuses /tmp."""
import filecmp
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("e8_build", ROOT / "agents" / "e8_scratch" / "build.py")
eb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(eb)

OLD = ("code. Put any scratch script in `/tmp`, never in `/workspace`, or delete it before `submit_patch`\n"
       "(untracked files in `/workspace` go into the patch).")


def _e8(tmp: Path) -> Path:
    d = tmp / "e8"
    (d / "prompts").mkdir(parents=True)
    (d / "skills" / "edit-fallback").mkdir(parents=True)
    (d / "agent.yaml").write_text("name: a\n")
    (d / "eval_config.yaml").write_text("max_time_minutes: 8.0\n")
    (d / "skills" / "edit-fallback" / "SKILL.md").write_text("skill\n")
    (d / "prompts" / "system.md").write_text("intro\n" + OLD + "\n\n## Editing\nmore\n")
    return d


def test_only_the_scratch_sentence_changes(tmp_path):
    out = tmp_path / "out"
    eb.build(_e8(tmp_path), out)
    prompt = (out / "prompts" / "system.md").read_text()
    assert OLD not in prompt and eb.NEW in prompt
    assert prompt == (tmp_path / "e8" / "prompts" / "system.md").read_text().replace(OLD, eb.NEW)
    for f in ("agent.yaml", "eval_config.yaml", "skills/edit-fallback/SKILL.md"):
        assert filecmp.cmp(tmp_path / "e8" / f, out / f, shallow=False), f


def test_the_new_sentence_says_how():
    assert "run_command" in eb.NEW and "write_file" in eb.NEW and "/tmp" in eb.NEW
    assert "untracked files in `/workspace` go into the patch" in eb.NEW


def test_a_prompt_without_the_sentence_is_refused(tmp_path):
    d = _e8(tmp_path)
    (d / "prompts" / "system.md").write_text("intro\n")
    with pytest.raises(ValueError):
        eb.build(d, tmp_path / "out")
