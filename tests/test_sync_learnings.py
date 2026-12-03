"""The learning sync is built from trace rows, and a fixture is enough to see the ranking."""
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "sync_learnings.json"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


rl = _load("research_ledger", ROOT / "analysis" / "research_ledger.py")
sl = _load("sync_learnings", ROOT / "analysis" / "sync_learnings.py")


def _idea(**overrides):
    row = {column: "" for column in rl.COLUMNS}
    row.update(judge_code="ours", outcome_kind_code="none", is_gpu_run="true",
               is_agent_change="true", is_pinned="false")
    row.update(overrides)
    return row


def _fixture():
    return json.loads(FIXTURE.read_text())


def test_a_label_without_k_is_colab_and_an_empty_task_set_comes_from_the_suffix():
    assert sl.machine_of("c31be8-nlp25") == "Colab, GPU not recorded"
    assert sl.machine_of("k-c31be8-hard36") == "Kaggle 4xL4"
    assert sl.task_set_of("c31be8-nlp25", "") == "nlp25"
    assert sl.task_set_of("k-c31be8-hard36", "") == "hard36"
    assert sl.task_set_of("devset-c31be8-c1", "dev") == "dev"


def test_the_scoreboard_is_one_row_per_label_and_different_budgets_do_not_compare():
    data = _fixture()
    board = sl.scoreboard(data["tasks"])
    assert [row["label"] for row in board] == ["colab-arm", "k-base", "k-calls50", "k-same"]
    assert list(board[0]) == sl.SCOREBOARD_COLUMNS
    base = next(row for row in board if row["label"] == "k-base")
    same = next(row for row in board if row["label"] == "k-same")
    calls = next(row for row in board if row["label"] == "k-calls50")
    assert base["machine"] == "Kaggle 4xL4"
    assert base["solved_count"] == "1" and base["task_count"] == "2"
    assert base["no_patch_count"] == "1" and base["calls_used_up_count"] == "1"
    assert base["timed_out_count"] == "0"
    assert base["avg_task_seconds"] == "150"
    assert base["budget"] == "36 calls / 8 min"
    assert base["run_date"] == "2026-11-20"
    assert base["comparable_group"] == same["comparable_group"]
    assert calls["budget"] == "50 calls / 8 min"
    assert calls["comparable_group"] != base["comparable_group"]
    colab = next(row for row in board if row["label"] == "colab-arm")
    assert colab["comparable_group"] != base["comparable_group"]
    assert colab["timed_out_count"] == "1"


def test_failure_patterns_count_runs_and_tasks_and_keep_only_ids():
    data = _fixture()
    rows = sl.failure_patterns(data["tasks"], data["hits"])
    assert [row["pattern_code"] for row in rows] == list(sl.PATTERN_CODES)
    by = {row["pattern_code"]: row for row in rows}
    assert by["no_patch_call_cap"]["task_count"] == "2"
    assert by["no_patch_call_cap"]["run_count"] == "2"
    assert by["repeated_reads"]["task_count"] == "1"
    assert by["repeated_reads"]["example_task_id"] == "t1"
    assert by["edit_failures"]["example_label"] == "k-base"
    assert by["write_refused_outside_workspace"]["example_task_id"] == "t7"
    assert by["no_patch_gave_up"]["task_count"] == "1"
    for row in rows:
        assert set(row) == set(sl.PATTERN_COLUMNS)
        assert "problem_statement" not in row
        assert len(row["example_task_id"]) < 80


def test_a_graded_idea_gets_the_scoreboard_sentence_and_a_closed_idea_stays_closed():
    data = _fixture()
    board = sl.scoreboard(data["tasks"])
    patterns = sl.failure_patterns(data["tasks"], data["hits"])
    closed = _idea(
        idea_id="already-closed",
        idea_text="A change we already judged",
        outcome_kind_code="trace_count",
        clear_direction_code="no_clear_move",
        source_name="k-calls50",
        result_text="the old sentence",
    )
    helped = _idea(
        idea_id="same-budget-change",
        idea_text="Change the prompt and keep the budget",
        source_name="k-same",
    )
    cap = _idea(idea_id="raise-call-cap", idea_text="Raise the call cap", source_name="")
    ideas = sl.apply_ideas([closed, helped, cap], board, patterns)
    by = {row["idea_id"]: row for row in ideas}
    assert by["already-closed"]["clear_direction_code"] == "no_clear_move"
    assert "not comparable" in by["already-closed"]["result_text"]
    assert "solved 0 of 2 vs baseline 1 of 2" in by["already-closed"]["result_text"]
    assert "same machine yes" in by["already-closed"]["result_text"]
    assert by["same-budget-change"]["clear_direction_code"] == "up"
    assert "helped" in by["same-budget-change"]["result_text"]
    assert "solved 2 of 2 vs baseline 1 of 2" in by["same-budget-change"]["result_text"]
    assert "same machine yes" in by["same-budget-change"]["result_text"]
    fresh = [row for row in ideas if row["evidence_text"] == "from traces"]
    codes = {row["idea_id"] for row in fresh}
    assert "from-traces-no-patch-call-cap" not in codes
    assert "from-traces-edit-failures" in codes
    assert all(row["outcome_kind_code"] == "none" for row in fresh)


def test_the_top_open_ideas_are_the_highest_shares_and_the_page_has_five_lines():
    data = _fixture()
    board = sl.scoreboard(data["tasks"])
    patterns = sl.failure_patterns(data["tasks"], data["hits"])
    ideas = sl.apply_ideas([
        _idea(idea_id="raise-call-cap", idea_text="Raise the call cap"),
        _idea(idea_id="same-budget-change", idea_text="Change the prompt and keep the budget",
              source_name="k-same"),
    ], board, patterns)
    steering = sl.steering_rows(ideas, when="2026-11-20T16:00:00Z")
    assert len(steering) == 5
    # The open call-cap idea covers the pattern on 2 of 4 runs, ahead of the new rows.
    assert [row["direction_id"] for row in steering] == [
        "raise-call-cap",
        "from-traces-command-timeouts",
        "from-traces-context-wipes",
        "from-traces-edit-failures",
        "from-traces-no-patch-gave-up",
    ]
    assert ideas[0]["priority_count"] == "67"
    assert steering[0]["rounds_left_count"] == "1"
    entries = [
        {"ref": "58622854", "submitted_ts": "2026-11-20T16:48:12Z", "finished_ts": "",
         "wall_hours": "", "final_status_text": "pending", "budget_calls": "50",
         "budget_minutes": "8", "mean_task_seconds": "305", "below_017_mean": "no",
         "source_name": "test"},
    ]
    page = sl.steer_snapshot(board, patterns, ideas, steering, entries)
    learned = [line for line in page.splitlines() if line.startswith("- ")]
    assert len(learned) == 5
    assert "Pending leaderboard entry" in page
    assert "58622854" in page and "timeout becomes likely" in page
    assert "Leaderboard entries (wall time)" in page
    assert "What failed and why" in page
    assert "What runs next" in page
    assert "k-base" in page and "t2" in page
    assert "problem_statement" not in page


def test_a_same_budget_peer_is_the_baseline_when_the_gpu_type_is_missing():
    tasks = [
        {"label": "c31be-nlp25", "agent": "ours 31B-e (5 min)", "task_set_code": "nlp25",
         "instance_id": "a", "resolved": True, "outcome": "solved", "ended": "ended_itself",
         "seconds": 10, "tool_calls": 35, "loaded_ts": "2026-11-19T00:00:00Z"},
        {"label": "c31be8-nlp25", "agent": "ours 31B-e (8 min)", "task_set_code": "nlp25",
         "instance_id": "b", "resolved": True, "outcome": "solved", "ended": "ended_itself",
         "seconds": 10, "tool_calls": 36, "loaded_ts": "2026-11-19T01:00:00Z"},
        {"label": "e8fn-nlp25", "agent": "ours 31B-e (8 min)", "task_set_code": "nlp25",
         "instance_id": "d", "resolved": False, "outcome": "patch_failed", "ended": "ended_itself",
         "seconds": 10, "tool_calls": 36, "loaded_ts": "2026-11-19T01:30:00Z"},
        {"label": "c31be8-think2k-nlp25", "agent": "ours 31B-e8, thinking 2048", "task_set_code": "nlp25",
         "instance_id": "c", "resolved": False, "outcome": "patch_failed", "ended": "ended_itself",
         "seconds": 10, "tool_calls": 36, "loaded_ts": "2026-11-19T02:00:00Z"},
    ]
    board = sl.scoreboard(tasks)
    idea = _idea(
        idea_id="think",
        idea_text="Halve the thinking budget",
        source_name="jcblearning/htlnlp-colab-official-c31be8-think2k-nlp25",
    )
    out = sl.apply_ideas([idea], board, sl.failure_patterns(tasks, []))[0]
    assert "vs baseline 1 of 1 (c31be8-nlp25)" in out["result_text"]
    assert "not comparable" in out["result_text"]
    assert out["clear_direction_code"] == ""
    assert out["outcome_kind_code"] == "none"


def test_a_same_machine_peer_is_the_baseline_not_an_earlier_other_machine():
    tasks = [
        {"label": "aaa-other", "agent": "ours 31B-e (8 min)", "task_set_code": "hard36",
         "instance_id": "a", "resolved": False, "outcome": "no_patch", "ended": "time_cap",
         "seconds": 10, "tool_calls": 36, "loaded_ts": "2026-11-20T01:00:00Z"},
        {"label": "k-base", "agent": "ours 31B-e (8 min)", "task_set_code": "hard36",
         "instance_id": "b", "resolved": True, "outcome": "solved", "ended": "ended_itself",
         "seconds": 10, "tool_calls": 36, "loaded_ts": "2026-11-20T02:00:00Z"},
        {"label": "k-base", "agent": "ours 31B-e (8 min)", "task_set_code": "hard36",
         "instance_id": "c", "resolved": False, "outcome": "no_patch", "ended": "call_cap",
         "seconds": 10, "tool_calls": 36, "loaded_ts": "2026-11-20T02:00:00Z"},
        {"label": "k-calls50", "agent": "ours 31B-e (8 min)", "task_set_code": "hard36",
         "instance_id": "d", "resolved": True, "outcome": "solved", "ended": "ended_itself",
         "seconds": 10, "tool_calls": 50, "loaded_ts": "2026-11-20T03:00:00Z"},
        {"label": "k-calls50", "agent": "ours 31B-e (8 min)", "task_set_code": "hard36",
         "instance_id": "e", "resolved": True, "outcome": "solved", "ended": "ended_itself",
         "seconds": 10, "tool_calls": 50, "loaded_ts": "2026-11-20T03:00:00Z"},
    ]
    board = sl.scoreboard(tasks)
    idea = _idea(idea_id="cap", idea_text="Raise the call cap", source_name="k-calls50",
                 outcome_kind_code="trace_count", clear_direction_code="no_clear_move")
    text = sl.apply_ideas([idea], board, sl.failure_patterns(tasks, []))[0]["result_text"]
    assert "solved 2 of 2 vs baseline 1 of 2 (k-base)" in text
    assert "same machine yes" in text
    assert "not comparable" in text


def test_a_named_stem_sums_the_chunks_of_that_run():
    tasks = [
        {"label": "devset-c31be8-c1", "agent": "ours 31B-e (8 min)", "task_set_code": "dev",
         "instance_id": "a", "resolved": True, "outcome": "solved", "ended": "ended_itself",
         "seconds": 10, "tool_calls": 8, "loaded_ts": "2026-11-17T00:00:00Z"},
        {"label": "devset-c31be8-c2", "agent": "ours 31B-e (8 min)", "task_set_code": "dev",
         "instance_id": "b", "resolved": False, "outcome": "no_patch", "ended": "time_cap",
         "seconds": 20, "tool_calls": 36, "loaded_ts": "2026-11-17T00:00:00Z"},
        {"label": "devset-m31be-c1", "agent": "ours 31B-e (5 min)", "task_set_code": "dev",
         "instance_id": "c", "resolved": False, "outcome": "no_patch", "ended": "time_cap",
         "seconds": 20, "tool_calls": 36, "loaded_ts": "2026-11-17T00:00:00Z"},
    ]
    board = sl.scoreboard(tasks)
    idea = _idea(idea_id="eight", idea_text="The run named devset-c31be8", source_name="devset-c31be8")
    out = sl.apply_ideas([idea], board, sl.failure_patterns(tasks, []))
    text = out[0]["result_text"]
    assert "solved 1 of 2" in text
    assert "not comparable" in text


def test_the_colab_source_name_is_the_run_not_a_label_mentioned_beside_it():
    tasks = [
        {"label": "c31be8-nlp25", "agent": "ours 31B-e (8 min)", "task_set_code": "nlp25",
         "instance_id": "a", "resolved": True, "outcome": "solved", "ended": "ended_itself",
         "seconds": 10, "tool_calls": 36, "loaded_ts": "2026-11-19T00:00:00Z"},
        {"label": "c31be8-think2k-nlp25", "agent": "ours 31B-e (8 min)", "task_set_code": "nlp25",
         "instance_id": "b", "resolved": False, "outcome": "patch_failed", "ended": "ended_itself",
         "seconds": 10, "tool_calls": 36, "loaded_ts": "2026-11-19T01:00:00Z"},
    ]
    # one solved out of one, and one not, so the counts differ
    board = sl.scoreboard(tasks)
    idea = _idea(
        idea_id="think",
        idea_text="Halve the thinking budget",
        source_name="jcblearning/htlnlp-colab-official-c31be8-think2k-nlp25",
        evidence_text="Baseline c31be8-nlp25 solved the other one.",
        outcome_kind_code="trace_count",
        clear_direction_code="no_clear_move",
    )
    text = sl.apply_ideas([idea], board, sl.failure_patterns(tasks, []))[0]["result_text"]
    assert "solved 0 of 1 vs baseline 1 of 1 (c31be8-nlp25)" in text


def test_running_again_does_not_grade_a_from_traces_row_or_add_it_twice():
    data = _fixture()
    board = sl.scoreboard(data["tasks"])
    patterns = sl.failure_patterns(data["tasks"], data["hits"])
    once = sl.apply_ideas([_idea(idea_id="raise-call-cap", idea_text="Raise the call cap")], board, patterns)
    twice = sl.apply_ideas(once, board, patterns)
    ids = [row["idea_id"] for row in twice]
    assert ids.count("from-traces-edit-failures") == 1
    fresh = next(row for row in twice if row["idea_id"] == "from-traces-edit-failures")
    assert fresh["result_text"] == "not run"
    assert fresh["clear_direction_code"] == ""


def test_a_missing_token_is_named_and_not_printed():
    try:
        sl.require_token({})
    except SystemExit as exc:
        assert str(exc) == "DATABRICKS_TOKEN is not set"
    else:
        raise AssertionError("expected SystemExit")
