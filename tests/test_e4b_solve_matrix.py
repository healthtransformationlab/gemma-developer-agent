"""Finding 27 (#162): 12 E4B runs on the same 23 development tasks solve a stable core plus a rotating fringe."""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROWS = list(csv.DictReader(open(ROOT / "analysis" / "e4b_solve_matrix.csv")))
SOURCES = list(csv.DictReader(open(ROOT / "analysis" / "e4b_solve_matrix_sources.csv")))


def test_the_table_is_23_tasks_by_12_runs_and_its_counts_add_up():
    runs = [s["run_label"] for s in SOURCES]
    assert len(ROWS) == 23 and len(runs) == 12
    for r in ROWS:
        cells = [r[run] for run in runs]
        assert int(r["ran_count"]) == sum(c != "" for c in cells)
        assert int(r["solved_count"]) == sum(c == "1" for c in cells)
    for s in SOURCES:
        assert int(s["solved_count"]) == sum(r[s["run_label"]] == "1" for r in ROWS)


def test_finding_27_states_what_the_table_shows():
    solved = {r["instance_id"]: int(r["solved_count"]) for r in ROWS}
    assert sum(n > 0 for n in solved.values()) == 9 and sum(n == 0 for n in solved.values()) == 14
    assert solved["fastapi_14301"] == 12
    per_run = sorted(int(s["solved_count"]) for s in SOURCES)
    assert (per_run[0], per_run[-1]) == (3, 5)
    text = (ROOT / "docs" / "findings.md").read_text()
    head = next(line for line in text.splitlines() if line.startswith("**27."))
    body = text.split(head, 1)[1].split("\n**26.", 1)[0]
    for needed in ("9 of the 23", "14", "3 to 5", "fastapi_14301", "e4b_solve_matrix.csv", "#162"):
        assert needed in head + body, f"finding 27 states {needed}"
