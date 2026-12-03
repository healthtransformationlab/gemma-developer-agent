"""CPU checks for the small model on recorded E4B runs (#152). Not a run of any change.

A. Broken patches (idea ``e4b-compile-check``). Every recorded E4B task-run whose final patch is non-empty and whose
   verdict from the competition's ``verify_task`` is "errors before any test ran" (pytest exit code 2), on a task whose
   reference patch passes in the same harness. Its patch, stripped of test files and runner config as the grader
   strips them, is applied at the task's base commit. It is *caught* when a changed ``.py`` file that compiled before
   no longer compiles, or a changed module that imported before no longer imports. Pass: caught in at least 60% of
   the broken runs, across at least 8.

B. A self-check signal for a retry (idea ``e4b-retry-on-self-check``). Every recorded E4B task-run with a verdict and a
   non-empty patch. Neither task set has ``PASS_TO_PASS``, so the existing tests stand in: the test files the task's
   ``test_patch`` changes that already exist at the base commit, as they are there (or, when it changes none, the
   test files named for a changed module). A patch *flags* when a test that passes at the base commit fails or
   errors with it. Pass: flagged in at least 30% of checkable failing runs and at most 10% of checkable solved runs.
   Also: failing runs that ended with 10 or more calls and 150 or more seconds left.

Runs come from Kaggle kernel output and dataset versions (downloads only) and, for one run only there, the Unity
Catalog trace tables (warehouse 20e58799ac61f0da). Verdicts come from health-transformation-lab-nlp's
``data/tasks/official_agent_runs/`` CSVs, or the run's own result where it has no CSV. Reference patches and hidden
tests are read only to pick tasks and test files; nothing here ships.

    python analysis/e4b_failure_checks.py --fetch DIR --verdicts NLP_RUNS_DIR
    python analysis/e4b_failure_checks.py --data DIR --verdicts NLP_RUNS_DIR --practice-tasks TASKS_JSONL \\
        --own-tasks OWN_TASKS_JSONL --libs LIBS_DIR --snapshots SNAPSHOTS_DIR --venvs VENVS_DIR [--skip-tests]
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BROKEN_PATH = ROOT / "analysis" / "e4b_broken_patches.csv"
SELF_CHECK_PATH = ROOT / "analysis" / "e4b_self_check_runs.csv"
REFERENCE_PATH = ROOT / "analysis" / "e4b_reference_control.csv"
sys.dont_write_bytecode = True

# Pass marks, fixed in #152 before anything was measured.
A_MIN_SHARE = 0.60
A_MIN_BROKEN = 8
B_MIN_FAILING_SHARE = 0.30
B_MAX_SOLVED_SHARE = 0.10
IDLE_CALLS = 10
IDLE_SECONDS = 150
IMPORT_TIMEOUT = 60
PYTEST_TIMEOUT = 300
PYTHON = "python3.12"

MODEL_CSV = "gemma-4-e4b-it-qat-w4a16-ct_swegemma{}.csv"
REPO_DIR = {"fastapi/fastapi": "fastapi", "Textualize/rich": "rich", "psf/requests": "requests",
            "encode/httpx": "httpx"}
PROTECTED_NAMES = {"conftest.py", "pytest.ini", "pyproject.toml", "tox.ini", "setup.cfg", ".pytest.ini",
                   "sitecustomize.py", "usercustomize.py", "_swegemma_stubs.py"}
TEST_DIRS = {"tests", "test", "testing"}
MODULE_ROOTS = ("python/", "src/")
NOT_PACKAGES = {"tests", "test", "testing", "scripts", "docs", "docs_src", "examples", "benchmarks", "tools", "kaggle",
                "notebooks"}


@dataclass(frozen=True)
class Run:
    """One recorded E4B run: where its patches are and where its verdicts are."""
    label: str
    kind: str          # kernel, kernel_per_task, dataset, uc
    ref: str | None    # kernel or dataset ref, with /<version> where the latest is not the run
    csv_suffix: str | None  # the verdict CSV in official_agent_runs/, or None when the run's own result holds them


RUNS = (
    Run("e4b-kaggle-21", "kernel_per_task", None, ""),
    Run("statement", "kernel", "jcblearning/htlnlp-offrun-statement", "_statement"),
    Run("graph", "kernel", "jcblearning/htlnlp-offrun-graph", "_graph"),
    Run("report", "kernel", "jcblearning/htlnlp-offrun-report", "_report"),
    Run("kaggle-e4b-statement", "kernel", "jcblearning/htlnlp-offrun-kaggle-e4b-statement", "_kaggle-e4b-statement"),
    Run("devset", "kernel", "jcblearning/htlnlp-offrun-devset/2", "_devset"),
    Run("devset-prompt97", "kernel", "jcblearning/htlnlp-offrun-devset/3", "_devset-prompt97"),
    Run("devset-max-output-8192", "kernel", "jcblearning/htlnlp-offrun-devset-max-output-8192", "_devset-max-output-8192"),
    Run("devset-pr60", "kernel", "jcblearning/htlnlp-offrun-devset-devset-pr60", "_devset-pr60"),
    Run("devset-pr107", "kernel", "jcblearning/htlnlp-offrun-devset-pr107", "_devset-pr107"),
    Run("devset-prompt98-out8192", "kernel", "jcblearning/htlnlp-offrun-devset-prompt98-out8192",
        "_devset-prompt98-out8192"),
    Run("devset-e4b-all-k", "kernel", "jcblearning/htlnlp-offrun-devset-e4b-all-k", "_devset-e4b-all-k"),
    Run("colab-statement", "dataset", "jcblearning/htlnlp-colab-official-colab-statement/36", "_colab-statement"),
    Run("colab-statement-l4", "dataset", "jcblearning/htlnlp-colab-official-colab-statement/49", "_colab-statement-l4"),
    Run("colab-graph", "dataset", "jcblearning/htlnlp-colab-official-colab-graph/20", "_colab-graph"),
    Run("colab-graph-l4", "dataset", "jcblearning/htlnlp-colab-official-colab-graph-l4/26", "_colab-graph-l4"),
    Run("colab-report", "dataset", "jcblearning/htlnlp-colab-official-colab-report/17", "_colab-report"),
    Run("devset-e4b-all", "dataset", "jcblearning/htlnlp-colab-official-devset-e4b-all", None),
    Run("devset-e4b-tests", "dataset", "jcblearning/htlnlp-colab-official-devset-e4b-tests", None),
    Run("devset-e4b-colab-l4", "uc", "devset-e4b-colab-l4", None),
)

BROKEN_COLUMNS = ["run_label", "instance_id", "task_set_name", "empty_exit_code", "changed_py_count", "is_applied",
                  "is_compile_caught", "is_import_caught", "catch_code", "error_kind_code", "edit_file_count",
                  "edit_py_count", "write_file_count", "edit_path_code"]
SELF_CHECK_COLUMNS = ["run_label", "instance_id", "task_set_name", "is_resolved", "test_exit_code",
                      "test_file_rule_code", "test_file_count", "base_pass_count", "broken_test_count", "is_flagged",
                      "is_timeout", "tool_call_count", "agent_seconds", "calls_left_count", "seconds_left", "is_idle"]


# ---- patches -------------------------------------------------------------------------------------------------


def _unquote(path: str) -> str:
    path = path.strip().split("\t")[0]
    if path.startswith('"') and path.endswith('"'):
        path = path[1:-1]
    for prefix in ("a/", "b/"):
        if path.startswith(prefix):
            return path[2:]
    return path


def _sections(patch: str | None):
    """[(paths, text, new_path)] per file section of a git diff. ``new_path`` is None for a deleted file."""
    out, cur, paths, new = [], [], [], ""
    for line in (patch or "").splitlines(keepends=True):
        if line.startswith("diff --git "):
            if cur:
                out.append((paths, "".join(cur), new))
            cur, paths, new = [line], [], ""
            m = re.match(r'^diff --git ("?a/.*?"?) ("?b/.*?"?)\s*$', line.rstrip("\r\n"))
            if m:
                paths = [_unquote(m.group(1)), _unquote(m.group(2))]
                new = paths[1]
            continue
        if not cur:
            cur = [line]
        else:
            cur.append(line)
        if line.startswith("+++ "):
            target = line[4:].rstrip("\r\n").split("\t")[0].strip()
            new = None if target == "/dev/null" else _unquote(target)
            if new:
                paths.append(new)
        elif line.startswith("--- "):
            source = line[4:].rstrip("\r\n").split("\t")[0].strip()
            if source != "/dev/null":
                paths.append(_unquote(source))
    if cur:
        out.append((paths, "".join(cur), new))
    return out


def is_protected(path: str) -> bool:
    """The grader's rule (swegemma ``_is_protected_test_or_config_path``): test files and runner config."""
    p = Path(path)
    name = p.name
    if name in PROTECTED_NAMES or name.endswith(".pth"):
        return True
    if (name.startswith("test_") and name.endswith(".py")) or name.endswith("_test.py"):
        return True
    return bool({part.lower() for part in p.parts[:-1]} & TEST_DIRS and name.endswith(".py"))


def strip_protected(patch: str | None) -> str:
    """The patch without file sections for test files and runner config, as the grader strips them."""
    kept = [text for paths, text, _ in _sections(patch) if not any(is_protected(p) for p in paths if p)]
    out = "".join(kept)
    return out if out.strip() else ""


def changed_py_files(patch: str | None) -> list[str]:
    """The ``.py`` files a patch leaves in place (changed or created), in patch order."""
    out = []
    for _, _, new in _sections(patch):
        if new and new.endswith(".py") and new not in out:
            out.append(new)
    return out


def module_name(path: str, package_dirs: set[str] | None = None) -> str | None:
    """The dotted module of a ``.py`` file, or None for a script, a test or a file outside a package.

    By rule: a leading ``python/`` or ``src/`` is the import root, and the file must sit in a package directory that
    is not tests, scripts, docs or examples. With ``package_dirs`` (directories holding ``__init__.py``), the
    module's package is the longest run of such directories above the file."""
    if not path.endswith(".py"):
        return None
    if package_dirs is not None:
        parts = path.split("/")
        i = len(parts) - 1
        while i > 0 and "/".join(parts[:i]) in package_dirs:
            i -= 1
        pkg = parts[i:-1]
        if not pkg:
            return None
        names = pkg + ([] if parts[-1] == "__init__.py" else [parts[-1][:-3]])
        return ".".join(names) if all(n.isidentifier() for n in names) else None
    for root in MODULE_ROOTS:
        if path.startswith(root):
            path = path[len(root):]
            break
    parts = path.split("/")
    if len(parts) < 2 or parts[0] in NOT_PACKAGES or any(p in TEST_DIRS for p in parts[:-1]):
        return None
    names = parts[:-1] + ([] if parts[-1] == "__init__.py" else [parts[-1][:-3]])
    if not all(n.isidentifier() for n in names) or names[-1].startswith("test_"):
        return None
    return ".".join(names)


def compile_error(text: str, path: str) -> str | None:
    """None when ``text`` compiles as Python, else ``line N: message`` (the test ``python -m py_compile`` makes)."""
    try:
        compile(text, path, "exec", dont_inherit=True)
        return None
    except SyntaxError as e:
        return f"line {e.lineno}: {e.msg}"
    except (ValueError, TypeError) as e:  # null bytes and the like
        return f"line 0: {e}"


def catch_code(base_compiles: bool, patch_compiles: bool, base_imports: bool | None,
               patch_imports: bool | None) -> str:
    """``compile`` when the patch stops a file that compiled from compiling, else ``import`` when it stops a module
    that imported from importing, else ``none``. A file or module that failed before the patch is not judged."""
    if base_compiles and not patch_compiles:
        return "compile"
    if base_imports and patch_imports is False:
        return "import"
    return "none"


# ---- traces --------------------------------------------------------------------------------------------------


def _is_edit_py(call: dict) -> bool:
    return call.get("function_name") == "run_command" and "edit.py" in str(
        (call.get("arguments") or {}).get("command", ""))


def edit_counts(tool_calls) -> dict:
    """Edits that took effect: ``edit_file`` and ``write_file`` calls that succeeded, and ``edit.py`` runs that wrote."""
    ok = [c for c in tool_calls if c.get("is_ok")]
    return {"edit_file_count": sum(c["function_name"] == "edit_file" for c in ok),
            "edit_py_count": sum(_is_edit_py(c) for c in ok),
            "write_file_count": sum(c["function_name"] == "write_file" for c in ok)}


def edit_path_code(tool_calls) -> str:
    """How a run changed files: ``edit_file``, ``edit_py`` (the skill's script), ``both``, ``write_file`` or ``none``."""
    n = edit_counts(tool_calls)
    tool = n["edit_file_count"] or n["write_file_count"]
    if n["edit_py_count"] and tool:
        return "both"
    if n["edit_py_count"]:
        return "edit_py"
    if n["edit_file_count"]:
        return "edit_file"
    if n["write_file_count"]:
        return "write_file"
    return "none"


def trace_calls(trace: dict) -> list[dict]:
    """Tool calls of a swegemma trace (``steps``), each with whether it took effect."""
    calls = []
    for step in trace.get("steps") or []:
        obs = step.get("observation") or {}
        content = obs.get("content") if isinstance(obs, dict) else None
        try:
            out = json.loads(content) if isinstance(content, str) else {}
        except ValueError:
            out = {}
        out = out if isinstance(out, dict) else {}
        for call in step.get("tool_calls") or []:
            name, args = call.get("function_name"), call.get("arguments") or {}
            ok = out.get("status") == "ok"
            if name == "run_command" and "edit.py" in str(args.get("command", "")):
                ok = ok and "NOTHING WRITTEN" not in str(out.get("stdout", ""))
            calls.append({"function_name": name, "arguments": args, "is_ok": ok})
    return calls


# ---- tests ---------------------------------------------------------------------------------------------------


def _is_test_module(path: str) -> bool:
    """A file pytest collects by name: ``test_*.py`` or ``*_test.py`` (helpers and ``conftest.py`` are not)."""
    name = Path(path).name
    return name.endswith(".py") and (name.startswith("test_") or name.endswith("_test.py"))


def existing_test_files(test_patch: str, base_paths) -> list[str]:
    """Test files the task's ``test_patch`` changes that already exist at the base commit (the grader's files)."""
    base = set(base_paths)
    out = []
    for paths, _, _ in _sections(test_patch):
        for p in paths:
            if p and _is_test_module(p) and p in base and p not in out:
                out.append(p)
    return out


def name_rule_test_files(changed, base_paths) -> list[str]:
    """Existing test files named for a changed module: ``test_<stem>.py``, ``test_<stem>_*.py``, ``<stem>_test.py``."""
    stems = {Path(c).stem for c in changed if c.endswith(".py") and not is_protected(c)} - {"__init__", "__main__"}
    out = set()
    for p in base_paths:
        name = Path(p).name
        if not _is_test_module(p):
            continue
        for s in stems:
            if name in (f"test_{s}.py", f"{s}_test.py") or (name.startswith(f"test_{s}_") and name.endswith(".py")):
                out.add(p)
    return sorted(out)


def junit_outcomes(xml_path) -> dict:
    """``{classname::name: passed|failed|error|skipped}`` from a pytest JUnit XML file; {} when it is missing."""
    try:
        root = ET.parse(xml_path).getroot()
    except (OSError, ET.ParseError):
        return {}
    out = {}
    for case in root.iter("testcase"):
        key = f"{case.get('classname', '')}::{case.get('name', '')}"
        tags = {child.tag for child in case}
        out[key] = ("error" if "error" in tags else "failed" if "failure" in tags else
                    "skipped" if "skipped" in tags else "passed")
    return out


def broken_tests(base_outcomes: dict, patch_outcomes: dict) -> list[str]:
    """Tests that pass at the base commit and fail, error or are gone with the patch (a skip is not a break)."""
    return sorted(t for t, o in base_outcomes.items()
                  if o == "passed" and patch_outcomes.get(t, "gone") in ("failed", "error", "gone"))


def idle_budget(tool_call_count, agent_seconds, max_calls: int = 40, max_seconds: int = 300) -> dict:
    calls_left = int(max_calls) - int(tool_call_count)
    seconds_left = round(float(max_seconds) - float(agent_seconds), 1)
    return {"calls_left_count": calls_left, "seconds_left": seconds_left,
            "is_idle": calls_left >= IDLE_CALLS and seconds_left >= IDLE_SECONDS}


def a_passes(caught: int, broken: int) -> bool:
    return broken >= A_MIN_BROKEN and caught / broken >= A_MIN_SHARE


def b_passes(flag_failing: int, n_failing: int, flag_solved: int, n_solved: int) -> bool:
    return (n_failing > 0 and n_solved > 0 and flag_failing / n_failing >= B_MIN_FAILING_SHARE
            and flag_solved / n_solved <= B_MAX_SOLVED_SHARE)


# ---- download ------------------------------------------------------------------------------------------------


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _kaggle(*args: str) -> None:
    env = dict(os.environ)
    if env.get("KAGGLE_API_KEY") and not env.get("KAGGLE_API_TOKEN"):
        env["KAGGLE_API_TOKEN"] = env["KAGGLE_API_KEY"]
    r = subprocess.run(["kaggle", *args], capture_output=True, text=True, env=env, check=False)
    if r.returncode != 0:
        print(f"kaggle {' '.join(args)[:160]}: {(r.stderr or r.stdout).strip()[:300]}", file=sys.stderr)


def _csv_rows(verdicts_dir: Path, run: Run) -> list[dict]:
    if run.csv_suffix is None:
        return []
    path = Path(verdicts_dir) / MODEL_CSV.format(run.csv_suffix)
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


UC_ROOT_SQL = """
select m.trace_id, m.tags['instance_id'] as instance_id, m.tags['outcome_code'] as outcome_code,
       m.tags['is_resolved'] as is_resolved, s.start_time_unix_nano as root_start_ns,
       s.end_time_unix_nano as root_end_ns, to_json(s.attributes:['mlflow.spanOutputs']) as outputs
from health_transformation_lab.ops_agent_trace.coding_agent_trace_metadata m
inner join health_transformation_lab.ops_agent_trace.coding_agent_otel_spans s
  on s.trace_id = m.trace_id and s.name = m.tags['instance_id']
where m.tags['run_label'] = '{label}'
"""
UC_TOOLS_SQL = """
select s.trace_id, s.name, s.start_time_unix_nano as st
from health_transformation_lab.ops_agent_trace.coding_agent_otel_spans s
inner join health_transformation_lab.ops_agent_trace.coding_agent_trace_metadata m on m.trace_id = s.trace_id
where m.tags['run_label'] = '{label}' and s.name <> 'model turn' and s.name <> m.tags['instance_id']
"""


def fetch(out_dir: Path, verdicts_dir: Path) -> None:
    """Each run's results into ``out_dir/<label>/``, then the traces of its broken runs (exit code 2)."""
    out_dir = Path(out_dir)
    for run in RUNS:
        dest = out_dir / run.label
        dest.mkdir(parents=True, exist_ok=True)
        if run.kind == "kernel":
            _kaggle("kernels", "output", run.ref, "-p", str(dest), "--file-pattern", r"result\.json$", "-q", "-o")
        elif run.kind == "kernel_per_task":
            for row in _csv_rows(verdicts_dir, run):
                slug = row["kaggle_kernel_url"].rstrip("/").rsplit("/", 1)[-1]
                task_dest = dest / "tasks" / row["instance_id"]
                task_dest.mkdir(parents=True, exist_ok=True)
                _kaggle("kernels", "output", f"jcblearning/{slug}", "-p", str(task_dest), "--file-pattern",
                        r"(result\.json|trace_.*\.json)$", "-q", "-o")
        elif run.kind == "dataset":
            _kaggle("datasets", "download", run.ref, "-f", "working/result.json", "-p", str(dest), "-q", "-o")
        elif run.kind == "uc":
            sql_rows = _load("e4b_bfp", ROOT / "analysis" / "big_fix_precheck.py").sql_rows
            for name, sql in (("runs", UC_ROOT_SQL), ("tools", UC_TOOLS_SQL)):
                with open(dest / f"{name}.jsonl", "w") as f:
                    for row in sql_rows(sql.format(label=run.ref)):
                        f.write(json.dumps(row) + "\n")
        print(f"{run.label}: fetched", file=sys.stderr)
    for run in RUNS:
        ids = sorted(r.instance_id for r in load_run(out_dir, verdicts_dir, run)
                     if r.test_exit_code == 2 and r.patch)
        dest = out_dir / run.label
        if not ids or run.kind in ("uc", "kernel_per_task"):
            continue
        if run.kind == "kernel":
            _kaggle("kernels", "output", run.ref, "-p", str(dest), "--file-pattern",
                    r"trace_(" + "|".join(re.escape(i) for i in ids) + r")\.json$", "-q", "-o")
        else:
            for iid in ids:
                _kaggle("datasets", "download", run.ref, "-f", f"working/tasks/{iid}/results/traces/trace_{iid}.json",
                        "-p", str(dest / "traces"), "-q", "-o")
        print(f"{run.label}: traces for {len(ids)} broken runs", file=sys.stderr)


# ---- loading the runs ----------------------------------------------------------------------------------------


@dataclass
class TaskRun:
    run_label: str
    instance_id: str
    patch: str | None
    is_resolved: bool | None
    test_exit_code: int | None
    tool_call_count: int | None
    agent_seconds: float | None
    max_tool_calls: int | None
    max_time_minutes: float | None
    patch_bytes_recorded: int | None = None


def _int(x):
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return None


def _float(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _results(dest: Path) -> dict:
    """``{instance_id: result}`` from a run folder: per-task ``result.json`` files win over the run-level one."""
    out = {}
    for p in sorted(Path(dest).rglob("result.json")):
        try:
            d = json.loads(p.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(d, dict) and isinstance(d.get("runs"), (dict, list)):
            runs = d["runs"].values() if isinstance(d["runs"], dict) else d["runs"]
            for r in runs:
                if isinstance(r, dict) and r.get("instance_id"):
                    out.setdefault(r["instance_id"], r)
    for p in sorted(Path(dest).rglob("result.json")):
        try:
            d = json.loads(p.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(d, dict) and d.get("instance_id") and "patch" in d:
            out[d["instance_id"]] = d
    return out


def _uc_patch(outputs_json):
    if not outputs_json:
        return None, None
    try:
        out = json.loads(outputs_json)
        if isinstance(out, str):
            out = json.loads(out)
    except ValueError:
        return None, None
    if not isinstance(out, dict):
        return None, None
    return out.get("patch"), out


def load_run(data_dir: Path, verdicts_dir: Path, run: Run) -> list[TaskRun]:
    dest = Path(data_dir) / run.label
    if run.kind == "uc":
        tools = Counter()
        tools_path = dest / "tools.jsonl"
        if tools_path.exists():
            for line in tools_path.read_text().splitlines():
                if line.strip():
                    tools[json.loads(line)["trace_id"]] += 1
        rows = []
        runs_path = dest / "runs.jsonl"
        for line in (runs_path.read_text().splitlines() if runs_path.exists() else []):
            if not line.strip():
                continue
            r = json.loads(line)
            patch, _ = _uc_patch(r.get("outputs"))
            rows.append(TaskRun(run.label, r["instance_id"], patch, r.get("is_resolved") == "true", None,
                                tools[r["trace_id"]], (int(r["root_end_ns"]) - int(r["root_start_ns"])) / 1e9,
                                None, None))
        return rows
    results = _results(dest)
    rows = []
    if run.csv_suffix is not None:
        for c in _csv_rows(verdicts_dir, run):
            res = results.get(c["instance_id"])
            patch = res.get("patch") if res else None
            rows.append(TaskRun(run.label, c["instance_id"], patch,
                                c["is_resolved"] == "True" if c["is_resolved"] in ("True", "False") else None,
                                _int(c["test_exit_code"]), _int(c["tool_call_count"]), _float(c["agent_seconds"]),
                                _int(c["max_tool_calls"]), _float(c["max_time_minutes"]),
                                _int(c["agent_patch_bytes"])))
        return rows
    for iid, res in sorted(results.items()):
        ver = res.get("verification") or {}
        code = ver.get("test_exit_code")
        budgets = res.get("budgets") or {}
        rows.append(TaskRun(run.label, iid, res.get("patch"),
                            bool(ver.get("is_resolved")) if code not in (None, -1) else None,
                            code if code not in (None, -1) else None, _int(res.get("tool_call_count")),
                            _float(res.get("agent_phase_seconds")), _int(budgets.get("max_tool_calls")),
                            _float(budgets.get("max_time_minutes"))))
    return rows


def _traces(dest: Path) -> dict:
    out = {}
    for p in Path(dest).rglob("trace_*.json"):
        out.setdefault(p.stem.removeprefix("trace_"), p)
    return out


# ---- trees, venvs and commands -------------------------------------------------------------------------------


def _jsonl(path):
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def _git(tree, *args, check=True, **kw):
    return subprocess.run(["git", "-c", "safe.directory=*", "-C", str(tree), *args], capture_output=True, text=True,
                          check=check, **kw)


def _extract(task: dict, libs: Path, snapshots: Path) -> Path:
    td = Path(tempfile.mkdtemp(prefix=f"e4b-{task['instance_id']}-"))
    if task["instance_id"].startswith("htlnlp_"):
        subprocess.run(["tar", "-xzf", str(Path(snapshots) / f"{task['instance_id']}.tgz"), "-C", str(td)], check=True)
        _git(td, "config", "user.email", "x@x")
        _git(td, "config", "user.name", "x")
    else:
        clone = Path(libs) / REPO_DIR[task["repo"]]
        archive = subprocess.run(["git", "-c", "safe.directory=*", "-C", str(clone), "archive", task["base_commit"]],
                                 capture_output=True, check=True)
        subprocess.run(["tar", "-x", "-C", str(td)], input=archive.stdout, check=True)
        _git(td, "init", "-q")
        _git(td, "config", "user.email", "x@x")
        _git(td, "config", "user.name", "x")
        _git(td, "add", "-A")
        _git(td, "commit", "-q", "-m", "base")
    return td


def _reset(tree: Path) -> None:
    _git(tree, "reset", "-q", "--hard")
    _git(tree, "clean", "-q", "-fdx")


def _apply(tree: Path, patch: str) -> bool:
    """The grader applies in several passes; this tries git apply, then a recount, then patch with fuzz."""
    fd, path = tempfile.mkstemp(suffix=".diff")
    with os.fdopen(fd, "w") as f:
        f.write(patch if patch.endswith("\n") else patch + "\n")
    try:
        for cmd in (["git", "-c", "safe.directory=*", "apply", "--whitespace=nowarn", path],
                    ["git", "-c", "safe.directory=*", "apply", "--whitespace=nowarn", "--recount", path],
                    ["patch", "-p1", "-F3", "--batch", "-i", path]):
            if subprocess.run(cmd, cwd=tree, capture_output=True, check=False).returncode == 0:
                return True
            _reset(tree)
        return False
    finally:
        os.unlink(path)


def _env(tree: Path, own: bool) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTHON", "VIRTUAL_ENV"))}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONPATH"] = str(tree / "python") if own else str(tree)
    return env


def _venv_python(venvs: Path, task: dict) -> Path:
    name = "htlnlp" if task["instance_id"].startswith("htlnlp_") else task["instance_id"]
    return Path(venvs) / name / "bin" / "python"


_VENV_LOCK = threading.Lock()


def ensure_venv(venvs: Path, task: dict, tree: Path) -> Path:
    """A venv for the task: one shared for our tasks (made beforehand), one per practice task, made here with uv from
    the base commit's own requirements."""
    py = _venv_python(venvs, task)
    if py.exists() or task["instance_id"].startswith("htlnlp_"):
        return py
    with _VENV_LOCK:
        if py.exists():
            return py
        vdir = py.parents[1]
        subprocess.run(["uv", "venv", "-q", "-p", PYTHON, str(vdir)], check=True)
        pip = ["uv", "pip", "install", "-q", "-p", str(py)]
        repo = REPO_DIR[task["repo"]]
        if repo == "fastapi":
            if (tree / "requirements-tests.txt").exists():
                r = subprocess.run(pip + ["-r", "requirements-tests.txt"], cwd=tree, capture_output=True, text=True)
            else:
                r = subprocess.run(pip + ["-e", ".[all]", "--group", "tests"], cwd=tree, capture_output=True,
                                   text=True)
            if r.returncode != 0:
                subprocess.run(pip + ["-e", ".[all]", "pytest", "dirty-equals", "inline-snapshot", "sqlmodel", "flask",
                                      "anyio[trio]", "PyJWT", "pyyaml", "pwdlib[argon2]", "httpx"], cwd=tree,
                               capture_output=True, text=True)
        else:
            subprocess.run(pip + ["-e", ".", "pytest", "attrs", "typing-extensions"], cwd=tree, capture_output=True,
                           text=True)
        # the editable install points at this temporary tree; PYTHONPATH points each command at its own tree
        return py


def _compiles(tree: Path, files) -> dict:
    """``{file: None or error}`` for each file present, compiled with the sandbox's Python version."""
    present = [f for f in files if (tree / f).is_file()]
    if not present:
        return {}
    code = ("import json,sys\nout={}\nfor f in sys.argv[1:]:\n"
            "    try:\n        compile(open(f,'rb').read(), f, 'exec', dont_inherit=True); out[f]=None\n"
            "    except SyntaxError as e:\n        out[f]=f'line {e.lineno}: {e.msg}'\n"
            "    except (ValueError, TypeError) as e:\n        out[f]=f'line 0: {e}'\nprint(json.dumps(out))")
    r = subprocess.run([PYTHON, "-I", "-c", code, *present], cwd=tree, capture_output=True, text=True, check=False)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {f: compile_error((tree / f).read_text(errors="replace"), f) for f in present}


def _imports(py: Path, tree: Path, own: bool, module: str) -> tuple[bool, str, str]:
    """Whether ``import module`` works in a fresh interpreter, the exception's name, and its last line."""
    try:
        r = subprocess.run([str(py), "-c", f"import {module}"], cwd=tree, env=_env(tree, own), capture_output=True,
                           text=True, timeout=IMPORT_TIMEOUT, check=False)
    except subprocess.TimeoutExpired:
        return False, "Timeout", ""
    if r.returncode == 0:
        return True, "", ""
    last = (r.stderr.strip().splitlines() or [""])[-1]
    return False, last.split(":", 1)[0][:60], last[:300]


def _pytest(py: Path, tree: Path, own: bool, files) -> tuple[dict, bool]:
    fd, xml = tempfile.mkstemp(suffix=".xml")
    os.close(fd)
    os.unlink(xml)
    try:
        subprocess.run([str(py), "-m", "pytest", "-q", "-p", "no:cacheprovider", "-o", "addopts=",
                        f"--junitxml={xml}", *files], cwd=tree, env=_env(tree, own), capture_output=True, text=True,
                       timeout=PYTEST_TIMEOUT, check=False)
        return junit_outcomes(xml), False
    except subprocess.TimeoutExpired:
        return {}, True
    finally:
        if os.path.exists(xml):
            os.unlink(xml)


def _package_dirs(tree: Path) -> set[str]:
    return {str(p.parent.relative_to(tree)) for p in tree.rglob("__init__.py") if ".git" not in p.parts}


def _base_paths(tree: Path) -> set[str]:
    return set(_git(tree, "ls-files").stdout.split("\n")) - {""}


def _b(x) -> str:
    return "" if x is None else "true" if x else "false"


# ---- the checks for one task ---------------------------------------------------------------------------------


def check_task(task: dict, runs: list[TaskRun], broken_keys: set, empty_exit: dict, traces: dict, libs, snapshots,
               venvs, skip_tests: bool) -> tuple[list[dict], list[dict]]:
    iid, own = task["instance_id"], task["instance_id"].startswith("htlnlp_")
    tree = _extract(task, libs, snapshots)
    broken_rows, self_rows = [], []
    try:
        py = ensure_venv(venvs, task, tree)
        base_paths = _base_paths(tree)
        pkg_dirs = _package_dirs(tree)
        base_compile_cache, base_import_cache, base_tests_cache = {}, {}, {}

        def base_compiles(f):
            if f not in base_compile_cache:
                base_compile_cache[f] = (_compiles(tree, [f]).get(f, "absent"))
            return base_compile_cache[f]

        def base_imports(m):
            if m not in base_import_cache:
                base_import_cache[m] = _imports(py, tree, own, m)[0]
            return base_import_cache[m]

        def base_tests(files):
            key = tuple(files)
            if key not in base_tests_cache:
                base_tests_cache[key] = _pytest(py, tree, own, files)
            return base_tests_cache[key]

        for r in runs:
            stripped = strip_protected(r.patch)
            changed = changed_py_files(stripped)
            is_broken = (r.run_label, iid) in broken_keys
            files_rule, files = "none", []
            if not is_broken and skip_tests:
                pass
            else:
                files = existing_test_files(task["test_patch"], base_paths)
                files_rule = "test_patch_files" if files else "none"
                if not files:
                    files = name_rule_test_files(changed, base_paths)
                    files_rule = "name_rule" if files else "none"
            # base state before the patch is applied
            base_c = {f: base_compiles(f) for f in changed}
            mods = {f: module_name(f, pkg_dirs) or module_name(f) for f in changed}
            base_i = {f: base_imports(m) for f, m in mods.items() if m}
            base_t = base_tests(files) if files and not skip_tests else ({}, False)
            applied = bool(stripped) and _apply(tree, stripped)
            try:
                if is_broken:
                    patch_c = _compiles(tree, changed) if applied else {}
                    codes, kind, detail, judged = [], "", "", False
                    for f in changed if applied else []:
                        base_ok = base_c.get(f) in (None, "absent")
                        imp_base = base_i.get(f) if mods.get(f) else None
                        imp_patch = None
                        judged = judged or bool(imp_base)
                        if imp_base and patch_c.get(f) is None:
                            imp_patch, err, last = _imports(py, tree, own, mods[f])
                            kind = kind or ("" if imp_patch else err)
                            detail = detail or ("" if imp_patch else f"{f}: {last}")
                        c = catch_code(base_ok, patch_c.get(f) is None, imp_base, imp_patch)
                        codes.append(c)
                        if c == "compile":
                            kind = "SyntaxError"
                            detail = f"{f}: {patch_c.get(f)}"
                    code = "compile" if "compile" in codes else "import" if "import" in codes else "none"
                    if code == "none":
                        kind = ""
                    tr = traces.get((r.run_label, iid))
                    calls = trace_calls(json.loads(tr.read_text())) if tr else None
                    counts = edit_counts(calls) if calls is not None else {}
                    broken_rows.append({
                        "run_label": r.run_label, "instance_id": iid, "task_set_name": "own" if own else "practice",
                        "empty_exit_code": empty_exit.get(iid, ""), "changed_py_count": len(changed),
                        "is_applied": _b(applied), "is_compile_caught": _b("compile" in codes if applied else None),
                        "is_import_caught": _b("import" in codes if applied else None),
                        "catch_code": code if applied else "not_applied", "error_kind_code": kind,
                        "edit_file_count": counts.get("edit_file_count", ""),
                        "edit_py_count": counts.get("edit_py_count", ""),
                        "write_file_count": counts.get("write_file_count", ""),
                        "edit_path_code": edit_path_code(calls) if calls is not None else "no_trace",
                        "_import_judged": judged, "_detail": detail if code != "none" else ""})
                if r.is_resolved is None or skip_tests:
                    continue
                flagged, timeout, nbroken, base_pass = None, False, None, None
                if files and applied:
                    base_out, base_timeout = base_t
                    base_pass = sum(o == "passed" for o in base_out.values())
                    if base_out and not base_timeout:
                        patch_out, timeout = _pytest(py, tree, own, files)
                        broken = broken_tests(base_out, patch_out) if not timeout else []
                        nbroken = len(broken)
                        flagged = timeout or nbroken > 0
                budget = (idle_budget(r.tool_call_count, r.agent_seconds, r.max_tool_calls or 40,
                                      60 * (r.max_time_minutes or 5)) if r.tool_call_count is not None
                          and r.agent_seconds is not None and r.max_tool_calls else {})
                self_rows.append({
                    "run_label": r.run_label, "instance_id": iid, "task_set_name": "own" if own else "practice",
                    "is_resolved": _b(r.is_resolved), "test_exit_code": "" if r.test_exit_code is None else
                    r.test_exit_code, "test_file_rule_code": files_rule if applied else "not_applied",
                    "test_file_count": len(files), "base_pass_count": "" if base_pass is None else base_pass,
                    "broken_test_count": "" if nbroken is None else nbroken, "is_flagged": _b(flagged),
                    "is_timeout": _b(timeout), "tool_call_count": "" if r.tool_call_count is None else
                    r.tool_call_count, "agent_seconds": "" if r.agent_seconds is None else r.agent_seconds,
                    "calls_left_count": budget.get("calls_left_count", ""),
                    "seconds_left": budget.get("seconds_left", ""), "is_idle": _b(budget.get("is_idle"))})
            finally:
                _reset(tree)
    finally:
        shutil.rmtree(tree, ignore_errors=True)
    return broken_rows, self_rows


# ---- the reference control (description, added after B was measured) -----------------------------------------

REFERENCE_COLUMNS = ["instance_id", "task_set_name", "test_file_count", "base_pass_count", "broken_test_count",
                     "is_reference_flagged"]


def reference_task(task: dict, libs, snapshots, venvs) -> dict:
    """Whether the task's own reference patch breaks an existing test of the test_patch files, at the base commit."""
    iid, own = task["instance_id"], task["instance_id"].startswith("htlnlp_")
    tree = _extract(task, libs, snapshots)
    try:
        py = ensure_venv(venvs, task, tree)
        files = existing_test_files(task["test_patch"], _base_paths(tree))
        row = {"instance_id": iid, "task_set_name": "own" if own else "practice", "test_file_count": len(files),
               "base_pass_count": "", "broken_test_count": "", "is_reference_flagged": ""}
        if not files:
            return row
        base_out, base_timeout = _pytest(py, tree, own, files)
        row["base_pass_count"] = sum(o == "passed" for o in base_out.values())
        if not base_out or base_timeout or not _apply(tree, strip_protected(task["patch"])):
            return row
        out, timeout = _pytest(py, tree, own, files)
        broken = broken_tests(base_out, out) if not timeout else []
        row["broken_test_count"] = len(broken)
        row["is_reference_flagged"] = _b(timeout or bool(broken))
        return row
    finally:
        shutil.rmtree(tree, ignore_errors=True)


def reference_control(practice_tasks, own_tasks, libs, snapshots, venvs, workers: int = 3) -> dict:
    """Run the reference control for every task in the self-check table, write it, and print B split by it."""
    tasks = {t["instance_id"]: t for t in _jsonl(practice_tasks) + _jsonl(own_tasks)}
    with open(SELF_CHECK_PATH, newline="") as f:
        runs = list(csv.DictReader(f))
    ids = sorted({r["instance_id"] for r in runs})
    with ThreadPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(lambda i: reference_task(tasks[i], libs, snapshots, venvs), ids))
    with open(REFERENCE_PATH, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=REFERENCE_COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return summarize_reference(runs, rows)


def summarize_reference(runs, ref_rows) -> dict:
    ref = {r["instance_id"]: r["is_reference_flagged"] for r in ref_rows}
    print(f"reference control: the reference patch breaks an existing test on "
          f"{sum(v == 'true' for v in ref.values())} of {sum(v != '' for v in ref.values())} checkable tasks")
    out = {}
    for name, keep in (("reference keeps the tests green", "false"), ("reference breaks a test", "true")):
        sub = [r for r in runs if ref.get(r["instance_id"]) == keep and r["is_flagged"] != ""]
        f = [r for r in sub if r["is_resolved"] == "false"]
        s = [r for r in sub if r["is_resolved"] == "true"]
        ff, fs = sum(r["is_flagged"] == "true" for r in f), sum(r["is_flagged"] == "true" for r in s)
        out[keep] = {"failing": len(f), "flagged_failing": ff, "solved": len(s), "flagged_solved": fs}
        print(f"    {name}: failing {ff}/{len(f)} flagged, solved {fs}/{len(s)} flagged")
    return out


# ---- the run -------------------------------------------------------------------------------------------------


def _empty_exit_codes(verdicts_dir: Path) -> dict:
    out = {}
    for name in ("devset_controls.csv", "context_run_controls.csv"):
        with open(Path(verdicts_dir) / name, newline="") as f:
            for r in csv.DictReader(f):
                if r["patch_source_code"] == "empty":
                    out[r["instance_id"]] = r["test_exit_code"]
    return out


def verifiable_tasks(verdicts_dir: Path) -> set:
    """Tasks whose reference patch passes and whose empty patch fails in the competition's own harness."""
    ref, emp = {}, {}
    for name in ("devset_controls.csv", "context_run_controls.csv"):
        with open(Path(verdicts_dir) / name, newline="") as f:
            for r in csv.DictReader(f):
                (ref if r["patch_source_code"] == "reference" else emp)[r["instance_id"]] = r["is_resolved"] == "True"
    return {i for i, ok in ref.items() if ok and emp.get(i) is False}


def run(data_dir, verdicts_dir, practice_tasks, own_tasks, libs, snapshots, venvs, skip_tests=False,
        workers: int = 3, debug=None) -> dict:
    tasks = {t["instance_id"]: t for t in _jsonl(practice_tasks) + _jsonl(own_tasks)}
    ok_tasks = verifiable_tasks(verdicts_dir)
    empty_exit = _empty_exit_codes(verdicts_dir)
    inventory, by_task, broken_keys, traces = [], defaultdict(list), set(), {}
    for spec in RUNS:
        rows = load_run(data_dir, verdicts_dir, spec)
        tr = _traces(Path(data_dir) / spec.label)
        n_patch = sum(1 for r in rows if r.patch)
        mismatch = sum(1 for r in rows if r.patch is not None and r.patch_bytes_recorded is not None
                       and len(r.patch.encode()) != r.patch_bytes_recorded)
        missing = sum(1 for r in rows if r.patch is None)
        inventory.append((spec.label, len(rows), n_patch, missing, mismatch))
        for r in rows:
            if r.instance_id not in ok_tasks or r.instance_id not in tasks or not r.patch:
                continue
            by_task[r.instance_id].append(r)
            if r.test_exit_code == 2:
                broken_keys.add((r.run_label, r.instance_id))
            if r.instance_id in tr:
                traces[(r.run_label, r.instance_id)] = tr[r.instance_id]
    for label, n, n_patch, missing, mismatch in inventory:
        print(f"run {label}: {n} task-runs, {n_patch} non-empty patches, {missing} without a recorded patch, "
              f"{mismatch} patch sizes unlike the verdict CSV")

    broken_rows, self_rows = [], []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = [pool.submit(check_task, tasks[iid], runs, broken_keys, empty_exit, traces, libs, snapshots, venvs,
                            skip_tests) for iid, runs in sorted(by_task.items())]
        for fut in futs:
            b, s = fut.result()
            broken_rows += b
            self_rows += s
    broken_rows.sort(key=lambda r: (r["run_label"], r["instance_id"]))
    self_rows.sort(key=lambda r: (r["run_label"], r["instance_id"]))
    with open(BROKEN_PATH, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=BROKEN_COLUMNS, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(broken_rows)
    if debug:
        with open(Path(debug) / "broken_detail.jsonl", "w") as f:
            for r in broken_rows:
                f.write(json.dumps({k: r[k] for k in ("run_label", "instance_id", "catch_code", "_detail")}) + "\n")
    if not skip_tests:
        with open(SELF_CHECK_PATH, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=SELF_CHECK_COLUMNS, lineterminator="\n")
            w.writeheader()
            w.writerows(self_rows)
    return summarize(broken_rows, self_rows if not skip_tests else None)


def summarize(broken_rows, self_rows=None) -> dict:
    out = {}
    applied = [r for r in broken_rows if r["is_applied"] == "true"]
    caught = [r for r in applied if r["catch_code"] in ("compile", "import")]
    out["a"] = {"broken": len(broken_rows), "applied": len(applied), "caught": len(caught)}
    print(f"A broken patches: {len(broken_rows)} runs with exit code 2 and a patch; {len(applied)} applied; caught "
          f"{len(caught)}/{len(applied)} ({len(caught) / len(applied) if applied else 0:.2f}; compile "
          f"{sum(r['catch_code'] == 'compile' for r in applied)}, import "
          f"{sum(r['catch_code'] == 'import' for r in applied)}) -> "
          f"{'PASS' if a_passes(len(caught), len(applied)) else 'FAIL'}")
    for ts in ("practice", "own"):
        sub = [r for r in applied if r["task_set_name"] == ts]
        print(f"    {ts}: caught {sum(r['catch_code'] in ('compile', 'import') for r in sub)}/{len(sub)}")
    for label, sel in (("empty patch exits 2 too", lambda r: r["empty_exit_code"] == "2"),
                       ("empty patch exits 1 or other", lambda r: r["empty_exit_code"] != "2")):
        sub = [r for r in applied if sel(r)]
        print(f"    {label}: caught {sum(r['catch_code'] in ('compile', 'import') for r in sub)}/{len(sub)}")
    paths = Counter(r["edit_path_code"] for r in broken_rows)
    print(f"    edit path of the broken runs: {dict(sorted(paths.items()))}")
    paths_caught = Counter(r["edit_path_code"] for r in caught)
    print(f"    edit path of the caught runs: {dict(sorted(paths_caught.items()))}")
    print(f"    error kinds of the caught runs: {dict(Counter(r['error_kind_code'] for r in caught))}")
    if broken_rows and "_import_judged" in broken_rows[0]:
        none = [r for r in applied if r["catch_code"] == "none"]
        print(f"    not caught: {len(none)}; of those, the import check judged a module in "
              f"{sum(bool(r['_import_judged']) for r in none)} (the rest: no changed module imported at the base "
              f"commit in our venv, or no module changed)")
    if self_rows is None:
        return out
    failing = [r for r in self_rows if r["is_resolved"] == "false"]
    solved = [r for r in self_rows if r["is_resolved"] == "true"]
    cf = [r for r in failing if r["is_flagged"] != ""]
    cs = [r for r in solved if r["is_flagged"] != ""]
    ff = sum(r["is_flagged"] == "true" for r in cf)
    fs = sum(r["is_flagged"] == "true" for r in cs)
    out["b"] = {"failing": len(failing), "checkable_failing": len(cf), "flagged_failing": ff, "solved": len(solved),
                "checkable_solved": len(cs), "flagged_solved": fs}
    print(f"B self-check: failing {ff}/{len(cf)} checkable flagged ({ff / len(cf) if cf else 0:.2f}; "
          f"{len(failing) - len(cf)} of {len(failing)} not checkable); solved {fs}/{len(cs)} flagged "
          f"({fs / len(cs) if cs else 0:.2f}; {len(solved) - len(cs)} of {len(solved)} not checkable) -> "
          f"{'PASS' if b_passes(ff, len(cf), fs, len(cs)) else 'FAIL'}")
    for ts in ("practice", "own"):
        a = [r for r in cf if r["task_set_name"] == ts]
        b = [r for r in cs if r["task_set_name"] == ts]
        print(f"    {ts}: failing {sum(r['is_flagged'] == 'true' for r in a)}/{len(a)}, solved "
              f"{sum(r['is_flagged'] == 'true' for r in b)}/{len(b)}")
    for code in ("1", "2", "124"):
        a = [r for r in cf if str(r["test_exit_code"]) == code]
        print(f"    failing with exit code {code}: flagged {sum(r['is_flagged'] == 'true' for r in a)}/{len(a)}")
    print(f"    timeouts counted as flags: {sum(r['is_timeout'] == 'true' for r in cf + cs)}")
    print(f"    test file rule (failing): {dict(Counter(r['test_file_rule_code'] for r in failing))}")
    known = [r for r in failing if r["is_idle"] != ""]
    idle = sum(r["is_idle"] == "true" for r in known)
    fl = [r for r in known if r["is_flagged"] == "true"]
    out["idle"] = {"failing_known": len(known), "idle": idle, "flagged": len(fl),
                   "flagged_idle": sum(r["is_idle"] == "true" for r in fl)}
    print(f"idle budget: {idle}/{len(known)} failing runs ended with >= {IDLE_CALLS} calls and >= {IDLE_SECONDS} s left;"
          f" flagged and idle {out['idle']['flagged_idle']}/{len(fl)}")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--fetch", type=Path, help="download every run's results into this folder, then stop")
    ap.add_argument("--data", type=Path)
    ap.add_argument("--verdicts", type=Path, required=True,
                    help="health-transformation-lab-nlp data/tasks/official_agent_runs")
    ap.add_argument("--practice-tasks")
    ap.add_argument("--own-tasks")
    ap.add_argument("--libs")
    ap.add_argument("--snapshots")
    ap.add_argument("--venvs")
    ap.add_argument("--skip-tests", action="store_true", help="A only: do not run the existing tests (B)")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--debug", type=Path, help="write error lines of the caught runs here (not committed)")
    ap.add_argument("--reference-control", action="store_true",
                    help="after B: run each task's reference patch against the same existing tests (description)")
    a = ap.parse_args(argv)
    if a.fetch:
        fetch(a.fetch, a.verdicts)
        return 0
    missing = [k for k in ("data", "practice_tasks", "own_tasks", "libs", "snapshots", "venvs") if not getattr(a, k)]
    if missing:
        ap.error("missing " + ", ".join("--" + m.replace("_", "-") for m in missing))
    if a.reference_control:
        reference_control(a.practice_tasks, a.own_tasks, a.libs, a.snapshots, a.venvs, a.workers)
        return 0
    run(a.data, a.verdicts, a.practice_tasks, a.own_tasks, a.libs, a.snapshots, a.venvs, a.skip_tests, a.workers,
        a.debug)
    return 0


if __name__ == "__main__":
    sys.exit(main())
