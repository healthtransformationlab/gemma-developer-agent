"""Plain-language ntfy copy: titles, meaning, You need to, Central times, refs last."""
import importlib.util
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


notify = _load("notify", ROOT / "analysis" / "notify.py")


def test_plain_body_order_and_you_need_to():
    body = notify.plain_body(
        "Our best so far.",
        detail="Finished at 12:46 PM Central.",
        need="nothing",
        ref="58486057",
    )
    lines = body.splitlines()
    assert lines[0] == "Our best so far."
    assert lines[-2] == "You need to: nothing"
    assert lines[-1] == "[58486057]"
    assert "wall_hours" not in body
    assert "12:46 PM Central" in body


def test_central_time_format():
    when = datetime(2026, 11, 20, 18, 46, tzinfo=timezone.utc)
    assert notify.central_time(when) == "12:46 PM Central"


def test_needs_you_is_loud_only_when_need_is_not_nothing(monkeypatch):
    monkeypatch.setenv("NTFY_TOKEN", "tk_test")   # #176: Yes button only on access-controlled topics
    monkeypatch.setenv("NTFY_TOPIC", "topic-main-test")
    monkeypatch.setenv("NTFY_REPLY_TOPIC", "topic-reply-test")
    seen = []

    def capture_open(req, timeout=30):
        headers = {k.lower(): v for k, v in req.headers.items()}
        seen.append({
            "priority": headers.get("priority") or headers.get("x-priority"),
            "actions": headers.get("actions") or headers.get("x-actions") or "",
            "body": req.data.decode() if req.data else "",
        })
        resp = __import__("unittest.mock").mock.MagicMock()
        resp.read.return_value = b"ok"
        resp.__enter__.return_value = resp
        resp.__exit__.return_value = False
        return resp

    monkeypatch.setattr(notify.urllib.request, "urlopen", capture_open)
    notify.result(
        "Entry scored 0.17",
        notify.plain_body("Our best so far.", need="nothing", ref="58486057"),
    )
    assert seen[0]["priority"] in ("default", "3")
    assert "You need to: nothing" in seen[0]["body"]
    assert seen[0]["actions"] == ""

    notify.needs_you(
        "Ready to start a GPU run",
        notify.plain_body(
            "The next test is ready and we have hours left.",
            detail="It will use about 5 hours of this week's GPU time.",
            need="say Yes to start, or No to skip",
        ),
        "act-1",
    )
    assert seen[1]["priority"] in ("high", "4", "urgent", "5")
    assert "http, Yes," in seen[1]["actions"]
