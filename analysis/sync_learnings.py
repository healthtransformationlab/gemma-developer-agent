"""Build the scoreboard, the failure patterns and the steer page from trace rows.

The Databricks tables are read only when this file is run. Tests pass a fixture
of task rows and span hits, and never see a token. Counts and ids only: task
text is not a column and is not written.

    python analysis/sync_learnings.py
    python analysis/sync_learnings.py --fixture tests/fixtures/sync_learnings.json
"""
from __future__ import annotations

import csv
import json
import os
import re
import sys
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
import leaderboard_entry as lb  # noqa: E402
import research_ledger as rl  # noqa: E402

SCHEMA = "health_transformation_lab.ops_agent_trace"
WAREHOUSE = os.environ.get("DATABRICKS_SQL_WAREHOUSE_ID") or os.environ.get(
    "MLFLOW_TRACING_SQL_WAREHOUSE_ID"
) or "20e58799ac61f0da"

SCOREBOARD_COLUMNS = [
    "label",
    "agent",
    "task_set_code",
    "machine",
    "task_count",
    "solved_count",
    "no_patch_count",
    "timed_out_count",
    "calls_used_up_count",
    "avg_task_seconds",
    "budget",
    "run_date",
    "comparable_group",
    "wall_hours",
    "below_017_mean",
]

# Map a scoreboard budget string to the measured mean and a matching leaderboard entry's wall hours.
_BUDGET_MEAN = {
    "36 calls / 8 min": ("253", "58486057"),
    "50 calls / 8 min": ("305", "58622854"),
}

PATTERN_CODES = (
    "no_patch_call_cap",
    "no_patch_time",
    "no_patch_gave_up",
    "patch_fails_tests",
    "patch_stripped",
    "edit_failures",
    "write_refused_outside_workspace",
    "command_timeouts",
    "repeated_reads",
    "context_wipes",
)

PATTERN_COLUMNS = [
    "pattern_code",
    "run_count",
    "task_count",
    "share_pct",
    "example_label",
    "example_task_id",
]

# A phrase here means an existing idea already aims at that failure.
PHRASES = {
    "no_patch_call_cap": ("call cap", "max_tool_calls"),
    "no_patch_time": ("time cap", "minutes"),
    "no_patch_gave_up": ("gave up", "ended itself"),
    "patch_fails_tests": ("failing test", "test report", "before submit"),
    "patch_stripped": ("stripped", "scratch file"),
    "edit_failures": ("edit",),
    "write_refused_outside_workspace": ("workspace",),
    "command_timeouts": ("command timeout", "timed out"),
    "repeated_reads": ("repeated read", "less to read", "shorter tool"),
    "context_wipes": ("context window", "context length", "context wipe"),
}

IDEA_TEXT = {
    "no_patch_call_cap": "Stop runs that end on the call cap with no patch",
    "no_patch_time": "Stop runs that end on the time cap with no patch",
    "no_patch_gave_up": "Stop runs that stop themselves with no patch",
    "patch_fails_tests": "Make a submitted patch pass the tests",
    "patch_stripped": "Keep the grader from stripping the patch",
    "edit_failures": "Make edit_file apply on the first try",
    "write_refused_outside_workspace": "Keep writes inside /workspace",
    "command_timeouts": "Stop commands from timing out",
    "repeated_reads": "Stop reading the same file again and again",
    "context_wipes": "Stop the context window from wiping the run",
}

CLOSED_VERDICTS = {"up", "down", "no_clear_move", "pending", "one_draw", "not_ours"}
_CALLS = re.compile(r"calls(\d+)")
_MINUTES = re.compile(r"(\d+)\s*min")
_TOKEN = re.compile(r"[A-Za-z0-9][\w.-]*")


def require_token(env: dict) -> str:
    token = (env.get("DATABRICKS_TOKEN") or env.get("DATABRICKS_API_TOKEN") or "").strip()
    if not token:
        raise SystemExit("DATABRICKS_TOKEN is not set")
    return token


def machine_of(label: str) -> str:
    if label.startswith("k-") or label.startswith("kaggle"):
        return "Kaggle 4xL4"
    # Colab is the default path; the traces do not record the GPU type.
    return "Colab, GPU not recorded"


def task_set_of(label: str, recorded: str) -> str:
    if recorded:
        return recorded
    if label.endswith("-hard36") or label.endswith("hard36"):
        return "hard36"
    if label.endswith("-nlp25") or label.endswith("nlp25"):
        return "nlp25"
    return ""


def budget_of(label: str, agent: str, tool_calls: list[int]) -> str:
    calls = None
    match = _CALLS.search(label)
    if match:
        calls = int(match.group(1))
    elif tool_calls:
        calls = max(tool_calls)
    minutes = None
    match = _MINUTES.search(agent or "")
    if match:
        minutes = int(match.group(1))
    if calls and minutes:
        return f"{calls} calls / {minutes} min"
    if calls:
        return f"{calls} calls"
    if minutes:
        return f"{minutes} min"
    return "unknown"


def _group(label: str, machine: str, budget: str, task_set: str) -> str:
    known = machine == "Kaggle 4xL4" and budget != "unknown"
    if not known:
        return f"not-comparable|{label}"
    return f"{machine}|{budget}|{task_set}"


def scoreboard(tasks: list[dict], entries: list[dict] | None = None) -> list[dict]:
    grouped: dict[str, list[dict]] = defaultdict(list)
    for task in tasks:
        grouped[str(task["label"])].append(task)
    by_ref = {str(row["ref"]): row for row in (entries or [])}
    rows = []
    for label, items in grouped.items():
        agent = str(items[0].get("agent") or "")
        task_set = task_set_of(label, str(items[0].get("task_set_code") or ""))
        seconds = [float(item["seconds"]) for item in items if item.get("seconds") not in (None, "")]
        calls = [int(item["tool_calls"]) for item in items if item.get("tool_calls") not in (None, "")]
        loaded = min(str(item.get("loaded_ts") or "") for item in items)
        machine = machine_of(label)
        budget = budget_of(label, agent, calls)
        solved = sum(1 for item in items if item.get("resolved") in (True, "true", "True", 1))
        mean_s, entry_ref = _BUDGET_MEAN.get(budget, ("", ""))
        entry = by_ref.get(entry_ref, {})
        # Prefer this run's own mean when present; else the measured mean for the budget.
        avg = str(int(round(sum(seconds) / len(seconds)))) if seconds else mean_s
        flag = lb.below_017_mean(avg) if avg else "unknown"
        rows.append({
            "label": label,
            "agent": agent,
            "task_set_code": task_set,
            "machine": machine,
            "task_count": str(len(items)),
            "solved_count": str(solved),
            "no_patch_count": str(sum(1 for item in items if item.get("outcome") == "no_patch")),
            "timed_out_count": str(sum(1 for item in items if item.get("ended") == "time_cap")),
            "calls_used_up_count": str(sum(1 for item in items if item.get("ended") == "call_cap")),
            "avg_task_seconds": avg,
            "budget": budget,
            "run_date": loaded[:10],
            "comparable_group": _group(label, machine, budget, task_set),
            "wall_hours": entry.get("wall_hours") or "",
            "below_017_mean": flag,
        })
    rows.sort(key=lambda row: (row["run_date"], row["label"]))
    return rows


def _tasks_for(pattern: str, tasks: list[dict], hits: list[dict]) -> set[tuple[str, str]]:
    found: set[tuple[str, str]] = set()
    if pattern == "no_patch_call_cap":
        found = {(t["label"], t["instance_id"]) for t in tasks
                 if t.get("outcome") == "no_patch" and t.get("ended") == "call_cap"}
    elif pattern == "no_patch_time":
        found = {(t["label"], t["instance_id"]) for t in tasks
                 if t.get("outcome") == "no_patch" and t.get("ended") == "time_cap"}
    elif pattern == "no_patch_gave_up":
        found = {(t["label"], t["instance_id"]) for t in tasks
                 if t.get("outcome") == "no_patch" and t.get("ended") == "ended_itself"}
    elif pattern == "patch_fails_tests":
        found = {(t["label"], t["instance_id"]) for t in tasks if t.get("outcome") == "patch_failed"}
    elif pattern == "repeated_reads":
        counts: dict[tuple[str, str, str], int] = defaultdict(int)
        for hit in hits:
            if hit.get("kind") == "read" and hit.get("path"):
                counts[(hit["label"], hit["instance_id"], hit["path"])] += 1
        found = {(label, task) for (label, task, _path), n in counts.items() if n >= 3}
        found |= {(hit["label"], hit["instance_id"]) for hit in hits if hit.get("kind") == "repeated_read"}
    else:
        kind = {
            "patch_stripped": "patch_stripped",
            "edit_failures": "edit_fail",
            "write_refused_outside_workspace": "write_refused",
            "command_timeouts": "command_timeout",
            "context_wipes": "context_wipe",
        }[pattern]
        found = {(hit["label"], hit["instance_id"]) for hit in hits if hit.get("kind") == kind}
    return found


def failure_patterns(tasks: list[dict], hits: list[dict]) -> list[dict]:
    n_runs = len({t["label"] for t in tasks}) or 1
    rows = []
    for code in PATTERN_CODES:
        pairs = _tasks_for(code, tasks, hits)
        runs = {label for label, _task in pairs}
        example = min(pairs) if pairs else ("", "")
        rows.append({
            "pattern_code": code,
            "run_count": str(len(runs)),
            "task_count": str(len(pairs)),
            "share_pct": f"{(100.0 * len(runs) / n_runs):.1f}",
            "example_label": example[0],
            "example_task_id": example[1],
        })
    return rows


def _failed_run_count(board: list[dict]) -> int:
    return sum(1 for row in board if int(row["solved_count"]) < int(row["task_count"]))


def _pattern_priority(row: dict, failed_runs: int) -> int:
    if failed_runs <= 0:
        return 0
    return int(round(100.0 * int(row["run_count"]) / failed_runs))


def _blob(idea: dict) -> str:
    return " ".join(idea.get(key) or "" for key in ("source_name", "idea_text", "change_text", "evidence_text", "result_text"))


def linked_labels(idea: dict, labels: list[str]) -> list[str]:
    """The run label this idea names, or every chunk of a named stem.

    source_name wins over a label that is only mentioned in the evidence.
    """
    source = idea.get("source_name") or ""
    named = re.search(r"htlnlp-colab-official-([A-Za-z0-9][\w.-]*)$", source)
    if named and named.group(1) in labels:
        return [named.group(1)]
    if source in labels:
        return [source]
    text = _blob(idea)
    exact = [label for label in labels if re.search(rf"(?<![\w.-]){re.escape(label)}(?![\w.-])", text)]
    if exact:
        return [max(exact, key=len)]
    stems = []
    for token in _TOKEN.findall(text):
        matched = [label for label in labels if label == token or label.startswith(token + "-")]
        if matched and token not in labels:
            stems.append((token, matched))
    if not stems:
        return []
    _token, matched = max(stems, key=lambda item: len(item[0]))
    return sorted(matched)


def _sum_rows(rows: list[dict]) -> tuple[int, int]:
    return (sum(int(row["solved_count"]) for row in rows), sum(int(row["task_count"]) for row in rows))


def _common_prefix(a: str, b: str) -> int:
    n = 0
    for left, right in zip(a, b):
        if left != right:
            break
        n += 1
    return n


def _sentence(idea_rows: list[dict], peers: list[dict]) -> str:
    solved, total = _sum_rows(idea_rows)
    if not peers:
        return f"solved {solved} of {total}. not comparable."
    base = peers[0]
    base_solved, base_total = int(base["solved_count"]), int(base["task_count"])
    same_machine = all(row["machine"] == base["machine"] for row in idea_rows) and base["machine"] != "unknown"
    same_budget = all(row["budget"] == base["budget"] for row in idea_rows)
    same_size = total == base_total
    # Only Kaggle 4xL4 is like-for-like enough for helped / hurt. Colab has no GPU type.
    like = (
        same_machine and same_budget and same_size
        and base["machine"] == "Kaggle 4xL4"
        and all(row["machine"] == "Kaggle 4xL4" for row in idea_rows)
    )
    if like:
        if solved > base_solved:
            state = "helped"
        elif solved < base_solved:
            state = "hurt"
        else:
            state = "no clear move"
    else:
        state = "not comparable"
    machine = "yes" if same_machine else "no"
    return (
        f"solved {solved} of {total} vs baseline {base_solved} of {base_total} ({base['label']}), "
        f"same machine {machine}. {state}."
    )


def _state(text: str) -> str:
    for name in ("not comparable", "no clear move", "helped", "hurt", "not run"):
        if name in text:
            return name
    return ""


def _addresses(idea: dict, code: str) -> bool:
    blob = (idea.get("idea_text", "") + " " + idea.get("change_text", "")).lower()
    return any(phrase in blob for phrase in PHRASES[code])


def _blank_idea() -> dict:
    return {column: "" for column in rl.COLUMNS}


def apply_ideas(ideas: list[dict], board: list[dict], patterns: list[dict]) -> list[dict]:
    by_label = {row["label"]: row for row in board}
    failed = _failed_run_count(board)
    priority = {row["pattern_code"]: _pattern_priority(row, failed) for row in patterns}
    out = []
    for original in ideas:
        idea = dict(original)
        proposal = idea.get("idea_id", "").startswith("from-traces-") or idea.get("evidence_text") == "from traces"
        labels = [] if proposal else linked_labels(idea, list(by_label))
        closed = rl.verdict(idea) in CLOSED_VERDICTS
        if labels:
            chosen = [by_label[label] for label in labels]
            task_set = chosen[0]["task_set_code"]
            peers = [row for row in board if row["label"] not in labels and row["task_set_code"] == task_set and task_set]
            machine = chosen[0]["machine"]
            same_machine = [row for row in peers if row["machine"] == machine]
            if same_machine:
                peers = same_machine
            same = [row for row in peers if row["comparable_group"] == chosen[0]["comparable_group"]
                    and not row["comparable_group"].startswith("not-comparable")]
            idea_label = chosen[0]["label"]

            def _calls(budget: str) -> int | None:
                match = re.match(r"(\d+) calls", budget or "")
                return int(match.group(1)) if match else None

            want = _calls(chosen[0]["budget"])
            same_calls = [
                row for row in peers
                if want is not None and _calls(row["budget"]) == want
            ]
            baseline_pool = same or same_calls or peers
            # Longest shared prefix, then the shorter label (the base run, not a later arm).
            baseline_pool = sorted(
                baseline_pool,
                key=lambda row: (
                    -_common_prefix(idea_label, row["label"]),
                    len(row["label"]),
                    row["run_date"],
                    row["label"],
                ),
            )
            idea["result_text"] = _sentence(chosen, baseline_pool[:1])
            if not closed:
                state = _state(idea["result_text"])
                if state == "helped":
                    idea["outcome_kind_code"] = "trace_count"
                    idea["clear_direction_code"] = "up"
                elif state == "hurt":
                    idea["outcome_kind_code"] = "trace_count"
                    idea["clear_direction_code"] = "down"
                elif state == "no clear move":
                    idea["outcome_kind_code"] = "trace_count"
                    idea["clear_direction_code"] = "no_clear_move"
        if not closed:
            shares = [priority[code] for code in PATTERN_CODES if _addresses(idea, code) and priority[code] > 0]
            if shares:
                idea["priority_count"] = str(max(shares))
        out.append(idea)
    addressed = set()
    for idea in out:
        for code in PATTERN_CODES:
            if _addresses(idea, code):
                addressed.add(code)
    have = {idea["idea_id"] for idea in out}
    for row in patterns:
        code = row["pattern_code"]
        if float(row["share_pct"]) <= 5 or code in addressed:
            continue
        idea_id = "from-traces-" + code.replace("_", "-")
        if idea_id in have:
            continue
        fresh = _blank_idea()
        fresh.update({
            "idea_id": idea_id,
            "idea_text": IDEA_TEXT[code],
            "change_text": "from traces",
            "judge_code": "ours",
            "outcome_kind_code": "none",
            "result_text": "not run",
            "evidence_text": "from traces",
            "source_name": row["example_label"],
            "priority_count": str(priority[code]),
            "is_gpu_run": "true",
            "is_agent_change": "true",
            "is_pinned": "false",
        })
        out.append(fresh)
    return out


def _open(idea: dict) -> bool:
    if rl.verdict(idea) != "untested":
        return False
    if str(idea.get("is_agent_change", "")).lower() != "true":
        return False
    return str(idea.get("priority_count", "")).strip() != ""


def steering_rows(ideas: list[dict], when: str) -> list[dict]:
    chosen = [idea for idea in ideas if _open(idea)]
    chosen.sort(key=lambda idea: (-int(idea["priority_count"]), idea["idea_id"]))
    rows = []
    for idea in chosen[:5]:
        rows.append({
            "direction_id": idea["idea_id"],
            "direction_text": idea["idea_text"],
            "rounds_left_count": "1",
            "idea_id": idea["idea_id"],
            "created_at_ts": when,
        })
    return rows


def steer_snapshot(
    board: list[dict],
    patterns: list[dict],
    ideas: list[dict],
    steering: list[dict],
    entries: list[dict] | None = None,
) -> str:
    ranked = sorted(patterns, key=lambda row: (-float(row["share_pct"]), row["pattern_code"]))[:5]
    learned = []
    for row in ranked:
        learned.append(
            f"- {row['pattern_code'].replace('_', ' ')}: {row['task_count']} tasks in "
            f"{row['run_count']} runs ({row['share_pct']}% of runs), "
            f"example {row['example_label']} {row['example_task_id']}".rstrip()
        )
    while len(learned) < 5:
        learned.append("- No further pattern is in this fixture.")
    failed = ["| Pattern | Runs | Tasks | Share | Example |", "|---|---|---|---|---|"]
    for row in patterns:
        failed.append(
            f"| {row['pattern_code']} | {row['run_count']} | {row['task_count']} | "
            f"{row['share_pct']}% | {row['example_label']} {row['example_task_id']} |".rstrip()
        )
    by_id = {idea["idea_id"]: idea for idea in ideas}
    by_label = {row["label"]: row for row in board}
    nxt = ["| Order | Idea | Machine |", "|---|---|---|"]
    for index, row in enumerate(steering, start=1):
        idea = by_id.get(row["idea_id"], {})
        machine = ""
        for code in PATTERN_CODES:
            if _addresses(idea, code):
                example = next(item for item in patterns if item["pattern_code"] == code)["example_label"]
                if example in by_label:
                    machine = by_label[example]["machine"]
                break
        if not machine and idea.get("source_name") in by_label:
            machine = by_label[idea["source_name"]]["machine"]
        nxt.append(f"| {index} | {row['direction_text']} | {machine or 'unknown'} |")
    entry_rows = entries if entries is not None else lb.read_entries(ROOT / "analysis" / "leaderboard_entry.csv")
    pending = lb.pending_brief(entry_rows)
    entry_table = lb.entry_scoreboard_lines(entry_rows)
    return "\n".join([
        "# Steer snapshot",
        "",
        "## Pending leaderboard entry",
        pending,
        "",
        *entry_table,
        "## What we learned",
        *learned,
        "",
        "## What failed and why",
        *failed,
        "",
        "## What runs next",
        *nxt,
        "",
    ])


def _write_csv(path: Path, columns: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({column: row.get(column, "") for column in columns})


def write_outputs(
    root: Path,
    board,
    patterns,
    ideas,
    steering,
    page: str,
    entries: list[dict] | None = None,
) -> None:
    analysis = root / "analysis"
    _write_csv(analysis / "run_scoreboard.csv", SCOREBOARD_COLUMNS, board)
    _write_csv(analysis / "failure_pattern.csv", PATTERN_COLUMNS, patterns)
    _write_csv(analysis / "ideas.csv", rl.COLUMNS, ideas)
    _write_csv(analysis / "steering.csv", rl.STEERING_COLUMNS, steering)
    if entries is not None:
        lb.write_entries(analysis / "leaderboard_entry.csv", entries)
    (analysis / "steer_snapshot.md").write_text(page)


def _chunks(data: dict, host: str, token: str) -> list[list]:
    result = data.get("result") or {}
    rows = list(result.get("data_array") or [])
    statement_id = data.get("statement_id")
    nxt = result.get("next_chunk_index")
    while nxt is not None and statement_id:
        request = urllib.request.Request(
            f"{host}/api/2.0/sql/statements/{statement_id}/result/chunks/{nxt}",
            headers={"Authorization": f"Bearer {token}"},
        )
        with urllib.request.urlopen(request, timeout=180) as response:
            chunk = json.load(response)
        rows.extend(chunk.get("data_array") or [])
        nxt = chunk.get("next_chunk_index")
    return rows


def _sql(statement: str, host: str, token: str) -> list[dict]:
    body = json.dumps({
        "warehouse_id": WAREHOUSE,
        "statement": statement,
        "wait_timeout": "50s",
    }).encode()
    request = urllib.request.Request(
        f"{host}/api/2.0/sql/statements",
        data=body,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=180) as response:
        data = json.load(response)
    state = (data.get("status") or {}).get("state")
    waited = 0
    while state in ("PENDING", "RUNNING") and waited < 240:
        statement_id = data.get("statement_id")
        if not statement_id:
            break
        import time
        time.sleep(2)
        waited += 2
        poll = urllib.request.Request(
            f"{host}/api/2.0/sql/statements/{statement_id}",
            headers={"Authorization": f"Bearer {token}"},
        )
        with urllib.request.urlopen(poll, timeout=60) as response:
            data = json.load(response)
        state = (data.get("status") or {}).get("state")
    if state != "SUCCEEDED":
        err = (data.get("status") or {}).get("error") or {}
        raise SystemExit(f"SQL {state}: {err.get('error_code', '')}")
    cols = [c["name"] for c in (data.get("manifest") or {}).get("schema", {}).get("columns") or []]
    return [dict(zip(cols, row)) for row in _chunks(data, host, token)]


def pull_rows(host: str, token: str) -> tuple[list[dict], list[dict]]:
    """Task rows and span hits. The statement returns codes, ids and paths, not task text."""
    tasks_sql = f"""
    SELECT tags['run_label'] AS label,
           any_value(tags['agent_name']) AS agent,
           coalesce(any_value(tags['task_set_code']), '') AS task_set_code,
           tags['instance_id'] AS instance_id,
           any_value(tags['is_resolved']) AS is_resolved,
           any_value(tags['outcome_code']) AS outcome,
           any_value(tags['ended_code']) AS ended,
           min(tags['loaded_ts']) AS loaded_ts,
           max(variant_get(s.attributes, '$.agent_seconds', 'double')) AS seconds,
           max(variant_get(s.attributes, '$.tool_call_count', 'int')) AS tool_calls
    FROM {SCHEMA}.coding_agent_trace_unified u
    LATERAL VIEW explode(u.spans) e AS s
    WHERE tags['run_label'] IS NOT NULL AND tags['instance_id'] IS NOT NULL
    GROUP BY tags['run_label'], tags['instance_id']
    """
    hits_sql = f"""
    SELECT label, instance_id, kind, '' AS path FROM (
      SELECT tags['run_label'] AS label, tags['instance_id'] AS instance_id,
             CASE
               WHEN s.name = 'edit_file' AND s.status.code = 'STATUS_CODE_ERROR' THEN 'edit_fail'
               WHEN s.name = 'write_file'
                    AND regexp_extract(to_json(s.attributes), '"error_message":"([^"]*)"', 1) LIKE 'Path traversal%'
                    THEN 'write_refused'
               WHEN s.name = 'run_command'
                    AND regexp_extract(to_json(s.attributes), '"error_type":"([^"]*)"', 1) = 'TimeoutExceeded'
                    THEN 'command_timeout'
               ELSE ''
             END AS kind
      FROM {SCHEMA}.coding_agent_trace_unified u
      LATERAL VIEW explode(u.spans) e AS s
      WHERE tags['run_label'] IS NOT NULL
        AND s.name IN ('edit_file', 'write_file', 'run_command')
    ) WHERE kind <> ''
    GROUP BY label, instance_id, kind
    UNION ALL
    SELECT label, instance_id, 'repeated_read' AS kind, '' AS path FROM (
      SELECT tags['run_label'] AS label, tags['instance_id'] AS instance_id,
             regexp_extract(to_json(s.attributes), '"filepath":"([^"]*)"', 1) AS path,
             COUNT(*) AS n
      FROM {SCHEMA}.coding_agent_trace_unified u
      LATERAL VIEW explode(u.spans) e AS s
      WHERE s.name = 'read_file' AND s.status.code = 'STATUS_CODE_OK' AND tags['run_label'] IS NOT NULL
      GROUP BY tags['run_label'], tags['instance_id'],
               regexp_extract(to_json(s.attributes), '"filepath":"([^"]*)"', 1)
      HAVING n >= 3
    ) GROUP BY label, instance_id
    """
    context_sql = f"""
    SELECT tags['run_label'] AS label, tags['instance_id'] AS instance_id
    FROM {SCHEMA}.coding_agent_trace_unified
    WHERE tags['run_label'] IS NOT NULL AND (
      lower(response) LIKE '%context length%'
      OR lower(response) LIKE '%context window%'
      OR lower(response) LIKE '%maximum context%'
    )
    """
    task_rows = []
    for row in _sql(tasks_sql, host, token):
        task_rows.append({
            "label": row["label"],
            "agent": row.get("agent") or "",
            "task_set_code": row.get("task_set_code") or "",
            "instance_id": row["instance_id"],
            "resolved": str(row.get("is_resolved") or "").lower() in ("true", "1", "yes"),
            "outcome": row.get("outcome") or "",
            "ended": row.get("ended") or "",
            "seconds": float(row["seconds"]) if row.get("seconds") not in (None, "") else None,
            "tool_calls": int(float(row["tool_calls"])) if row.get("tool_calls") not in (None, "") else None,
            "loaded_ts": row.get("loaded_ts") or "",
        })
    hits = []
    for row in _sql(hits_sql, host, token):
        if row.get("kind"):
            hits.append({
                "label": row["label"],
                "instance_id": row["instance_id"],
                "kind": row["kind"],
                "path": row.get("path") or "",
            })
    for row in _sql(context_sql, host, token):
        hits.append({"label": row["label"], "instance_id": row["instance_id"], "kind": "context_wipe", "path": ""})
    return task_rows, hits


def build_from(tasks: list[dict], hits: list[dict], ideas: list[dict], when: str):
    entries = lb.build()
    board = scoreboard(tasks, entries)
    patterns = failure_patterns(tasks, hits)
    updated = apply_ideas(ideas, board, patterns)
    steering = steering_rows(updated, when=when)
    page = steer_snapshot(board, patterns, updated, steering, entries)
    return board, patterns, updated, steering, page, entries


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    when = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    ideas = rl.load_ideas(ROOT / "analysis" / "ideas.csv")
    if "--fixture" in argv:
        payload = json.loads(Path(argv[argv.index("--fixture") + 1]).read_text())
        tasks, hits = payload["tasks"], payload["hits"]
    else:
        host = (os.environ.get("DATABRICKS_HOST") or "").rstrip("/")
        if not host:
            raise SystemExit("DATABRICKS_HOST is not set")
        token = require_token(os.environ)
        tasks, hits = pull_rows(host, token)
    board, patterns, updated, steering, page, entries = build_from(tasks, hits, ideas, when)
    write_outputs(ROOT, board, patterns, updated, steering, page, entries)
    rl.main([])
    labels = {row["label"] for row in board}
    print(f"runs {len(board)} tasks {len(tasks)} labels {len(labels)}")
    print(f"steering {' '.join(row['idea_id'] for row in steering)}")
    print(lb.pending_brief(entries))
    return 0


if __name__ == "__main__":
    sys.exit(main())
