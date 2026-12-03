"""CI gate: every private PR needs pull_requests/pr-private-<n>-review.md with a passing verdict."""

from pathlib import Path

import pytest

from importlib.util import module_from_spec, spec_from_file_location

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / ".github" / "scripts" / "check_pr_review.py"


def _load():
    spec = spec_from_file_location("check_pr_review", SCRIPT)
    mod = module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def check_pr_review():
    return _load()


def _write_review(tmp_path: Path, pr: int, verdict: str | None) -> Path:
    folder = tmp_path / "pull_requests"
    folder.mkdir()
    path = folder / f"pr-private-{pr}-review.md"
    if verdict is None:
        path.write_text("# no frontmatter\n", encoding="utf-8")
    else:
        path.write_text(
            f"---\npr: {pr}\nverdict: {verdict}\n---\n\n# ok\n",
            encoding="utf-8",
        )
    return path


def test_tool_branches_are_exempt(check_pr_review, tmp_path):
    assert check_pr_review.check(None, "dependabot/npm", tmp_path) == []
    assert check_pr_review.check(None, "renovate/pin", tmp_path) == []
    assert check_pr_review.check(None, "kaggle-results/run-1", tmp_path) == []


def test_missing_review_fails(check_pr_review, tmp_path):
    (tmp_path / "pull_requests").mkdir()
    problems = check_pr_review.check(42, "chore/42-slug", tmp_path)
    assert len(problems) == 1
    assert "pr-private-42-review.md" in problems[0]


def test_request_changes_fails(check_pr_review, tmp_path):
    _write_review(tmp_path, 7, "request-changes")
    problems = check_pr_review.check(7, "feat/7-slug", tmp_path)
    assert len(problems) == 1
    assert "request-changes" in problems[0]


def test_approve_passes(check_pr_review, tmp_path):
    _write_review(tmp_path, 9, "approve")
    assert check_pr_review.check(9, "docs/9-slug", tmp_path) == []


def test_approve_with_nits_passes(check_pr_review, tmp_path):
    _write_review(tmp_path, 10, "approve-with-nits")
    assert check_pr_review.check(10, "fix/10-slug", tmp_path) == []


def test_missing_verdict_fails(check_pr_review, tmp_path):
    _write_review(tmp_path, 11, None)
    problems = check_pr_review.check(11, "chore/11-slug", tmp_path)
    assert len(problems) == 1
    assert "no frontmatter verdict" in problems[0]


def test_missing_pr_number_fails(check_pr_review, tmp_path):
    problems = check_pr_review.check(None, "chore/1-slug", tmp_path)
    assert problems and "PR_NUMBER" in problems[0]
