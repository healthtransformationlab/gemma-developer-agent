"""The kept public policy is six tools, 28 calls, 60-second commands, and an 8192-token ceiling.

The three changes that same author dropped, and the still-unscored jump to 40 calls, are absent.
"""
import filecmp
import importlib.util
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def _load(path: Path):
    class _Loader(yaml.SafeLoader):
        pass

    _Loader.add_constructor("!include", lambda loader, node: loader.construct_scalar(node))
    return yaml.load(path.read_text(), _Loader)
_spec = importlib.util.spec_from_file_location(
    "repair_build", ROOT / "agents" / "repair_incumbent" / "build.py"
)
rb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rb)

FILES = ("agent.yaml", "eval_config.yaml", "configs/sampling.yaml", "prompts/system.md")
SIX = ["run_command", "read_file", "edit_file", "write_file", "get_status", "submit_patch"]


def test_the_build_is_the_four_files_and_repeats(tmp_path):
    rb.build(tmp_path / "a")
    rb.build(tmp_path / "b")
    for name in FILES:
        assert (tmp_path / "a" / name).is_file(), name
        assert filecmp.cmp(tmp_path / "a" / name, tmp_path / "b" / name, shallow=False), name
        assert filecmp.cmp(ROOT / "agents" / "repair_incumbent" / name, tmp_path / "a" / name, shallow=False)


def test_six_tools_one_31b_and_no_adapter_or_graph():
    agent = _load(ROOT / "agents" / "repair_incumbent" / "agent.yaml")
    assert agent["model"] == "gemma-4-31b-it-qat-w4a16-ct"
    assert "adapter" not in agent and "skills" not in agent and "sub_agents" not in agent
    assert agent["tools"] == SIX


def test_the_budget_is_the_kept_one_not_the_unscored_40():
    ev = yaml.safe_load((ROOT / "agents" / "repair_incumbent" / "eval_config.yaml").read_text())["evaluation"]
    assert ev == {
        "timeout_seconds": 60,
        "max_tool_calls": 28,
        "max_time_minutes": 8,
        "max_turns": 80,
    }


def test_the_output_ceiling_stays_at_the_kept_8192():
    sampling = yaml.safe_load((ROOT / "agents" / "repair_incumbent" / "configs" / "sampling.yaml").read_text())
    assert sampling["temperature"] == 0.2
    assert sampling["max_output_tokens"] == 8192
    assert sampling["thinking_config"]["thinking_budget"] == 4096


def test_the_prompt_states_the_kept_policy_and_not_the_dropped_paragraph():
    text = (ROOT / "agents" / "repair_incumbent" / "prompts" / "system.md").read_text()
    assert "{problem_description}" in text and "{hints?}" in text
    assert "four paid calls and 75 seconds" in text
    assert "After the last edit, not an earlier one" in text
    assert "Do not run a full suite" in text
    assert "get_code_neighbors" in text and "Do not call" in text
    assert "new-file verification" not in text
