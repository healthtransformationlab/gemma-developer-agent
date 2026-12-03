"""Sort failed patches on the Kaggle hard36 runs into four kinds (CPU, recorded patches).

Kinds (exclusive, first match wins):

    wrong_file               no overlap with the gold non-test files
    right_change_plus_stray  gold files are covered, gold added lines are present, and the
                             agent also touches another non-test file
    broke_another_test       gold files only, gold added lines present, still fails
    right_file_wrong_change  overlaps a gold file but the gold change is not in the patch

Counts and ids only. Never task text.

    python analysis/patch_sort_hard36.py \\
        --tasks /tmp/harder-set-hard36/tasks.jsonl \\
        --runs /tmp/k-c31be8-hard36/k-c31be8-hard36 \\
               /tmp/k-c31be8-calls50-hard36/k-c31be8-calls50-hard36 \\
        --verdicts /tmp/k-c31be8-hard36-verify/verdicts-complete.jsonl \\
                   /tmp/k-c31be8-calls50-hard36-verify-complete.jsonl \\
        --out analysis/patch_sort_hard36.csv
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from collections import defaultdict
from pathlib import Path

_FILE = re.compile(r"^\+\+\+ b/(\S+)", re.M)
_TEST = re.compile(r"(^|/)(tests?/|test_)")
_ADDED = re.compile(r"^\+(?!\+\+)", re.M)

KINDS = (
    "wrong_file",
    "right_change_plus_stray",
    "broke_another_test",
    "right_file_wrong_change",
)

PATTERN_COLUMNS = [
    "pattern_code",
    "run_count",
    "task_count",
    "share_pct",
    "example_label",
    "example_task_id",
]


def files_of(patch: str) -> set[str]:
    return {f for f in _FILE.findall(patch or "") if not _TEST.search(f)}


def added_lines(patch: str) -> set[str]:
    return {line[1:].rstrip() for line in (patch or "").splitlines() if _ADDED.match(line)}


def classify(gold_patch: str, agent_patch: str) -> str:
    gold = files_of(gold_patch)
    agent = files_of(agent_patch)
    if not gold:
        return "right_file_wrong_change"
    if not (gold & agent):
        return "wrong_file"
    gold_adds = {line for line in added_lines(gold_patch) if line.strip()}
    agent_adds = added_lines(agent_patch)
    has_gold_change = bool(gold_adds) and gold_adds.issubset(agent_adds)
    covers = gold.issubset(agent)
    stray = bool(agent - gold)
    if covers and has_gold_change and stray:
        return "right_change_plus_stray"
    if covers and has_gold_change and not stray:
        return "broke_another_test"
    return "right_file_wrong_change"


def read_verdicts(path: Path) -> dict[str, bool]:
    out = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            out[str(row["instance_id"])] = bool(row["resolved"])
    return out


def sort_run(run_dir: Path, tasks: dict[str, dict], verdicts: dict[str, bool], label: str) -> list[dict]:
    base = run_dir / "output" / "tasks"
    if not base.is_dir():
        base = run_dir
    rows = []
    for task_dir in sorted(p for p in base.iterdir() if p.is_dir()):
        iid = task_dir.name
        if iid not in tasks or verdicts.get(iid, False):
            continue
        result = json.loads((task_dir / "result.json").read_text(encoding="utf-8", errors="replace"))
        agent_patch = str(result.get("patch") or "")
        if not agent_patch.strip():
            continue
        kind = classify(tasks[iid].get("patch") or "", agent_patch)
        rows.append({"label": label, "instance_id": iid, "kind": kind})
    return rows


def pattern_rows(rows: list[dict], run_denominator: int) -> list[dict]:
    by_kind: dict[str, list[dict]] = {kind: [] for kind in KINDS}
    for row in rows:
        by_kind[row["kind"]].append(row)
    n_runs = max(1, run_denominator)
    out = []
    for kind in KINDS:
        items = by_kind[kind]
        runs = {item["label"] for item in items}
        example = min(items, key=lambda item: (item["label"], item["instance_id"])) if items else None
        out.append({
            "pattern_code": kind,
            "run_count": str(len(runs)),
            "task_count": str(len(items)),
            "share_pct": f"{(100.0 * len(runs) / n_runs):.1f}",
            "example_label": example["label"] if example else "",
            "example_task_id": example["instance_id"] if example else "",
        })
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tasks", type=Path, required=True)
    ap.add_argument("--runs", type=Path, nargs="+", required=True)
    ap.add_argument("--verdicts", type=Path, nargs="+", required=True)
    ap.add_argument("--labels", nargs="*")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--patterns-out", type=Path)
    a = ap.parse_args(argv)
    if len(a.verdicts) != len(a.runs):
        raise SystemExit("--verdicts must match --runs one-for-one")
    tasks = {
        json.loads(line)["instance_id"]: json.loads(line)
        for line in a.tasks.read_text(encoding="utf-8").splitlines()
        if line.strip()
    }
    labels = a.labels or [p.name for p in a.runs]
    rows = []
    for run_dir, verdicts_path, label in zip(a.runs, a.verdicts, labels):
        rows.extend(sort_run(run_dir, tasks, read_verdicts(verdicts_path), label))
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        with a.out.open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=["label", "instance_id", "kind"], lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    patterns = pattern_rows(rows, run_denominator=len(a.runs))
    if a.patterns_out:
        a.patterns_out.parent.mkdir(parents=True, exist_ok=True)
        with a.patterns_out.open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=PATTERN_COLUMNS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(patterns)
    for row in patterns:
        print(f"{row['pattern_code']}: tasks {row['task_count']} runs {row['run_count']} ({row['share_pct']}%)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
