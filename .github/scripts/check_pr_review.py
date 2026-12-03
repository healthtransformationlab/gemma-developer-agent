"""Fail CI unless this private PR has a stored review with a passing verdict.

Every agent PR must land `pull_requests/pr-private-<n>-review.md` (AGENTS.md,
"Pull requests, reviews and merge"). The file's YAML frontmatter must set
`verdict:` to `approve` or `approve-with-nits`. `request-changes` fails the check.

Tool branches (`dependabot/`, `renovate/`, `kaggle-results/`) are exempt.

Usage in CI:
  PR_NUMBER=119 BRANCH=chore/118-slug python .github/scripts/check_pr_review.py
  # or: GITHUB_EVENT_PATH=/github/workflow/event.json ...
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL_BRANCHES = ("dependabot/", "renovate/", "kaggle-results/")
PASSING = frozenset({"approve", "approve-with-nits"})
VERDICT = re.compile(r"(?m)^verdict:\s*([a-z-]+)\s*$")


def review_path(pr_number: int, root: Path = ROOT) -> Path:
    return root / "pull_requests" / f"pr-private-{pr_number}-review.md"


def pr_number_from_env() -> int | None:
    raw = os.environ.get("PR_NUMBER", "").strip()
    if raw.isdigit():
        return int(raw)
    event_path = os.environ.get("GITHUB_EVENT_PATH")
    if not event_path:
        return None
    data = json.loads(Path(event_path).read_text(encoding="utf-8"))
    n = (data.get("pull_request") or {}).get("number") or data.get("number")
    return int(n) if n is not None else None


def check(
    pr_number: int | None,
    branch: str,
    root: Path | str = ROOT,
) -> list[str]:
    if branch.startswith(TOOL_BRANCHES):
        return []
    if pr_number is None:
        return ["set PR_NUMBER or GITHUB_EVENT_PATH so the check knows which pull request this is"]
    path = review_path(pr_number, Path(root))
    if not path.is_file():
        return [
            f"missing {path.relative_to(Path(root))}: write it with /pr-review "
            f"(or /create-pr) before CI can pass (AGENTS.md, Pull requests, reviews and merge)"
        ]
    text = path.read_text(encoding="utf-8")
    m = VERDICT.search(text)
    if not m:
        return [
            f"{path.relative_to(Path(root))} has no frontmatter verdict: "
            "add 'verdict: approve' (or approve-with-nits / request-changes)"
        ]
    verdict = m.group(1)
    if verdict not in PASSING:
        return [
            f"{path.relative_to(Path(root))} verdict is '{verdict}': "
            "CI passes only for approve or approve-with-nits; fix the 🔴 findings and re-review"
        ]
    return []


if __name__ == "__main__":
    branch = os.environ.get("BRANCH") or os.environ.get("GITHUB_HEAD_REF") or ""
    number = pr_number_from_env()
    found = check(number, branch)
    for p in found:
        print(f"::error::{p}")
    if not found:
        print(
            f"pull_requests/pr-private-{number}-review.md passes "
            f"(branch '{branch or '?'}')"
        )
    sys.exit(1 if found else 0)
