"""Control panel wiring: plain-language messages; no backfill replay."""
import importlib.util
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def test_leaderboard_timeout_and_score_use_plain_titles(monkeypatch, tmp_path):
    panel = _load("control_panel", ROOT / "analysis" / "control_panel.py")
    monkeypatch.setattr(panel, "STATE_PATH", tmp_path / "state.json")
    sent = []
    monkeypatch.setattr(panel.notify, "result", lambda title, body: sent.append((title, body)))
    prev = [{"ref": "58575084", "final_status_text": "pending"}]
    cur = [{
        "ref": "58575084",
        "final_status_text": "Notebook Timeout",
        "finished_ts": "2026-11-20T16:52:45Z",
    }]
    panel.on_leaderboard(prev, cur)
    assert sent[0][0] == "Entry ran out of time"
    assert sent[0][1].splitlines()[0] == "No score; this slot was lost."
    assert "You need to: nothing" in sent[0][1]
    assert sent[0][1].endswith("[58575084]")
    assert "wall_hours" not in sent[0][1]

    sent.clear()
    panel.on_leaderboard(
        [{"ref": "58486057", "final_status_text": "pending"}],
        [{"ref": "58486057", "final_status_text": "0.17", "finished_ts": "2026-11-19T03:03:25Z"}],
    )
    assert sent[0][0] == "Entry scored 0.17"
    assert "Our best so far" in sent[0][1]
    assert "Central" in sent[0][1]


def test_first_pass_backfill_sends_nothing(monkeypatch, tmp_path):
    panel = _load("control_panel", ROOT / "analysis" / "control_panel.py")
    monkeypatch.setattr(panel, "STATE_PATH", tmp_path / "state.json")
    monkeypatch.setattr(panel, "ENTRIES_PATH", tmp_path / "entries.csv")
    (tmp_path / "entries.csv").write_text(
        "ref,final_status_text,finished_ts\n58486057,0.17,2026-11-19T03:03:25Z\n"
    )
    sent = []
    monkeypatch.setattr(panel.notify, "result", lambda *a, **k: sent.append(a))
    monkeypatch.setattr(panel.notify, "needs_you", lambda *a, **k: sent.append(a))
    monkeypatch.setattr(panel, "_read_candidate", lambda: None)
    monkeypatch.setattr(panel, "_read_gpu_ready", lambda: None)
    monkeypatch.setattr(panel, "_read_gpu_graded", lambda: None)
    monkeypatch.setattr(panel, "_mtime", lambda path: None)

    def no_refresh():
        return None

    # Replace the refresh block by stubbing build import path used inside one_pass.
    monkeypatch.setitem(sys.modules, "leaderboard_entry", None)
    # one_pass catches Exception on refresh — force a quiet skip via empty module error.
    class Boom:
        def build(self):
            raise RuntimeError("skip refresh")

        def write_entries(self, *a, **k):
            raise RuntimeError("skip refresh")

    monkeypatch.setitem(sys.modules, "leaderboard_entry", Boom())
    panel.one_pass()
    assert sent == []
    state = panel._load_state()
    assert state.get("seeded_entries") is True


def test_gpu_ready_and_graded_plain_copy(monkeypatch, tmp_path):
    panel = _load("control_panel", ROOT / "analysis" / "control_panel.py")
    monkeypatch.setattr(panel, "STATE_PATH", tmp_path / "state.json")
    asked = []
    results = []
    monkeypatch.setattr(
        panel.approvals, "ask",
        lambda title, body, command: asked.append((title, body, command)) or "act",
    )
    monkeypatch.setattr(panel.notify, "result", lambda title, body: results.append((title, body)))
    panel.on_gpu_ready("k-covertests-hard36", 5.3, 24.0, "covering tests after edit")
    assert asked[0][0] == "Ready to start a test run"
    assert "You need to: say Yes" in asked[0][1]
    assert asked[0][2] == "gpu:k-covertests-hard36"
    panel.on_gpu_graded(
        "k-covertests-hard36", 12, 11, 240, ["a"], [],
        one_change="covering tests after each edit",
    )
    assert results[0][0] == "A better agent was found"
    assert results[0][1].splitlines()[0] == (
        "covering tests after each edit beat the baseline by 1 task."
    )
    assert "You need to: nothing" in results[0][1]
    results.clear()
    panel.on_gpu_graded("k-covertests-hard36", 10, 11, 240, [], ["a"])
    assert results[0][0] == "Test run finished"
    assert "k-covertests-hard36 was worse" in results[0][1]


def test_stale_watcher_asks_without_yes_no_command(monkeypatch, tmp_path):
    panel = _load("control_panel", ROOT / "analysis" / "control_panel.py")
    monkeypatch.setattr(panel, "STATE_PATH", tmp_path / "state.json")
    sent = []
    monkeypatch.setattr(
        panel.notify, "needs_you",
        lambda title, body, action_id="": sent.append((title, body, action_id)),
    )
    now = datetime(2026, 11, 20, 18, 0, tzinfo=timezone.utc)
    last = now - timedelta(minutes=46)
    panel.check_watcher_heartbeat(last_check_in=last, now=now)
    assert sent[0][0] == "The watcher stopped"
    assert sent[0][1].splitlines()[0].startswith("We have not heard")
    assert "You need to: make sure the watcher is running again" in sent[0][1]
    assert sent[0][2] == ""
