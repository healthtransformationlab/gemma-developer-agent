"""31B-c36t6-locator: 58752620's package with 36 calls in place of 32, the same 6-minute cap; reproducible zip (#150)."""
import hashlib
import importlib.util
import sys
import zipfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "agents" / "31b_c36t6_locator" / "package"
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("c36t6_build", ROOT / "agents" / "31b_c36t6_locator" / "build.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)

# sha256 (first 16 hex) of each file in 58752620's zip (15902bbc), every file but eval_config.yaml
LOCATOR_FILES = {
    "agent.yaml": "e762b9d876a182c3",
    "configs/sampling.yaml": "4003a3f5fde51c4f",
    "prompts/analyzer.md": "bb4881ce3a09b8d2",
    "prompts/system.md": "8598eeb34b2ca085",
    "skills/edit-fallback/SKILL.md": "a3de94f74b1b3e4f",
    "skills/edit-fallback/scripts/edit.py": "efd23fbc6a0d3297",
    "skills/edit-fallback/scripts/find.py": "8a9239af9968a11f",
    "skills/edit-fallback/scripts/install.py": "31ea5376052fb731",
    "skills/pipeline-doctor/SKILL.md": "780fcf47cf1d76d4",
    "skills/pipeline-doctor/resources/ladder.md": "f8bd9da97f6f6d87",
    "skills/pipeline-doctor/scripts/classify.py": "0b1407fe881a9269",
    "sub_agents/code_analyzer.yaml": "1b0bb49372665bbd",
}


def test_two_builds_are_identical_and_hold_the_thirteen_files(tmp_path):
    a, b = tmp_path / "a.zip", tmp_path / "b.zip"
    assert build.build(a) == build.build(b)
    assert sorted(zipfile.ZipFile(a).namelist()) == sorted([*LOCATOR_FILES, "eval_config.yaml"])


def test_every_file_but_eval_config_is_58752620s():
    for name, sha in LOCATOR_FILES.items():
        assert hashlib.sha256((PKG / name).read_bytes()).hexdigest()[:16] == sha, name


def test_the_budget_is_36_calls_and_6_minutes():
    ev = yaml.safe_load((PKG / "eval_config.yaml").read_text())["evaluation"]
    assert (ev["max_tool_calls"], ev["max_time_minutes"], ev["max_turns"], ev["timeout_seconds"]) == (36, 6.0, 80, 120)


def test_the_locator_line_is_in_the_prompt():
    assert "find.py --issue" in (PKG / "prompts" / "system.md").read_text()
