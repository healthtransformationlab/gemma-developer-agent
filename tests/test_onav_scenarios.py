"""The open-navigator scenarios aid (aids/onav-scenarios, issue 10): every scenario's test fails with its bug and
passes with its fix, and every fix is small. Skipped where the app's libraries are not installed."""
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
AID = ROOT / "aids" / "onav-scenarios"
NEEDS = ("fastapi", "httpx", "requests", "rich", "pydantic")


@pytest.mark.skipif(any(importlib.util.find_spec(m) is None for m in NEEDS), reason="the app's libraries are missing")
def test_every_scenario_fails_with_its_bug_and_passes_with_its_fix():
    r = subprocess.run([sys.executable, str(AID / "build_tasks.py"), "--check"], capture_output=True, text=True,
                       timeout=600)
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.count("fails with the bug True, passes with the fix True") == 10


def test_the_aid_is_kept_apart_from_the_submission():
    readme = (AID / "README.md").read_text()
    assert "An aid only" in readme and "never findings" in readme
    assert not (ROOT / "skills" / "onav-scenarios").exists()


HUB_COUNT = 12


@pytest.mark.skipif(any(importlib.util.find_spec(m) is None for m in NEEDS), reason="the app's libraries are missing")
def test_every_hub_scenario_fails_with_its_bug_and_passes_with_its_fix():
    """#15: the second set, with fixes that add new public names across several places and thin statements."""
    r = subprocess.run([sys.executable, str(AID / "build_tasks.py"), "--set", "hub", "--check"], capture_output=True,
                       text=True, timeout=900)
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.count("fails with the bug True, passes with the fix True") == HUB_COUNT


def test_the_hub_set_has_the_kinds_the_agents_fail():
    """#15: at least 6 fixes add a new public name the test calls, at least 4 touch two or more places, at least 5
    statements are 25 words or fewer."""
    sys.path.insert(0, str(AID))
    try:
        from scenarios_hub import SCENARIOS_HUB
    finally:
        sys.path.remove(str(AID))
    assert len(SCENARIOS_HUB) == HUB_COUNT
    assert len({s["slug"] for s in SCENARIOS_HUB}) == HUB_COUNT
    assert sum(bool(s.get("new_names")) for s in SCENARIOS_HUB) >= 6
    assert sum(len(s["bugs"]) >= 2 for s in SCENARIOS_HUB) >= 4
    assert sum(len(s["statement"].split()) <= 25 for s in SCENARIOS_HUB) >= 5
    for s in SCENARIOS_HUB:
        for name in s.get("new_names", []):
            assert name in s["test_code"], f"{s['slug']}: the test should call {name}"


def test_the_first_set_does_not_ship_the_hub_package():
    """#15: the ten original scenarios keep their snapshots, so their base commits do not change."""
    text = (AID / "build_tasks.py").read_text()
    assert 'APP_FILES = ["civic_app", "pyproject.toml", "tests/__init__.py"]' in text
