"""Failed patches on hard36 sort into four buckets from the recorded patch only."""
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "patch_sort_hard36.json"


def _load():
    spec = importlib.util.spec_from_file_location(
        "patch_sort_hard36", ROOT / "analysis" / "patch_sort_hard36.py"
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules["patch_sort_hard36"] = module
    spec.loader.exec_module(module)
    return module


def test_the_four_failed_patch_kinds():
    ps = _load()
    data = json.loads(FIXTURE.read_text())
    assert ps.classify(data["gold"]["wrong_file"], data["agent"]["wrong_file"]) == "wrong_file"
    assert ps.classify(data["gold"]["stray"], data["agent"]["stray"]) == "right_change_plus_stray"
    assert ps.classify(data["gold"]["broke"], data["agent"]["broke"]) == "broke_another_test"
    assert ps.classify(data["gold"]["right_file"], data["agent"]["right_file"]) == "right_file_wrong_change"


def test_pattern_rows_count_runs_and_tasks_without_task_text():
    ps = _load()
    rows = [
        {"label": "k-a", "instance_id": "t1", "kind": "wrong_file"},
        {"label": "k-a", "instance_id": "t2", "kind": "right_file_wrong_change"},
        {"label": "k-b", "instance_id": "t1", "kind": "wrong_file"},
    ]
    out = ps.pattern_rows(rows, run_denominator=2)
    by = {r["pattern_code"]: r for r in out}
    assert by["wrong_file"]["task_count"] == "2"
    assert by["wrong_file"]["run_count"] == "2"
    assert by["wrong_file"]["example_task_id"] == "t1"
    assert "problem_statement" not in by["wrong_file"]
