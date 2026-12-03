"""#44: 31B-e8-fix with find.py's function block. Built from 31B-e8 (af1e006): the e8_scratch prompt sentence (PR 32)
and this repository's find.py; every other file is af1e006's."""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("e8_fn_build", ROOT / "agents" / "e8_fn" / "build.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)

OLD = build.OLD


def _e8(tmp_path):
    d = tmp_path / "e8"
    (d / "prompts").mkdir(parents=True)
    (d / "skills" / "edit-fallback" / "scripts").mkdir(parents=True)
    (d / "prompts" / "system.md").write_text("Before.\ncode. " + OLD.split("code. ", 1)[1] + "\nAfter.\n")
    (d / "skills" / "edit-fallback" / "scripts" / "find.py").write_text("# old find.py\n")
    (d / "skills" / "edit-fallback" / "scripts" / "edit.py").write_text("# edit.py\n")
    (d / "agent.yaml").write_text("name: a\n")
    return d


def test_build_applies_the_scratch_sentence_and_the_new_find_py_only(tmp_path):
    out = tmp_path / "out"
    build.build(_e8(tmp_path), out)
    prompt = (out / "prompts" / "system.md").read_text()
    assert build.NEW in prompt and OLD not in prompt
    shipped = (out / "skills" / "edit-fallback" / "scripts" / "find.py").read_text()
    assert shipped == (ROOT / "skills" / "edit-fallback" / "scripts" / "find.py").read_text()
    assert "Functions to read first:" in shipped
    assert (out / "skills" / "edit-fallback" / "scripts" / "edit.py").read_text() == "# edit.py\n"
    assert (out / "agent.yaml").read_text() == "name: a\n"


def test_build_refuses_a_prompt_without_the_sentence(tmp_path):
    d = _e8(tmp_path)
    (d / "prompts" / "system.md").write_text("no sentence here\n")
    try:
        build.build(d, tmp_path / "out")
    except ValueError:
        return
    raise AssertionError("expected ValueError")
