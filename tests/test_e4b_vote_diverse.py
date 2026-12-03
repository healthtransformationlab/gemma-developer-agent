"""#172: E4B-vote-diverse, three full attempts with three different small-model setups, then a vote."""
import importlib.util
import os
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "agents" / "e4b_vote_diverse" / "package"
FULL = ROOT / "agents" / "e4b_vote_full" / "package"
PUB = ROOT / "agents" / "e4b_pub" / "package"
SCRIPTS = PKG / "skills" / "attempt" / "scripts"

sys.dont_write_bytecode = True   # a .pyc in the package would be refused by the competition
_spec = importlib.util.spec_from_file_location("e4b_vote_diverse_attempt", SCRIPTS / "attempt.py")
attempt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(attempt)

_loader = yaml.SafeLoader
_loader.add_constructor("!include", lambda l, n: l.construct_scalar(n))


def load(path):
    return yaml.load(path.read_text(), Loader=_loader)


SOLVERS = {"solver_pub": "../configs/sampling_pub.yaml", "solver_all": "../configs/sampling_all.yaml",
           "solver_pub_nothink": "../configs/sampling_nothink.yaml"}


def test_three_different_setups_run_in_order_then_a_voter_and_a_submitter():
    root = load(PKG / "agent.yaml")
    assert root["agent_class"] == "SequentialAgent" and root["name"] == "e4b_vote_diverse"
    assert [s["config_path"].split("/")[-1][:-5] for s in root["sub_agents"]] == [
        "starter_1", "solver_pub", "starter_2", "solver_all", "starter_3", "solver_pub_nothink", "voter", "submitter"]
    for name, sampling in SOLVERS.items():
        agent = load(PKG / "sub_agents" / f"{name}.yaml")
        assert agent["model"] == "gemma-4-e4b-it-qat-w4a16-ct" and agent["include_contents"] == "none"
        assert agent["generate_content_config"] == sampling and "submit_patch" not in agent["tools"]
    allc = load(PKG / "sub_agents" / "solver_all.yaml")
    assert allc["adapter"] == "copyfix" and allc["skills"] == ["skills/edit-fallback"]
    assert "adapter" not in load(PKG / "sub_agents" / "solver_pub.yaml")


def test_each_setups_sampling_is_its_own():
    pub = yaml.safe_load((PKG / "configs" / "sampling_pub.yaml").read_text())
    assert pub == yaml.safe_load((PUB / "configs" / "sampling.yaml").read_text())
    nothink = yaml.safe_load((PKG / "configs" / "sampling_nothink.yaml").read_text())
    assert nothink["thinking_config"] == {"thinking_budget": 0, "include_thoughts": True}
    assert {k: v for k, v in nothink.items() if k != "thinking_config"} == \
        {k: v for k, v in pub.items() if k != "thinking_config"}
    allc = yaml.safe_load((PKG / "configs" / "sampling_all.yaml").read_text())
    assert allc["max_output_tokens"] == 12288 and allc["thinking_config"]["thinking_budget"] == 4096


def test_the_prompts_reply_done_and_never_submit():
    for name in ("solver_pub.md", "solver_all.md"):
        text = (PKG / "prompts" / name).read_text()
        assert "{problem_description}" in text and "{hints?}" in text and "STOP" in text and "DONE" in text
        assert text.replace("Never call `submit_patch`", "").replace("Never call submit_patch", "") \
            .replace("Do not call submit_patch", "").count("submit_patch") == 0, name
    assert (PKG / "prompts" / "solver_pub.md").read_text() == (FULL / "prompts" / "solver.md").read_text()
    allp = (PKG / "prompts" / "solver_all.md").read_text()
    assert "edit-fallback" in allp and "code_analyzer" not in allp and "pipeline-doctor" not in allp


def test_the_budget_and_cutoffs():
    ev = yaml.safe_load((PKG / "eval_config.yaml").read_text())["evaluation"]
    assert ev == {"timeout_seconds": 240, "max_tool_calls": 100, "max_time_minutes": 9, "max_turns": 300}
    assert attempt.START_BY_SECONDS == {2: 170, 3: 330}


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "workspace"
    (r / "pkg").mkdir(parents=True)
    (r / "pkg" / "mod.py").write_text("def f(x):\n    return x\n")
    for args in (["init", "-q"], ["add", "-A"], ["-c", "user.email=a@b", "-c", "user.name=a", "commit", "-qm", "base"],
                 ["tag", "_swegemma_baseline"]):
        subprocess.run(["git", *args], cwd=r, check=True, capture_output=True)
    return r


def run(repo, command, tmp_path):
    elsewhere = tmp_path / "skill_tmp"
    elsewhere.mkdir(exist_ok=True)
    env = {**os.environ, "PWD": str(repo), "PYTHONDONTWRITEBYTECODE": "1"}
    out = subprocess.run([sys.executable, str(SCRIPTS / f"{command}.py")], cwd=elsewhere, env=env,
                         capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return out.stdout


BROKEN = "def f(x):\n    return x +\n"            # a syntax error
GOOD = "def f(x):\n    return x + 1\n"


def test_compile_check_on_the_choice(repo):
    bad = "diff --git a/pkg/mod.py b/pkg/mod.py\n--- a/pkg/mod.py\n+++ b/pkg/mod.py\n@@ -1,2 +1,2 @@\n def f(x):\n-    return x\n+    return x +\n"
    good = bad.replace("+    return x +\n", "+    return x + 1\n")
    assert attempt.compiles(str(repo), good) and not attempt.compiles(str(repo), bad)

    class S:
        def candidates(self):
            return [bad, bad, good]
    out = attempt.apply_winner(str(repo), S())
    assert out.startswith("attempt 3 applied") and "1 of 3 compile" in out
    assert (repo / "pkg" / "mod.py").read_text() == GOOD

    class T:
        def candidates(self):
            return [bad, bad]
    assert attempt.apply_winner(str(repo), T()).startswith("attempt 1 applied (2 of 2"), "none compile: plain vote"


def _build(tmp_path, name):
    spec = importlib.util.spec_from_file_location("e4b_vote_diverse_build", ROOT / "agents" / "e4b_vote_diverse" / "build.py")
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    return build.build(tmp_path / name)


def test_the_build_is_byte_identical_and_holds_only_allowed_files(tmp_path):
    assert _build(tmp_path, "a.zip") == _build(tmp_path, "b.zip")
    names = zipfile.ZipFile(tmp_path / "a.zip").namelist()
    assert all(n.rsplit(".", 1)[-1] in ("yaml", "yml", "md", "txt", "py", "json", "safetensors") for n in names), names
    for need in ("adapters/copyfix/adapter_model.safetensors", "skills/edit-fallback/scripts/edit.py",
                 "skills/attempt/scripts/vote.py", "configs/control.yaml"):
        assert need in names


def test_the_competition_compiler_accepts_the_built_package(tmp_path):
    compiler = pytest.importorskip("adk_submission.compiler")
    registry = pytest.importorskip("adk_submission.registry")
    _build(tmp_path, "sub.zip")
    unpacked = tmp_path / "sub"
    zipfile.ZipFile(tmp_path / "sub.zip").extractall(unpacked)
    tools = {}
    for name in ("run_command", "read_file", "edit_file", "write_file", "get_status", "submit_patch",
                 "search_similar_code"):
        fn = lambda *a, **k: {}
        fn.__name__ = name
        tools[name] = fn
    models = registry.ModelRegistry()
    models.register("gemma-4-e4b-it-qat-w4a16-ct", "openai/gemma-4-e4b-it-qat-w4a16-ct")
    agent = compiler.compile_submission(unpacked, tool_registry=tools, model_registry=models)
    assert [a.name for a in agent.sub_agents] == ["starter_1", "solver_pub", "starter_2", "solver_all", "starter_3",
                                                  "solver_pub_nothink", "voter", "submitter"]
