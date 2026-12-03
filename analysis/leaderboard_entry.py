"""Leaderboard entry wall-time ledger (CPU only).

One row per competition entry in `analysis/leaderboard_entry.csv`:

    ref, submitted_ts, finished_ts, wall_hours, final_status_text,
    budget_calls, budget_minutes, mean_task_seconds, below_017_mean

`finished_ts` is the first time the submission watcher saw COMPLETE or failed.
`wall_hours` is finished less submitted. `final_status_text` is the public score
or `Notebook Timeout`. Unknown times are the literal `unknown`, never guessed.

Budgets and mean seconds come from our measured Kaggle 4×L4 runs for that setting.
A candidate is flagged (`below_017_mean=no`) when its mean is not at least 25%
below the 0.17 entry's measured mean (253 s at 36 calls / 8 min).

    python analysis/leaderboard_entry.py
    python analysis/leaderboard_entry.py --from-kaggle
"""
from __future__ import annotations

import argparse
import csv
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENTRIES_PATH = ROOT / "analysis" / "leaderboard_entry.csv"
PLAN_PATH = ROOT / "docs" / "leaderboard-plan.md"
HTL_LEDGER = Path(
    os.environ.get("HTL_LEADERBOARD_LEDGER")
    or "/home/developer/projects/health-transformation-lab-nlp/data/tasks/leaderboard_entries.csv"
)

COLUMNS = [
    "ref",
    "submitted_ts",
    "finished_ts",
    "wall_hours",
    "final_status_text",
    "budget_calls",
    "budget_minutes",
    "mean_task_seconds",
    "below_017_mean",
    "source_name",
]

# 0.17 entry (58486057): 36 calls / 8 minutes; hard36 mean 253 s on Kaggle 4×L4.
BASELINE_017_MEAN_SECONDS = 253
BASELINE_017_REF = "58486057"
SPEED_THRESHOLD = BASELINE_017_MEAN_SECONDS * 0.75  # 189.75: at least 25% below
TIMEOUT_HOURS = 12.0

# Budget and our measured mean for each known entry. mean_task_seconds empty = not measured.
ENTRY_META = {
    "58290615": {"budget_calls": "40", "budget_minutes": "4.5", "mean_task_seconds": "", "label": "1"},
    "58333590": {"budget_calls": "40", "budget_minutes": "4.5", "mean_task_seconds": "", "label": "3"},
    "58364801": {"budget_calls": "40", "budget_minutes": "4.5", "mean_task_seconds": "", "label": "4"},
    "58406723": {"budget_calls": "28", "budget_minutes": "5", "mean_task_seconds": "", "label": "31B-d2-5m"},
    "58448837": {"budget_calls": "28", "budget_minutes": "8", "mean_task_seconds": "", "label": "31B-public"},
    "58486057": {"budget_calls": "36", "budget_minutes": "8", "mean_task_seconds": "253", "label": "31B-e8"},
    "58575084": {"budget_calls": "36", "budget_minutes": "8", "mean_task_seconds": "253", "label": "31B-e8-repeat"},
    "58622854": {"budget_calls": "50", "budget_minutes": "8", "mean_task_seconds": "305", "label": "31B-e8-50calls"},
}

# Observed pending→terminal transitions from kaggle-results/leaderboard-entries-* (never guessed).
# Seeded with main's pending row for 58364801; others from consecutive watcher snapshots.
WATCHER_BACKFILL = {
    "58364801": {
        "finished_ts": "2026-11-15T17:48:36Z",
        "wall_hours": "15.50",
        "final_status_text": "0.05",
        "source_name": "watcher:leaderboard-entries-43743124224",
    },
    "58406723": {
        "finished_ts": "2026-11-17T00:07:08Z",
        "wall_hours": "23.98",
        "final_status_text": "0.12",
        "source_name": "watcher:leaderboard-entries-43984870622",
    },
    "58448837": {
        "finished_ts": "2026-11-18T03:31:26Z",
        "wall_hours": "27.43",
        "final_status_text": "0.15",
        "source_name": "watcher:leaderboard-entries-44230934600",
    },
    "58486057": {
        "finished_ts": "2026-11-19T03:03:25Z",
        "wall_hours": "27.00",
        "final_status_text": "0.17",
        "source_name": "watcher:leaderboard-entries-44448595061",
    },
    "58575084": {
        "finished_ts": "2026-11-20T16:52:45Z",
        "wall_hours": "22.16",
        "final_status_text": "Notebook Timeout",
        "source_name": "watcher:leaderboard-entries-44777628050",
    },
}

# Already terminal when first watched: wall time unknown. Plan names no exact finish clock.
UNKNOWN_WALL = {
    "58290615": {"final_status_text": "0.05", "source_name": "first_sight_terminal"},
    "58333590": {"final_status_text": "0.03", "source_name": "first_sight_terminal"},
    # #86: the 50-call entry ended at the notebook runtime limit; Kaggle lists it COMPLETE with no score.
    "58622854": {"final_status_text": "Notebook Timeout", "source_name": "leaderboard_plan:#86"},
}

COMPETITION = "gemma-4-developer-agent"
TOKEN_NAME = "KAGGLE_API_TOKEN"
NO_SCORE_TEXT = "complete, no score"

TS = "%Y-%m-%dT%H:%M:%SZ"
_TIMEOUT = re.compile(r"exceeded the allowed runtime", re.I)


def parse_ts(text: str) -> datetime:
    return datetime.strptime(text, TS).replace(tzinfo=timezone.utc)


def wall_hours(submitted_ts: str, finished_ts: str) -> str:
    if not submitted_ts or not finished_ts or finished_ts == "unknown":
        return "unknown" if finished_ts == "unknown" or not finished_ts else ""
    return f"{(parse_ts(finished_ts) - parse_ts(submitted_ts)).total_seconds() / 3600:.2f}"


def below_017_mean(mean_task_seconds: str) -> str:
    """yes / no / unknown — no when mean is not at least 25% below the 0.17 entry's 253 s."""
    if mean_task_seconds.strip() == "":
        return "unknown"
    try:
        mean = float(mean_task_seconds)
    except ValueError:
        return "unknown"
    return "yes" if mean <= SPEED_THRESHOLD + 1e-9 else "no"


def final_status_from_api(status: str, public_score: str, error_description: str = "") -> str:
    if _TIMEOUT.search(error_description or ""):
        return "Notebook Timeout"
    if (public_score or "").strip() != "":
        return str(public_score).strip()
    if (status or "").lower() == "pending":
        return "pending"
    if (status or "").lower() == "error":
        return "Notebook Timeout" if _TIMEOUT.search(error_description or "") else "error"
    return ""


def empty_row(ref: str) -> dict:
    meta = ENTRY_META.get(ref, {})
    mean = meta.get("mean_task_seconds", "")
    return {
        "ref": ref,
        "submitted_ts": _submitted_from_plan_or_api(ref),
        "finished_ts": "",
        "wall_hours": "",
        "final_status_text": "",
        "budget_calls": meta.get("budget_calls", ""),
        "budget_minutes": meta.get("budget_minutes", ""),
        "mean_task_seconds": mean,
        "below_017_mean": below_017_mean(mean),
        "source_name": "",
    }


def merge_row(base: dict, **updates) -> dict:
    row = dict(base)
    row.update({k: v for k, v in updates.items() if v is not None})
    mean = row.get("mean_task_seconds", "")
    row["below_017_mean"] = below_017_mean(mean)
    if row.get("finished_ts") == "unknown":
        row["wall_hours"] = "unknown"
    elif row.get("submitted_ts") and row.get("finished_ts") and not row.get("wall_hours"):
        row["wall_hours"] = wall_hours(row["submitted_ts"], row["finished_ts"])
    return row


def backfill_rows() -> dict[str, dict]:
    """Known entries only. Unknown finish times stay `unknown`."""
    rows: dict[str, dict] = {}
    for ref, meta in ENTRY_META.items():
        rows[ref] = empty_row(ref)
    for ref, known in UNKNOWN_WALL.items():
        rows[ref] = merge_row(
            rows.get(ref, empty_row(ref)),
            finished_ts="unknown",
            wall_hours="unknown",
            final_status_text=known["final_status_text"],
            source_name=known["source_name"],
            submitted_ts=_submitted_from_plan_or_api(ref),
        )
    for ref, known in WATCHER_BACKFILL.items():
        rows[ref] = merge_row(
            rows.get(ref, empty_row(ref)),
            finished_ts=known["finished_ts"],
            wall_hours=known["wall_hours"],
            final_status_text=known["final_status_text"],
            source_name=known["source_name"],
            submitted_ts=_submitted_from_plan_or_api(ref),
        )
    return rows


def _submitted_from_plan_or_api(ref: str) -> str:
    # Hard-coded submitted times from the Kaggle submissions list / watcher (not guessed).
    known = {
        "58290615": "2026-11-13T01:09:18Z",
        "58333590": "2026-11-14T05:52:38Z",
        "58364801": "2026-11-15T02:18:52Z",
        "58406723": "2026-11-16T00:08:33Z",
        "58448837": "2026-11-17T00:05:34Z",
        "58486057": "2026-11-18T00:03:11Z",
        "58575084": "2026-11-19T18:43:21Z",
        "58622854": "2026-11-20T16:48:12Z",
    }
    return known.get(ref, "")


def _terminal_text(text: str) -> bool:
    t = (text or "").strip()
    if t in ("", "pending"):
        return False
    if t == "Notebook Timeout":
        return True
    try:
        float(t)
        return True
    except ValueError:
        return t != ""


def apply_watcher_ledger(rows: dict[str, dict], ledger_rows: list[dict], now: datetime | None = None) -> dict[str, dict]:
    """Update from the live htlnlp ledger without inventing finish times."""
    del now  # reserved for future elapsed fields
    for raw in ledger_rows:
        ref = str(raw.get("ref") or "")
        if not ref:
            continue
        base = rows.get(ref, empty_row(ref))
        submitted = raw.get("submitted_ts") or base.get("submitted_ts") or _submitted_from_plan_or_api(ref)
        status = (raw.get("status") or "").lower()
        score = raw.get("public_score") or ""
        text = raw.get("final_status_text") or final_status_from_api(status, score, raw.get("error_description") or "")
        finished = raw.get("finished_ts") or raw.get("completed_ts") or ""
        hours = raw.get("wall_hours") or raw.get("scoring_hours") or ""
        base_finished = base.get("finished_ts") or ""
        base_text = base.get("final_status_text") or ""
        # A known backfill (score / Notebook Timeout + finish clock) wins over a stale pending ledger row.
        if _terminal_text(base_text) and base_finished and base_finished != "unknown":
            if status == "pending" or not _terminal_text(text):
                rows[ref] = merge_row(base, submitted_ts=submitted or base.get("submitted_ts"))
                continue
        # Keep a previously known finish; never clear unknown to a guess.
        if base_finished and base_finished != "unknown" and not finished:
            finished = base_finished
            hours = base.get("wall_hours") or hours
        if not finished and status in ("complete", "error") and base_finished == "unknown":
            finished = "unknown"
            hours = "unknown"
        if status == "pending" and not _terminal_text(base_text):
            finished = ""
            hours = ""
            text = text or "pending"
        source = base.get("source_name") or ""
        if finished and finished != "unknown" and not source:
            source = "watcher_ledger"
        if not hours and finished and finished != "unknown" and submitted:
            hours = wall_hours(submitted, finished)
        if finished == "unknown":
            hours = "unknown"
        rows[ref] = merge_row(
            base,
            submitted_ts=submitted,
            finished_ts=finished,
            wall_hours=hours,
            final_status_text=text or base_text or "",
            source_name=source or base.get("source_name") or "",
        )
    return rows


def kaggle_ts(text: str) -> str:
    """Kaggle's submissions list writes `2026-11-26 17:40:19.553000` (UTC); the ledger keeps ISO 8601."""
    stamp = (text or "").strip().split(".", 1)[0]
    if not stamp:
        return ""
    return datetime.strptime(stamp, "%Y-%m-%d %H:%M:%S").strftime(TS)


def apply_kaggle_submissions(rows: dict[str, dict], subs: list[dict]) -> dict[str, dict]:
    """Merge Kaggle's own submissions list (#189). Scores and statuses come from Kaggle; a finish time is
    never invented (the list has none), so a terminal row with no recorded finish reads `unknown`."""
    for raw in subs:
        ref = str(raw.get("ref") or "").strip()
        if not ref:
            continue
        status = (raw.get("status") or "").rsplit(".", 1)[-1].strip().lower()
        score = (raw.get("publicScore") or "").strip()
        base = rows.get(ref) or empty_row(ref)
        base_text = (base.get("final_status_text") or "").strip()
        submitted = base.get("submitted_ts") or kaggle_ts(raw.get("date") or "")
        source = base.get("source_name") or "kaggle_submissions_list"
        if status == "pending":
            text = base_text if _terminal_text(base_text) else "pending"
            rows[ref] = merge_row(base, submitted_ts=submitted, final_status_text=text, source_name=source)
            continue
        if score:
            text = score
        elif _terminal_text(base_text):
            text = base_text
        else:
            text = "error" if status == "error" else NO_SCORE_TEXT
        finished = base.get("finished_ts") or "unknown"
        hours = base.get("wall_hours") if finished != "unknown" else "unknown"
        rows[ref] = merge_row(base, submitted_ts=submitted, finished_ts=finished, wall_hours=hours or "",
                              final_status_text=text, source_name=source)
    return rows


def kaggle_submissions() -> list[dict]:
    """Our entries from `kaggle competitions submissions <competition> --csv`. Needs KAGGLE_API_TOKEN."""
    import io
    import shutil
    import subprocess

    if not os.environ.get(TOKEN_NAME, "").strip():
        raise SystemExit(f"{TOKEN_NAME} is not set: --from-kaggle reads the submissions list through the kaggle CLI.")
    if shutil.which("kaggle") is None:
        raise SystemExit("the kaggle CLI is not installed (pip install kaggle)")
    out = subprocess.run(["kaggle", "competitions", "submissions", COMPETITION, "--csv"],
                         capture_output=True, text=True, timeout=120)
    if out.returncode != 0:
        raise SystemExit(f"kaggle competitions submissions failed (exit {out.returncode}): {out.stderr.strip()[:300]}")
    text = out.stdout[out.stdout.find("ref,"):] if "ref," in out.stdout else ""
    return list(csv.DictReader(io.StringIO(text)))


def is_pending(row: dict) -> bool:
    text = (row.get("final_status_text") or "").strip().lower()
    finished = (row.get("finished_ts") or "").strip()
    if text == "pending":
        return True
    if finished in ("",) and text in ("", "pending"):
        return True
    return False


def pending_brief(rows: list[dict], now: datetime | None = None) -> str:
    """One or two lines for the daily page: hours elapsed and when a timeout becomes likely."""
    from zoneinfo import ZoneInfo

    now = now or datetime.now(timezone.utc)
    pending = [r for r in rows if is_pending(r)]
    if not pending:
        return "No pending leaderboard entry."
    lines = []
    for row in pending:
        submitted = row.get("submitted_ts") or ""
        if not submitted:
            lines.append(f"Pending ref {row['ref']}: submitted_ts unknown.")
            continue
        start = parse_ts(submitted)
        elapsed = (now - start).total_seconds() / 3600
        likely_dt = datetime.fromtimestamp(start.timestamp() + TIMEOUT_HOURS * 3600, tz=timezone.utc)
        utc = likely_dt.strftime("%I:%M %p UTC").lstrip("0")
        central_s = likely_dt.astimezone(ZoneInfo("America/Chicago")).strftime("%I:%M %p Central").lstrip("0")
        lines.append(
            f"Pending ref {row['ref']}: {elapsed:.1f} h elapsed since {submitted}; "
            f"timeout becomes likely at {TIMEOUT_HOURS:.0f} h "
            f"({utc} / {central_s})."
        )
    return "\n".join(lines)


def entry_scoreboard_lines(rows: list[dict]) -> list[str]:
    """Markdown table for the steer / daily page."""
    header = [
        "## Leaderboard entries (wall time)",
        "",
        "| Ref | Budget | Mean s | Wall h | Status | ≥25% below 0.17 mean |",
        "|---|---|---:|---:|---|---|",
    ]
    body = []
    for row in sorted(rows, key=lambda r: r.get("submitted_ts") or ""):
        budget = ""
        if row.get("budget_calls") and row.get("budget_minutes"):
            budget = f"{row['budget_calls']} calls / {row['budget_minutes']} min"
        flag = row.get("below_017_mean") or "unknown"
        if flag == "no":
            flag = "**no**"
        body.append(
            f"| {row['ref']} | {budget or 'unknown'} | {row.get('mean_task_seconds') or 'unknown'} | "
            f"{row.get('wall_hours') or 'unknown'} | {row.get('final_status_text') or ''} | {flag} |"
        )
    return header + body + [""]


def write_entries(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS, lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        for row in sorted(rows, key=lambda r: (r.get("submitted_ts") or "", r.get("ref") or "")):
            writer.writerow({c: row.get(c, "") for c in COLUMNS})


def read_entries(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def build(ledger_path: Path | None = None) -> list[dict]:
    rows = backfill_rows()
    path = ledger_path or HTL_LEDGER
    if path.is_file():
        with path.open(newline="", encoding="utf-8") as handle:
            rows = apply_watcher_ledger(rows, list(csv.DictReader(handle)))
    # Ensure the open 50-call entry is present even if the on-disk ledger is stale.
    pending_ref = "58622854"
    if pending_ref not in rows or not _terminal_text(rows[pending_ref].get("final_status_text") or ""):
        if pending_ref not in rows or not rows[pending_ref].get("finished_ts"):
            rows[pending_ref] = merge_row(
                rows.get(pending_ref, empty_row(pending_ref)),
                submitted_ts=_submitted_from_plan_or_api(pending_ref),
                finished_ts="",
                wall_hours="",
                final_status_text="pending",
                source_name=rows.get(pending_ref, {}).get("source_name") or "kaggle_submissions_list",
            )
    return sorted(rows.values(), key=lambda r: (r.get("submitted_ts") or "", r.get("ref") or ""))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--ledger", type=Path, default=None, help="htlnlp leaderboard_entries.csv")
    ap.add_argument("--out", type=Path, default=ENTRIES_PATH)
    ap.add_argument("--print-pending", action="store_true")
    ap.add_argument("--from-kaggle", action="store_true",
                    help="merge Kaggle's own submissions list into the ledger (#189); needs KAGGLE_API_TOKEN")
    a = ap.parse_args(argv)
    subs = kaggle_submissions() if a.from_kaggle else None   # settings first: fails before any write
    rows = build(a.ledger)
    if subs is not None:
        by_ref = {r["ref"]: r for r in rows}
        for kept in read_entries(a.out) if a.out.is_file() else []:
            by_ref.setdefault(kept["ref"], kept)   # rows a previous refresh added
        rows = sorted(apply_kaggle_submissions(by_ref, subs).values(),
                      key=lambda r: (r.get("submitted_ts") or "", r.get("ref") or ""))
    write_entries(a.out, rows)
    print(f"wrote {a.out} ({len(rows)} entries)")
    if a.print_pending:
        print(pending_brief(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
