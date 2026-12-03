"""CPU check for E4B-vote (#168): would an agreement vote over 3 recorded E4B runs solve more than one run?

For every 3-run subset of the runs given, each task gets the patch E4B-vote's own `choose()` would apply
(agents/e4b_vote/package/skills/attempt/scripts/attempt.py), graded by that run's recorded verdict. Recorded
runs are full-length single attempts, so this sizes the vote, not the shorter attempts E4B-vote makes.

usage: python analysis/e4b_vote_simulation.py RUNS_DIR [--tasks analysis/e4b_solve_matrix.csv]
RUNS_DIR holds one folder per run label with <label>/working/tasks/<instance_id>/result.json (a kernel's output).
"""
import csv
import importlib.util
import itertools
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location(
    "e4b_vote_attempt", ROOT / "agents" / "e4b_vote" / "package" / "skills" / "attempt" / "scripts" / "attempt.py")
attempt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(attempt)


def load(runs_dir: Path, tasks: set) -> dict:
    runs = {}
    for f in sorted(runs_dir.glob("*/working/tasks/*/result.json")):
        d = json.loads(f.read_text())
        if d.get("instance_id") in tasks:
            label = f.relative_to(runs_dir).parts[0]
            runs.setdefault(label, {})[d["instance_id"]] = (d.get("patch") or "",
                                                            bool((d.get("verification") or {}).get("is_resolved")))
    return runs


def simulate(runs: dict, k: int = 3) -> list:
    """One row per k-run subset: the vote's solved count and each member's."""
    labels = sorted(runs)
    shared = sorted(set.intersection(*(set(runs[l]) for l in labels)))
    rows = []
    for sub in itertools.combinations(labels, k):
        voted = 0
        for t in shared:
            pick = attempt.choose([runs[l][t][0] for l in sub])
            voted += pick is not None and runs[sub[pick]][t][1]
        rows.append({"runs_text": " ".join(sub), "vote_solved_count": voted,
                     "member_solved_text": " ".join(str(sum(runs[l][t][1] for t in shared)) for l in sub),
                     "task_count": len(shared)})
    return rows


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        print(__doc__)
        return 2
    tasks_csv = Path(args[args.index("--tasks") + 1]) if "--tasks" in args else ROOT / "analysis" / "e4b_solve_matrix.csv"
    tasks = {r["instance_id"] for r in csv.DictReader(tasks_csv.open())}
    rows = simulate(load(Path(args[0]), tasks))
    w = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
    single = sum(sum(map(int, r["member_solved_text"].split())) / 3 for r in rows) / len(rows)
    print(f"# vote mean {sum(r['vote_solved_count'] for r in rows) / len(rows):.2f} vs single-run mean {single:.2f}",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
