"""#116: cross-set ideas view helpers (parse CSV cells; do not recompute)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "ideas_view", ROOT / "analysis" / "ideas_view.py"
)
iv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(iv)


def test_direction_from_solve_pair_uses_two_task_noise_band():
    assert iv.direction_from_delta(5) == "up"
    assert iv.direction_from_delta(-3) == "down"
    assert iv.direction_from_delta(2) == "level"
    assert iv.direction_from_delta(-1) == "level"
    assert iv.direction_from_delta(0) == "level"


def test_parse_set_cell_solve_ratio():
    cell = iv.parse_set_cell(
        "31/129 -> 36/129 (devset-c31be8-c1; unknown -> devset-cpub-c1; unknown)"
    )
    assert cell["display"].startswith("31/129 -> 36/129")
    assert cell["direction"] == "up"  # +5
    assert "unknown" in cell["hardware_codes"]


def test_parse_set_cell_level_within_two_tasks():
    cell = iv.parse_set_cell(
        "32/129 -> 31/129 (devset-m31be; modal_a100 -> devset-c31be8; unknown)"
    )
    assert cell["direction"] == "level"  # -1
    assert "modal_a100" in cell["hardware_codes"]


def test_parse_leaderboard_score_pair():
    cell = iv.parse_set_cell("0.17 -> 0.15 (58486057 vs 58448837)")
    assert cell["direction"] == "level"  # ~1.2 tasks
    cell_up = iv.parse_set_cell("0.12 -> 0.17 (58406723 -> 58486057; other changes too)")
    assert cell_up["direction"] == "up"


def test_parse_blank_and_non_pair():
    assert iv.parse_set_cell("")["direction"] == ""
    assert iv.parse_set_cell("pending (58685342)")["direction"] == ""
    assert iv.parse_set_cell("timed out (58622854)")["direction"] == ""


def test_parse_unfinished_has_no_arrow():
    cell = iv.parse_set_cell("unfinished (8 of 25; repair-nlp25 solved 2)")
    assert cell["direction"] == ""
    assert "unfinished" in cell["display"]


def test_parse_rejects_mismatched_denominators():
    cell = iv.parse_set_cell("17/25 -> 2/8 (c31be8-nlp25; unknown -> repair-nlp25; unknown)")
    assert cell["direction"] == ""


def test_every_paired_cell_in_ideas_csv_uses_same_task_count():
    """Every base→change cell shares one task count, unless marked unfinished."""
    import csv
    import re

    path = ROOT / "analysis" / "ideas.csv"
    pair = re.compile(r"(\d+)\s*/\s*(\d+)\s*->\s*(\d+)\s*/\s*(\d+)")
    cols = [
        "practice_result_text",
        "nlp25_result_text",
        "hard36_result_text",
        "leaderboard_result_text",
    ]
    bad = []
    with path.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            for col in cols:
                text = (row.get(col) or "").strip()
                if not text or text.lower().startswith("unfinished"):
                    continue
                if text.lower().startswith("screen24:"):
                    continue
                if text.lower().startswith("pending") or "timed out" in text.lower():
                    continue
                m = pair.search(text)
                if not m:
                    continue
                if m.group(2) != m.group(4):
                    bad.append((row["idea_id"], col, text))
    assert bad == []


def test_repeats_label():
    assert iv.repeats_label("yes") == "Yes"
    assert iv.repeats_label("no") == "Mixed"
    assert iv.repeats_label("one_set") == "One set only"
    assert iv.repeats_label("") == ""


def test_hardware_badge_plain_names():
    assert iv.hardware_badge_name("kaggle_4xl4") == "Kaggle 4xL4"
    assert iv.hardware_badge_name("colab_a100") == "Colab A100"
    assert iv.hardware_badge_name("colab_l4") == "Colab L4"
    assert iv.hardware_badge_name("modal_a100") == "Modal"
    assert iv.hardware_badge_name("unknown") == ""


def test_group_label_plain_language():
    assert iv.group_label("up") == "Helped"
    assert iv.group_label("down") == "Didn't help"
    assert iv.group_label("no_clear_move") == "No difference shown"
    assert iv.group_label("one_draw") == "No difference shown"
    assert iv.group_label("pending") == "No difference shown"
    assert iv.group_label("untested") == "Untested"


def test_sort_key_more_sets_then_queue():
    a = {"sets_filled": 3, "priority_count": "2", "idea_id": "a"}
    b = {"sets_filled": 1, "priority_count": "99", "idea_id": "b"}
    c = {"sets_filled": 3, "priority_count": "10", "idea_id": "c"}
    ordered = sorted([a, b, c], key=iv.sort_key)
    assert [r["idea_id"] for r in ordered] == ["c", "a", "b"]


def test_build_html_has_four_set_columns_and_hardware_badges():
    ideas = [
        {
            "idea_id": "demo",
            "idea_text": "Demo idea",
            "change_text": "change",
            "judge_code": "ours",
            "outcome_kind_code": "trace_count",
            "clear_direction_code": "up",
            "priority_count": "5",
            "practice_result_text": "10/20 -> 14/20 (a; colab_a100 -> b; kaggle_4xl4)",
            "nlp25_result_text": "12/25 -> 17/25 (x; unknown -> y; unknown)",
            "hard36_result_text": "",
            "leaderboard_result_text": "0.12 -> 0.17 (refs)",
            "is_consistent_code": "yes",
            "result_text": "up",
            "evidence_text": "",
            "source_name": "docs",
            "is_gpu_run": "false",
            "is_agent_change": "true",
            "is_pinned": "false",
            "score_before_ratio": "",
            "score_after_ratio": "",
            "draw_count": "",
            "paired_p_value": "",
            "claimed_direction_code": "",
            "author_draw_text": "",
            "source_url": "",
            "notebook_idea_id": "",
        }
    ]
    hardware = [
        {
            "run_label": "c31be8-hard36",
            "task_set_code": "hard36",
            "agent_name": "ours",
            "hardware_code": "colab_a100",
            "task_count": "36",
            "solved_count": "11",
            "avg_task_seconds": "207.09",
            "p90_task_seconds": "373.48",
        },
        {
            "run_label": "k-c31be8-hard36",
            "task_set_code": "hard36",
            "agent_name": "ours",
            "hardware_code": "kaggle_4xl4",
            "task_count": "36",
            "solved_count": "11",
            "avg_task_seconds": "252.816",
            "p90_task_seconds": "480.907",
        },
    ]
    html = iv.build_html(ideas, hardware)
    assert "Practice 129" in html
    assert "Our 25" in html
    assert "Hard 36" in html
    assert "Leaderboard" in html
    assert "Colab A100" in html
    assert "Kaggle 4xL4" in html
    assert "repeats" in html.lower() or "Repeats" in html
    assert "data-set=" in html
    assert "data-hardware=" in html
    assert "2 or more" in html.lower()
