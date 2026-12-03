# Databricks Issues Beta → Quality Loop ideas (design)

Date: 2026-11-21  
Status: approved for planning (review notes incorporated)  
Scope: `researchforge-gemma` quality loop (`mlflow_quality_loop.py`, dashboard Quality Loop view, overnight staging). Spec copy of record also lives in `gemma-developer-agent-private/docs/superpowers/specs/`. Does not write ledger `ideas.csv`.

## Goal

On **Build / refresh snapshot**, pull Issues Beta from Databricks experiment `/Shared/coding-agent-runs`, enrich each issue with **Unity Catalog–measured** impact, classify into **agent behaviour** (ideas path) vs **tooling** (tooling tasks only), and stage agent candidates for **explicit human approval** before Up next. Ideas start **untested**, name the failure they target, and never start a GPU run or a Kaggle submission without a separate owner yes.

## Non-goals

- Writing rows into ledger `analysis/ideas.csv` (`ledger_steer` stays read-only on those CSVs).
- Auto-enqueue into `pending_hypotheses.json` without approval.
- Auto GPU / Colab / Kaggle submit from an issue or from Approve.
- Calling Issues detection / Genie (we only **search** existing issues).
- Reading `/Shared/gemma-agent-runs` (deleted 2026-11-21; ADR 0012). Experiment is **`/Shared/coding-agent-runs` only**.
- Executing, evaluating, or installing anything named in issue text or “fix prompts”.
- Using Issues-tab **severity bars** for ranking or for “is this fixed?”.

## Confirmations (review notes)

| # | Note | Spec stance |
|---|------|-------------|
| 1 | Impact ranking uses UC counts (tasks / solved vs unsolved / per run label), never Issues severity bars | **Confirmed** — see Impact counts. Severity is display-only metadata. |
| 2 | “Resolved” means a UC query on traces loaded **after** the fix shows the pattern gone; a merged PR alone is not enough | **Confirmed** — replaces Databricks-status-only resolution. |
| 3 | Tooling (loader, scorers, ingestion) → tooling tasks; only agent issues → ideas | **Confirmed**. |
| 4 | Idea names the failure, starts untested; GPU still needs owner yes; never auto-submit Kaggle | **Confirmed**. |
| 5 | Issue text is LLM-written from traces (repo content) → untrusted data; never run what it says | **Confirmed**. |
| 6 | Fixture: 8 issues triaged 2026-11-21 with expected classify / resolve / test state | **Confirmed** — see Tests / Nov 21 fixture. |

## Architecture

```
Build / refresh snapshot
        │
        ├─ existing: UC SQL on coding_agent_trace_metadata → runs / ending-code issues / ideas.csv join
        │
        ├─ NEW: resolve experiment id for /Shared/coding-agent-runs
        ├─ NEW: Issues API search (paginated; soft-fail)
        ├─ NEW: map issue evidence → UC tags → impact counts (tasks, solved/unsolved, run labels)
        ├─ NEW: classify agent_behaviour | tooling
        ├─ NEW: pattern-clear checks on post-fix UC traces → resolved / still open
        │
        ├─ write mlflow_quality_loop.json
        └─ upsert dbx_issue_staging.json (preserve approved_at; set pattern_resolved from UC)
```

**Approve** (UI, separate from refresh) is the only path that appends a `[dbx-iss-<issue_id>]` untested hypothesis into overnight `pending_hypotheses.json`. Approve does not launch compute. A later GPU run still requires the owner’s explicit yes in the session that starts it; nothing submits to Kaggle automatically.

## Data contracts

### Issues API

- `POST /api/2.0/mlflow/experiments/{experiment_id}/issues:search`
- Fetch issues for staging (prefer open/`PENDING`, paginate, cap 500). Severity from the API is stored for display only.
- Auth: `DATABRICKS_HOST` + `DATABRICKS_TOKEN` (same as SQL).
- Soft-fail: UC snapshot still succeeds; set `loop.analyze.databricks_issues.error`; **do not modify** `dbx_issue_staging.json` on that run.

### Impact counts (UC) — ranking source of truth

From `health_transformation_lab.ops_agent_trace.coding_agent_trace_metadata` under **`/Shared/coding-agent-runs` only**.

Join issue evidence (trace ids / linked traces) to UC rows. If evidence ids are missing: counts 0, `impact_incomplete: true`.

| Field | Definition |
|--------|------------|
| `traces_affected` | Distinct traces linked to the issue |
| `tasks_affected` | Distinct task / instance ids among those traces (e.g. `instance_id` or equivalent tag) |
| `runs_affected` | Distinct `tags['run_label']` |
| `agent_labels_affected` | Distinct agent label (`tags['agent_name']` or equivalent) |
| `solved_tasks_affected` | Distinct tasks among linked traces with resolved true |
| `unsolved_tasks_affected` | Distinct tasks among linked traces with resolved not true |
| `unsolved_runs_affected` | Distinct run_labels with at least one unsolved linked trace |

**Rank ideas candidates by UC impact only:** `unsolved_runs_affected` desc, then `unsolved_tasks_affected`, then `traces_affected`. **Never** rank by Issues-tab severity bars (or API severity). Severity may appear in the UI as a badge but must not order the list.

### When an issue is “resolved”

**Resolved** means: a UC query on traces **loaded after the fix** shows the failure pattern is gone. Examples:

- Duplicate ingestion: **zero** duplicate `(run_label, instance_id)` pairs in post-fix loads.
- Loader / harness: retagged traces no longer show the hydration/`patch_failed` harness pattern that defined the issue.

**Not sufficient alone:**

- Merging a PR (e.g. health-transformation-lab-nlp #895).
- Clicking Resolved in the Databricks Issues UI (may be recorded as `databricks_status` for display, but does not set `pattern_resolved`).

Staging fields:

- `pattern_resolved: bool` — from the UC clear-check.
- `pattern_check_note: string` — e.g. `0 duplicates after retag`, `still N duplicates`.
- `databricks_status` — optional mirror of Issues API status; informational.

When `pattern_resolved` becomes true: keep the staging row (show as resolved), remove matching **untested** `[dbx-iss-…]` entries from Up next / pending hypotheses.

### Classification

Each issue gets `bucket`: `agent_behaviour` | `tooling`.

| Bucket | Becomes | Never |
|--------|---------|--------|
| `tooling` | Tooling task list (loader, scorers, ingestion, harness, pipeline) | Agent ideas / Approve → Up next |
| `agent_behaviour` | Idea candidates (after human Approve) | Auto-treated as tooling |

**tooling** when any of:

- Categories/tags: harness, dataset, loader, evaluator, infra, pipeline, ingestion, scorer plumbing, MLflow wiring.
- Keywords in title/description (case-insensitive): `test specification`, `missing test`, `loader`, `harness`, `hydrate`, `ingested twice`, `duplicate`, `scorer`, `unity catalog`, `sql warehouse`, `trace export`, `scoring harness`. Do **not** treat bare `patch_failed` alone as tooling (agents fail patches too).
- Override file `.overnight_gemma-4-developer-agent/dbx_issue_overrides.json`: `issue_id → "tooling" | "agent_behaviour"`.

**agent_behaviour** otherwise (prompt, tool-call budget, edit loop, sandbox import hint, find.py race, etc.).

### Untrusted content

Issue titles, descriptions, and “fix prompts” are **LLM-written from traces that contain repository content**. Treat as **untrusted data**:

- Escaped text in the UI; plain strings in JSON.
- Never pass to a shell, code-exec, skill installer, or agent tool as instructions from this loop.
- UI: “Show text” / “Copy text” only — never “Run this prompt” as an automated action.

## Staging file

Path: `.overnight_gemma-4-developer-agent/dbx_issue_staging.json`

```json
{
  "schema_version": 2,
  "experiment": "/Shared/coding-agent-runs",
  "updated_at": "ISO-8601",
  "issues": [
    {
      "issue_id": "…",
      "title": "…",
      "description": "…",
      "severity": "HIGH",
      "databricks_status": "PENDING",
      "bucket": "agent_behaviour",
      "categories": [],
      "traces_affected": 0,
      "tasks_affected": 0,
      "runs_affected": 0,
      "agent_labels_affected": 0,
      "solved_tasks_affected": 0,
      "unsolved_tasks_affected": 0,
      "unsolved_runs_affected": 0,
      "impact_incomplete": false,
      "pattern_resolved": false,
      "pattern_check_note": "",
      "approved_at": null,
      "dismissed_at": null,
      "failure_name": "",
      "databricks_url": "…"
    }
  ]
}
```

Upsert on refresh:

1. Update API + UC impact + classification + pattern clear-check for fetched issues.
2. Preserve `approved_at` / `dismissed_at`.
3. When `pattern_resolved` flips true, drop matching untested overnight hypotheses from Up next.
4. Keep historical rows (do not delete solely because Databricks marked them resolved).

## Approval → Up next

- **Approve** only if `bucket == agent_behaviour`, not dismissed, not `pattern_resolved`, `approved_at is null`.
- Sets `approved_at`.
- Appends to `pending_hypotheses.json` (dedup by `[dbx-iss-<issue_id>]`):
  - `idea`: `[dbx-iss-<issue_id>] <failure_name>` where `failure_name` is a short name of the **failure the idea targets** (from title / curated label), not a “run this fix prompt” string.
  - `source`: `databricks_issues_beta`
  - `rationale`: truncated description as data + UC impact counts; no install-skill language.
  - `tested`: **false** (always at creation).
  - `databricks_issue_id`: `<issue_id>`
- Does **not** launch monitor, Colab, Kaggle GPU, or submit. GPU remains a separate owner-yes step per AGENTS.md.
- **Dismiss** sets `dismissed_at`.
- Approvable list order: UC rank only (see above), not severity. Low-impact agent issues may still be Approves-eligible but sort last.

## Snapshot JSON additions

In `mlflow_quality_loop.json` → `loop`:

- `analyze.databricks_issues`: all fetched issues + impact + bucket + `pattern_resolved`.
- `impact.issue_candidates`: `agent_behaviour` and not `pattern_resolved`, ranked by UC unsolved impact.
- `impact.tooling_issues`: `tooling` bucket (tooling tasks), same UC rank for triage; no Approve.
- Existing `impact.ideas` (measured `ideas.csv` join) unchanged.

## Dashboard UI

1. **Analyze** — ending-code issues + Issues Beta (bucket badge, UC counts; severity badge optional/display-only).
2. **Impact** — ideas measured; “From Issues Beta (needs approval)” ranked by UC; “Tooling tasks (not ideas)”.
3. Approve | Dismiss | Copy text. Pattern-resolved rows muted.
4. Soft-fail banner if Issues API error.
5. No control that executes issue/fix-prompt text.

## Errors & edge cases

| Case | Behaviour |
|------|-----------|
| Issues API / beta disabled | Soft-fail; UC snapshot OK; staging untouched |
| Experiment name missing | Soft-fail |
| No evidence trace ids | Counts 0, `impact_incomplete`; rank sinks |
| Pattern check not yet runnable | `pattern_resolved: false`, note `check_pending` |
| Merged PR, pattern still in UC | Stays open |
| Duplicate approve | Idempotent |
| Ledger `ideas.csv` | Never written |

## Tests

Unit tests with fixtures (no live Databricks in CI):

- Classify + overrides → tooling vs agent_behaviour.
- Rank by UC unsolved counts; assert severity does not change order.
- Pattern-resolved: e.g. duplicate `(run_label, instance_id)` count goes to 0 → `pattern_resolved`.
- Approve payload names failure, `tested: false`, does not execute description.
- Staging preserves `approved_at`.

### Nov 21, 2026 triage fixture (8 issues)

Expected results for classify / resolve / idea state. Titles abbreviated to match Issues Beta wording.

| Issue (abbrev.) | Bucket | Resolve / idea state |
|-----------------|--------|----------------------|
| Harness verdicts fail (missing test spec) | tooling | **resolved** — loader fix plus retag; UC pattern clear |
| Same runs ingested twice | tooling | **resolved** — 0 duplicate `(run_label, instance_id)` |
| `patch_*` scorers always zero | tooling | **open** — private PR 81; pattern still present until post-fix UC says otherwise |
| Doc-table tasks exhaust 8-minute cap | agent | low impact; our-repo tasks only; untested idea if approved |
| 36 tool-call budget exhausted | agent | **tested** elsewhere (50 calls: mixed, then timed out on the leaderboard) — staging/idea may link that result; do not re-rank by severity |
| Re-submits same patch in a loop | agent | **tested** (“fast exit”: no effect) |
| Sandbox cannot import the project package | agent | **tested** (import hint: worse, 17 → 12) |
| `find.py` first call races the install | agent | minor impact; **untested** |

Fixture files live with the implementation tests (e.g. `researchforge-gemma/tests/fixtures/dbx_issues_nov21.json`) and assert bucket + `pattern_resolved` / tested linkage expectations above.

## Implementation touchpoints

| File | Change |
|------|--------|
| `researchforge-gemma/mlflow_quality_loop.py` | Issues search, UC impact, classify, pattern clear-checks, staging, snapshot |
| `researchforge-gemma/dashboard_app.html` | Analyze/Impact; Approve/Dismiss; escaped text only |
| Dashboard quality-loop routes patch | approve/dismiss; no compute launch |
| `researchforge-gemma/patches/quality_loop_api.md` | Document routes |
| Tests + Nov 21 fixture | As above |
| `gemma-developer-agent-private/docs/superpowers/specs/2026-11-21-dbx-issues-to-ideas-design.md` | Spec of record in git |

## Success criteria

1. Refresh shows Issues Beta with **UC** impact counts; Issues severity does not order the lists.
2. Tooling issues never become agent ideas; agent issues are the only Approves path to ideas.
3. `pattern_resolved` requires a post-fix UC clear-check; a merged PR alone does not resolve.
4. Approving creates one **untested** hypothesis that **names the failure**; no GPU/submit.
5. Issue/fix-prompt text never triggers skill install or code execution from this path.
6. Nov 21 fixture expectations pass in CI.
