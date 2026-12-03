"""Compare today's find.py identifier ranking with the ≤2-identifier behavior fallback (#106).

CPU only. Writes analysis/find_ranks_behavior.csv and prints the pass-mark summary.
usage: python analysis/find_behavior_eval.py <tasks.jsonl> <clones_dir> <out.csv>
"""
from __future__ import annotations

import csv
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO_DIR = {
    "fastapi/fastapi": "fastapi",
    "Textualize/rich": "rich",
    "psf/requests": "requests",
    "encode/httpx": "httpx",
}
TEST = re.compile(r"(^|/)(tests?|testing)/|(^|/)test_[^/]*\.py$|_test\.py$|(^|/)conftest\.py$")

sys.dont_write_bytecode = True


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


find = _load("fallback_find", ROOT / "skills" / "edit-fallback" / "scripts" / "find.py")
identifiers = _load("localize", ROOT / "analysis" / "localize.py").identifiers


def rank(files, gold):
    return next((k for k, f in enumerate(files, 1) if f in gold), None)


def main(tasks_path, repos_dir, out_path):
    rows, skipped = [], 0
    for line in open(tasks_path):
        t = json.loads(line)
        gold = {
            f
            for f in re.findall(r"^\+\+\+ b/(\S+)", t["patch"], re.M)
            if f.endswith(".py") and not TEST.search(f)
        }
        if not gold:
            continue
        words = identifiers(t["problem_statement"])[:5]
        td = tempfile.mkdtemp()
        try:
            archive = subprocess.run(
                [
                    "git",
                    "-C",
                    str(Path(repos_dir) / REPO_DIR[t["repo"]]),
                    "archive",
                    t["base_commit"],
                    "--",
                    ":(glob)**/*.py",
                ],
                capture_output=True,
            )
            if archive.returncode != 0:
                skipped += 1
                continue
            subprocess.run(["tar", "-x", "-C", td], input=archive.stdout, check=True)

            old_files, old_secs = [], 0.0
            t0 = time.perf_counter()
            if words:
                found = find.scan(td, words)
                main_files = [r for r in found if not r[0]]
                old_files = [r[2] for r in (main_files or found)][: find.MAX_FILES]
            old_secs = time.perf_counter() - t0

            t1 = time.perf_counter()
            ranked = find.rank_for_issue(td, words, t["problem_statement"])
            new_secs = time.perf_counter() - t1
            new_files = [r[0] for r in ranked][: find.MAX_FILES]

            rows.append(
                dict(
                    instance_id=t["instance_id"],
                    repo_name=t["repo"],
                    usable_identifier_count=len(words),
                    gold_file_count=len(gold),
                    old_find_file_rank_num=rank(old_files, gold),
                    new_find_file_rank_num=rank(new_files, gold),
                    old_find_seconds=round(old_secs, 3),
                    new_find_seconds=round(new_secs, 3),
                    added_seconds=round(max(0.0, new_secs - old_secs), 3),
                    used_fallback="true" if find.code_identifier_count(words) <= 2 else "false",
                )
            )
        finally:
            shutil.rmtree(td, ignore_errors=True)

    with open(out_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    def topk(key, k, subset=None):
        rs = rows if subset is None else [r for r in rows if subset(r)]
        return sum(
            1
            for r in rs
            if r[key] is not None and int(r[key]) <= k
        )

    def is_miss(r):
        v = r["old_find_file_rank_num"]
        return v is None or int(v) > 10

    def is_hit(r):
        v = r["old_find_file_rank_num"]
        return v is not None and int(v) <= 10

    misses = [r for r in rows if is_miss(r)]
    hits = [r for r in rows if is_hit(r)]
    rescued = sum(
        1
        for r in misses
        if r["new_find_file_rank_num"] is not None and int(r["new_find_file_rank_num"]) <= 5
    )
    regressions = sum(
        1
        for r in hits
        if r["new_find_file_rank_num"] is None or int(r["new_find_file_rank_num"]) > 10
    )
    mean_added = sum(r["added_seconds"] for r in rows) / max(len(rows), 1)

    print(len(rows), "tasks;", skipped, "skipped")
    print("misses", len(misses), "hits", len(hits))
    for label, key in (("old", "old_find_file_rank_num"), ("new", "new_find_file_rank_num")):
        print(
            label,
            "overall top1/5/10:",
            topk(key, 1),
            topk(key, 5),
            topk(key, 10),
            "| misses",
            topk(key, 1, is_miss),
            topk(key, 5, is_miss),
            topk(key, 10, is_miss),
            "| hits",
            topk(key, 1, is_hit),
            topk(key, 5, is_hit),
            topk(key, 10, is_hit),
        )
    print("rescued_to_top5", rescued, "regressions", regressions, "mean_added_s", round(mean_added, 3))
    print("PASS" if rescued >= 15 and regressions <= 3 else "FAIL")


if __name__ == "__main__":
    main(*sys.argv[1:4])
