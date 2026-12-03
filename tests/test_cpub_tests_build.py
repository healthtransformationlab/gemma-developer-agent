"""#27: the combined agent is the public bundle with one section of ours and our skill, nothing else changed.

The public bundle's files are never committed (its notebook states no licence), so the test builds from a made-up
bundle with the same shape: four files, a prompt whose steps are ### 1. to ### 4.
"""
import filecmp
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("cpub_build", ROOT / "agents" / "cpub_tests" / "build.py")
cb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cb)

FILES = ("agent.yaml", "eval_config.yaml", "configs/sampling.yaml", "prompts/system.md")


def _public(tmp: Path) -> Path:
    pub = tmp / "public"
    (pub / "configs").mkdir(parents=True)
    (pub / "prompts").mkdir()
    (pub / "agent.yaml").write_text("name: demo_agent\nmodel: m\ninstruction: !include prompts/system.md\n"
                                    "tools:\n  - run_command\n  - submit_patch\n"
                                    "generate_content_config: !include configs/sampling.yaml\n")
    (pub / "eval_config.yaml").write_text("max_tool_calls: 28\n")
    (pub / "configs" / "sampling.yaml").write_text("temperature: 0.0\n")
    (pub / "prompts" / "system.md").write_text("# Demo\n\n### 1. Find\nfind it\n\n### 2. Fix\nfix it\n\n"
                                               "### 3. Test\ntest it\n\n### 4. Submit\nsubmit it\n\n## Budget\nsmall\n")
    return pub


def _skill(tmp: Path) -> Path:
    s = tmp / "skill" / "edit-fallback"
    (s / "scripts").mkdir(parents=True)
    (s / "SKILL.md").write_text("---\nname: edit-fallback\n---\n")
    for f in ("install.py", "find.py", "edit.py"):
        (s / "scripts" / f).write_text(f"# {f}\n")
    return s


def test_the_section_goes_right_before_step_4(tmp_path):
    out = tmp_path / "out"
    cb.build(_public(tmp_path), _skill(tmp_path), out)
    prompt = (out / "prompts" / "system.md").read_text()
    section = (ROOT / "agents" / "cpub_tests" / "section.md").read_text().strip()
    assert prompt.index("### 3. Test") < prompt.index(section) < prompt.index("### 4. Submit")
    assert prompt.replace(section + "\n\n", "") == (tmp_path / "public" / "prompts" / "system.md").read_text()


def test_the_section_names_the_tests_command_and_the_install():
    section = (ROOT / "agents" / "cpub_tests" / "section.md").read_text()
    assert "find.py --tests" in section and "scripts/install.py" in section and "edit-fallback" in section
    assert "never `args`" in section, "the install takes no arguments (#156)"


def test_agent_yaml_gains_the_skill_and_nothing_else(tmp_path):
    out = tmp_path / "out"
    cb.build(_public(tmp_path), _skill(tmp_path), out)
    before = (tmp_path / "public" / "agent.yaml").read_text()
    after = (out / "agent.yaml").read_text()
    assert after == before.rstrip("\n") + "\nskills:\n  - skills/edit-fallback\n"
    for f in ("SKILL.md", "scripts/install.py", "scripts/find.py", "scripts/edit.py"):
        assert (out / "skills" / "edit-fallback" / f).is_file(), f


def test_the_other_files_are_unchanged_and_the_build_repeats(tmp_path):
    pub, skill = _public(tmp_path), _skill(tmp_path)
    cb.build(pub, skill, tmp_path / "a")
    cb.build(pub, skill, tmp_path / "b")
    for f in ("eval_config.yaml", "configs/sampling.yaml"):
        assert filecmp.cmp(pub / f, tmp_path / "a" / f, shallow=False), f
    for f in FILES:
        assert filecmp.cmp(tmp_path / "a" / f, tmp_path / "b" / f, shallow=False), f


def test_a_prompt_without_step_4_is_refused(tmp_path):
    pub = _public(tmp_path)
    (pub / "prompts" / "system.md").write_text("# Demo\nno steps\n")
    try:
        cb.build(pub, _skill(tmp_path), tmp_path / "out")
    except ValueError as e:
        assert "### 4." in str(e)
    else:
        raise AssertionError("a prompt with no ### 4. heading must be refused, not built")
