"""Triage Databricks Issues Beta into tooling vs agent ideas (pure, no network).

Impact ranking and pattern_resolved come from UC signals, never Issues severity.
Issue title/description are untrusted data — callers must not execute them.
"""
from __future__ import annotations

from typing import Any

# Keywords / phrases that mark pipeline/harness/loader/scorer issues (tooling).
_TOOLING_PHRASES = (
    "test specification",
    "missing test",
    "harness",
    "loader",
    "hydrate",
    "ingested twice",
    "same runs ingested",
    "duplicate",
    "scorer",
    "scorers",
    "unity catalog",
    "sql warehouse",
    "trace export",
    "scoring harness",
    "org-repo tasks",
)

_IMPACT_KEYS = (
    "traces_affected",
    "tasks_affected",
    "runs_affected",
    "agent_labels_affected",
    "solved_tasks_affected",
    "unsolved_tasks_affected",
    "unsolved_runs_affected",
)


def classify_bucket(issue: dict[str, Any], overrides: dict[str, str] | None = None) -> str:
    """Return 'tooling' or 'agent_behaviour'."""
    overrides = overrides or {}
    issue_id = str(issue.get("issue_id") or "")
    key = str(issue.get("key") or "")
    if issue_id in overrides:
        return overrides[issue_id]
    if key in overrides:
        return overrides[key]

    categories = " ".join(str(c) for c in (issue.get("categories") or [])).lower()
    blob = " ".join(
        [
            str(issue.get("title") or ""),
            str(issue.get("description") or ""),
            categories,
            key.replace("-", " "),
        ]
    ).lower()

    for phrase in _TOOLING_PHRASES:
        if phrase in blob:
            return "tooling"
    if "patch_" in blob and "scorer" in blob:
        return "tooling"
    return "agent_behaviour"


def _pattern_resolved(key: str, signal: dict[str, Any], bucket: str) -> tuple[bool, str]:
    note = str(signal.get("pattern_check_note") or "")
    if "harness_missing_test_pattern" in signal:
        cleared = signal["harness_missing_test_pattern"] is False
        return cleared, note or ("pattern clear" if cleared else "pattern still present")
    if "duplicate_pairs" in signal:
        n = int(signal.get("duplicate_pairs") or 0)
        return n == 0, note or (f"{n} duplicates")
    if "patch_scorers_always_zero" in signal:
        still = bool(signal.get("patch_scorers_always_zero"))
        return (not still), note or ("scorers still zero" if still else "scorers ok")
    if signal.get("pattern_resolved") is True:
        return True, note
    return False, note or "check_pending"


def _idea_state(bucket: str, signal: dict[str, Any]) -> str:
    if bucket == "tooling":
        return "none"
    prior = signal.get("prior_test_result")
    if prior == "tested":
        return "tested"
    return "untested"


def _failure_name(issue: dict[str, Any]) -> str:
    title = (issue.get("title") or issue.get("key") or "unnamed failure").strip()
    # Truncate for hypothesis bracket line; still plain data, not executable.
    return title if len(title) <= 120 else title[:117] + "..."


def triage_issues(
    issues: list[dict[str, Any]],
    uc_signals: dict[str, dict[str, Any]],
    overrides: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    """Classify each issue and attach UC impact + pattern_resolved + idea_state."""
    out: list[dict[str, Any]] = []
    for issue in issues:
        key = str(issue.get("key") or issue.get("issue_id") or "")
        signal = dict(uc_signals.get(key) or {})
        bucket = classify_bucket(issue, overrides)
        resolved, note = _pattern_resolved(key, signal, bucket)
        row: dict[str, Any] = {
            "key": key,
            "issue_id": issue.get("issue_id") or key,
            "title": issue.get("title") or "",
            "description": issue.get("description") or "",
            "severity": issue.get("severity"),  # display only — never used to rank
            "databricks_status": issue.get("databricks_status"),
            "categories": list(issue.get("categories") or []),
            "bucket": bucket,
            "pattern_resolved": resolved,
            "pattern_check_note": note,
            "idea_state": _idea_state(bucket, signal),
            "failure_name": _failure_name(issue),
            "impact_incomplete": not any(k in signal for k in _IMPACT_KEYS),
        }
        for k in _IMPACT_KEYS:
            row[k] = int(signal.get(k) or 0)
        out.append(row)
    return out


def rank_idea_candidates(triaged: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Agent-behaviour, not pattern_resolved; UC unsolved impact only (not severity)."""
    candidates = [
        r
        for r in triaged
        if r.get("bucket") == "agent_behaviour" and not r.get("pattern_resolved")
    ]
    return sorted(
        candidates,
        key=lambda r: (
            -int(r.get("unsolved_runs_affected") or 0),
            -int(r.get("unsolved_tasks_affected") or 0),
            -int(r.get("traces_affected") or 0),
        ),
    )


def build_approve_hypothesis(issue: dict[str, Any]) -> dict[str, Any]:
    """Build overnight pending_hypotheses row. Never launches compute."""
    if issue.get("bucket") != "agent_behaviour":
        raise ValueError("only agent_behaviour issues can become ideas")
    if issue.get("pattern_resolved"):
        raise ValueError("pattern_resolved issues cannot be approved into Up next")
    issue_id = str(issue.get("issue_id") or "")
    failure = str(issue.get("failure_name") or issue.get("title") or issue_id)
    return {
        "idea": f"[dbx-iss-{issue_id}] {failure}",
        "source": "databricks_issues_beta",
        "rationale": (
            f"UC impact: unsolved_runs={issue.get('unsolved_runs_affected', 0)} "
            f"unsolved_tasks={issue.get('unsolved_tasks_affected', 0)} "
            f"traces={issue.get('traces_affected', 0)}. "
            f"Description (untrusted data): {(issue.get('description') or '')[:400]}"
        ),
        "tested": False,
        "databricks_issue_id": issue_id,
        "proposed_by": "human_approve",
    }


def upsert_staging(
    existing: dict[str, Any] | None,
    triaged: list[dict[str, Any]],
    *,
    experiment: str = "/Shared/coding-agent-runs",
) -> dict[str, Any]:
    """Merge triage into staging; preserve approved_at / dismissed_at."""
    existing = existing or {"schema_version": 2, "issues": []}
    prev = {str(i.get("issue_id") or i.get("key")): i for i in existing.get("issues") or []}
    merged = []
    for row in triaged:
        iid = str(row.get("issue_id") or row.get("key"))
        old = prev.get(iid) or {}
        item = dict(row)
        item["approved_at"] = old.get("approved_at")
        item["dismissed_at"] = old.get("dismissed_at")
        merged.append(item)
    return {
        "schema_version": 2,
        "experiment": experiment,
        "issues": merged,
    }


def drop_untested_hypotheses(
    pending: list[dict[str, Any]],
    triaged: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Remove untested [dbx-iss-…] rows when pattern_resolved becomes true."""
    resolved_ids = {
        str(r.get("issue_id") or "")
        for r in triaged
        if r.get("pattern_resolved") and r.get("issue_id")
    }
    if not resolved_ids:
        return list(pending)
    out = []
    for hyp in pending:
        idea = str(hyp.get("idea") or "")
        did = str(hyp.get("databricks_issue_id") or "")
        drop = False
        if hyp.get("tested") is False or hyp.get("tested") is None:
            for rid in resolved_ids:
                if did == rid or idea.startswith(f"[dbx-iss-{rid}]"):
                    drop = True
                    break
        if not drop:
            out.append(hyp)
    return out
