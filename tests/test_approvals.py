"""Approvals listener: one command per action_id, 12 hours, once."""
import csv
import importlib.util
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def test_create_registers_one_command_and_needs_you_sends(monkeypatch, tmp_path):
    monkeypatch.setenv("NTFY_TOPIC", "topic-main-test")
    monkeypatch.setenv("NTFY_REPLY_TOPIC", "topic-reply-test")
    approvals = _load("approvals", ROOT / "analysis" / "approvals.py")
    notify = _load("notify", ROOT / "analysis" / "notify.py")
    monkeypatch.setattr(approvals, "PENDING_PATH", tmp_path / "pending.json")
    monkeypatch.setattr(approvals, "LOG_PATH", tmp_path / "approval_log.csv")
    sent = {}

    def fake_needs_you(title, body, action_id):
        sent["title"] = title
        sent["body"] = body
        sent["action_id"] = action_id

    monkeypatch.setattr(notify, "needs_you", fake_needs_you)
    monkeypatch.setattr(approvals, "notify", notify)
    body = notify.plain_body("The next test is ready.", need="say Yes to start it, or No to skip")
    action_id = approvals.ask("Ready to start a test run", body, command="gpu:k-covertests-hard36")
    assert action_id
    assert sent["action_id"] == action_id
    pending = json.loads((tmp_path / "pending.json").read_text())
    assert pending[action_id]["command"] == "gpu:k-covertests-hard36"
    assert pending[action_id]["used"] is False


def test_yes_runs_command_once_and_logs_row(monkeypatch, tmp_path):
    monkeypatch.setenv("NTFY_TOKEN", "tk_test")   # #176: a yes needs access-controlled topics or the PIN
    monkeypatch.setenv("NTFY_TOPIC", "topic-main-test")
    monkeypatch.setenv("NTFY_REPLY_TOPIC", "topic-reply-test")
    approvals = _load("approvals", ROOT / "analysis" / "approvals.py")
    monkeypatch.setattr(approvals, "PENDING_PATH", tmp_path / "pending.json")
    monkeypatch.setattr(approvals, "LOG_PATH", tmp_path / "approval_log.csv")
    ran = []

    def fake_run(command):
        ran.append(command)
        return 0

    monkeypatch.setattr(approvals, "run_command", fake_run)
    monkeypatch.setattr(approvals.notify, "needs_you", lambda *a, **k: None)
    action_id = approvals.ask("GPU?", "go", command="gpu:k-covertests-hard36")
    now = datetime(2026, 11, 20, 18, 0, tzinfo=timezone.utc)
    approvals.handle_reply(f"{action_id} yes", now=now)
    assert ran == ["gpu:k-covertests-hard36"]
    # Second yes is ignored.
    approvals.handle_reply(f"{action_id} yes", now=now + timedelta(minutes=1))
    assert ran == ["gpu:k-covertests-hard36"]
    rows = list(csv.DictReader((tmp_path / "approval_log.csv").open()))
    assert [r["answer"] for r in rows] == ["yes", "ignored:already-used"]
    assert rows[0]["action_id"] == action_id
    assert rows[0]["command"] == "gpu:k-covertests-hard36"
    assert rows[0]["asked_ts"]
    assert rows[0]["answered_ts"]


def test_no_and_unknown_and_expired_are_ignored_but_logged(monkeypatch, tmp_path):
    monkeypatch.setenv("NTFY_TOPIC", "topic-main-test")
    monkeypatch.setenv("NTFY_REPLY_TOPIC", "topic-reply-test")
    approvals = _load("approvals", ROOT / "analysis" / "approvals.py")
    monkeypatch.setattr(approvals, "PENDING_PATH", tmp_path / "pending.json")
    monkeypatch.setattr(approvals, "LOG_PATH", tmp_path / "approval_log.csv")
    ran = []
    monkeypatch.setattr(approvals, "run_command", lambda c: ran.append(c))
    monkeypatch.setattr(approvals.notify, "needs_you", lambda *a, **k: None)
    digest = "ab" * 32
    action_id = approvals.ask("GPU?", "go", command=f"submit:{digest}")
    now = datetime.now(timezone.utc)   # ask() stamps the real time, so expiry is measured from it
    approvals.handle_reply(f"{action_id} no", now=now)
    assert ran == []
    approvals.handle_reply("unknown-id yes", now=now)
    assert ran == []
    # A fresh id that we then expire without answering yes first.
    action_id2 = approvals.ask("GPU?", "go", command="gpu:k-covertests-hard36")
    old = now + timedelta(hours=13)
    approvals.handle_reply(f"{action_id2} yes", now=old)
    assert ran == []
    rows = list(csv.DictReader((tmp_path / "approval_log.csv").open()))
    answers = [r["answer"] for r in rows]
    assert "no" in answers
    assert "ignored:unknown" in answers
    assert "ignored:expired" in answers


def test_command_must_be_gpu_label_or_submit_sha(monkeypatch, tmp_path):
    monkeypatch.setenv("NTFY_TOPIC", "topic-main-test")
    monkeypatch.setenv("NTFY_REPLY_TOPIC", "topic-reply-test")
    approvals = _load("approvals", ROOT / "analysis" / "approvals.py")
    monkeypatch.setattr(approvals, "PENDING_PATH", tmp_path / "pending.json")
    monkeypatch.setattr(approvals, "LOG_PATH", tmp_path / "approval_log.csv")
    monkeypatch.setattr(approvals.notify, "needs_you", lambda *a, **k: None)
    try:
        approvals.ask("x", "y", command="rm -rf /")
        assert False, "expected ValueError"
    except ValueError:
        pass
    ok = approvals.ask("x", "y", command="submit:" + "a" * 64)
    assert ok


# --- #176: a "yes" needs the owner's PIN (or access-controlled topics) ----------------------------------------------

def _fresh(monkeypatch, tmp_path, **env):
    monkeypatch.setenv("NTFY_TOPIC", "topic-main-test")
    monkeypatch.setenv("NTFY_REPLY_TOPIC", "topic-reply-test")
    for k in ("APPROVAL_PIN", "NTFY_TOKEN"):
        monkeypatch.delenv(k, raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    approvals = _load("approvals", ROOT / "analysis" / "approvals.py")
    monkeypatch.setattr(approvals, "PENDING_PATH", tmp_path / "pending.json")
    monkeypatch.setattr(approvals, "LOG_PATH", tmp_path / "approval_log.csv")
    monkeypatch.setattr(approvals.notify, "needs_you", lambda *a, **k: None)
    ran = []
    monkeypatch.setattr(approvals, "run_command", lambda c: ran.append(c))
    return approvals, ran


def _answers(tmp_path):
    return [r["answer"] for r in csv.DictReader((tmp_path / "approval_log.csv").open())]


def test_yes_without_any_auth_configured_is_refused(monkeypatch, tmp_path):
    approvals, ran = _fresh(monkeypatch, tmp_path)
    action_id = approvals.ask("GPU?", "go", command="gpu:k-covertests-hard36")
    approvals.handle_reply(f"{action_id} yes")
    assert ran == []
    assert _answers(tmp_path) == ["ignored:no-auth-configured"]


def test_yes_needs_the_right_pin_and_a_wrong_pin_burns_the_request(monkeypatch, tmp_path):
    approvals, ran = _fresh(monkeypatch, tmp_path, APPROVAL_PIN="7391")
    action_id = approvals.ask("GPU?", "go", command="gpu:k-covertests-hard36")
    approvals.handle_reply(f"{action_id} yes")              # no PIN: ignored, still open
    approvals.handle_reply(f"{action_id} yes 0000")         # wrong PIN: burned
    approvals.handle_reply(f"{action_id} yes 7391")         # too late
    assert ran == []
    assert _answers(tmp_path) == ["ignored:bad-pin", "ignored:bad-pin", "ignored:already-used"]
    other = approvals.ask("GPU?", "go", command="gpu:k-covertests-hard36")
    approvals.handle_reply(f"{other} yes 7391")
    assert ran == ["gpu:k-covertests-hard36"]
    assert "7391" not in (tmp_path / "approval_log.csv").read_text()


def test_token_mode_accepts_the_one_tap_yes(monkeypatch, tmp_path):
    approvals, ran = _fresh(monkeypatch, tmp_path, NTFY_TOKEN="tk_test")
    action_id = approvals.ask("GPU?", "go", command="gpu:k-covertests-hard36")
    approvals.handle_reply(f"{action_id} yes")
    assert ran == ["gpu:k-covertests-hard36"]
