"""The 31B-lean bundle: context discipline, reproducible zip (#132)."""
import importlib.util
import re
import sys
import zipfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "agents" / "31b_lean" / "package"
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("lean_build", ROOT / "agents" / "31b_lean" / "build.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)
FILES = ["agent.yaml", "configs/sampling.yaml", "eval_config.yaml", "prompts/system.md",
         "skills/edit-fallback/SKILL.md", "skills/edit-fallback/scripts/edit.py",
         "skills/edit-fallback/scripts/find.py", "skills/edit-fallback/scripts/install.py"]


def test_the_zip_holds_exactly_the_eight_files_and_is_reproducible(tmp_path):
    a, b = tmp_path / "a.zip", tmp_path / "b.zip"
    sha_a, sha_b = build.build(a), build.build(b)
    assert sha_a == sha_b
    assert sorted(zipfile.ZipFile(a).namelist()) == sorted(FILES)


def test_unused_parts_are_gone():
    agent = yaml.safe_load(re.sub(r"!include \S+", '""', (PKG / "agent.yaml").read_text()))
    assert "search_similar_code" not in agent["tools"]
    assert agent["skills"] == ["skills/edit-fallback"]
    prompt = (PKG / "prompts" / "system.md").read_text()
    assert "search_similar_code" not in prompt and "pipeline-doctor" not in prompt


def test_budgets_and_the_short_turn_rule():
    ev = yaml.safe_load((PKG / "eval_config.yaml").read_text())["evaluation"]
    assert (ev["max_tool_calls"], ev["max_time_minutes"]) == (34, 7.0)
    prompt = (PKG / "prompts" / "system.md").read_text()
    assert "write at most one short sentence" in prompt
    assert "Never copy code you have" in prompt
    assert "find.py --issue" in prompt


def test_split_turn_counts_message_and_copied_code():
    spec2 = importlib.util.spec_from_file_location("tot", ROOT / "analysis" / "turn_output_tokens.py")
    tot = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(tot)
    msg = "I read it.\n```python\nx = 1\n```"
    m, c = tot.split_turn(100, msg)
    assert round(m, 1) == round(len(msg) / 3.6, 1) and round(c, 1) == round(len("```python\nx = 1\n```") / 3.6, 1)
    assert tot.split_turn(2, "a" * 100) == (2, 0)
