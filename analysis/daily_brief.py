"""Morning brief: re-sync learnings and send one low-priority ntfy message via notify.daily.

Runs at 7:00 AM Central. Never starts a GPU run or a submission.

    python analysis/daily_brief.py
    python analysis/daily_brief.py --dry-run
"""
from __future__ import annotations

import csv
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
import notify  # noqa: E402

CENTRAL = ZoneInfo("America/Chicago")


def _scoreboard() -> list[dict]:
    path = ROOT / "analysis" / "run_scoreboard.csv"
    if not path.is_file():
        return []
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def _ideas() -> list[dict]:
    path = ROOT / "analysis" / "ideas.csv"
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def _steering() -> list[dict]:
    path = ROOT / "analysis" / "steering.csv"
    if not path.is_file():
        return []
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def _leaderboard_scores(ideas: list[dict]) -> tuple[str, str]:
    """Best recorded public score and yesterday's entry, as plain ratios."""
    board = []
    for idea in ideas:
        if idea.get("outcome_kind_code") != "leaderboard":
            continue
        after = (idea.get("score_after_ratio") or "").strip()
        if after == "":
            continue
        board.append((float(after), idea.get("idea_id") or "", idea.get("idea_text") or ""))
    board.sort(reverse=True)
    best = f"{board[0][0]:.2f} ({board[0][1]})" if board else "none yet"
    yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%d")
    yday = "none"
    for idea in ideas:
        blob = " ".join([
            idea.get("result_text") or "",
            idea.get("evidence_text") or "",
            idea.get("source_name") or "",
        ])
        if yesterday in blob and idea.get("outcome_kind_code") == "leaderboard":
            score = (idea.get("score_after_ratio") or "").strip() or "pending"
            yday = f"{score} ({idea.get('idea_id')})"
            break
    return best, yday


def _overnight(board: list[dict]) -> str:
    today_central = datetime.now(CENTRAL).date()
    yesterday = today_central - timedelta(days=1)
    ran = []
    for row in board:
        day = (row.get("run_date") or "")[:10]
        if not day:
            continue
        try:
            d = datetime.strptime(day, "%Y-%m-%d").date()
        except ValueError:
            continue
        if d in (yesterday, today_central):
            ran.append(
                f"{row['label']} {row['solved_count']}/{row['task_count']}"
            )
    if not ran:
        return "nothing new overnight"
    return "; ".join(ran[:4])


def _recommended(ideas: list[dict], steering: list[dict]) -> str:
    if not steering:
        return "no direction queued"
    top = steering[0]
    idea_id = top.get("idea_id") or top.get("direction_id") or ""
    by = {idea["idea_id"]: idea for idea in ideas}
    idea = by.get(idea_id, {})
    needs = "owner yes" if str(idea.get("is_gpu_run", "")).lower() == "true" else "no GPU yes needed"
    text = top.get("direction_text") or idea.get("idea_text") or idea_id
    return f"{text} [{idea_id}]; needs: {needs}"


def _pending_entry_line() -> str:
    path = ROOT / "analysis" / "leaderboard_entry.py"
    if not path.is_file():
        return "No pending leaderboard entry."
    import importlib.util
    spec = importlib.util.spec_from_file_location("leaderboard_entry", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    rows = mod.read_entries(ROOT / "analysis" / "leaderboard_entry.csv")
    if not rows:
        rows = mod.build()
    return mod.pending_brief(rows)


def _ratio(text) -> str:
    try:
        return f"{float(text):.2f}"
    except (TypeError, ValueError):
        return "?"


def scout_line(line_rows: list[dict], lead_rows: list[dict], now=None) -> str:
    """Both boards against their previous reading, and the leads the scout proposed in the last day (#181)."""
    if not line_rows:
        return "Scout: no readings yet."
    parts = []
    for board in ("small", "main"):
        rows = sorted((r for r in line_rows if r.get("board_code") == board), key=lambda r: r.get("read_at_ts", ""))
        if not rows:
            continue
        cur = rows[-1]
        prev = rows[-2] if len(rows) > 1 else None
        top = f"{board} top {_ratio(cur.get('top_score_ratio'))}"
        us = f"us {_ratio(cur.get('our_score_ratio'))} #{cur.get('our_rank_num', '?')}"
        if prev:
            if prev.get("top_score_ratio") != cur.get("top_score_ratio"):
                top += f" (was {_ratio(prev.get('top_score_ratio'))})"
            if (prev.get("our_score_ratio"), prev.get("our_rank_num")) != (cur.get("our_score_ratio"), cur.get("our_rank_num")):
                us += f" (was {_ratio(prev.get('our_score_ratio'))} #{prev.get('our_rank_num', '?')})"
        parts.append(f"{top}, line {_ratio(cur.get('line_10pct_score_ratio'))}, {us}")
    stamp = now if isinstance(now, str) else (now or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")
    cutoff = (datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ") - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    fresh = [r for r in lead_rows if r.get("promoted_at_ts", "") >= cutoff]
    if fresh:
        names = ", ".join(
            f"{r['notebook_ref']} ({r.get('model_code', '?')}, "
            f"{'claims ' + _ratio(r['claimed_score_ratio']) if r.get('claimed_score_ratio') else 'no claim'})"
            for r in fresh[:3])
        more = f" and {len(fresh) - 3} more" if len(fresh) > 3 else ""
        parts.append(f"{len(fresh)} new lead{'s' if len(fresh) > 1 else ''}: {names}{more}")
    else:
        parts.append("no new leads")
    return "Scout: " + "; ".join(parts) + "."


def _scout_files() -> tuple[list[dict], list[dict]]:
    out = []
    for name in ("leaderboard_line.csv", "scout_leads.csv"):
        path = ROOT / "analysis" / name
        out.append(list(csv.DictReader(path.open(newline=""))) if path.is_file() else [])
    return out[0], out[1]


def build_message() -> str:
    ideas = _ideas()
    board = _scoreboard()
    steering = _steering()
    best, yday = _leaderboard_scores(ideas)
    meaning = f"Our best public score is {best}."
    detail = (
        f"Yesterday's entry: {yday}. "
        f"Overnight: {_overnight(board)}. "
        f"Today: {_recommended(ideas, steering)}. "
        f"{_pending_entry_line()} "
        f"{scout_line(*_scout_files())}"
    )
    return notify.plain_body(meaning, detail=detail, need="nothing")


def run_sync() -> None:
    env = os.environ.copy()
    nlp_env = Path("/home/developer/projects/health-transformation-lab-nlp/.env")
    if nlp_env.is_file():
        for line in nlp_env.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                key, val = line.split("=", 1)
                env.setdefault(key.strip(), val.strip().strip('"').strip("'"))
    subprocess.run(
        [sys.executable, str(ROOT / "analysis" / "sync_learnings.py")],
        check=True,
        cwd=str(ROOT),
        env=env,
    )


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    dry = "--dry-run" in argv
    if "--no-sync" not in argv:
        run_sync()
    message = build_message()
    print(message)
    if dry:
        return 0
    notify.daily(message)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
