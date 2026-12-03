"""Build the scenarios into tasks in the competition's format, and check them (aid only; README.md).

    python build_tasks.py --check              # each test fails with its bug and passes with the fix
    python build_tasks.py --out DIR            # DIR/tasks.jsonl and DIR/snapshots/<instance_id>.tgz
    python build_tasks.py --set hub --check    # the second set (#15): civic_hub, new names, several places

For each scenario: a one-commit git repository of the app with the bug put in (its commit is base_commit, made with
a fixed author and date so it is the same every build), the fix as `patch` (source only) and the scenario's test as
`test_patch`. The snapshot is that repository, as the harness expects.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True   # no __pycache__ beside the aid
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from scenarios import SCENARIOS  # noqa: E402
from scenarios_hub import SCENARIOS_HUB  # noqa: E402

REPO = "healthtransformationlab/onav-scenarios"
APP_FILES = ["civic_app", "pyproject.toml", "tests/__init__.py"]
# The second set ships civic_hub too; the first set's snapshots stay as they were, so its base commits do not change.
SETS = {"small": dict(scenarios=SCENARIOS, files=APP_FILES, repo=REPO, prefix="onav"),
        "hub": dict(scenarios=SCENARIOS_HUB, files=APP_FILES + ["civic_hub"], repo=REPO + "-hub", prefix="onavhub")}
GIT_ENV = {"GIT_AUTHOR_NAME": "onav", "GIT_AUTHOR_EMAIL": "onav@example.invalid", "GIT_COMMITTER_NAME": "onav",
           "GIT_COMMITTER_EMAIL": "onav@example.invalid", "GIT_AUTHOR_DATE": "2026-11-17T00:00:00Z",
           "GIT_COMMITTER_DATE": "2026-11-17T00:00:00Z"}


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True,
                          env={**os.environ, **GIT_ENV}).stdout


def copy_app(dst: Path, files=APP_FILES) -> None:
    for name in files:
        src = HERE / name
        if src.is_dir():
            shutil.copytree(src, dst / name, ignore=shutil.ignore_patterns("__pycache__"))
        else:
            (dst / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst / name)


def bug_edits(s: dict) -> list:
    """Every (file, old, new) replacement that puts the scenario's bug in: bug, bug2, then the list in bugs."""
    return [s[k] for k in ("bug", "bug2") if k in s] + list(s.get("bugs", []))


def put_bug(root: Path, s: dict) -> None:
    for rel, old, new in bug_edits(s):
        text = (root / rel).read_text()
        if text.count(old) != 1:
            raise SystemExit(f"{s['slug']}: the bug's old text is not in {rel} exactly once")
        (root / rel).write_text(text.replace(old, new))


def instance_id(n: int, s: dict, prefix: str = "onav") -> str:
    return f"{prefix}_{n}_{s['slug']}"


def build_one(n: int, s: dict, work: Path, kit: dict = SETS["small"]) -> dict:
    """The task for one scenario; leaves the base repository at work/<instance_id>."""
    iid = instance_id(n, s, kit["prefix"])
    base = work / iid
    base.mkdir(parents=True)
    copy_app(base, kit["files"])
    put_bug(base, s)
    git(base, "init", "-q", "-b", "main")
    git(base, "add", "-A")
    git(base, "commit", "-qm", "base")
    base_commit = git(base, "rev-parse", "HEAD").strip()
    fixed = work / f"{iid}.fixed"
    shutil.copytree(base, fixed)
    for rel in {edit[0] for edit in bug_edits(s)}:
        shutil.copyfile(HERE / rel, fixed / rel)
    patch = subprocess.run(["git", "-C", str(fixed), "diff", "HEAD"], capture_output=True, text=True).stdout
    test_rel = f"tests/{s['test']}"
    (fixed / test_rel).write_text(s["test_code"])
    git(fixed, "add", "-N", test_rel)
    test_patch = git(fixed, "diff", "--", test_rel)
    added = sum(1 for line in patch.splitlines() if line.startswith("+") and not line.startswith("+++"))
    limit = s.get("max_added_lines", 15)
    if added > limit:
        raise SystemExit(f"{iid}: the fix adds {added} lines; this scenario allows {limit}")
    return {"instance_id": iid, "repo": kit["repo"], "base_commit": base_commit, "patch": patch, "test_patch": test_patch,
            "problem_statement": s["statement"], "hints_text": "", "created_at": "2026-11-17T00:00:00Z"}


def pytest_passes(root: Path, test_rel: str) -> bool:
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", test_rel], cwd=root,
                       capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(root)})
    return r.returncode == 0


def check(task: dict, s: dict, work: Path) -> tuple[bool, bool]:
    """(fails with the bug, passes with the fix), the test added to each."""
    test_rel = f"tests/{s['test']}"
    out = []
    for name in (task["instance_id"], f"{task['instance_id']}.fixed"):
        root = work / name
        (root / test_rel).write_text(s["test_code"])
        out.append(pytest_passes(root, test_rel))
    return (not out[0], out[1])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, help="write tasks.jsonl and snapshots/ here")
    ap.add_argument("--check", action="store_true", help="each test fails with its bug and passes with the fix")
    ap.add_argument("--set", choices=sorted(SETS), default="small", help="small: the first ten (#10); hub: #15")
    a = ap.parse_args(argv)
    kit = SETS[a.set]
    work = Path(tempfile.mkdtemp(prefix="onav_"))
    try:
        tasks, bad = [], []
        for n, s in enumerate(kit["scenarios"], start=1):
            task = build_one(n, s, work, kit)
            tasks.append(task)
            if a.check:
                fails_before, passes_after = check(task, s, work)
                ok = fails_before and passes_after
                bad += [] if ok else [task["instance_id"]]
                print(f"{task['instance_id']}: fails with the bug {fails_before}, passes with the fix {passes_after}")
        if a.out:
            (a.out / "snapshots").mkdir(parents=True, exist_ok=True)
            (a.out / "tasks.jsonl").write_text("".join(json.dumps(t) + "\n" for t in tasks))
            for t in tasks:
                base = work / t["instance_id"]
                for f in base.rglob("tests/test_*.py"):
                    f.unlink()            # the snapshot is the base commit only
                with tarfile.open(a.out / "snapshots" / f"{t['instance_id']}.tgz", "w:gz") as tar:
                    tar.add(base, arcname=".")
            print(f"-> {a.out / 'tasks.jsonl'} ({len(tasks)} tasks)")
        if bad:
            print("not fail-to-pass: " + ", ".join(bad))
            return 1
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
