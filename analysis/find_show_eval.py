"""Estimate from recorded 31B runs the calls `find.py --show` would save (#124). CPU only.

For each recorded run, take the names the agent passed to its first `find.py` call, replay `find.py --show` with
them at the task's base commit, and count how many of the agent's first 3 `read_file` calls after that call fall
inside the code `--show` would have printed (those reads would not have been needed). Harm check: runs where every
shown function is outside the files the reference patch changes, against runs where today's top-3 files miss them.

usage: python analysis/find_show_eval.py <spans.jsonl> <tasks.jsonl> <clones_dir> <out.csv> [--find PATH]
  spans.jsonl: one JSON object per span (run_label, instance_id, solved, trace_id, name, st, inputs), exported from
  health_transformation_lab.ops_agent_trace.coding_agent_otel_spans (query in the findings section).
"""
from __future__ import annotations

import csv
import importlib.util
import io
import json
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHOW_FUNC_LINES = 40  # find.py SHOW_FUNC_LINES (public PR 207)
FIRST_READS = 3
COVERED_SHARE = 0.75
REPO_DIR = {"fastapi/fastapi": "fastapi", "Textualize/rich": "rich", "psf/requests": "requests",
            "encode/httpx": "httpx"}
TEST = re.compile(r"(^|/)(tests?|testing)/|(^|/)test_[^/]*\.py$|_test\.py$|(^|/)conftest\.py$")
COLUMNS = ["run_label", "instance_id", "is_solved", "find_names_text", "shown_count", "first_reads_count",
           "covered_reads_count", "reads_in_shown_file_count", "is_shown_in_gold", "is_top3_file_in_gold"]
sys.dont_write_bytecode = True


def _norm(path: str) -> str:
    path = path.replace("/workspace/", "")
    return path[2:] if path.startswith("./") else path


def find_names(command: str):
    """The names of a `find.py NAME ...` call, or None for --tests, --read or another command."""
    if "find.py" not in command:
        return None
    tail = command.split("find.py", 1)[1]
    tail = re.split(r"\s(?:\||&&|;|>)\s?", tail, maxsplit=1)[0]
    try:
        parts = shlex.split(tail)
    except ValueError:
        parts = tail.split()
    if not parts or parts[0] in ("--tests", "--read"):
        return None
    return [p for p in parts if p not in ("--show",)] or None


def shown_ranges(output: str):
    """[(rel, first, last_shown)] for each `== rel:first-last` block `--show` printed (at most 40 lines each)."""
    out = []
    for m in re.finditer(r"^== (.+?):(\d+)-(\d+)$", output, re.M):
        first, last = int(m.group(2)), int(m.group(3))
        out.append((m.group(1), first, min(last, first + SHOW_FUNC_LINES - 1)))
    return out


def is_covered(read, ranges) -> bool:
    """A read (path, start, end) is covered when at least 75% of its lines are inside shown code in the same file."""
    path, start, end = read
    if start is None or end is None:
        return False
    path, start, end = _norm(path), int(start), int(end)
    if end < start:
        return False
    span = end - start + 1
    inside = set()
    for rel, a, b in ranges:
        if _norm(rel) == path:
            inside.update(range(max(a, start), min(b, end) + 1))
    return len(inside) >= COVERED_SHARE * span


def _load_find(path: Path):
    spec = importlib.util.spec_from_file_location("eval_find", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run_find(find, root: str, args):
    find.root_dir = lambda: root
    buf = io.StringIO()
    with redirect_stdout(buf):
        try:
            find.main(list(args))
        except SystemExit:
            pass
    return buf.getvalue()


def _top_files(output: str, k: int = 3):
    return [m.group(1) for m in re.finditer(r"^(\S+\.py)  \(names \d+, defines \d+\)$", output, re.M)][:k]


def main(spans_path, tasks_path, clones_dir, out_path, find_path=None):
    find = _load_find(Path(find_path) if find_path else ROOT / "skills" / "edit-fallback" / "scripts" / "find.py")
    if not hasattr(find, "render_code"):
        raise SystemExit(f"{find_path}: this find.py has no --show (public PR 207)")
    tasks = {}
    for line in open(tasks_path):
        t = json.loads(line)
        gold = {f for f in re.findall(r"^\+\+\+ b/(\S+)", t["patch"], re.M) if f.endswith(".py") and not TEST.search(f)}
        tasks[t["instance_id"]] = (t["repo"], t["base_commit"], gold)
    runs = defaultdict(list)
    for line in open(spans_path):
        s = json.loads(line)
        runs[s["trace_id"]].append(s)
    rows, roots, skipped = [], {}, set()
    try:
        for trace_id, spans in sorted(runs.items()):
            spans.sort(key=lambda s: int(s["st"]))
            label, iid, solved = spans[0]["run_label"], spans[0]["instance_id"], spans[0]["solved"] == "true"
            if iid not in tasks:
                continue
            names, at = None, None
            for i, s in enumerate(spans):
                if s["name"] == "run_command":
                    names = find_names(json.loads(s["inputs"] or "{}").get("command", ""))
                    if names:
                        at = i
                        break
            if not names:
                continue
            reads = []
            for s in spans[at + 1:]:
                if s["name"] == "read_file":
                    inp = json.loads(s["inputs"] or "{}")
                    reads.append((inp.get("filepath", ""), inp.get("start_line"), inp.get("end_line")))
                    if len(reads) == FIRST_READS:
                        break
            repo, base, gold = tasks[iid]
            if iid not in roots:
                archive = subprocess.run(["git", "-C", str(Path(clones_dir) / REPO_DIR[repo]), "archive", base],
                                         capture_output=True)
                if archive.returncode != 0:
                    roots[iid] = None
                else:
                    td = tempfile.mkdtemp(prefix="showeval-")
                    subprocess.run(["tar", "-x", "-C", td], input=archive.stdout, check=True)
                    roots[iid] = td
            root = roots[iid]
            if root is None:
                skipped.add(iid)
                continue
            shown = shown_ranges(_run_find(find, root, ["--show", *names]))
            top3 = _top_files(_run_find(find, root, names))
            rows.append({
                "run_label": label, "instance_id": iid, "is_solved": solved, "find_names_text": " | ".join(names),
                "shown_count": len(shown), "first_reads_count": len(reads),
                "covered_reads_count": sum(is_covered(r, shown) for r in reads),
                "reads_in_shown_file_count": sum(_norm(r[0]) in {_norm(x[0]) for x in shown} for r in reads),
                "is_shown_in_gold": any(_norm(r[0]) in gold for r in shown),
                "is_top3_file_in_gold": any(_norm(f) in gold for f in top3),
            })
    finally:
        for td in roots.values():
            if td:
                shutil.rmtree(td, ignore_errors=True)
    with open(out_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    summarize(rows)
    print(f"skipped tasks (base commit not in the clone): {len(skipped)} {sorted(skipped)}")
    return rows


def summarize(rows):
    def mean(xs):
        return sum(xs) / len(xs) if xs else 0.0
    for name, sub in (("all", rows), ("solved", [r for r in rows if r["is_solved"]]),
                      ("unsolved", [r for r in rows if not r["is_solved"]])):
        print(f"{name}: runs {len(sub)}, covered reads per run {mean([r['covered_reads_count'] for r in sub]):.2f}, "
              f"runs with 1+ covered {sum(r['covered_reads_count'] > 0 for r in sub)}, "
              f"reads in a shown file per run {mean([r['reads_in_shown_file_count'] for r in sub]):.2f}, "
              f"shown misses gold {sum(not r['is_shown_in_gold'] for r in sub)}, "
              f"top-3 files miss gold {sum(not r['is_top3_file_in_gold'] for r in sub)}")


if __name__ == "__main__":
    args = sys.argv[1:]
    fp = None
    if "--find" in args:
        i = args.index("--find")
        fp = args[i + 1]
        del args[i:i + 2]
    if len(args) != 4:
        print(__doc__)
        sys.exit(2)
    main(*args, find_path=fp)
