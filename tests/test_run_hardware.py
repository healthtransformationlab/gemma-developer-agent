"""#114: run hardware table and per-set idea result cells."""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "run_hardware", ROOT / "analysis" / "run_hardware.py"
)
rh = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rh)


def test_hardware_from_label_conventions():
    assert rh.hardware_from_label("k-c31be8-hard36") == "kaggle_4xl4"
    assert rh.hardware_from_label("k-screen-1") == "kaggle_4xl4"
    assert rh.hardware_from_label("devset-m31be-c1") == "modal_a100"
    assert rh.hardware_from_label("devset-m31be8-c2") == "modal_a100"
    assert rh.hardware_from_label("something-colab-l4") == "colab_l4"
    assert rh.hardware_from_label("devset-c31be8-c1") == "unknown"


def test_hardware_from_nvidia_smi_line():
    assert rh.hardware_from_nvidia_smi("NVIDIA A100-SXM4-40GB, 40960 MiB, 580.82.07") == "colab_a100"
    assert rh.hardware_from_nvidia_smi("NVIDIA L4, 23034 MiB, 550.54.15") == "colab_l4"
    assert rh.hardware_from_nvidia_smi("something else") == "unknown"


def test_hardware_precedence_log_then_tags_then_label():
    assert (
        rh.resolve_hardware(
            run_label="k-c31be8-hard36",
            nvidia_smi_line="NVIDIA A100-SXM4-40GB, 40960 MiB",
            tags={},
        )
        == "colab_a100"
    )
    assert (
        rh.resolve_hardware(
            run_label="devset-c31be8-c1",
            nvidia_smi_line=None,
            tags={"platform_name": "colab_l4"},
        )
        == "colab_l4"
    )
    assert (
        rh.resolve_hardware(
            run_label="k-c31be8-hard36",
            nvidia_smi_line=None,
            tags={},
        )
        == "kaggle_4xl4"
    )
    assert (
        rh.resolve_hardware(
            run_label="mystery-run",
            nvidia_smi_line=None,
            tags={},
        )
        == "unknown"
    )


def test_task_set_from_label_and_tags():
    assert rh.task_set_code("c31be8-nlp25", {"task_set_code": "nlp25"}) == "nlp25"
    assert rh.task_set_code("k-c31be8-hard36", {}) == "hard36"
    assert rh.task_set_code("k-screen-2", {}) == "screen24"
    assert rh.task_set_code("devset-c31bt-thin39", {}) == "thin39"
    assert rh.task_set_code("devset-cpubbig-48", {}) == "big48"
    assert rh.task_set_code("devset-e4b-all-k", {}) == "e4b23"
    assert rh.task_set_code("devset-c31be8-c1", {}) == "practice"
    assert rh.task_set_code("devset-exp025-c2", {}) == "practice"


def test_format_set_cell():
    cell = rh.format_set_cell(
        base_solved=31,
        base_total=129,
        base_labels=["devset-c31be8-c1", "devset-c31be8-c2"],
        base_hardware="colab_a100",
        change_solved=36,
        change_total=129,
        change_labels=["devset-c31be8fix-c1"],
        change_hardware="colab_a100",
    )
    assert "31/129" in cell and "36/129" in cell
    assert "->" in cell
    assert "colab_a100" in cell
    assert rh.format_set_cell(None, None, [], "", None, None, [], "") == ""


def test_consistency_code():
    assert rh.consistency_code(["up"]) == "one_set"
    assert rh.consistency_code(["up", "up"]) == "yes"
    assert rh.consistency_code(["up", "down"]) == "no"
    assert rh.consistency_code(["flat", "up"]) == "no"
    assert rh.consistency_code([]) == "one_set"


def test_direction_from_solved_pair():
    assert rh.direction_from_pair(31, 36) == "up"
    assert rh.direction_from_pair(17, 14) == "down"
    assert rh.direction_from_pair(14, 14) == "flat"
    assert rh.direction_from_pair(None, 10) is None


def test_chunk_matches_do_not_pull_r2_or_other_suffixes():
    by = {
        "devset-cpub-c1": {"solved_count": 9, "task_count": 32, "hardware_code": "unknown"},
        "devset-cpub-c2": {"solved_count": 10, "task_count": 32, "hardware_code": "unknown"},
        "devset-cpub-r2-c1": {"solved_count": 8, "task_count": 32, "hardware_code": "unknown"},
        "devset-cpubbig-48": {"solved_count": 14, "task_count": 48, "hardware_code": "unknown"},
    }
    solved, total, found, _ = rh._sum_labels(by, ["devset-cpub"])
    assert found == ["devset-cpub-c1", "devset-cpub-c2"]
    assert solved == 19 and total == 64
    solved_r2, total_r2, found_r2, _ = rh._sum_labels(by, ["devset-cpub-r2"])
    assert found_r2 == ["devset-cpub-r2-c1"]
    assert solved_r2 == 8 and total_r2 == 32


def test_hardware_from_colab_evidence_reads_nvidia_smi(tmp_path):
    log = tmp_path / "colab.log"
    log.write_text("boot\nNVIDIA A100-SXM4-40GB, 40960 MiB, 580.82.07\n", encoding="utf-8")
    assert rh.hardware_from_colab_evidence(tmp_path) == "colab_a100"
    empty = tmp_path / "empty_run"
    empty.mkdir()
    assert rh.hardware_from_colab_evidence(empty) == "unknown"


def test_pair_common_tasks_matches_equal_chunks_only():
    by = {
        "devset-cpub-c1": {"solved_count": 11, "task_count": 33, "hardware_code": "unknown"},
        "devset-cpub-c2": {"solved_count": 11, "task_count": 32, "hardware_code": "unknown"},
        "devset-cpub-c3": {"solved_count": 7, "task_count": 32, "hardware_code": "unknown"},
        "devset-cpub-c4": {"solved_count": 7, "task_count": 32, "hardware_code": "unknown"},
        "devset-cpub-r2-c1": {"solved_count": 10, "task_count": 33, "hardware_code": "unknown"},
        "devset-cpub-r2-c2": {"solved_count": 11, "task_count": 32, "hardware_code": "unknown"},
        "devset-cpub-r2-c3": {"solved_count": 7, "task_count": 32, "hardware_code": "unknown"},
        "devset-cpub-r2-c4": {"solved_count": 3, "task_count": 11, "hardware_code": "unknown"},
    }
    text, direction = rh.pair_common_tasks(by, ["devset-cpub"], ["devset-cpub-r2"])
    # c4 excluded (11 ≠ 32); c1+c2+c3 = 97 tasks, 29 -> 28
    assert "29/97 -> 28/97" in text
    assert direction == "down"


def test_pair_common_tasks_marks_unfinished_short_nlp25():
    by = {
        "c31be8-nlp25": {"solved_count": 17, "task_count": 25, "hardware_code": "unknown"},
        "repair-nlp25": {"solved_count": 2, "task_count": 8, "hardware_code": "unknown"},
    }
    text, direction = rh.pair_common_tasks(
        by, ["c31be8-nlp25"], ["repair-nlp25"], expected_size=25
    )
    assert text.startswith("unfinished (8 of 25")
    assert direction is None


def test_format_set_cell_rejects_mismatched_totals():
    assert (
        rh.format_set_cell(17, 25, ["a"], "x", 2, 8, ["b"], "y") == ""
    )
