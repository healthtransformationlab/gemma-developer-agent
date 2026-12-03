"""#166: the owner chose two E4B entries as the final picks (ADR 0005)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _section() -> str:
    text = (ROOT / "docs" / "leaderboard-plan.md").read_text()
    return text.split("## Choosing the two final submissions", 1)[1].split("\n## ", 1)[0]


def test_both_picks_are_e4b_entries_chosen_by_mean():
    section = _section()
    assert "Both picks are E4B entries" in section
    assert "higher mean" in section
    assert "adr/0005-both-final-picks-are-e4b.md" in section
    assert "The 31B pick" not in section


def test_the_decision_is_recorded_and_listed():
    adr = ROOT / "docs" / "adr" / "0005-both-final-picks-are-e4b.md"
    text = adr.read_text()
    for needed in ("Status: accepted", "Issue: #166", "## Context", "## Decision", "## Consequences", "## Revisit when"):
        assert needed in text, needed
    assert "0005-both-final-picks-are-e4b.md" in (ROOT / "docs" / "adr" / "README.md").read_text()
