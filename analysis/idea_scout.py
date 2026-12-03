"""Idea scout: both leaderboards and the competition's new public notebooks, read every day (spec 001 US1, #179).

    python analysis/idea_scout.py scan [--dry-run] [--since ISO_TS]

One pass:

- **Boards.** Reads the host's small-model board (the output of the notebook `small_board_notebook_ref`) and the
  main competition board, and adds one row per board per reading to `analysis/leaderboard_line.csv`: the top score,
  the teams at it, the score at the top-10% rank, our score and rank, and the team count.
- **Notebooks.** Lists the competition's public notebooks run since the last scan, pulls each new version, and adds
  one row per notebook version to `analysis/scouted_notebooks.csv`: the model, the budgets, the thinking budget, the
  temperature, the prompt's sha256, any claimed public score, the licence, and two flags. `is_new_config`: no earlier
  row has the same model, budgets, thinking, temperature and prompt. `is_above_our_best`: the claim is above our best
  for that model (`our_best_ratio` in `analysis/scout_settings.yaml`).

Keys, and why a second scan adds nothing:

- A board reading is keyed by (`board_code`, `read_at_ts`). `read_at_ts` is the small board's own "Last Updated"
  stamp, and the time the main board's download names (`...-publicleaderboard-<UTC time>.csv`); the scan time
  only when neither is found. A reading whose values equal that board's latest stored reading is not added, so
  an unchanged board adds nothing and a changed one always adds a row.
- A notebook row is keyed by (`notebook_ref`, `version_num`). `version_num` is the version in `kernel-metadata.json`
  when it has one; the CLI's metadata has none today, so it is the kernel list's `lastRunTime` as digits
  (YYYYMMDDHHMMSS), which changes with each new version. A version already recorded is not pulled again.
- Rows are merged by key and the file is rewritten whole, sorted; a scan with nothing new leaves it untouched.

Safety: every download goes into a new `untrusted_*` temporary folder, removed after reading. Nothing downloaded
is executed: a notebook is parsed as JSON, its code cells as Python syntax trees (`ast.parse` builds a tree and
runs nothing), its YAML with a safe loader. A notebook whose submission can't be read is recorded with `model_code`
`unknown`, empty cells and a reason in `extract_reason_text`.

Settings first: the settings file is checked, then `KAGGLE_API_TOKEN` (missing or malformed stops the command at
once, naming it), then one cheap Kaggle call, before any download. The real client shells out to the `kaggle` CLI.
No submission and no GPU run happen here.
"""
from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path, PurePosixPath

import yaml

ROOT = Path(__file__).resolve().parents[1]
SETTINGS_PATH = ROOT / "analysis" / "scout_settings.yaml"
LINE_PATH = ROOT / "analysis" / "leaderboard_line.csv"
NOTEBOOKS_PATH = ROOT / "analysis" / "scouted_notebooks.csv"
TOKEN_NAME = "KAGGLE_API_TOKEN"

LINE_COLUMNS = [
    "board_code",
    "read_at_ts",
    "top_score_ratio",
    "top_team_count",
    "line_10pct_score_ratio",
    "our_score_ratio",
    "our_rank_num",
    "team_count",
]
LINE_KEY = ("board_code", "read_at_ts")

NOTEBOOK_COLUMNS = [
    "notebook_ref",
    "version_num",
    "last_run_ts",
    "model_code",
    "max_tool_calls_count",
    "max_time_minutes",
    "thinking_budget_count",
    "temperature_ratio",
    "prompt_sha256",
    "claimed_score_text",
    "claimed_score_ratio",
    "licence_name",
    "is_new_config",
    "is_above_our_best",
    "is_compiled",  # filled by US2 (#180)
    "extract_reason_text",  # why a notebook's settings could not be read; empty when they were
    "read_at_ts",
]
NOTEBOOK_KEY = ("notebook_ref", "version_num")
CONFIG_FIELDS = ("model_code", "max_tool_calls_count", "max_time_minutes", "thinking_budget_count",
                 "temperature_ratio", "prompt_sha256")
MODEL_CODES = ("e4b", "e2b", "31b")

REQUIRED_SETTINGS = {
    "competition_slug": str,
    "small_board_notebook_ref": str,
    "our_team_name": str,
    "our_best_ratio": dict,
    "kernel_list_page_size": int,
    "max_list_pages": int,
    "first_scan_days": int,
}
MAX_NOTEBOOK_BYTES = 30 * 1024 * 1024
MAX_BOARD_BYTES = 50 * 1024 * 1024


class ScoutError(RuntimeError):
    """A download or a file that can't be read as expected."""


# --- settings and the credential -----------------------------------------------------------------------------------

def load_settings(path: Path | str | None = None) -> dict:
    """Read and check `scout_settings.yaml`; a missing or malformed setting stops at once, naming it."""
    path = Path(path) if path else SETTINGS_PATH
    if not path.exists():
        raise SystemExit(f"{path} is missing: the scout needs its settings (our best per model, the board, our team)")
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    errors = []
    for name, kind in REQUIRED_SETTINGS.items():
        value = data.get(name)
        if not isinstance(value, kind) or isinstance(value, bool) or (kind is str and not value.strip()):
            errors.append(f"{name} must be a {kind.__name__}")
        elif kind is int and value < 1:
            errors.append(f"{name} must be at least 1")
    best = data.get("our_best_ratio") if isinstance(data.get("our_best_ratio"), dict) else {}
    for code in MODEL_CODES:
        value = best.get(code)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 1:
            errors.append(f"our_best_ratio.{code} must be a score from 0 to 1")
    if errors:
        raise SystemExit(f"{path.name}: " + "; ".join(errors))
    data["our_best_ratio"] = {str(k): float(v) for k, v in best.items()}
    return data


def require_token() -> None:
    """Stop at once, naming the variable, when the Kaggle token is missing or malformed. Never prints its value."""
    token = (os.environ.get(TOKEN_NAME) or "").strip()
    if not token:
        raise SystemExit(f"{TOKEN_NAME} is not set: the scout reads Kaggle through the kaggle CLI, which needs it. "
                         "No Kaggle call was made.")
    if not re.fullmatch(r"[A-Za-z0-9_\-]{20,}", token):
        raise SystemExit(f"{TOKEN_NAME} is malformed: expected one word of 20 or more letters, digits, '_' or '-'. "
                         "No Kaggle call was made.")


# --- the Kaggle client ---------------------------------------------------------------------------------------------

class KaggleCli:
    """The real client: shells out to the `kaggle` CLI, which reads KAGGLE_API_TOKEN from the environment.

    Tests pass a fake with the same five methods. Each download method writes into the folder it is given.
    """

    RETRY_COUNT = 2  # a network blip can pass on its own; a refusal (401, 403, 404) fails at once
    RETRY_SECONDS = 5
    TIMEOUT_SECONDS = 180

    def __init__(self, competition: str):
        require_token()
        if shutil.which("kaggle") is None:
            raise SystemExit("the kaggle CLI is not installed (pip install kaggle)")
        self.competition = competition

    def _run(self, args: list[str]) -> str:
        error = ""
        for attempt in range(self.RETRY_COUNT + 1):
            try:
                out = subprocess.run(["kaggle", *args], capture_output=True, text=True,
                                     timeout=self.TIMEOUT_SECONDS)
            except subprocess.TimeoutExpired:
                error = f"timed out after {self.TIMEOUT_SECONDS} s"
            else:
                if out.returncode == 0:
                    return out.stdout
                tail = (out.stderr or out.stdout or "").strip()[-400:]
                error = f"exit code {out.returncode}: {tail}"
                if re.search(r"\b(401|403|404)\b|unauthori[sz]ed|forbidden|not found", tail, re.I):
                    break
            if attempt < self.RETRY_COUNT:
                time.sleep(self.RETRY_SECONDS)
        raise ScoutError(f"kaggle {' '.join(args[:2])} failed: {error}")

    def check(self) -> None:
        """One cheap authenticated call before any download."""
        self._run(["kernels", "list", "--competition", self.competition, "--page-size", "1", "--csv"])

    def small_board(self, ref: str, dest: Path) -> None:
        self._run(["kernels", "output", ref, "-p", str(dest)])

    def main_board(self, competition: str, dest: Path) -> None:
        self._run(["competitions", "leaderboard", competition, "--download", "-p", str(dest)])

    def list_notebooks(self, competition: str, page: int, page_size: int) -> str:
        return self._run(["kernels", "list", "--competition", competition, "--sort-by", "dateRun",
                          "--page-size", str(page_size), "--page", str(page), "--csv"])

    def pull_notebook(self, ref: str, dest: Path) -> None:
        self._run(["kernels", "pull", ref, "-p", str(dest), "-m"])


# --- small helpers -------------------------------------------------------------------------------------------------

def _parse_ts(text) -> datetime | None:
    text = str(text or "").strip()
    if not text:
        return None
    try:
        value = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _num(value) -> int | float | None:
    """A number from YAML or a CSV cell; None when there is none."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    try:
        number = float(str(value).strip())
    except ValueError:
        return None
    if not math.isfinite(number):
        return None
    return int(number) if number.is_integer() and "." not in str(value) else number


def _fmt(value) -> str:
    """One spelling per value in the CSVs: empty for unknown, no trailing .0, booleans as true/false."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        return str(int(value)) if value.is_integer() else repr(value)
    return str(value)


def _slug(ref: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", ref)[:60]


def _read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


# --- claims and licences -------------------------------------------------------------------------------------------

_NUM = r"(?<![\d.])(0?\.\d{1,4}|1\.0{1,4})(?!\d|\.\d)"
_SEP = r"[\s:=~≈*_`|(\[-]*(?:(?:of|is|was|at|around|about)\s+)?[\s:=~≈*_`(\[]*"
_LEAD = r"\b(?:scored|scores|scoring|LB|public(?:\s+(?:LB|leaderboard))?(?:\s+score)?|leaderboard(?:\s+score)?)"
_CLAIMS = (
    re.compile(_LEAD + _SEP + _NUM, re.I),  # "scored 0.08", "LB 0.10", "public score 0.10", "leaderboard 0.10"
    re.compile(_NUM + r"[\s*_`)\]]*(?:on\s+(?:the\s+)?)?(?:public|LB)\b", re.I),  # "0.12 public", "0.10 on LB"
)


# A cued score just after one of these words describes the board or another team, not the notebook's own entry
# ("top LB 0.29 ~ our local rate", "the leaders sit at LB 0.24"): #188.
_NOT_OURS = re.compile(r"\b(?:top|leaders?|leading|first[- ]place|winning|median)\b", re.I)
_NOT_OURS_WINDOW = 25
_CITED_TITLE = re.compile(
    r'''"[^"\n]+"|“[^”\n]+”|(?<!\w)'[^'\n]+'(?!\w)|‘[^’\n]+’'''
    r"|\*{1,2}(?:LB|leaderboard)\b[^*\n]*\|[^*\n]+\*{1,2}", re.I
)
_TITLE_PREFIX = re.compile(r"\b(?:notebook|config) (?:titled|named|called)\s*$", re.I)


def find_claim(text: str) -> tuple[str, float] | None:
    """The highest cued score in the text and the words that cue it; None when no number has a cue.

    A cue preceded within 25 characters by a word about the board (top, leaders, median, first place) is skipped."""
    best = None
    text = text or ""
    cited_titles = [title.span() for title in _CITED_TITLE.finditer(text)]
    for pattern in _CLAIMS:
        for match in pattern.finditer(text):
            prefix = text[max(0, match.start() - _NOT_OURS_WINDOW):match.start()]
            if _NOT_OURS.search(prefix) or _TITLE_PREFIX.search(prefix):
                continue
            if any(start < match.end() and match.start() < end for start, end in cited_titles):
                continue
            value = float(match.group(1))
            if best is None or value > best[1]:
                words = re.sub(r"\s+", " ", match.group(0)).strip(" *_`|([)]:=")
                best = (words[:80], value)
    return best


def parse_claimed_score(text: str) -> float | None:
    """A claimed public score, taken only from a cued number ("scored 0.08", "LB 0.10", "0.12 public")."""
    claim = find_claim(text)
    return claim[1] if claim else None


_LICENCES = (
    (r"apache(?:\s+licen[cs]e)?[\s,]*(?:version\s*|v)?2(?:\.0)?\b", "Apache-2.0"),
    (r"\bMIT\b", "MIT"),
    (r"\bCC[\s-]?BY[\s-]?SA[\s-]?4\.0\b", "CC-BY-SA-4.0"),
    (r"\bCC[\s-]?BY[\s-]?NC[\s-]?4\.0\b", "CC-BY-NC-4.0"),
    (r"\bCC[\s-]?BY[\s-]?4\.0\b", "CC-BY-4.0"),
    (r"\bCC0\b", "CC0-1.0"),
    (r"\bGPL[\s-]?v?3", "GPL-3.0"),
    (r"\bBSD[\s-]3[\s-]Clause\b", "BSD-3-Clause"),
)


def _licence_in(text: str) -> str:
    for pattern, name in _LICENCES:
        if re.search(pattern, text, re.I):
            return name
    return ""


def licence_name(metadata: dict, text: str) -> str:
    """The licence the notebook states, from its metadata or a line of its text that says "licence"; else empty."""
    for key in ("license", "licence", "license_name", "licenseName", "licenses"):
        value = metadata.get(key) if isinstance(metadata, dict) else None
        if isinstance(value, list) and value:
            value = value[0].get("name") if isinstance(value[0], dict) else value[0]
        if isinstance(value, str) and value.strip():
            return _licence_in(value) or value.strip()[:40]
    for line in (text or "").splitlines():
        if re.search(r"licen[cs]", line, re.I):
            name = _licence_in(line)
            if name:
                return name
    return ""


# --- reading a notebook's submission without running it ------------------------------------------------------------

_CANONICAL = {"agent.yaml": "agent.yaml", "eval_config.yaml": "eval_config.yaml",
              "sampling.yaml": "configs/sampling.yaml", "system.md": "prompts/system.md"}


_SUBMISSION_DIRS = ("prompts", "configs", "sub_agents", "skills", "adapters")
_WRITE_HELPER = re.compile(r"write|save|put|dump|emit", re.I)


def _is_submission_path(canonical: str) -> bool:
    return canonical in _CANONICAL.values() or canonical.split("/", 1)[0] in _SUBMISSION_DIRS


def _canonical(path_text: str) -> str:
    parts = PurePosixPath(path_text.replace("\\", "/")).parts
    if not parts:
        return ""
    if "sub_agents" in parts:
        return "/".join(parts[parts.index("sub_agents"):])
    return _CANONICAL.get(parts[-1]) or "/".join(parts[-2:])


def _as_notebook(notebook_json) -> dict:
    if isinstance(notebook_json, (bytes, bytearray)):
        notebook_json = notebook_json.decode("utf-8", errors="replace")
    if isinstance(notebook_json, str):
        notebook_json = json.loads(notebook_json)
    if not isinstance(notebook_json, dict):
        raise ValueError("a notebook is a JSON object")
    return notebook_json


def _source(cell: dict) -> str:
    source = cell.get("source", "")
    return "".join(source) if isinstance(source, list) else str(source or "")


def notebook_text(notebook_json) -> str:
    """Every cell's text and every text output, for claims and licences."""
    parts = []
    for cell in _as_notebook(notebook_json).get("cells", []):
        parts.append(_source(cell))
        for output in cell.get("outputs", []) or []:
            data = output.get("data") or {}
            for value in (output.get("text"), data.get("text/plain"), data.get("text/markdown")):
                if value:
                    parts.append("".join(value) if isinstance(value, list) else str(value))
    return "\n".join(parts)


def _clean_cell(source: str):
    """(python source or None, (path, content) for a %%writefile cell or None). IPython magics become `pass`."""
    lines = source.splitlines()
    first = next((i for i, line in enumerate(lines) if line.strip()), None)
    if first is None:
        return None, None
    head = lines[first].strip()
    if head.startswith("%%writefile"):
        words = [w for w in head.split()[1:] if not w.startswith("-")]
        return None, (words[0], "\n".join(lines[first + 1:]) + "\n") if words else None
    if head.startswith("%%"):
        if head.split()[0] in ("%%bash", "%%sh", "%%script", "%%html", "%%javascript", "%%js", "%%markdown"):
            return None, None
        lines = lines[first + 1:]
    cleaned = []
    for line in lines:
        stripped = line.lstrip()
        cleaned.append(line[: len(line) - len(stripped)] + "pass" if stripped[:1] in ("!", "%") else line)
    return "\n".join(cleaned), None


class _CodeReader:
    """Collects submission files from parsed code: string constants, path variables, FILES dicts, file writes."""

    def __init__(self, trees: list[ast.AST]):
        self.trees = trees
        self.consts: dict[str, str] = {}
        self.paths: dict[str, str] = {}
        self.files: dict[str, str] = {}

    def text(self, node) -> str | None:
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value
        if isinstance(node, ast.Name):
            return self.consts.get(node.id)
        if isinstance(node, ast.JoinedStr):
            out = []
            for part in node.values:
                if isinstance(part, ast.Constant):
                    out.append(str(part.value))
                elif isinstance(part, ast.FormattedValue):
                    inner = self.text(part.value)
                    out.append(inner if inner is not None else "{" + ast.unparse(part.value) + "}")
            return "".join(out)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            left, right = self.text(node.left), self.text(node.right)
            return left + right if left is not None and right is not None else None
        if isinstance(node, ast.Subscript):   # files['agent.yaml'], once that file has been read (#188)
            key = self.text(node.slice)
            return self.files.get(_canonical(key)) if key is not None else None
        if isinstance(node, ast.Call):
            func = node.func
            name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
            if name == "chr" and len(node.args) == 1 and isinstance(node.args[0], ast.Constant) \
                    and isinstance(node.args[0].value, int) and 0 <= node.args[0].value < 0x110000:
                return chr(node.args[0].value)
            if name == "replace" and isinstance(func, ast.Attribute) and len(node.args) in (2, 3):
                inner, old, new = self.text(func.value), self.text(node.args[0]), self.text(node.args[1])
                count = node.args[2].value if len(node.args) == 3 and isinstance(node.args[2], ast.Constant) else -1
                if None in (inner, old, new) or not isinstance(count, int):
                    return None
                return inner.replace(old, new, count)
            if name in ("strip", "lstrip", "rstrip") and isinstance(func, ast.Attribute) and not node.args:
                inner = self.text(func.value)
                return getattr(inner, name)() if inner is not None else None
            if name == "dedent" and len(node.args) == 1:
                inner = self.text(node.args[0])
                return textwrap.dedent(inner) if inner is not None else None
        return None

    def path(self, node) -> str | None:
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value
        if isinstance(node, ast.Name):
            return self.paths.get(node.id, self.consts.get(node.id))
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            left, right = self.path(node.left), self.path(node.right)
            if right is None:
                return None
            return f"{left}/{right}" if left else right
        if isinstance(node, ast.Call):
            func = node.func
            name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
            if name in ("Path", "PurePath", "PosixPath") and len(node.args) == 1:
                return self.path(node.args[0])
            if name in ("joinpath", "join"):
                base = [self.path(func.value)] if name == "joinpath" and isinstance(func, ast.Attribute) else []
                parts = [self.path(a) for a in node.args]
                if any(p is None for p in parts):
                    return None
                return "/".join(p for p in [*base, *parts] if p)
        return None

    def _files_dict(self, node) -> dict[str, str] | None:
        found = None
        if isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "loads" and len(node.args) == 1:
            raw = self.text(node.args[0])
            if raw is not None:
                try:
                    found = json.loads(raw)
                except ValueError:
                    return None
        elif isinstance(node, ast.Dict):
            found = {}
            for key, value in zip(node.keys, node.values):
                key_text, value_text = self.text(key) if key is not None else None, self.text(value)
                if key_text is None or value_text is None:
                    return None
                found[key_text] = value_text
        if not isinstance(found, dict) or not all(isinstance(v, str) for v in found.values()):
            return None
        if not any(_canonical(str(k)) in _CANONICAL.values() for k in found):
            return None
        return {_canonical(str(k)): v for k, v in found.items()}

    def _assignments(self):
        for tree in self.trees:
            for node in ast.walk(tree):
                if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                    yield node.targets[0].id, node.value
                elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value:
                    yield node.target.id, node.value

    def read(self) -> dict[str, str]:
        for _ in range(2):  # a second pass resolves constants built from other constants
            for name, value in self._assignments():
                text = self.text(value)
                if text is not None:
                    self.consts[name] = text
                elif isinstance(value, (ast.Call, ast.BinOp)):
                    path = self.path(value)
                    if path is not None:
                        self.paths[name] = path
        for tree in self.trees:
            for node in ast.walk(tree):
                if isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None:
                    target = node.targets[0] if isinstance(node, ast.Assign) and len(node.targets) == 1 else (
                        node.target if isinstance(node, ast.AnnAssign) else None)
                    if isinstance(target, ast.Subscript):   # files['agent.yaml'] = '...' (#188)
                        key = self.text(target.slice)
                        content = self.text(node.value)
                        if key is not None and content is not None and _is_submission_path(_canonical(key)):
                            self.files[_canonical(key)] = content
                        continue
                    files = self._files_dict(node.value)
                    if files:
                        self.files.update(files)
                elif isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "write_text":
                    path = self.path(node.func.value)
                    arg = node.args[0] if node.args else next((k.value for k in node.keywords if k.arg == "data"),
                                                              None)
                    content = self.text(arg) if arg is not None else None
                    if path and content is not None:
                        self.files[_canonical(path)] = content
                elif isinstance(node, ast.With):
                    self._with_write(node)
                elif isinstance(node, ast.Call) and len(node.args) >= 2:   # write("agent.yaml", "...") (#188)
                    func = node.func
                    name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
                    path = self.path(node.args[0]) if _WRITE_HELPER.search(name or "") else None
                    if path and _is_submission_path(_canonical(path)):
                        content = self.text(node.args[1])
                        if content is not None:
                            self.files[_canonical(path)] = content
        return self.files

    def _with_write(self, node: ast.With) -> None:
        """`with open(path, "w") as f: f.write(text)`."""
        for item in node.items:
            call, handle = item.context_expr, item.optional_vars
            if not (isinstance(call, ast.Call) and getattr(call.func, "id", "") == "open" and call.args
                    and isinstance(handle, ast.Name)):
                continue
            mode = self.text(call.args[1]) if len(call.args) > 1 else next(
                (self.text(k.value) for k in call.keywords if k.arg == "mode"), "r")
            path = self.path(call.args[0])
            if not path or "w" not in (mode or ""):
                continue
            chunks = []
            for inner in ast.walk(ast.Module(body=node.body, type_ignores=[])):
                if (isinstance(inner, ast.Call) and getattr(inner.func, "attr", "") == "write"
                        and getattr(inner.func.value, "id", "") == handle.id and inner.args):
                    chunk = self.text(inner.args[0])
                    if chunk is None:
                        chunks = None
                        break
                    chunks.append(chunk)
            if chunks:
                self.files[_canonical(path)] = "".join(chunks)


def extract_files(notebook_json) -> dict[str, str]:
    """The submission files a notebook writes, keyed by path (`agent.yaml`, `configs/sampling.yaml`, ...).

    Reads an embedded `FILES = json.loads('...')` dict, `(DIR / 'configs' / 'sampling.yaml').write_text(...)` calls,
    `with open(...) as f: f.write(...)` blocks, `files['agent.yaml'] = '...'` assignments (and a later `.replace`),
    `write('agent.yaml', '...')` helpers (#188) and `%%writefile` cells, from the code cells' syntax trees. Never
    executes a cell.
    """
    trees, files = [], {}
    for cell in _as_notebook(notebook_json).get("cells", []):
        if cell.get("cell_type") != "code":
            continue
        code, written = _clean_cell(_source(cell))
        if written:
            files[_canonical(written[0])] = written[1]
        if code is None:
            continue
        try:
            trees.append(ast.parse(code))
        except (SyntaxError, ValueError, RecursionError, MemoryError):
            continue
    files.update(_CodeReader(trees).read())
    return files


class _YamlLoader(yaml.SafeLoader):
    """The safe loader, reading a tag such as `!include prompts/system.md` as the plain text "!include ..."."""


def _tagged(loader, suffix, node):
    return f"!{suffix} {loader.construct_scalar(node)}" if isinstance(node, yaml.ScalarNode) else None


# Own tables: only YAML's standard tags, so a tag that other code adds to yaml.SafeLoader can't change the reading.
_YamlLoader.yaml_constructors = {tag: build for tag, build in yaml.SafeLoader.yaml_constructors.items()
                                 if tag is None or tag.startswith("tag:yaml.org,2002:")}
_YamlLoader.yaml_multi_constructors = {"!": _tagged}


def _yaml(text: str | None) -> dict:
    if not text:
        return {}
    try:
        data = yaml.load(text, Loader=_YamlLoader)  # noqa: S506 - a SafeLoader subclass
    except yaml.YAMLError:
        return {}
    return data if isinstance(data, dict) else {}


def model_code(model_name) -> str:
    text = str(model_name or "").lower()
    return next((code for code in MODEL_CODES if code in text), "unknown")


def _included(files: dict[str, str], value) -> str | None:
    """The file an `!include path` value names, else None."""
    if isinstance(value, str) and value.startswith("!include "):
        path = value.split(None, 1)[1].strip()
        return files.get(path, files.get(_canonical(path)))
    return None


def extract_settings(notebook_json) -> dict:
    """The submission's settings: model, budgets, thinking, temperature and the prompt's sha256.

    Unknown values are `unknown` (model) or None/"" (the rest), with the reason in `extract_reason_text`.
    """
    settings = {"model_code": "unknown", "max_tool_calls_count": None, "max_time_minutes": None,
                "thinking_budget_count": None, "temperature_ratio": None, "prompt_sha256": "",
                "extract_reason_text": ""}
    try:
        files = extract_files(notebook_json)
    except (ValueError, TypeError) as error:
        settings["extract_reason_text"] = f"notebook is not readable JSON: {error}"[:200]
        return settings
    reasons = []
    agent = _yaml(files.get("agent.yaml"))
    if "agent.yaml" not in files:
        reasons.append("no agent.yaml found in the code cells")
    else:
        model = agent.get("model")
        if not isinstance(model, str):
            match = re.search(r"^model:\s*[\"']?([^\s\"'#]+)", files["agent.yaml"], re.M)
            model = match.group(1) if match else None
        settings["model_code"] = model_code(model)
        if settings["model_code"] == "unknown":
            reasons.append(f"agent.yaml model {model!r} is not e4b, e2b or 31b" if model else "agent.yaml has no model")

    evaluation = _yaml(files.get("eval_config.yaml"))
    if isinstance(evaluation.get("evaluation"), dict):
        evaluation = evaluation["evaluation"]
    settings["max_tool_calls_count"] = _num(evaluation.get("max_tool_calls"))
    settings["max_time_minutes"] = _num(evaluation.get("max_time_minutes"))

    sampling_value = agent.get("generate_content_config")
    sampling = _yaml(files.get("configs/sampling.yaml") or _included(files, sampling_value))
    if not sampling and isinstance(sampling_value, dict):
        sampling = sampling_value
    settings["temperature_ratio"] = _num(sampling.get("temperature"))
    thinking = sampling.get("thinking_config")
    settings["thinking_budget_count"] = _num(thinking.get("thinking_budget")) if isinstance(thinking, dict) else None

    instruction = agent.get("instruction")
    prompt = _included(files, instruction)
    if prompt is None and isinstance(instruction, str) and instruction and not instruction.startswith("!"):
        prompt = instruction
    if prompt is None:
        prompt = files.get("prompts/system.md")
    if prompt is not None:
        settings["prompt_sha256"] = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
    elif "agent.yaml" in files:
        reasons.append("no system prompt found")
    settings["extract_reason_text"] = "; ".join(reasons)
    return settings


# --- flags ---------------------------------------------------------------------------------------------------------

def _config_key(row: dict) -> tuple:
    return tuple(
        str(row.get(name, "") or "").strip() if name in ("model_code", "prompt_sha256")
        else _fmt(_num(row.get(name)))
        for name in CONFIG_FIELDS
    )


def _is_unread(row: dict) -> bool:
    return str(row.get("model_code", "") or "unknown") == "unknown" and not row.get("prompt_sha256")


BOARD_OF_MODEL = {"e4b": "small", "e2b": "small", "31b": "main"}


def board_tops(line_rows: list[dict], recorded_rows: list[dict]) -> dict[str, float]:
    """Each board's top score: from this scan's readings, else the last recorded reading of that board."""
    tops: dict[str, float] = {}
    for rows in (line_rows, sorted(recorded_rows, key=lambda r: r.get("read_at_ts") or "", reverse=True)):
        for row in rows:
            code, top = row.get("board_code"), _num(row.get("top_score_ratio"))
            if code and top is not None and code not in tops:
                tops[code] = float(top)
    return tops


def _apply_claim(row: dict, claim, best: dict[str, float], tops: dict[str, float]) -> None:
    """Set `claimed_score_ratio` and `is_above_our_best` from a claim, clearing one above its board's top."""
    code = row.get("model_code")
    board = BOARD_OF_MODEL.get(code)
    ceiling = tops.get(board) if board else (max(tops.values()) if tops else None)
    if claim is not None and ceiling is not None and claim > ceiling + 1e-9:
        claim = None
    current = _num(row.get("claimed_score_ratio"))
    if claim is None:
        row["claimed_score_ratio"] = ""
    elif current is None or abs(current - claim) > 1e-9:
        row["claimed_score_ratio"] = _fmt(claim)
    if claim is None:
        row["is_above_our_best"] = "false"
    elif code in best:
        row["is_above_our_best"] = _fmt(claim > best[code])
    elif claim > max(best.values()):
        row["is_above_our_best"] = "true"
    elif claim <= min(best.values()):
        row["is_above_our_best"] = "false"
    else:
        row["is_above_our_best"] = ""


def set_flags(new_rows: list[dict], known_rows: list[dict], our_best: dict,
              board_tops: dict | None = None) -> list[dict]:
    """Copies of `new_rows` with `is_new_config` and `is_above_our_best` set ("true", "false", or "" if unknown).

    New: no known row, nor an earlier row of `new_rows`, has the same model, budgets, thinking, temperature and
    prompt. Above: the claimed score is above `our_best[model]`; for an unknown model, above every model's best is
    true, at or below every model's best is false, and between them unknown.

    A claim above its board's top (the small board for E4B and E2B, the main board for 31B, both for an unknown model)
    cannot be that entry's own public score, since the board would show it: its ratio is cleared, its words kept
    (#188).
    """
    seen = {_config_key(r) for r in known_rows if not _is_unread(r)}
    best = {k: float(v) for k, v in our_best.items()}
    tops = board_tops or {}
    out = []
    for source in new_rows:
        row = dict(source)
        if _is_unread(row):
            row["is_new_config"] = ""
        else:
            key = _config_key(row)
            row["is_new_config"] = "false" if key in seen else "true"
            seen.add(key)
        _apply_claim(row, _num(row.get("claimed_score_ratio")), best, tops)
        out.append(row)
    return out


# --- boards --------------------------------------------------------------------------------------------------------

def _score(row) -> float:
    return float(row["score_ratio"]) if isinstance(row, dict) else float(row)


def line_10pct(rows) -> float:
    """The score at rank ceil(teams / 10) when the rows are sorted by score, highest first.

    Rows are numbers or dicts with `score_ratio`.
    """
    scores = sorted((_score(r) for r in rows), reverse=True)
    if not scores:
        raise ValueError("a board with no scored teams has no top-10% line")
    return scores[math.ceil(len(scores) / 10) - 1]


def board_rows(csv_text: str) -> list[dict]:
    """A board CSV as rows of `rank_num`, `team_name`, `score_ratio`, finding the columns by header name."""
    reader = csv.DictReader(io.StringIO(csv_text.lstrip("﻿")))
    headers = {(h or "").strip().lower(): h for h in reader.fieldnames or []}
    score_col = next((headers[h] for h in ("publicscore", "score", "public_score") if h in headers), None)
    team_col = next((headers[h] for h in ("teamname", "team_name", "team") if h in headers), None)
    rank_col = headers.get("rank")
    if not score_col or not team_col:
        raise ScoutError(f"board columns not found (score and team) in {reader.fieldnames}")
    rows = []
    for raw in reader:
        score = _num(raw.get(score_col))
        if score is None:
            continue
        rows.append({"rank_num": _num(raw.get(rank_col)) if rank_col else None,
                     "team_name": (raw.get(team_col) or "").strip(), "score_ratio": float(score)})
    return rows


def board_line(board_code: str, read_at_ts: str, rows: list[dict], our_team: str) -> dict:
    """One `leaderboard_line.csv` row from a board's rows."""
    if not rows:
        raise ScoutError(f"the {board_code} board has no scored teams")
    scores = [r["score_ratio"] for r in rows]
    top = max(scores)
    ours = next((r for r in rows if r["team_name"].casefold() == our_team.casefold()), None)
    our_rank = None
    if ours:
        our_rank = ours["rank_num"] or 1 + sum(1 for s in scores if s > ours["score_ratio"])
    return {
        "board_code": board_code,
        "read_at_ts": read_at_ts,
        "top_score_ratio": _fmt(top),
        "top_team_count": _fmt(sum(1 for s in scores if s == top)),
        "line_10pct_score_ratio": _fmt(line_10pct(scores)),
        "our_score_ratio": _fmt(ours["score_ratio"]) if ours else "",
        "our_rank_num": _fmt(our_rank),
        "team_count": _fmt(len(rows)),
    }


def _files_in(folder: Path, suffix: str) -> list[Path]:
    return sorted(p for p in folder.rglob(f"*{suffix}") if p.is_file() and not p.is_symlink())


def read_small_board(client, settings: dict, now: datetime) -> dict:
    with tempfile.TemporaryDirectory(prefix="untrusted_smlb_") as tmp:
        folder = Path(tmp)
        client.small_board(settings["small_board_notebook_ref"], folder)
        csvs = [p for p in _files_in(folder, ".csv") if p.name == "leaderboard.csv"] or _files_in(folder, ".csv")
        if not csvs:
            raise ScoutError("the small-model board notebook's output has no CSV")
        text = csvs[0].read_text(encoding="utf-8-sig")
        stamp = None
        for log in _files_in(folder, ".log"):
            match = re.search(r"Last Updated:\s*(\d{4}-\d{2}-\d{2})[ T](\d{2}:\d{2}(?::\d{2})?)\s*UTC",
                              log.read_text(encoding="utf-8", errors="replace"))
            if match:
                stamp = _parse_ts(f"{match.group(1)}T{match.group(2)}")
                break
    return board_line("small", _iso(stamp or now), board_rows(text), settings["our_team_name"])


def read_main_board(client, settings: dict, now: datetime) -> dict:
    with tempfile.TemporaryDirectory(prefix="untrusted_main_") as tmp:
        folder = Path(tmp)
        client.main_board(settings["competition_slug"], folder)
        text, name = None, ""
        for archive in _files_in(folder, ".zip"):
            with zipfile.ZipFile(archive) as zf:  # read in memory; nothing is extracted to disk
                member = next((i for i in zf.infolist() if i.filename.endswith(".csv")), None)
                if member and member.file_size <= MAX_BOARD_BYTES:
                    text, name = zf.read(member).decode("utf-8-sig"), member.filename
                    break
        if text is None:
            csvs = _files_in(folder, ".csv")
            text, name = (csvs[0].read_text(encoding="utf-8-sig"), csvs[0].name) if csvs else (None, "")
        if text is None:
            raise ScoutError("the main board download has no CSV")
    # The download names the time it was made (...-publicleaderboard-2026-11-26T23:08:15.csv, UTC). Not the newest
    # LastSubmissionDate: an entry is scored up to a day after it is submitted, so that date can stand still while
    # the board changes.
    match = re.search(r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})", name)
    stamp = _parse_ts(match.group(1)) if match else None
    return board_line("main", _iso(stamp or now), board_rows(text), settings["our_team_name"])


# --- notebooks -----------------------------------------------------------------------------------------------------

def parse_kernel_list(text: str) -> list[dict]:
    """The CLI's `kernels list --csv` output as rows (ref, title, author, lastRunTime, totalVotes)."""
    lines = (text or "").splitlines()
    start = next((i for i, line in enumerate(lines) if line.startswith("ref,")), None)
    if start is None:
        return []
    return [r for r in csv.DictReader(lines[start:]) if (r.get("ref") or "").strip()]


def list_new_notebooks(client, settings: dict, since: datetime, known_rows: list[dict], log=print) -> list[dict]:
    """Listed notebooks run at or after `since` whose run isn't recorded yet, newest first."""
    recorded = {(r.get("notebook_ref"), r.get("last_run_ts")) for r in known_rows}
    page_size, found = settings["kernel_list_page_size"], []
    for page in range(1, settings["max_list_pages"] + 1):
        items = parse_kernel_list(client.list_notebooks(settings["competition_slug"], page, page_size))
        reached_since = False
        for item in items:
            ran = _parse_ts(item.get("lastRunTime"))
            if ran is None:
                continue
            if ran < since:
                reached_since = True
                break
            if (item["ref"], _iso(ran)) not in recorded and item["ref"] not in {f["ref"] for f in found}:
                found.append({**item, "last_run_ts": _iso(ran), "version_key": ran.strftime("%Y%m%d%H%M%S")})
        if reached_since or len(items) < page_size:
            break
    else:
        log(f"notebooks: stopped after max_list_pages={settings['max_list_pages']} pages before reaching {_iso(since)}")
    return found


def _metadata_version(metadata: dict) -> str:
    for key in ("version_number", "versionNumber", "current_version_number", "currentVersionNumber", "version"):
        value = _num(metadata.get(key)) if isinstance(metadata, dict) else None
        if isinstance(value, int) and value > 0:
            return str(value)
    return ""


def read_pulled(folder: Path) -> tuple[dict | None, dict, str]:
    """(notebook, metadata, reason) from a pulled notebook's folder. Reads files only."""
    metadata = {}
    meta_path = folder / "kernel-metadata.json"
    if meta_path.is_file():
        try:
            metadata = json.loads(meta_path.read_text(encoding="utf-8"))
        except ValueError:
            metadata = {}
    named = Path(str(metadata.get("code_file") or "")).name if isinstance(metadata, dict) else ""
    candidates = [folder / named] if named else []
    candidates += _files_in(folder, ".ipynb") + _files_in(folder, ".py")
    code = next((p for p in candidates if p.is_file() and not p.is_symlink()), None)
    if code is None:
        return None, metadata, "the pull has no notebook or Python script"
    if code.stat().st_size > MAX_NOTEBOOK_BYTES:
        return None, metadata, f"{code.name} is larger than {MAX_NOTEBOOK_BYTES // (1024 * 1024)} MiB"
    text = code.read_text(encoding="utf-8", errors="replace")
    if code.suffix == ".py":
        return {"cells": [{"cell_type": "code", "source": text}]}, metadata, ""
    if code.suffix != ".ipynb":
        return None, metadata, f"{code.name} is not a notebook or a Python script"
    try:
        return _as_notebook(text), metadata, ""
    except ValueError as error:
        return None, metadata, f"{code.name} is not readable JSON: {error}"[:200]


def scout_notebook(client, item: dict, read_at_ts: str) -> dict:
    """One `scouted_notebooks.csv` row for a listed notebook, without its flags."""
    ref = item["ref"]
    row = {name: "" for name in NOTEBOOK_COLUMNS}
    row.update(notebook_ref=ref, version_num=item["version_key"], last_run_ts=item["last_run_ts"],
               model_code="unknown", read_at_ts=read_at_ts)
    title = item.get("title") or ""
    with tempfile.TemporaryDirectory(prefix=f"untrusted_nb_{_slug(ref)}_") as tmp:
        try:
            client.pull_notebook(ref, Path(tmp))
        except ScoutError as error:
            row["extract_reason_text"] = f"pull failed: {error}"[:300]
            notebook, metadata, reason = None, {}, row["extract_reason_text"]
        else:
            notebook, metadata, reason = read_pulled(Path(tmp))
    row["version_num"] = _metadata_version(metadata) or row["version_num"]
    text = title
    if notebook is None:
        row["extract_reason_text"] = reason
    else:
        settings = extract_settings(notebook)
        for name, value in settings.items():
            row[name] = _fmt(value)
        text = title + "\n" + notebook_text(notebook)
    claim = find_claim(text)
    if claim:
        row["claimed_score_text"], row["claimed_score_ratio"] = claim[0], _fmt(claim[1])
    row["licence_name"] = licence_name(metadata, text)
    return row


# --- writing -------------------------------------------------------------------------------------------------------

def merge_rows(path: Path, rows: list[dict], columns: list[str], key: tuple, sort_key, dry_run: bool) -> list[dict]:
    """Add the rows whose key isn't in the file; rewrite it whole and sorted. Returns the rows added."""
    existing = _read_csv(path)
    keys = {tuple(r.get(k, "") for k in key) for r in existing}
    added = []
    for row in rows:
        row_key = tuple(row.get(k, "") for k in key)
        if row_key not in keys:
            keys.add(row_key)
            added.append(row)
    if dry_run or not added:
        return added
    header = list(columns)
    if existing:
        header += [c for c in existing[0] if c not in header]
    everything = sorted(existing + added, key=sort_key)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    with open(temporary, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=header, lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        for row in everything:
            writer.writerow({c: row.get(c, "") for c in header})
    os.replace(temporary, path)
    return added


# --- the scan ------------------------------------------------------------------------------------------------------

def changed_readings(line_rows: list[dict], known_lines: list[dict]) -> list[dict]:
    """The readings whose values differ from their board's latest stored reading (an unchanged board adds nothing)."""
    latest = {}
    for row in sorted(known_lines, key=lambda r: r.get("read_at_ts", "")):
        latest[row.get("board_code")] = row
    values = [c for c in LINE_COLUMNS if c not in LINE_KEY]
    return [row for row in line_rows
            if row["board_code"] not in latest
            or any(str(latest[row["board_code"]].get(c, "")) != row[c] for c in values)]


def _board_text(row: dict) -> str:
    ours = (f"us {row['our_score_ratio']} at rank {row['our_rank_num']}" if row["our_score_ratio"]
            else "us not on it")
    return (f"{row['board_code']} board ({row['read_at_ts']}): top {row['top_score_ratio']} "
            f"({row['top_team_count']} teams), top-10% line {row['line_10pct_score_ratio']}, {ours}, "
            f"{row['team_count']} teams")


def scan(client, settings: dict, line_path: Path | None = None, notebooks_path: Path | None = None,
         now: datetime | None = None, since: str | None = None, dry_run: bool = False, log=print) -> dict:
    """One pass over both boards and the new notebooks. Returns what it read, added and flagged."""
    line_path = Path(line_path) if line_path else LINE_PATH
    notebooks_path = Path(notebooks_path) if notebooks_path else NOTEBOOKS_PATH
    now = now or datetime.now(timezone.utc)
    read_at_ts = _iso(now)
    errors = []
    client.check()

    line_rows = []
    for name, reader in (("small", read_small_board), ("main", read_main_board)):
        try:
            line_rows.append(reader(client, settings, now))
        except ScoutError as error:
            errors.append(f"{name} board: {error}")
            log(f"{name} board: failed: {error}")

    known = _read_csv(notebooks_path)
    since_dt = _parse_ts(since) if since else None
    if since_dt is None:
        recorded = [t for t in (_parse_ts(r.get("last_run_ts")) for r in known) if t]
        since_dt = max(recorded) if recorded else now - timedelta(days=settings["first_scan_days"])
    try:
        listed = list_new_notebooks(client, settings, since_dt, known, log=log)
    except ScoutError as error:
        errors.append(f"notebook list: {error}")
        log(f"notebook list: failed: {error}")
        listed = []
    rows = [scout_notebook(client, item, read_at_ts)
            for item in sorted(listed, key=lambda i: (i["last_run_ts"], i["ref"]))]
    rows = set_flags(rows, known, settings["our_best_ratio"], board_tops=board_tops(line_rows, _read_csv(line_path)))

    new_lines = merge_rows(line_path, changed_readings(line_rows, _read_csv(line_path)), LINE_COLUMNS, LINE_KEY,
                           lambda r: (r.get("read_at_ts", ""), r.get("board_code", "")), dry_run)
    new_rows = merge_rows(notebooks_path, rows, NOTEBOOK_COLUMNS, NOTEBOOK_KEY,
                          lambda r: (r.get("last_run_ts", ""), r.get("notebook_ref", ""), r.get("version_num", "")),
                          dry_run)
    flagged = [r for r in new_rows if r["is_above_our_best"] == "true"]

    for row in line_rows:
        log(_board_text(row))
    unread = sum(1 for r in new_rows if r["model_code"] == "unknown")
    log(f"notebooks: {len(listed)} run since {_iso(since_dt)} and not yet recorded; {len(new_rows)} new rows "
        f"({sum(1 for r in new_rows if r['is_new_config'] == 'true')} new configs, {unread} unreadable)")
    for row in flagged:
        log(f"  above our best: {row['notebook_ref']} ({row['model_code']}, claims {row['claimed_score_text']!r})")
    written = "dry run: nothing written" if dry_run else (
        f"{line_path.name} +{len(new_lines)}, {notebooks_path.name} +{len(new_rows)}")
    log(written)
    return {"line_rows": line_rows, "new_line_rows": new_lines, "new_notebook_rows": new_rows,
            "flagged_rows": flagged, "errors": errors}


def reflag(settings: dict, notebooks_path=None, line_path=None, dry_run: bool = False, log=print) -> list[str]:
    """Re-apply the claim checks to every stored row, with no download (#188): the claim is re-read from its recorded
    words, then checked against the latest board tops and our best. Run it after either changes. Touches only
    `claimed_score_ratio` and `is_above_our_best`. Returns the refs whose row changed."""
    notebooks_path = Path(notebooks_path) if notebooks_path else NOTEBOOKS_PATH
    line_path = Path(line_path) if line_path else LINE_PATH
    rows = _read_csv(notebooks_path)
    tops = board_tops([], _read_csv(line_path))
    best = {k: float(v) for k, v in settings["our_best_ratio"].items()}
    changed = []
    for row in rows:
        before = (row.get("claimed_score_ratio", ""), row.get("is_above_our_best", ""))
        _apply_claim(row, parse_claimed_score(row.get("claimed_score_text") or ""), best, tops)
        if (row["claimed_score_ratio"], row["is_above_our_best"]) != before:
            changed.append(row["notebook_ref"])
            log(f"reflag: {row['notebook_ref']} claim {before[0] or '-'} -> {row['claimed_score_ratio'] or '-'}, "
                f"above our best {before[1] or '-'} -> {row['is_above_our_best'] or '-'}")
    if changed and not dry_run:
        with notebooks_path.open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=NOTEBOOK_COLUMNS, lineterminator="\n")
            writer.writeheader()
            writer.writerows([{c: r.get(c, "") for c in NOTEBOOK_COLUMNS} for r in rows])
    return changed


# --- promotion (US3, #181) -------------------------------------------------------------------------------------------
STEERING_PATH = ROOT / "analysis" / "steering.csv"
LEADS_PATH = ROOT / "analysis" / "scout_leads.csv"
STEERING_COLUMNS = ["direction_id", "direction_text", "rounds_left_count", "idea_id", "created_at_ts"]
LEAD_COLUMNS = ["lead_id", "notebook_ref", "source_url", "model_code", "claimed_score_ratio", "is_compiled",
                "settings_text", "promoted_at_ts", "lead_state_code"]


def _settings_text(row: dict) -> str:
    parts = []
    if row.get("max_tool_calls_count"):
        parts.append(f"{row['max_tool_calls_count']} calls")
    if row.get("max_time_minutes"):
        parts.append(f"{row['max_time_minutes']} minutes")
    if row.get("thinking_budget_count"):
        parts.append(f"thinking {row['thinking_budget_count']}")
    if row.get("temperature_ratio"):
        parts.append(f"temperature {row['temperature_ratio']}")
    return ", ".join(parts) or "settings not read"


def lead_slug(ref: str) -> str:
    """owner/name -> owner-name, the same slug analysis/idea_package.py gives agents/public/<slug>."""
    return re.sub(r"[^a-z0-9-]+", "-", ref.lower().replace("/", "-")).strip("-")


def _is_lead(row: dict) -> bool:
    return row.get("is_above_our_best") == "true" or (row.get("is_new_config") == "true"
                                                      and row.get("is_compiled") == "true")


def promote(notebooks_path=None, steering_path=None, leads_path=None, now=None, dry_run: bool = False,
            log=print) -> list[dict]:
    """Scouted rows that claim more than our best, or are a new config whose package compiled, become leads.

    Each lead gets one row in scout_leads.csv and one proposed direction in steering.csv (rounds_left_count 0), so
    it never becomes ResearchForge's next round on its own: the owner, or a session on the owner's word, sets the
    rounds to start it (#181). A second run adds nothing. Returns the leads added."""
    notebooks_path = Path(notebooks_path) if notebooks_path else NOTEBOOKS_PATH
    steering_path = Path(steering_path) if steering_path else STEERING_PATH
    leads_path = Path(leads_path) if leads_path else LEADS_PATH
    stamp = now if isinstance(now, str) else _iso(now or datetime.now(timezone.utc))
    lead_rows = _read_csv(leads_path)
    known_leads = {r["lead_id"] for r in lead_rows}
    steering = _read_csv(steering_path)
    known_directions = {r.get("direction_id") for r in steering}
    newest = {}
    for row in _read_csv(notebooks_path):
        ref = row["notebook_ref"]
        if ref not in newest or (row.get("version_num", ""), row.get("read_at_ts", "")) > (
                newest[ref].get("version_num", ""), newest[ref].get("read_at_ts", "")):
            newest[ref] = row
    # A proposed lead follows its row: its claim is updated, and it is withdrawn once it no longer qualifies (#188).
    synced = False
    for lead in lead_rows:
        row = newest.get(lead.get("notebook_ref"))
        if row is None or lead.get("lead_state_code") != "proposed":
            continue
        claim = row.get("claimed_score_ratio", "")
        state = "proposed" if _is_lead(row) else "withdrawn"
        if (lead.get("claimed_score_ratio", ""), lead["lead_state_code"]) != (claim, state):
            log(f"lead {lead['lead_id']}: claim {lead.get('claimed_score_ratio') or '-'} -> {claim or '-'}, {state}")
            lead["claimed_score_ratio"], lead["lead_state_code"] = claim, state
            synced = True
    if synced and not dry_run:
        with leads_path.open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=LEAD_COLUMNS, lineterminator="\n")
            writer.writeheader()
            writer.writerows([{c: r.get(c, "") for c in LEAD_COLUMNS} for r in lead_rows])
    latest = {ref: row for ref, row in newest.items() if _is_lead(row)}
    added = []
    for ref in sorted(latest):
        row = latest[ref]
        lead_id = f"scout-{lead_slug(ref)}"
        if lead_id in known_leads:
            continue
        added.append({"lead_id": lead_id, "notebook_ref": ref, "source_url": f"https://www.kaggle.com/code/{ref}",
                      "model_code": row.get("model_code", ""), "claimed_score_ratio": row.get("claimed_score_ratio", ""),
                      "is_compiled": row.get("is_compiled", ""), "settings_text": _settings_text(row),
                      "promoted_at_ts": stamp, "lead_state_code": "proposed"})
    for lead in added:
        claim = f"claims {float(lead['claimed_score_ratio']):.2f}" if lead["claimed_score_ratio"] else "no claim"
        log(f"lead: {lead['notebook_ref']} ({lead['model_code']}, {claim}; {lead['settings_text']})")
    if dry_run or not added:
        return added
    merge_rows(leads_path, added, LEAD_COLUMNS, ("lead_id",), lambda r: (r.get("promoted_at_ts", ""), r["lead_id"]),
               False)
    new_directions = [
        {"direction_id": lead["lead_id"],
         "direction_text": (f"Proposed by the scout: {lead['notebook_ref']} ({lead['model_code']}; "
                            f"{lead['settings_text']}). Package it with analysis/idea_package.py and propose it for a "
                            "slot; set rounds to 1 to start a round"),
         "rounds_left_count": "0", "idea_id": lead["lead_id"], "created_at_ts": stamp}
        for lead in added if lead["lead_id"] not in known_directions]
    if new_directions:
        columns = list(steering[0].keys()) if steering else STEERING_COLUMNS
        with steering_path.open("a", newline="") as handle:
            csv.DictWriter(handle, fieldnames=columns, lineterminator="\n").writerows(
                [{c: d.get(c, "") for c in columns} for d in new_directions])
    return added


def main(argv: list[str] | None = None, client=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    scan_parser = commands.add_parser("scan", help="read both boards and the new public notebooks")
    scan_parser.add_argument("--dry-run", action="store_true", help="read everything, write nothing")
    scan_parser.add_argument("--since", metavar="ISO_TS",
                             help="list notebooks run at or after this time (default: the newest run already "
                                  "recorded, else first_scan_days ago)")
    promote_parser = commands.add_parser("promote", help="turn scouted leads into proposed directions (#181)")
    promote_parser.add_argument("--dry-run", action="store_true", help="list the leads, write nothing")
    reflag_parser = commands.add_parser("reflag", help="re-apply the claim checks to stored rows, no download (#188)")
    reflag_parser.add_argument("--dry-run", action="store_true", help="list the changes, write nothing")
    args = parser.parse_args(argv)
    if args.command == "promote":
        promote(dry_run=args.dry_run)
        return 0
    if args.command == "reflag":
        reflag(load_settings(SETTINGS_PATH), dry_run=args.dry_run)
        return 0

    settings = load_settings(SETTINGS_PATH)
    require_token()
    if args.since and _parse_ts(args.since) is None:
        raise SystemExit(f"--since {args.since!r} is not an ISO time such as 2026-11-26T00:00:00Z")
    client = client or KaggleCli(settings["competition_slug"])
    try:
        summary = scan(client, settings, since=args.since, dry_run=args.dry_run)
    except ScoutError as error:
        raise SystemExit(f"scan stopped: {error}")
    return 1 if summary["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
