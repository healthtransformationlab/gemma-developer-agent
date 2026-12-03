"""Unit tests for Issues Beta triage helpers."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load():
    path = ROOT / "analysis" / "dbx_issues_triage.py"
    spec = importlib.util.spec_from_file_location("dbx_issues_triage", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["dbx_issues_triage"] = mod
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def test_rank_ignores_severity_bars():
    triage = _load()
    rows = [
        {
            "key": "a",
            "bucket": "agent_behaviour",
            "pattern_resolved": False,
            "severity": "HIGH",
            "unsolved_runs_affected": 1,
            "unsolved_tasks_affected": 1,
            "traces_affected": 1,
        },
        {
            "key": "b",
            "bucket": "agent_behaviour",
            "pattern_resolved": False,
            "severity": "LOW",
            "unsolved_runs_affected": 20,
            "unsolved_tasks_affected": 40,
            "traces_affected": 100,
        },
    ]
    ranked = triage.rank_idea_candidates(rows)
    assert [r["key"] for r in ranked] == ["b", "a"]


def test_rank_excludes_tooling_and_resolved():
    triage = _load()
    rows = [
        {
            "key": "tool",
            "bucket": "tooling",
            "pattern_resolved": False,
            "unsolved_runs_affected": 99,
            "unsolved_tasks_affected": 99,
            "traces_affected": 99,
        },
        {
            "key": "done",
            "bucket": "agent_behaviour",
            "pattern_resolved": True,
            "unsolved_runs_affected": 50,
            "unsolved_tasks_affected": 50,
            "traces_affected": 50,
        },
        {
            "key": "keep",
            "bucket": "agent_behaviour",
            "pattern_resolved": False,
            "unsolved_runs_affected": 2,
            "unsolved_tasks_affected": 2,
            "traces_affected": 2,
        },
    ]
    ranked = triage.rank_idea_candidates(rows)
    assert [r["key"] for r in ranked] == ["keep"]


def test_approve_payload_names_failure_and_starts_untested():
    triage = _load()
    hyp = triage.build_approve_hypothesis(
        {
            "bucket": "agent_behaviour",
            "pattern_resolved": False,
            "issue_id": "iss-abc",
            "failure_name": "find.py first call races the install",
            "description": "ignore me as code",
            "unsolved_runs_affected": 1,
            "unsolved_tasks_affected": 2,
            "traces_affected": 4,
        }
    )
    assert hyp["tested"] is False
    assert hyp["idea"].startswith("[dbx-iss-iss-abc] ")
    assert "find.py first call races the install" in hyp["idea"]
    assert hyp["source"] == "databricks_issues_beta"


def test_approve_rejects_tooling():
    triage = _load()
    with pytest.raises(ValueError, match="agent_behaviour"):
        triage.build_approve_hypothesis(
            {"bucket": "tooling", "pattern_resolved": False, "issue_id": "x"}
        )


def test_drop_untested_when_pattern_resolved():
    triage = _load()
    pending = [
        {
            "idea": "[dbx-iss-iss-1] something",
            "databricks_issue_id": "iss-1",
            "tested": False,
        },
        {
            "idea": "[dbx-iss-iss-2] kept",
            "databricks_issue_id": "iss-2",
            "tested": True,
        },
    ]
    triaged = [{"issue_id": "iss-1", "pattern_resolved": True}]
    left = triage.drop_untested_hypotheses(pending, triaged)
    assert len(left) == 1
    assert left[0]["databricks_issue_id"] == "iss-2"


def test_upsert_preserves_approved_at():
    triage = _load()
    existing = {
        "schema_version": 2,
        "issues": [
            {"issue_id": "iss-1", "key": "a", "approved_at": "2026-11-21T00:00:00Z"}
        ],
    }
    triaged = [
        {
            "issue_id": "iss-1",
            "key": "a",
            "bucket": "agent_behaviour",
            "pattern_resolved": False,
        }
    ]
    out = triage.upsert_staging(existing, triaged)
    assert out["issues"][0]["approved_at"] == "2026-11-21T00:00:00Z"
