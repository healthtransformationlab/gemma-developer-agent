"""Leaderboard entry wall hours: known times only, never guessed."""
import importlib.util
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load():
    spec = importlib.util.spec_from_file_location(
        "leaderboard_entry", ROOT / "analysis" / "leaderboard_entry.py"
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules["leaderboard_entry"] = module
    spec.loader.exec_module(module)
    return module


le = _load()


def test_backfill_marks_first_sight_entries_unknown_and_keeps_watcher_transitions():
    rows = {r["ref"]: r for r in le.build(ledger_path=Path("/nonexistent"))}
    assert rows["58290615"]["finished_ts"] == "unknown"
    assert rows["58290615"]["wall_hours"] == "unknown"
    assert rows["58290615"]["final_status_text"] == "0.05"
    assert rows["58486057"]["finished_ts"] == "2026-11-19T03:03:25Z"
    assert rows["58486057"]["wall_hours"] == "27.00"
    assert rows["58486057"]["final_status_text"] == "0.17"
    assert rows["58575084"]["final_status_text"] == "Notebook Timeout"
    assert rows["58575084"]["wall_hours"] == "22.16"


def test_mean_flag_is_no_unless_at_least_25_percent_below_017_baseline():
    assert le.SPEED_THRESHOLD == le.BASELINE_017_MEAN_SECONDS * 0.75
    assert le.below_017_mean("253") == "no"
    assert le.below_017_mean("305") == "no"
    assert le.below_017_mean("189") == "yes"
    assert le.below_017_mean("") == "unknown"
    rows = {r["ref"]: r for r in le.build(ledger_path=Path("/nonexistent"))}
    assert rows["58486057"]["mean_task_seconds"] == "253"
    assert rows["58486057"]["below_017_mean"] == "no"
    assert rows["58622854"]["mean_task_seconds"] == "305"
    assert rows["58622854"]["below_017_mean"] == "no"


def test_pending_brief_names_elapsed_hours_and_timeout_likely_clock():
    rows = [{
        "ref": "58622854",
        "submitted_ts": "2026-11-20T16:48:12Z",
        "finished_ts": "",
        "wall_hours": "",
        "final_status_text": "pending",
    }]
    now = datetime(2026, 11, 20, 20, 48, 12, tzinfo=timezone.utc)
    text = le.pending_brief(rows, now=now)
    assert "58622854" in text
    assert "4.0 h elapsed" in text
    assert "timeout becomes likely at 12 h" in text
    assert "UTC" in text and "Central" in text


def test_watcher_ledger_pending_to_complete_sets_finished_without_overwriting_known():
    seed = le.backfill_rows()
    ledger = [{
        "ref": "58622854",
        "submitted_ts": "2026-11-20T16:48:12Z",
        "status": "pending",
        "public_score": "",
        "finished_ts": "",
        "wall_hours": "",
        "final_status_text": "pending",
    }]
    rows = le.apply_watcher_ledger(seed, ledger)
    assert rows["58622854"]["final_status_text"] == "pending"
    assert rows["58622854"]["finished_ts"] == ""
    done = le.apply_watcher_ledger(rows, [{
        **ledger[0],
        "status": "complete",
        "public_score": "0.18",
        "finished_ts": "2026-11-21T04:48:12Z",
        "wall_hours": "12.00",
        "final_status_text": "0.18",
    }])
    assert done["58622854"]["finished_ts"] == "2026-11-21T04:48:12Z"
    assert done["58622854"]["wall_hours"] == "12.00"
    # A known backfill is not cleared by a blank ledger field.
    kept = le.apply_watcher_ledger(done, [{
        "ref": "58486057",
        "submitted_ts": "2026-11-18T00:03:11Z",
        "status": "complete",
        "public_score": "0.17",
        "finished_ts": "",
        "completed_ts": "",
        "wall_hours": "",
        "final_status_text": "0.17",
    }])
    assert kept["58486057"]["finished_ts"] == "2026-11-19T03:03:25Z"


# #189: the ledger refreshes from Kaggle's own submissions list.
KAGGLE_SUBS = [
    {"ref": "58959264", "date": "2026-11-26 17:40:19.553000", "status": "SubmissionStatus.PENDING", "publicScore": ""},
    {"ref": "58890353", "date": "2026-11-25 13:39:43.117000", "status": "SubmissionStatus.COMPLETE", "publicScore": "0.06"},
    {"ref": "58622854", "date": "2026-11-20 16:48:12.873000", "status": "SubmissionStatus.COMPLETE", "publicScore": ""},
    {"ref": "58575084", "date": "2026-11-19 18:43:21.287000", "status": "SubmissionStatus.COMPLETE", "publicScore": ""},
    {"ref": "58486057", "date": "2026-11-18 00:03:11.490000", "status": "SubmissionStatus.COMPLETE", "publicScore": "0.17"},
    {"ref": "99999999", "date": "2026-11-27 01:00:00.000000", "status": "SubmissionStatus.COMPLETE", "publicScore": ""},
]


def test_kaggle_ts_is_iso_utc():
    assert le.kaggle_ts("2026-11-26 17:40:19.553000") == "2026-11-26T17:40:19Z"
    assert le.kaggle_ts("2026-11-26 17:40:19") == "2026-11-26T17:40:19Z"


def test_kaggle_refresh_adds_new_entries_and_never_invents_a_finish():
    rows = {r["ref"]: r for r in le.build(ledger_path=Path("/nonexistent"))}
    rows = le.apply_kaggle_submissions(rows, KAGGLE_SUBS)
    assert rows["58959264"]["final_status_text"] == "pending"
    assert rows["58959264"]["submitted_ts"] == "2026-11-26T17:40:19Z"
    assert rows["58890353"]["final_status_text"] == "0.06"
    assert rows["58890353"]["finished_ts"] == "unknown" and rows["58890353"]["wall_hours"] == "unknown"
    assert rows["99999999"]["final_status_text"] == "complete, no score"
    # Known terminal texts and watcher finish times are kept.
    assert rows["58575084"]["final_status_text"] == "Notebook Timeout"
    assert rows["58575084"]["finished_ts"] == "2026-11-20T16:52:45Z"
    assert rows["58486057"]["wall_hours"] == "27.00"


def test_the_50_call_entry_is_a_timeout_not_pending():
    rows = le.build(ledger_path=Path("/nonexistent"))
    by = {r["ref"]: r for r in rows}
    assert by["58622854"]["final_status_text"] == "Notebook Timeout"
    assert not le.is_pending(by["58622854"])
    refreshed = le.apply_kaggle_submissions(by, KAGGLE_SUBS)
    pending = [r["ref"] for r in refreshed.values() if le.is_pending(r)]
    assert pending == ["58959264"]


def test_from_kaggle_needs_the_token(monkeypatch, tmp_path):
    monkeypatch.delenv("KAGGLE_API_TOKEN", raising=False)
    import pytest
    with pytest.raises(SystemExit, match="KAGGLE_API_TOKEN"):
        le.main(["--from-kaggle", "--ledger", "/nonexistent", "--out", str(tmp_path / "e.csv")])
    assert not (tmp_path / "e.csv").exists()
