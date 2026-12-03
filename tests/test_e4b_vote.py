"""#168: E4B-vote, three short attempts and an agreement vote over their patches, at zero thinking."""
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
PKG = ROOT / "agents" / "e4b_vote" / "package"
SCRIPT = PKG / "skills" / "attempt" / "scripts" / "attempt.py"

sys.dont_write_bytecode = True   # a .pyc in the package would be refused by the competition
_spec = importlib.util.spec_from_file_location("e4b_vote_attempt", SCRIPT)
attempt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(attempt)


def _git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True).stdout


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "workspace"
    (r / "pkg").mkdir(parents=True)
    (r / "pkg" / "mod.py").write_text("def f(x):\n    return x\n")
    (r / "tests").mkdir()
    (r / "tests" / "test_mod.py").write_text("def test_f():\n    pass\n")
    _git(r, "init", "-q")
    _git(r, "-c", "user.email=a@b", "-c", "user.name=a", "add", "-A")
    _git(r, "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-qm", "base")
    _git(r, "tag", "_swegemma_baseline")
    return r


def run(repo, command, tmp_path, env_extra=None):
    """Run the skill's no-argument script for a command (start.py or vote.py) as the harness does: from a temporary
    folder, with the shell's PWD set to the workspace. A dict `args` breaks the small model's tool calls (#168)."""
    elsewhere = tmp_path / "skill_tmp"
    elsewhere.mkdir(exist_ok=True)
    env = {**os.environ, "PWD": str(repo), "PYTHONDONTWRITEBYTECODE": "1", **(env_extra or {})}
    out = subprocess.run([sys.executable, str(SCRIPT.parent / f"{command}.py")], cwd=elsewhere, env=env,
                         capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return out.stdout

def edit(repo, body):
    (repo / "pkg" / "mod.py").write_text(body)


FIX_A = "def f(x):\n    return x + 1\n"
FIX_A_SPACED = "def f(x):\n    return x  +  1   # fixed\n"
FIX_B = "def f(x):\n    return x * 2\n"


def test_three_attempts_and_a_vote_apply_the_change_most_attempts_agree_on(repo, tmp_path):
    assert "Attempt 1 of 3" in run(repo, "start", tmp_path)
    edit(repo, FIX_A)
    assert "Attempt 2 of 3" in run(repo, "start", tmp_path)
    assert (repo / "pkg" / "mod.py").read_text() == "def f(x):\n    return x\n", "each attempt starts from the original"
    edit(repo, FIX_B)
    assert "Attempt 3 of 3" in run(repo, "start", tmp_path)
    edit(repo, FIX_A_SPACED)                                 # the same change as attempt 1, laid out differently
    out = run(repo, "vote", tmp_path)
    assert "VOTE: attempt 1 applied (2 of 3" in out
    assert (repo / "pkg" / "mod.py").read_text() == FIX_A
    assert _git(repo, "status", "--short").strip() == "M pkg/mod.py", "candidates live outside the patch"


def test_a_fourth_start_or_a_late_start_stops_and_applies_the_winner(repo, tmp_path):
    run(repo, "start", tmp_path)
    edit(repo, FIX_B)
    state_file = repo / ".git" / attempt.STATE_DIR / "state.json"
    state = json.loads(state_file.read_text())
    state["t0"] -= attempt.START_BY_SECONDS[2] + 1          # attempt 2 would start too late
    state_file.write_text(json.dumps(state))
    out = run(repo, "start", tmp_path)
    assert out.startswith("STOP.") and "attempt 1 applied" in out
    assert (repo / "pkg" / "mod.py").read_text() == FIX_B, "a late start keeps the work instead of resetting"
    assert run(repo, "start", tmp_path).startswith("STOP."), "once stopped, later attempts stop too"


def test_no_source_change_never_wins_and_leaves_the_tree_clean(repo, tmp_path):
    run(repo, "start", tmp_path)
    (repo / "tests" / "test_mod.py").write_text("def test_f():\n    assert True\n")   # a test-only change
    run(repo, "start", tmp_path)
    (repo / "scratch.py").write_text("print(1)\n")                                   # a top-level scratch file
    run(repo, "start", tmp_path)
    out = run(repo, "vote", tmp_path)
    assert "no attempt changed source code" in out
    assert _git(repo, "status", "--short").strip() == ""


def test_the_workspace_is_found_from_the_venv_layout_when_pwd_is_missing(repo, tmp_path):
    venv = repo.parent / "venv"
    venv.mkdir()
    env = {k: v for k, v in os.environ.items() if k != "PWD"}
    env["VIRTUAL_ENV"] = str(venv)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    elsewhere = tmp_path / "skill_tmp2"
    elsewhere.mkdir()
    out = subprocess.run([sys.executable, str(SCRIPT.parent / "start.py")], cwd=elsewhere, env=env,
                         capture_output=True, text=True)
    assert "Attempt 1 of 3" in out.stdout


def test_norm_ignores_layout_comments_tests_and_top_level_scratch():
    a = "diff --git a/pkg/m.py b/pkg/m.py\n--- a/pkg/m.py\n+++ b/pkg/m.py\n@@ -1 +1 @@\n-    return x\n+    return x + 1\n"
    b = a.replace("+    return x + 1", "+    return x  +  1  # note")
    t = "diff --git a/tests/test_m.py b/tests/test_m.py\n--- a/tests/test_m.py\n+++ b/tests/test_m.py\n@@ -1 +1 @@\n-a\n+b\n"
    s = "diff --git a/s.py b/s.py\nnew file mode 100644\n--- /dev/null\n+++ b/s.py\n@@ -0,0 +1 @@\n+print(1)\n"
    assert attempt.norm(a) == attempt.norm(b) and attempt.norm(a)
    assert attempt.norm(t) == () and attempt.norm(s) == ()
    assert attempt.choose([t, a, s, b]) == 1
    assert attempt.choose([t, s]) is None


def test_the_package_is_starters_fresh_solvers_without_submit_and_a_voter():
    root = yaml.safe_load((PKG / "agent.yaml").read_text())
    assert root["agent_class"] == "SequentialAgent"
    paths = [s["config_path"] for s in root["sub_agents"]]
    assert paths == ["sub_agents/starter_1.yaml", "sub_agents/solver_1.yaml", "sub_agents/starter_2.yaml",
                     "sub_agents/solver_2.yaml", "sub_agents/starter_3.yaml", "sub_agents/solver_3.yaml",
                     "sub_agents/voter.yaml", "sub_agents/submitter.yaml"]
    loader = yaml.SafeLoader
    loader.add_constructor("!include", lambda l, n: l.construct_scalar(n))
    for p in paths:
        agent = yaml.load((PKG / p).read_text(), Loader=loader)
        assert agent["model"] == "gemma-4-e4b-it-qat-w4a16-ct" and agent["include_contents"] == "none"
        if "starter" in p:   # a one-call agent, so the small model can't skip the reset (it did, as a solver's first call)
            assert agent.get("tools", []) == [] and agent["skills"] == ["skills/attempt"]
        elif "solver" in p:
            assert "submit_patch" not in agent["tools"] and "skills" not in agent
        elif "voter" in p:   # vote3: the voter called vote.py and submit_patch in one turn, and the patch taken was
            # attempt 3's tree, not the vote's winner, in all 4 tasks checked. Submitting is the next agent's only job.
            assert "submit_patch" not in agent.get("tools", []) and agent["skills"] == ["skills/attempt"]
        else:
            assert agent["tools"] == ["submit_patch"] and "skills" not in agent
    prompt = (PKG / "prompts" / "solver.md").read_text()
    assert "{problem_description}" in prompt and "{hints?}" in prompt, "fresh contexts need the issue in the prompt"
    assert "run_skill_script" not in prompt and "Never call submit_patch" in prompt and "STOP" in prompt
    for name, script in (("starter", "scripts/start.py"), ("voter", "scripts/vote.py")):
        text = (PKG / "prompts" / f"{name}.md").read_text()
        assert script in text and "never `args`" in text and "(" not in text.split(script)[0][-200:], \
            "describe the call in words: copied call syntax came out as text, not a tool call (#168)"
    assert "submit_patch" not in (PKG / "prompts" / "voter.md").read_text()
    assert "submit_patch" in (PKG / "prompts" / "submitter.md").read_text()
    sampling = yaml.safe_load((PKG / "configs" / "sampling.yaml").read_text())
    assert sampling["thinking_config"] == {"thinking_budget": 0, "include_thoughts": True}

def test_the_build_is_byte_identical_and_holds_only_allowed_files(tmp_path):
    spec = importlib.util.spec_from_file_location("e4b_vote_build", ROOT / "agents" / "e4b_vote" / "build.py")
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    a, b = build.build(tmp_path / "a.zip"), build.build(tmp_path / "b.zip")
    assert a == b
    names = zipfile.ZipFile(tmp_path / "a.zip").namelist()
    assert all(n.rsplit(".", 1)[-1] in ("yaml", "yml", "md", "txt", "py") for n in names), names
    assert "skills/attempt/scripts/attempt.py" in names and "agent.yaml" in names


def test_the_competition_compiler_accepts_the_built_package(tmp_path):
    compiler = pytest.importorskip("adk_submission.compiler")
    registry = pytest.importorskip("adk_submission.registry")

    spec = importlib.util.spec_from_file_location("e4b_vote_build", ROOT / "agents" / "e4b_vote" / "build.py")
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    build.build(tmp_path / "sub.zip")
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


def test_attempt_3_is_skipped_when_attempts_1_and_2_already_agree(repo, tmp_path):
    run(repo, "start", tmp_path)
    edit(repo, FIX_A)
    run(repo, "start", tmp_path)
    edit(repo, FIX_A_SPACED)
    out = run(repo, "start", tmp_path)
    assert out.startswith("STOP.") and "attempts 1 and 2 agree" in out
    assert (repo / "pkg" / "mod.py").read_text() == FIX_A


def test_the_vote_prints_every_attempt_for_grading_afterwards(repo, tmp_path):
    run(repo, "start", tmp_path)
    edit(repo, FIX_A)
    run(repo, "start", tmp_path)
    edit(repo, FIX_B)
    out = run(repo, "vote", tmp_path)
    assert "=== attempt 1 ===" in out and "+    return x + 1" in out
    assert "=== attempt 2 ===" in out and "+    return x * 2" in out
