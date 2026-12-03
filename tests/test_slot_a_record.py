"""#173: slot A's entry and E4B-all's score are recorded where the plan and the final picks read them."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def row(label):
    return next(l for l in (ROOT / "docs" / "experiments.md").read_text().splitlines() if l.startswith(f"| {label} |"))


def test_e4b_all_scored_006_and_slot_a_went_to_e4b_pub():
    assert "| 58890353 | 0.06 |" in row("L14")
    l15 = row("L15")
    assert "58959264" in l15 and "5de17be106d03d0e" in l15 and "E4B-pub, draw 1" in l15


def test_the_plan_records_the_file_name_rule():
    plan = (ROOT / "docs" / "leaderboard-plan.md").read_text()
    assert "**Slot A, 2026-11-26.**" in plan and "`submission.zip`" in plan and "58959264" in plan
