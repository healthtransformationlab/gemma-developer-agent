"""#183: E4B-mobius-max is the Mobius study's max scaffold, unchanged except the model, on the competition E4B."""
import importlib.util
import sys
import zipfile
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "agents" / "e4b_mobius_max" / "package"
MODEL = "gemma-4-e4b-it-qat-w4a16-ct"
sys.dont_write_bytecode = True

_loader = yaml.SafeLoader
_loader.add_constructor("!include", lambda l, n: l.construct_scalar(n))


def load(path):
    return yaml.load(path.read_text(), Loader=_loader)


def test_the_main_agent_is_the_studys_max_level_on_e4b():
    agent = load(PKG / "agent.yaml")
    assert agent["model"] == MODEL and "adapter" not in agent
    names = [t if isinstance(t, str) else "agent_tool" for t in agent["tools"]]
    assert names == ["run_command", "read_file", "edit_file", "write_file", "get_status", "submit_patch",
                     "get_code_neighbors", "search_similar_code", "get_code_subgraph", "agent_tool"]
    assert agent["tools"][-1]["agent_tool"] == {"config_path": "sub_agents/code_analyzer.yaml", "skip_summarization": True}


def test_the_analyzer_is_the_competition_samples_on_e4b_without_its_31b_adapter():
    sub = load(PKG / "sub_agents" / "code_analyzer.yaml")
    assert sub["model"] == MODEL and "adapter" not in sub
    assert sub["tools"] == ["read_file", "search_similar_code", "get_code_neighbors", "get_code_subgraph"]
    assert sub["instruction"] == "../prompts/analyzer.md"
    assert (PKG / "prompts" / "analyzer.md").read_text().startswith("You are a specialized code analysis sub-agent.")


CONTEXT_TOKENS = 32768          # the competition's vLLM max_model_len
LARGEST_PROMPT_TOKENS = 15710   # largest per-call prompt in devset-e4b-mobius-max-k's 298 calls (#183)
LARGEST_OUTPUT_TOKENS = 5124    # largest per-call output in the same run


def test_the_studys_sampling_budgets_and_nine_rule_prompt():
    assert yaml.safe_load((PKG / "configs" / "sampling.yaml").read_text()) == {
        "temperature": 1.0, "top_p": 0.95, "max_output_tokens": 8192,
        "thinking_config": {"thinking_budget": 4096, "include_thoughts": True}}
    assert yaml.safe_load((PKG / "eval_config.yaml").read_text())["evaluation"] == {
        "timeout_seconds": 150, "max_tool_calls": 50, "max_time_minutes": 6, "max_turns": 80}
    prompt = (PKG / "prompts" / "system.md").read_text()
    assert prompt.startswith("You are an autonomous software engineer.") and "## Rules" in prompt
    assert all(f"\n{n}. " in prompt for n in range(1, 10)) and "\n10. " not in prompt
    notice = (PKG / "NOTICE.md").read_text()
    assert "Apache License, Version 2.0" in notice and "7356b06" in notice
    assert "max_output_tokens" in notice and "8192" in notice, "the one change from the study is stated"


def test_the_output_cap_leaves_room_for_every_recorded_prompt_and_answer():
    """#183: at the study's 16384 the server refused any prompt over 16384 tokens (fastapi_15280 ended so, and 17 of 23
    tasks came within 2000 tokens of it). The cap must fit the largest recorded answer and leave the largest recorded
    prompt a margin of at least half again."""
    cap = yaml.safe_load((PKG / "configs" / "sampling.yaml").read_text())["max_output_tokens"]
    assert cap >= LARGEST_OUTPUT_TOKENS
    assert CONTEXT_TOKENS - cap >= LARGEST_PROMPT_TOKENS * 1.5


def _build(tmp_path, name):
    spec = importlib.util.spec_from_file_location("e4b_mobius_max_build", ROOT / "agents" / "e4b_mobius_max" / "build.py")
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    return build.build(tmp_path / name)


def test_the_build_is_byte_identical_and_holds_only_allowed_files(tmp_path):
    assert _build(tmp_path, "a.zip") == _build(tmp_path, "b.zip")
    names = zipfile.ZipFile(tmp_path / "a.zip").namelist()
    assert all(n.rsplit(".", 1)[-1] in ("yaml", "yml", "md", "txt", "py", "json", "safetensors") for n in names), names
    assert sorted(names) == ["NOTICE.md", "agent.yaml", "configs/sampling.yaml", "eval_config.yaml",
                             "prompts/analyzer.md", "prompts/system.md", "sub_agents/code_analyzer.yaml"]


def test_the_competition_compiler_accepts_the_built_package(tmp_path):
    compiler = pytest.importorskip("adk_submission.compiler")
    registry = pytest.importorskip("adk_submission.registry")
    _build(tmp_path, "sub.zip")
    unpacked = tmp_path / "sub"
    zipfile.ZipFile(tmp_path / "sub.zip").extractall(unpacked)
    tools = {}
    for name in ("run_command", "read_file", "edit_file", "write_file", "get_status", "submit_patch",
                 "get_code_neighbors", "search_similar_code", "get_code_subgraph"):
        fn = lambda *a, **k: {}
        fn.__name__ = name
        tools[name] = fn
    models = registry.ModelRegistry()
    models.register(MODEL, f"openai/{MODEL}")
    agent = compiler.compile_submission(unpacked, tool_registry=tools, model_registry=models)
    assert agent.name == "swe_agent_max"
