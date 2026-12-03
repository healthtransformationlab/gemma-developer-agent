"""ntfy control panel: three senders, topics from the environment only."""
import importlib.util
import sys
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


notify = _load("notify", ROOT / "analysis" / "notify.py")


def _load_notify():
    return _load("notify", ROOT / "analysis" / "notify.py")


def test_needs_you_posts_high_priority_with_yes_no_http_actions(monkeypatch):
    monkeypatch.setenv("NTFY_TOKEN", "tk_test")   # #176: the one-tap Yes button exists only on access-controlled topics
    monkeypatch.setenv("NTFY_TOPIC", "topic-main-test")
    monkeypatch.setenv("NTFY_REPLY_TOPIC", "topic-reply-test")
    captured = {}

    def fake_urlopen(req, timeout=30):
        captured["url"] = req.full_url
        captured["headers"] = {k.lower(): v for k, v in req.header_items()}
        captured["body"] = req.data.decode() if req.data else ""
        return mock.Mock(**{"read.return_value": b"{}", "__enter__.return_value": mock.Mock(read=lambda: b"{}"),
                            "__exit__.return_value": False})

    # urllib.request.Request stores headers differently; capture via urlopen wrapper
    def capture_open(req, timeout=30):
        captured["url"] = req.full_url
        captured["method"] = req.get_method()
        captured["headers"] = {k.lower(): v for k, v in req.headers.items()}
        captured["body"] = req.data.decode() if isinstance(req.data, (bytes, bytearray)) else (req.data or "")
        resp = mock.MagicMock()
        resp.read.return_value = b"ok"
        resp.__enter__.return_value = resp
        resp.__exit__.return_value = False
        return resp

    monkeypatch.setattr(notify.urllib.request, "urlopen", capture_open)
    body = notify.plain_body(
        "The next test run is ready.",
        need="say Yes to start it, or No to skip",
    )
    notify.needs_you("Ready to start a test run", body, "act-1")
    assert captured["url"].endswith("/topic-main-test")
    assert "topic-reply-test" not in captured["url"]
    assert captured["headers"].get("priority") == "high" or captured["headers"].get("x-priority") == "high"
    actions = captured["headers"].get("actions") or captured["headers"].get("x-actions") or ""
    assert "http, Yes," in actions and "http, No," in actions
    assert "topic-reply-test" in actions
    assert "act-1 yes" in actions and "act-1 no" in actions
    assert "You need to: say Yes" in captured["body"]


def test_result_and_daily_use_default_and_low_priority(monkeypatch):
    monkeypatch.setenv("NTFY_TOPIC", "topic-main-test")
    monkeypatch.setenv("NTFY_REPLY_TOPIC", "topic-reply-test")
    seen = []

    def capture_open(req, timeout=30):
        headers = {k.lower(): v for k, v in req.headers.items()}
        seen.append(headers.get("priority") or headers.get("x-priority") or "default")
        resp = mock.MagicMock()
        resp.read.return_value = b"ok"
        resp.__enter__.return_value = resp
        resp.__exit__.return_value = False
        return resp

    monkeypatch.setattr(notify.urllib.request, "urlopen", capture_open)
    notify.result("Entry scored 0.17", notify.plain_body("Our best so far.", need="nothing"))
    notify.daily("Our best public score is 0.17.")
    assert seen[0] in ("default", "3")
    assert seen[1] in ("low", "2")


def test_loud_alert_without_action_id_is_urgent_and_has_no_buttons(monkeypatch):
    monkeypatch.setenv("NTFY_TOPIC", "topic-main-test")
    monkeypatch.setenv("NTFY_REPLY_TOPIC", "topic-reply-test")
    captured = {}

    def capture_open(req, timeout=30):
        captured["headers"] = {k.lower(): v for k, v in req.headers.items()}
        resp = mock.MagicMock()
        resp.read.return_value = b"ok"
        resp.__enter__.return_value = resp
        resp.__exit__.return_value = False
        return resp

    monkeypatch.setattr(notify.urllib.request, "urlopen", capture_open)
    body = notify.plain_body(
        "We have not heard from the overnight monitor.",
        need="make sure the watcher is running again",
    )
    notify.needs_you("The watcher stopped", body, action_id="")
    prio = captured["headers"].get("priority") or captured["headers"].get("x-priority")
    assert prio in ("urgent", "max", "5", "high", "4")
    actions = captured["headers"].get("actions") or captured["headers"].get("x-actions") or ""
    assert actions == ""


def test_missing_topic_raises_without_printing_secret_names_as_values(monkeypatch):
    monkeypatch.delenv("NTFY_TOPIC", raising=False)
    monkeypatch.delenv("NTFY_REPLY_TOPIC", raising=False)
    try:
        notify.result("x", "y")
        assert False, "expected SystemExit"
    except SystemExit as exc:
        msg = str(exc)
        assert "NTFY_TOPIC" in msg
        # Must not embed a topic slug that looks like a secret value beyond the env var name.
        assert "ntfy.sh/" not in msg


def _capture(monkeypatch, notify):
    captured = {}

    class Resp:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return b""

    def fake_urlopen(request, timeout=30):
        captured["headers"] = {k.lower(): v for k, v in request.header_items()}
        captured["body"] = request.data.decode("utf-8")
        return Resp()
    monkeypatch.setattr(notify.urllib.request, "urlopen", fake_urlopen)
    return captured


def test_pin_mode_sends_no_yes_button_and_never_the_pin(monkeypatch):
    # #176: a Yes button anyone reading the topic could press is gone unless the topics are access-controlled
    monkeypatch.setenv("NTFY_TOPIC", "topic-main-test")
    monkeypatch.setenv("NTFY_REPLY_TOPIC", "topic-reply-test")
    monkeypatch.setenv("APPROVAL_PIN", "7391")
    monkeypatch.delenv("NTFY_TOKEN", raising=False)
    notify = _load_notify()
    captured = _capture(monkeypatch, notify)
    body = notify.plain_body("The next test is ready.", need="say Yes to start it, or No to skip")
    notify.needs_you("Ready to start a test run", body, "act-1")
    actions = captured["headers"].get("actions", "")
    assert "http, Yes," not in actions and "http, No," in actions
    assert "act-1 yes <your PIN>" in captured["body"]
    assert "7391" not in captured["body"] + actions
    assert "authorization" not in captured["headers"]


def test_token_mode_sends_the_token_and_puts_it_on_the_yes_button(monkeypatch):
    monkeypatch.setenv("NTFY_TOPIC", "topic-main-test")
    monkeypatch.setenv("NTFY_REPLY_TOPIC", "topic-reply-test")
    monkeypatch.setenv("NTFY_TOKEN", "tk_test")
    notify = _load_notify()
    captured = _capture(monkeypatch, notify)
    body = notify.plain_body("The next test is ready.", need="say Yes to start it, or No to skip")
    notify.needs_you("Ready to start a test run", body, "act-1")
    assert captured["headers"]["authorization"] == "Bearer tk_test"
    actions = captured["headers"]["actions"]
    assert "http, Yes," in actions and "headers.Authorization=Bearer tk_test" in actions
