"""Poll leaderboard, GPU queue and watcher heartbeat; send notify messages.

Nothing here starts a GPU run or a submission on its own — that takes a Yes on
an action_id through ``approvals``.

    python analysis/control_panel.py           # loop
    python analysis/control_panel.py --once    # one pass
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
import approvals  # noqa: E402
import notify  # noqa: E402

STATE_PATH = ROOT / "analysis" / "control_panel_state.json"
ENTRIES_PATH = ROOT / "analysis" / "leaderboard_entry.csv"
QUEUE_PATH = ROOT / "analysis" / "gpu_queue_after_refresh.md"
WATCHER_HEARTBEAT_PATH = Path(
    os.environ.get(
        "WATCHER_HEARTBEAT_PATH",
        str(Path.home() / ".local/share/researchforge/logs/scheduler_gemma-4-developer-agent.log"),
    )
)
STALE_AFTER = timedelta(minutes=45)
TS = "%Y-%m-%dT%H:%M:%SZ"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _load_state() -> dict:
    if not STATE_PATH.is_file():
        return {}
    return json.loads(STATE_PATH.read_text(encoding="utf-8"))


def _save_state(state: dict) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(STATE_PATH)


def _read_entries(path: Path = ENTRIES_PATH) -> list[dict]:
    if not path.is_file():
        return []
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _is_score(text: str) -> bool:
    try:
        float(text)
        return True
    except ValueError:
        return False


def _best_score(entries: list[dict]) -> float | None:
    best = None
    for row in entries:
        text = (row.get("final_status_text") or "").strip()
        if _is_score(text):
            value = float(text)
            best = value if best is None else max(best, value)
    return best


def on_leaderboard(prev: list[dict], cur: list[dict]) -> None:
    """Send result() when an entry newly scores or times out. Never on backfill."""
    before = {r["ref"]: r for r in prev}
    best = _best_score(cur)
    for row in cur:
        ref = row.get("ref") or ""
        text = (row.get("final_status_text") or "").strip()
        old = before.get(ref) or {}
        old_text = (old.get("final_status_text") or "").strip()
        if text in ("", "pending") or text == old_text:
            continue
        finished = row.get("finished_ts") or ""
        when = ""
        if finished and finished != "unknown":
            try:
                when = f"Finished at {notify.central_time(_parse_maybe(finished))}."
            except ValueError:
                when = ""
        if text == "Notebook Timeout":
            notify.result(
                "Entry ran out of time",
                notify.plain_body(
                    "No score; this slot was lost.",
                    detail=when,
                    need="nothing",
                    ref=ref,
                ),
            )
        elif _is_score(text):
            score = float(text)
            if best is not None and score >= best - 1e-12:
                meaning = "Our best so far."
            else:
                meaning = "A score, but not our best."
            notify.result(
                f"Entry scored {text}",
                notify.plain_body(meaning, detail=when, need="nothing", ref=ref),
            )


def on_submission_slot(entries: list[dict], candidate: dict | None) -> None:
    """When no entry is pending and a preflight-passed candidate exists, ask."""
    if candidate is None or not candidate.get("passed_preflight"):
        return
    pending = [r for r in entries if (r.get("final_status_text") or "").strip().lower() == "pending"]
    if pending:
        return
    command = candidate.get("command") or ""
    name = candidate.get("name") or "candidate"
    change = candidate.get("one_change") or "one change"
    hours = candidate.get("projected_hours") or "?"
    body = notify.plain_body(
        "A new entry is ready to send to the leaderboard.",
        detail=(
            f"The change is: {change}. "
            f"It should take about {hours} hours on the board."
        ),
        need="say Yes to submit it, or No to skip",
    )
    approvals.ask("Ready to submit a new entry", body, command=command)


def on_gpu_ready(label: str, hours_cost: float, hours_left: float, one_change: str) -> None:
    body = notify.plain_body(
        "The next test run is ready, and we have GPU hours left this week.",
        detail=(
            f"The change is: {one_change}. "
            f"It will use about {hours_cost:.0f} hours; we have about {hours_left:.0f} left."
        ),
        need="say Yes to start it, or No to skip",
        ref=label,
    )
    approvals.ask("Ready to start a test run", body, command=f"gpu:{label}")


def on_gpu_graded(
    label: str,
    solved: int,
    baseline_solved: int,
    mean_seconds: float,
    gained: list[str],
    lost: list[str],
    one_change: str = "",
) -> None:
    delta = solved - baseline_solved
    name = (one_change or "").strip() or label
    if delta > 0:
        title = "A better agent was found"
        meaning = f"{name} beat the baseline by {delta} task{'s' if delta != 1 else ''}."
    elif delta < 0:
        title = "Test run finished"
        meaning = f"{name} was worse than the baseline by {-delta} task{'s' if delta != -1 else ''}."
    else:
        title = "Test run finished"
        meaning = f"{name} matched the baseline."
    detail = (
        f"Solved {solved} of 36 (baseline {baseline_solved}). "
        f"About {mean_seconds:.0f} seconds per task."
    )
    if gained:
        detail += f" Newly solved: {len(gained)}."
    if lost:
        detail += f" Lost: {len(lost)}."
    notify.result(
        title,
        notify.plain_body(meaning, detail=detail, need="nothing", ref=label),
    )


def check_watcher_heartbeat(last_check_in: datetime | None, now: datetime | None = None) -> None:
    now = now or _now()
    if last_check_in is None:
        return
    if now - last_check_in < STALE_AFTER:
        return
    minutes = int((now - last_check_in).total_seconds() // 60)
    notify.needs_you(
        "The watcher stopped",
        notify.plain_body(
            "We have not heard from the overnight monitor.",
            detail=f"Last check-in was {notify.central_time(last_check_in)} ({minutes} minutes ago).",
            need="make sure the watcher is running again",
        ),
        action_id="",
    )


def _mtime(path: Path) -> datetime | None:
    if not path.is_file():
        return None
    return datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)


def _read_candidate() -> dict | None:
    """Optional hand-written candidate file written by a pack step."""
    path = ROOT / "analysis" / "submission_candidate.json"
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if not data.get("passed_preflight"):
        return None
    return data


def _read_gpu_ready() -> dict | None:
    """Optional ready-run file: label, hours_cost, hours_left, one_change."""
    path = ROOT / "analysis" / "gpu_ready.json"
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _read_gpu_graded() -> dict | None:
    path = ROOT / "analysis" / "gpu_graded.json"
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def one_pass(now: datetime | None = None) -> None:
    now = now or _now()
    state = _load_state()
    # Refresh the entry CSV from the htlnlp ledger when present (CPU only).
    try:
        import leaderboard_entry as lb
        lb.write_entries(ENTRIES_PATH, lb.build())
    except Exception:  # noqa: BLE001
        pass
    entries = _read_entries()
    prev = state.get("entries") or []
    # First pass after install: write state only. Never replay old scores as new alerts.
    if not state.get("seeded_entries"):
        state["entries"] = entries
        state["seeded_entries"] = True
    else:
        on_leaderboard(prev, entries)
        state["entries"] = entries

    # Submission slot: only ask once per candidate command until answered/expired.
    candidate = _read_candidate()
    asked_submit = state.get("asked_submit_command") or ""
    if candidate and candidate.get("command") != asked_submit:
        on_submission_slot(entries, candidate)
        state["asked_submit_command"] = candidate.get("command") or asked_submit

    ready = _read_gpu_ready()
    asked_gpu = state.get("asked_gpu_label") or ""
    if ready and ready.get("label") and ready["label"] != asked_gpu:
        on_gpu_ready(
            label=ready["label"],
            hours_cost=float(ready.get("hours_cost") or 0),
            hours_left=float(ready.get("hours_left") or 0),
            one_change=str(ready.get("one_change") or ""),
        )
        state["asked_gpu_label"] = ready["label"]

    graded = _read_gpu_graded()
    last_graded = state.get("last_graded_label") or ""
    if graded and graded.get("label") and graded["label"] != last_graded:
        on_gpu_graded(
            label=graded["label"],
            solved=int(graded.get("solved") or 0),
            baseline_solved=int(graded.get("baseline_solved") or 0),
            mean_seconds=float(graded.get("mean_seconds") or 0),
            gained=list(graded.get("gained") or []),
            lost=list(graded.get("lost") or []),
            one_change=str(graded.get("one_change") or ""),
        )
        state["last_graded_label"] = graded["label"]

    last_alert = state.get("watcher_stale_alert_ts") or ""
    heartbeat = _mtime(WATCHER_HEARTBEAT_PATH)
    if heartbeat is not None:
        state["watcher_last_seen_ts"] = heartbeat.strftime(TS)
        if now - heartbeat >= STALE_AFTER:
            # Alert at most once per stale episode.
            if not last_alert or _parse_maybe(last_alert) < heartbeat:
                check_watcher_heartbeat(heartbeat, now=now)
                state["watcher_stale_alert_ts"] = now.strftime(TS)

    state["last_pass_ts"] = now.strftime(TS)
    _save_state(state)


def _parse_maybe(text: str) -> datetime:
    return datetime.strptime(text, TS).replace(tzinfo=timezone.utc)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--interval", type=float, default=120.0)
    a = ap.parse_args(argv)
    if a.once:
        one_pass()
        return 0
    while True:
        try:
            one_pass()
        except Exception as exc:  # noqa: BLE001
            print(f"control_panel error: {type(exc).__name__}", file=sys.stderr)
        time.sleep(a.interval)


if __name__ == "__main__":
    raise SystemExit(main())
