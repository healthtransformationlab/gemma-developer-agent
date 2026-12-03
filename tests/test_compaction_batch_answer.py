"""#108: CPU estimates for compaction, batched reads and answer length."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "compaction_batch_answer", ROOT / "analysis" / "compaction_batch_answer.py"
)
cba = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cba)


def test_compaction_events_from_input_token_drops():
    events = [
        {"kind": "model_turn", "input_tokens": 10000, "output_tokens": 50, "seconds": 8.0, "message": "a"},
        {"kind": "read_file", "command": None},
        {"kind": "model_turn", "input_tokens": 12000, "output_tokens": 40, "seconds": 9.0, "message": "b"},
        {"kind": "model_turn", "input_tokens": 5000, "output_tokens": 200, "seconds": 25.0, "message": "c"},  # drop
        {"kind": "model_turn", "input_tokens": 5500, "output_tokens": 30, "seconds": 6.0, "message": "d"},
    ]
    comps = cba.compaction_events(events, drop_min=1500)
    assert len(comps) == 1
    assert comps[0]["turn_num"] == 3
    assert comps[0]["tokens_dropped"] == 7000
    assert comps[0]["seconds_at_drop"] == 25.0
    assert comps[0]["seconds_before"] == 9.0
    assert comps[0]["seconds_after"] == 6.0
    assert comps[0]["cached_token_count"] == 0


def test_no_compaction_when_drop_is_small():
    events = [
        {"kind": "model_turn", "input_tokens": 8000, "output_tokens": 10, "seconds": 5.0, "message": "a"},
        {"kind": "model_turn", "input_tokens": 7000, "output_tokens": 10, "seconds": 5.0, "message": "b"},
    ]
    assert cba.compaction_events(events, drop_min=1500) == []


def test_batched_reads_count_consecutive_read_only_tools():
    events = [
        {"kind": "read_file"},
        {"kind": "read_file"},
        {"kind": "run_command", "command": "sed -n '1,40p' pkg/a.py"},
        {"kind": "edit_file"},
        {"kind": "read_file"},
        {"kind": "run_command", "command": "pytest -q"},
        {"kind": "read_file"},
        {"kind": "read_file"},
        {"kind": "read_file"},
    ]
    batches = cba.read_batches(events)
    # [r,r,sed] then [r,r,r] — first batch size 3, second size 3
    assert [b["n_calls"] for b in batches] == [3, 3]
    assert cba.calls_saved_by_batching(batches) == 4
    assert cba.seconds_saved_by_batching(batches) == 0.0  # no seconds on tools → 0


def test_batched_reads_ignore_model_turns_between_tools():
    """ADK inserts a model turn between every tool; that must not break a batch."""
    events = [
        {"kind": "read_file", "seconds": 0.1},
        {"kind": "model_turn", "input_tokens": 1000, "output_tokens": 20, "seconds": 5.0, "message": "m"},
        {"kind": "read_file", "seconds": 0.2},
        {"kind": "model_turn", "input_tokens": 1100, "output_tokens": 10, "seconds": 4.0, "message": "n"},
        {"kind": "run_command", "command": "cat pkg/a.py", "seconds": 0.3},
    ]
    batches = cba.read_batches(events)
    assert len(batches) == 1 and batches[0]["n_calls"] == 3
    assert cba.calls_saved_by_batching(batches) == 2


def test_batched_reads_with_seconds_and_call_cap_flag():
    events = [
        {"kind": "read_file", "seconds": 0.4},
        {"kind": "read_file", "seconds": 0.5},
        {"kind": "read_file", "seconds": 0.6},
        {"kind": "run_command", "command": "cat pkg/x.py", "seconds": 0.2},
    ]
    batches = cba.read_batches(events)
    assert len(batches) == 1 and batches[0]["n_calls"] == 4
    # one batched call keeps the first tool's seconds; save the rest
    assert abs(cba.seconds_saved_by_batching(batches) - (0.5 + 0.6 + 0.2)) < 1e-9
    assert cba.calls_saved_by_batching(batches) == 3
    assert cba.would_free_at_least_n_calls(batches, 3) is True


def test_answer_length_stats_split_thinking_when_message_shorter():
    turns = [
        {"output_tokens": 100, "message": "x" * 40},   # ~10 visible tokens
        {"output_tokens": 200, "message": "y" * 400},  # ~100 visible
        {"output_tokens": 50, "message": ""},
    ]
    stats = cba.answer_length_stats(turns)
    assert stats["output_p50"] == 100
    assert stats["output_p95"] >= 100
    assert stats["output_max"] == 200
    assert stats["visible_p50"] is not None
    assert stats["thinking_p50"] is not None
    # cap at p99 of output: savings vs uncapped mean
    assert stats["p99_cap_tokens_saved_mean"] >= 0


def test_percentile():
    assert cba.percentile([1, 2, 3, 4, 5], 50) == 3
    assert cba.percentile([10], 99) == 10
    assert cba.percentile([], 50) is None


def test_is_read_only_command():
    assert cba.is_read_only_command("cat foo.py")
    assert cba.is_read_only_command("sed -n '1,20p' a.py")
    assert cba.is_read_only_command("grep -n foo bar.py")
    assert not cba.is_read_only_command("pytest -q")
    assert not cba.is_read_only_command("python /tmp/h/edit.py a.py")
