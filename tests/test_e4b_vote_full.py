"""#170: E4B-vote-full, three full E4B-pub attempts and a vote, with the budget to fit them."""
import importlib.util
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "agents" / "e4b_vote_full" / "package"
VOTE = ROOT / "agents" / "e4b_vote" / "package"
PUB = ROOT / "agents" / "e4b_pub" / "package"
SCRIPTS = PKG / "skills" / "attempt" / "scripts"

sys.dont_write_bytecode = True   # a .pyc in the package would be refused by the competition
_spec = importlib.util.spec_from_file_location("e4b_vote_full_attempt", SCRIPTS / "attempt.py")
attempt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(attempt)

_loader = yaml.SafeLoader
_loader.add_constructor("!include", lambda l, n: l.construct_scalar(n))


def load(path):
    return yaml.load(path.read_text(), Loader=_loader)


def test_the_task_budget_fits_three_full_attempts():
    ev = yaml.safe_load((PKG / "eval_config.yaml").read_text())["evaluation"]
    assert ev == {"timeout_seconds": 240, "max_tool_calls": 100, "max_time_minutes": 9, "max_turns": 300}
    assert attempt.ATTEMPTS == 3 and attempt.START_BY_SECONDS == {2: 170, 3: 330}


def test_each_attempt_is_e4b_pubs_own_and_the_control_agents_run_without_thinking():
    root = load(PKG / "agent.yaml")
    assert root["agent_class"] == "SequentialAgent" and root["name"] == "e4b_vote_full"
    assert [s["config_path"] for s in root["sub_agents"]] == [s["config_path"] for s in load(VOTE / "agent.yaml")["sub_agents"]]
    sampling = (PKG / "configs" / "sampling.yaml").read_text()
    assert sampling == (PUB / "configs" / "sampling.yaml").read_text(), "an attempt samples as E4B-pub does"
    assert yaml.safe_load((PKG / "configs" / "control.yaml").read_text())["thinking_config"]["thinking_budget"] == 0
    for p in sorted((PKG / "sub_agents").glob("*.yaml")):
        cfg = load(p)["generate_content_config"]
        assert cfg == ("../configs/sampling.yaml" if p.stem.startswith("solver") else "../configs/control.yaml"), p.name


def test_the_solver_prompt_is_e4b_pubs_procedure_without_submitting():
    solver = (PKG / "prompts" / "solver.md").read_text()
    pub = (PUB / "prompts" / "system.md").read_text()
    for section in ("## 1. Extract", "## 2. Locate", "## 3. Edit", "## 4. Verify"):
        body = pub[pub.index(section):pub.index("\n## ", pub.index(section) + 4)]
        assert body in solver, section
    assert pub[pub.index("# DECISION RULES"):] in solver
    assert "{problem_description}" in solver and "{hints?}" in solver
    assert "28 tool calls and 8 minutes in total" not in solver and "About 28 tool calls and 3 minutes" in solver
    assert "Never call submit_patch" in solver and "Do not call submit_patch" in solver
    assert "Call `submit_patch`" not in solver and "run_skill_script" not in solver and "STOP" in solver


def test_the_attempt_skill_is_e4b_votes_with_only_the_cutoffs_changed():
    mine = (SCRIPTS / "attempt.py").read_text().splitlines()
    theirs = (VOTE / "skills" / "attempt" / "scripts" / "attempt.py").read_text().splitlines()
    diff = [(a, b) for a, b in zip(mine, theirs) if a != b]
    assert len(mine) == len(theirs) and len(diff) == 1 and diff[0][0].startswith("START_BY_SECONDS")
    for name in ("start.py", "vote.py", "../SKILL.md"):
        assert (SCRIPTS / name).read_text() == (VOTE / "skills" / "attempt" / "scripts" / name).read_text()
    for name in ("starter.md", "voter.md", "submitter.md"):
        assert (PKG / "prompts" / name).read_text() == (VOTE / "prompts" / name).read_text()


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


@pytest.mark.parametrize("seconds,starts", [(169, True), (171, False)])
def test_attempt_2_starts_only_within_170_seconds(repo, tmp_path, seconds, starts):
    run(repo, "start", tmp_path)
    (repo / "pkg" / "mod.py").write_text("def f(x):\n    return x + 1\n")
    state_file = repo / ".git" / attempt.STATE_DIR / "state.json"
    state = json.loads(state_file.read_text())
    state["t0"] -= seconds
    state_file.write_text(json.dumps(state))
    out = run(repo, "start", tmp_path)
    assert out.startswith("Attempt 2 of 3") if starts else out.startswith("STOP.")


def _build(tmp_path, name):
    spec = importlib.util.spec_from_file_location("e4b_vote_full_build", ROOT / "agents" / "e4b_vote_full" / "build.py")
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    return build.build(tmp_path / name)


def test_the_build_is_byte_identical_and_holds_only_allowed_files(tmp_path):
    assert _build(tmp_path, "a.zip") == _build(tmp_path, "b.zip")
    names = zipfile.ZipFile(tmp_path / "a.zip").namelist()
    assert all(n.rsplit(".", 1)[-1] in ("yaml", "yml", "md", "txt", "py") for n in names), names
    assert "configs/control.yaml" in names and "skills/attempt/scripts/vote.py" in names


def test_the_competition_compiler_accepts_the_built_package(tmp_path):
    compiler = pytest.importorskip("adk_submission.compiler")
    registry = pytest.importorskip("adk_submission.registry")
    _build(tmp_path, "sub.zip")
    unpacked = tmp_path / "sub"
    zipfile.ZipFile(tmp_path / "sub.zip").extractall(unpacked)
    tools = {}
    for name in ("run_command", "read_file", "edit_file", "write_file", "get_status", "submit_patch"):
        fn = lambda *a, **k: {}
        fn.__name__ = name
        tools[name] = fn
    models = registry.ModelRegistry()
    models.register("gemma-4-e4b-it-qat-w4a16-ct", "openai/gemma-4-e4b-it-qat-w4a16-ct")
    agent = compiler.compile_submission(unpacked, tool_registry=tools, model_registry=models)
    assert [a.name for a in agent.sub_agents] == ["starter_1", "solver_1", "starter_2", "solver_2", "starter_3", "solver_3",
                                                  "voter", "submitter"]
