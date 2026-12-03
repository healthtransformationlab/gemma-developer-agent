# Databricks Issues Beta → Quality Loop ideas Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Triage Databricks Issues Beta into tooling vs agent ideas with UC-measured impact and pattern-resolved checks, proven first by the Nov 21 eight-issue fixture, then wired into the ResearchForge quality loop (approve-before-Up-next, no auto GPU/submit).

**Architecture:** Pure triage module (`analysis/dbx_issues_triage.py`) classifies, ranks, and applies UC pattern-clear signals with no network I/O. `mlflow_quality_loop.py` (researchforge-gemma) fetches Issues/UC and calls triage; dashboard Approve is a separate write to staging + `pending_hypotheses.json`. Issue text is never executed.

**Tech Stack:** Python 3.12, pytest, Databricks Issues REST + SQL (live path only; CI uses fixtures).

## Global Constraints

- Experiment: `/Shared/coding-agent-runs` only (never `gemma-agent-runs`).
- Rank by UC unsolved impact only — never Issues severity bars.
- `pattern_resolved` only from post-fix UC clear-checks; merged PR alone is insufficient.
- Tooling → tooling tasks; only `agent_behaviour` → ideas.
- Ideas start `tested: false`, name the failure; Approve does not start GPU; never auto-submit Kaggle.
- Issue / fix-prompt text is untrusted data: display/copy only.
- Spec: `docs/superpowers/specs/2026-11-21-dbx-issues-to-ideas-design.md`.

## File map

| File | Responsibility |
|------|----------------|
| `analysis/dbx_issues_triage.py` | classify, rank, apply pattern signals, build approve payload (pure) |
| `tests/fixtures/dbx_issues_nov21.json` | Eight-issue Nov 21 triage fixture + expected results + UC signals |
| `tests/test_dbx_issues_nov21.py` | Fixture-driven tests (first failing test) |
| `tests/test_dbx_issues_triage.py` | Unit tests: rank ignores severity; approve payload; staging upsert |
| `/home/developer/projects/researchforge-gemma/dbx_issues_triage.py` | Copy/sync of pure module for the quality-loop process |
| `/home/developer/projects/researchforge-gemma/mlflow_quality_loop.py` | Fetch Issues + UC; call triage; write snapshot + staging |
| `/home/developer/projects/researchforge-gemma/dashboard_app.html` | Analyze/Impact UI; Approve/Dismiss |
| `researchforge-gemma/patches/quality_loop_api.md` | Document approve/dismiss routes |

---

### Task 1: Nov 21 eight-issue fixture (failing test first)

**Files:**
- Create: `tests/fixtures/dbx_issues_nov21.json`
- Create: `tests/test_dbx_issues_nov21.py`
- Create: `analysis/dbx_issues_triage.py` (minimal stub only after RED)

**Interfaces:**
- Produces: `triage_issues(issues: list[dict], uc_signals: dict) -> list[dict]` each with `key`, `bucket`, `pattern_resolved`, `idea_state` (`untested` | `tested` | `none`), `unsolved_runs_affected`, `failure_name`

- [ ] **Step 1: Write the fixture JSON**

Eight issues with `key`, `title`, `severity` (decoy for ranking tests), `categories`, and expected `bucket` / `pattern_resolved` / `idea_state`. Include `uc_signals` per key: duplicate counts, harness pattern present, impact counts, `prior_test_result` where tested.

Expected table (must match spec):

| key | bucket | pattern_resolved | idea_state |
|-----|--------|------------------|------------|
| harness-missing-test-spec | tooling | true | none |
| same-runs-ingested-twice | tooling | true | none |
| patch-scorers-always-zero | tooling | false | none |
| doc-table-eight-minute-cap | agent_behaviour | false | untested |
| tool-call-budget-36 | agent_behaviour | false | tested |
| resubmit-same-patch-loop | agent_behaviour | false | tested |
| sandbox-cannot-import | agent_behaviour | false | tested |
| find-py-install-race | agent_behaviour | false | untested |

- [ ] **Step 2: Write the failing test**

```python
import json
from pathlib import Path

import pytest

FIXTURE = Path(__file__).parent / "fixtures" / "dbx_issues_nov21.json"


def test_nov21_eight_issue_triage():
    from analysis.dbx_issues_triage import triage_issues

    data = json.loads(FIXTURE.read_text())
    results = triage_issues(data["issues"], data["uc_signals"])
    assert len(results) == 8
    by_key = {r["key"]: r for r in results}
    for expected in data["expected"]:
        got = by_key[expected["key"]]
        assert got["bucket"] == expected["bucket"], expected["key"]
        assert got["pattern_resolved"] is expected["pattern_resolved"], expected["key"]
        assert got["idea_state"] == expected["idea_state"], expected["key"]
```

- [ ] **Step 3: Run test to verify it fails**

Run: `pytest tests/test_dbx_issues_nov21.py::test_nov21_eight_issue_triage -v`  
Expected: FAIL (import error or assert) — not PASS.

- [ ] **Step 4: Implement minimal `triage_issues` to pass the fixture**

In `analysis/dbx_issues_triage.py`: keyword/override classify; set `pattern_resolved` from `uc_signals` (e.g. `duplicate_pairs == 0`, `harness_missing_test_pattern == false`); set `idea_state` from `prior_test_result` or default `untested` for agent / `none` for tooling; compute rank fields from signals; never use severity for ordering helpers.

- [ ] **Step 5: Run test to verify it passes**

Run: `pytest tests/test_dbx_issues_nov21.py -v`  
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add tests/fixtures/dbx_issues_nov21.json tests/test_dbx_issues_nov21.py analysis/dbx_issues_triage.py
git commit -m "Prove Nov 21 Issues Beta triage with a fixture-first test."
```

---

### Task 2: Rank by UC impact, ignore severity

**Files:**
- Modify: `analysis/dbx_issues_triage.py`
- Create: `tests/test_dbx_issues_triage.py`

**Interfaces:**
- Produces: `rank_idea_candidates(triaged: list[dict]) -> list[dict]` — only `agent_behaviour` and not `pattern_resolved`, sorted by `unsolved_runs_affected` desc, then `unsolved_tasks_affected`, then `traces_affected`

- [ ] **Step 1: Failing test — high severity low impact sorts after low severity high impact**

```python
from analysis.dbx_issues_triage import rank_idea_candidates

def test_rank_ignores_severity_bars():
    rows = [
        {"key": "a", "bucket": "agent_behaviour", "pattern_resolved": False,
         "severity": "HIGH", "unsolved_runs_affected": 1, "unsolved_tasks_affected": 1, "traces_affected": 1},
        {"key": "b", "bucket": "agent_behaviour", "pattern_resolved": False,
         "severity": "LOW", "unsolved_runs_affected": 20, "unsolved_tasks_affected": 40, "traces_affected": 100},
    ]
    ranked = rank_idea_candidates(rows)
    assert [r["key"] for r in ranked] == ["b", "a"]
```

- [ ] **Step 2: Run — expect FAIL**
- [ ] **Step 3: Implement `rank_idea_candidates`**
- [ ] **Step 4: Run — expect PASS**
- [ ] **Step 5: Commit**

---

### Task 3: Approve payload (untested, names failure, no compute)

**Files:**
- Modify: `analysis/dbx_issues_triage.py`
- Modify: `tests/test_dbx_issues_triage.py`

**Interfaces:**
- Produces: `build_approve_hypothesis(issue: dict) -> dict` with `idea` `[dbx-iss-<id>] <failure_name>`, `tested: False`, `source: databricks_issues_beta`; raises if `bucket != agent_behaviour` or `pattern_resolved`

- [ ] **Step 1: Failing tests for happy path + tooling rejection**
- [ ] **Step 2: Run — FAIL**
- [ ] **Step 3: Implement**
- [ ] **Step 4: PASS + commit**

---

### Task 4: Staging upsert + pattern_resolved clears Up next

**Files:**
- Modify: `analysis/dbx_issues_triage.py`
- Modify: `tests/test_dbx_issues_triage.py`

**Interfaces:**
- Produces: `upsert_staging(existing: dict, triaged: list[dict]) -> dict` preserving `approved_at`/`dismissed_at`; `drop_untested_hypotheses(pending: list, triaged: list) -> list` removes `[dbx-iss-…]` when `pattern_resolved` and hypothesis `tested` is false

- [ ] **Steps:** failing tests → implement → pass → commit

---

### Task 5: Wire ResearchForge quality loop (soft-fail fetch)

**Files:**
- Create: copy `dbx_issues_triage.py` into `researchforge-gemma/`
- Modify: `researchforge-gemma/mlflow_quality_loop.py`
- Modify: `researchforge-gemma/patches/quality_loop_api.md`

**Interfaces:**
- Consumes: `triage_issues`, `rank_idea_candidates`, `upsert_staging`
- Produces: snapshot `loop.analyze.databricks_issues`, `loop.impact.issue_candidates`, `loop.impact.tooling_issues`; writes `dbx_issue_staging.json`

- [ ] **Step 1:** Unit-test soft-fail path with monkeypatched Issues client raising → staging unchanged, `error` set (test in private if fetch helpers live in analysis module; else thin wrapper).
- [ ] **Step 2:** Implement fetch helpers + integrate into `build()`.
- [ ] **Step 3:** Manual dry note in patch doc; commit private-side helpers; sync researchforge copy.

---

### Task 6: Dashboard Approve / Dismiss

**Files:**
- Modify: `researchforge-gemma/dashboard_app.html`
- Modify: dashboard quality-loop routes patch + `patches/quality_loop_api.md`

- [ ] Approve calls `build_approve_hypothesis` and appends pending_hypotheses; Dismiss sets `dismissed_at`; escaped text only; no run/skill actions.
- [ ] Commit / sync as applicable.

---

## Spec coverage checklist

| Spec requirement | Task |
|------------------|------|
| Nov 21 fixture expectations | 1 |
| UC rank, not severity | 2 |
| Approve → untested idea naming failure | 3 |
| pattern_resolved from UC; drop Up next | 4 |
| Soft-fail Issues; snapshot sections | 5 |
| UI Approve/Dismiss; untrusted text | 6 |
| No ideas.csv writes; no auto GPU/submit | 3, 6 |
| `/Shared/coding-agent-runs` only | 5 |

## Execution

User directed: write plan, then **build test-first starting with Task 1**. Use inline execution in this session (executing-plans + TDD).
