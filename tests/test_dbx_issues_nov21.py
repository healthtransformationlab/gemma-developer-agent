"""Nov 21 Issues Beta triage fixture: classify, pattern_resolved, idea_state."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = Path(__file__).parent / "fixtures" / "dbx_issues_nov21.json"


def _load_triage():
    path = ROOT / "analysis" / "dbx_issues_triage.py"
    spec = importlib.util.spec_from_file_location("dbx_issues_triage", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["dbx_issues_triage"] = mod
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def test_nov21_eight_issue_triage():
    triage = _load_triage()
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    results = triage.triage_issues(data["issues"], data["uc_signals"])
    assert len(results) == 8
    by_key = {r["key"]: r for r in results}
    for expected in data["expected"]:
        got = by_key[expected["key"]]
        assert got["bucket"] == expected["bucket"], expected["key"]
        assert got["pattern_resolved"] is expected["pattern_resolved"], expected["key"]
        assert got["idea_state"] == expected["idea_state"], expected["key"]


def test_nov21_fixture_has_eight_issues_and_matching_expected():
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert len(data["issues"]) == 8
    assert len(data["expected"]) == 8
    assert {i["key"] for i in data["issues"]} == {e["key"] for e in data["expected"]}
    assert set(data["uc_signals"]) == {i["key"] for i in data["issues"]}
