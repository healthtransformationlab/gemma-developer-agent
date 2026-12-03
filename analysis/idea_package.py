"""Turn a scouted public notebook into a submission package and check it on CPU (spec 001, US2, #180).

    python analysis/idea_package.py <notebook_ref> [--notebook-dir DIR]

<notebook_ref> is owner/slug. DIR holds the pulled notebook (`kaggle kernels pull <ref> -p DIR -m`): its .ipynb and
kernel-metadata.json. It defaults to untrusted_nb_<owner>_<slug> in the current folder.

The notebook's code cells are read as text and never run. Two ways of writing a submission are read:
- an embedded FILES JSON dict: FILES = json.loads('{"agent.yaml": ...}'), as kawh1111/g4-e4b-v3b does;
- write_text calls on a path built from string parts: (AGENT_DIR / 'configs' / 'sampling.yaml').write_text('''...'''),
  as robinamirbahar/gemma-4-e4b-loop-breaker-developer-agent does.
Any other notebook stops with the reason. A file outside the package, or with an extension the competition refuses,
is refused.

It writes agents/public/<slug>/package/ (the files, unchanged), build.py (a deterministic zip, as
agents/e4b_pub/build.py) and SOURCE.md (where the files came from). The CPU check builds the zip twice, which must be
byte-identical, allows only the competition's file extensions, and runs the competition's own compiler
(adk_submission.compiler.compile_submission); the compile step is skipped, saying so, where adk_submission isn't
installed. The result goes to is_compiled in analysis/scouted_notebooks.csv when that file exists.

The live test of a public config is a leaderboard draw, which only the owner approves: the command prints the slot
proposal and submits nothing. It starts no GPU run.
"""
from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import importlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
PUBLIC_DIR = ROOT / "agents" / "public"
SCOUTED_CSV = ROOT / "analysis" / "scouted_notebooks.csv"
ALLOWED_EXTENSIONS = frozenset({".yaml", ".yml", ".md", ".txt", ".py", ".json", ".safetensors"})  # rulebook-notes.md
ROOT_CONFIGS = ("agent.yaml", "agent.yml", "root_agent.yaml", "root_agent.yml")
MAX_UNPACKED_BYTES = 3 * 1024 ** 3
# HARNESS_README.md: the nine tools SwegemmaContext registers, and the four models a submission may declare
HARNESS_TOOLS = ("run_command", "read_file", "edit_file", "write_file", "get_status", "submit_patch",
                 "get_code_neighbors", "search_similar_code", "get_code_subgraph")
ALLOWED_MODELS = ("gemma-4-31b-it-qat-w4a16-ct", "gemma-4-12b-it-qat-w4a16-ct", "gemma-4-e4b-it-qat-w4a16-ct",
                  "gemma-4-e2b-it-qat-w4a16-ct")
REF_RE = re.compile(r"^([A-Za-z0-9][A-Za-z0-9_.-]*)/([A-Za-z0-9][A-Za-z0-9_.-]*)$")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")
PATTERN_TEXT = {"files_json": "an embedded `FILES` JSON dict", "write_text": "`write_text` calls"}


class UnsupportedNotebook(ValueError):
    """The notebook writes its submission in a way this reader does not follow."""


class RefusedFile(ValueError):
    """A file the competition would refuse: outside the package, or an extension it does not allow."""


@dataclass
class Reading:
    files: dict[str, str]
    pattern_code: str                      # files_json or write_text
    notes: list[str] = field(default_factory=list)


# Reading the notebook: code cells as text, parsed with ast, never run


def _code_cells(notebook_json) -> list[str]:
    nb = json.loads(notebook_json) if isinstance(notebook_json, (str, bytes)) else notebook_json
    if not isinstance(nb, dict):
        raise UnsupportedNotebook("unsupported notebook: not a notebook JSON object")
    cells = []
    for cell in nb.get("cells") or []:
        if isinstance(cell, dict) and cell.get("cell_type") == "code":
            src = cell.get("source", "")
            cells.append(src if isinstance(src, str) else "".join(s for s in src if isinstance(s, str)))
    return cells


def _parse(source: str) -> ast.Module | None:
    """The cell's syntax tree; IPython magics and shell lines (%pip, !ls) blanked first if it doesn't parse."""
    try:
        return ast.parse(source)
    except SyntaxError:
        pass
    lines = ["" if line.lstrip().startswith(("%", "!")) else line for line in source.split("\n")]
    try:
        return ast.parse("\n".join(lines))
    except SyntaxError:
        return None


def _dotted(node) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return f"{_dotted(node.value)}.{node.attr}"
    return ""


def _check_path(path) -> str:
    """The path if it is a plain relative path inside the package with an allowed extension, else RefusedFile."""
    if not isinstance(path, str) or not path or "\x00" in path or "\\" in path or path.startswith("/") \
            or re.match(r"^[A-Za-z]:", path) or any(p in ("", ".", "..") for p in path.split("/")):
        raise RefusedFile(f"refused: {path!r} is outside the package or not a plain relative path")
    if PurePosixPath(path).suffix.lower() not in ALLOWED_EXTENSIONS:
        raise RefusedFile(f"refused: {path!r} has an extension the competition refuses "
                          f"(allowed: {' '.join(sorted(ALLOWED_EXTENSIONS))})")
    return path


def _checked(files: dict, need_root: bool) -> dict[str, str]:
    out = {}
    for path, text in files.items():
        _check_path(path)
        if not isinstance(text, str):
            raise UnsupportedNotebook(f"unsupported notebook: the content of {path} is not text")
        try:
            text.encode("utf-8")
        except UnicodeEncodeError as e:
            raise UnsupportedNotebook(f"unsupported notebook: the content of {path} is not UTF-8 text ({e})") from e
        out[path] = text
    if need_root and not any(name in out for name in ROOT_CONFIGS):
        raise UnsupportedNotebook("unsupported notebook: the files it writes have no agent.yaml")
    return out


def _files_json(trees: list[ast.Module]) -> dict | None:
    """The last FILES = json.loads('...') in notebook order, its string literal read with ast.literal_eval."""
    found = None
    for tree in trees:
        for node in ast.walk(tree):
            targets = node.targets if isinstance(node, ast.Assign) else \
                [node.target] if isinstance(node, (ast.AugAssign, ast.AnnAssign)) else \
                node.targets if isinstance(node, ast.Delete) else []
            for t in targets:
                if isinstance(t, ast.Subscript) and isinstance(t.value, ast.Name) and t.value.id == "FILES":
                    raise UnsupportedNotebook("unsupported notebook: FILES is changed after it is defined, so reading "
                                              "it would need running the notebook")
            if isinstance(node, ast.Call) and _dotted(node.func).startswith("FILES.") and \
                    node.func.attr in ("update", "pop", "popitem", "setdefault", "clear", "__setitem__"):
                raise UnsupportedNotebook("unsupported notebook: FILES is changed after it is defined, so reading it "
                                          "would need running the notebook")
            if not (isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "FILES"
                                                         for t in node.targets)):
                continue
            value = node.value
            if not (isinstance(value, ast.Call) and _dotted(value.func) in ("json.loads", "loads")
                    and len(value.args) == 1 and not value.keywords):
                continue
            try:
                text = ast.literal_eval(value.args[0])   # the string token only
            except (ValueError, SyntaxError) as e:
                raise UnsupportedNotebook("unsupported notebook: FILES = json.loads(...) is not given a string "
                                          "literal") from e
            if not isinstance(text, (str, bytes)):
                raise UnsupportedNotebook("unsupported notebook: FILES = json.loads(...) is not given a string")
            try:
                data = json.loads(text)
            except json.JSONDecodeError as e:
                raise UnsupportedNotebook(f"unsupported notebook: the FILES JSON does not parse ({e})") from e
            if not isinstance(data, dict) or not all(isinstance(k, str) and isinstance(v, str)
                                                     for k, v in data.items()):
                raise UnsupportedNotebook("unsupported notebook: FILES is not a JSON object of path to text")
            found = data
    return found


class _WriteTextReader(ast.NodeVisitor):
    """Follows string constants, folder aliases and write_text calls through the cells, in order."""

    def __init__(self):
        self.strings: dict[str, str] = {}
        self.paths: dict[str, tuple[str, tuple[str, ...] | None]] = {}
        self.writes: list[tuple[str, tuple[str, ...] | None, str | None, str, int]] = []
        self.copies: list[tuple[str, str]] = []
        self.cell = 0

    def text(self, node) -> str | None:
        """A string the notebook builds from literals and names bound to literals, or None."""
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value
        if isinstance(node, ast.Name):
            return self.strings.get(node.id)
        if isinstance(node, ast.JoinedStr):
            parts = []
            for v in node.values:
                if isinstance(v, ast.FormattedValue):
                    if v.conversion not in (-1, ord("s")) or v.format_spec is not None:
                        return None
                    v = v.value
                s = self.text(v)
                if s is None:
                    return None
                parts.append(s)
            return "".join(parts)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            left, right = self.text(node.left), self.text(node.right)
            return None if left is None or right is None else left + right
        return None

    def path(self, node) -> tuple[str, tuple[str, ...] | None] | None:
        """(root, parts) of a path expression; parts None when a part can't be read without running the cell."""
        if isinstance(node, ast.Name):
            return self.paths.get(node.id, (node.id, ()))
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            left = self.path(node.left)
            if left is None:
                return None
            root, parts = left
            part = self.text(node.right)
            if parts is None or part is None:
                return root, None
            return root, parts + (part,)
        if isinstance(node, (ast.Call, ast.Attribute, ast.Subscript)):
            return ast.unparse(node), ()
        return None

    def visit_Assign(self, node):
        self.visit(node.value)
        if len(node.targets) != 1 or not isinstance(node.targets[0], ast.Name):
            for t in node.targets:
                for n in ast.walk(t):
                    if isinstance(n, ast.Name):
                        self.strings.pop(n.id, None)
                        self.paths.pop(n.id, None)
            return
        name = node.targets[0].id
        self.strings.pop(name, None)
        self.paths.pop(name, None)
        text = self.text(node.value)
        if text is not None:
            self.strings[name] = text
        elif isinstance(node.value, ast.BinOp) and isinstance(node.value.op, ast.Div):
            p = self.path(node.value)
            if p is not None:
                self.paths[name] = p

    def visit_Call(self, node):
        self.generic_visit(node)
        func = node.func
        if isinstance(func, ast.Attribute) and func.attr == "write_text" and node.args:
            target = self.path(func.value)
            if target is not None:
                root, parts = target
                self.writes.append((root, parts, self.text(node.args[0]), ast.unparse(node.args[0])[:80],
                                    node.lineno))
        elif _dotted(func).endswith("copytree") and len(node.args) >= 2:
            dest = self.path(node.args[1])
            if dest is not None:
                self.copies.append((dest[0], ast.unparse(node)[:120]))

    def package_root(self) -> str | None:
        """The folder whose writes include agent.yaml; the one with the most writes when several do."""
        counts: dict[str, int] = {}
        for root, parts, *_ in self.writes:
            if parts is not None and str(PurePosixPath(*parts)) in ROOT_CONFIGS:
                counts.setdefault(root, 0)
        for root, *_ in self.writes:
            if root in counts:
                counts[root] += 1
        return max(counts, key=counts.get) if counts else None


def read_notebook(notebook_json) -> Reading:
    """The submission files a notebook writes, its pattern, and notes for SOURCE.md. Nothing is executed."""
    trees = [t for t in map(_parse, _code_cells(notebook_json)) if t is not None]
    files = _files_json(trees)
    if files is not None:
        return Reading(_checked(files, need_root=True), "files_json")
    reader = _WriteTextReader()
    for tree in trees:
        reader.visit(tree)
    root = reader.package_root()
    if root is None:
        raise UnsupportedNotebook("unsupported notebook: no code cell sets FILES = json.loads('...') and no "
                                  "write_text call writes agent.yaml under one folder")
    files = {}
    for w_root, parts, text, arg, line in reader.writes:
        if w_root != root:
            continue
        if parts is None:
            raise UnsupportedNotebook(f"unsupported notebook: a file name under {root} (line {line}) is computed, "
                                      "so reading it would need running the notebook")
        path = _check_path(str(PurePosixPath(*parts)) if parts else "")
        if text is None:
            raise UnsupportedNotebook(f"unsupported notebook: the content written to {path} ({arg}) is not text "
                                      "it can read without running the notebook")
        files[path] = text
    notes = [f"It copies a template folder into its package first (`{call}`), then writes the files above; files "
             "of that template it does not delete would also be in its zip, and are not packaged here."
             for dest, call in reader.copies if dest == root]
    return Reading(_checked(files, need_root=True), "write_text", notes)


def extract_files(notebook_json) -> dict[str, str]:
    """{relative path: content} of the submission files the notebook writes, read from its code cells as text."""
    return read_notebook(notebook_json).files


# Writing the package


BUILD_PY = '''"""Build the @REF@ package from agents/public/@SLUG@/package, byte for byte the same every time.

A public notebook's submission files, packaged unchanged by analysis/idea_package.py (spec 001, #180); SOURCE.md says
where they came from. The build is E4B-pub's (agents/e4b_pub/build.py).

usage: python agents/public/@SLUG@/build.py OUT.zip   (prints "sha256 <hex>")
Fixed timestamps and permissions, files sorted, no bytecode: the sha256 identifies the package.
"""
import hashlib
import sys
import zipfile
from pathlib import Path

PKG = Path(__file__).resolve().parent / "package"


def build(out) -> str:
    files = sorted(p for p in PKG.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files:
            info = zipfile.ZipInfo(p.relative_to(PKG).as_posix(), date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, p.read_bytes())
    return hashlib.sha256(Path(out).read_bytes()).hexdigest()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    print("sha256", build(sys.argv[1]))
'''


def slug_for(notebook_ref: str) -> str:
    """owner/slug -> owner-slug, the folder under agents/public/."""
    m = REF_RE.match(notebook_ref or "")
    slug = f"{m.group(1)}-{m.group(2)}".lower() if m else ""
    if not SLUG_RE.match(slug):
        raise ValueError(f"not a notebook ref (owner/slug): {notebook_ref!r}")
    return slug


def _cell_text(value) -> str:
    return re.sub(r"[\s|]+", " ", str(value)).strip()[:200] or "not recorded"


def _source_md(slug: str, files: dict[str, str], source: dict) -> str:
    ref = source.get("notebook_ref")
    s = {k: _cell_text(source.get(k) or "not recorded")
         for k in ("title_text", "version_text", "licence_name", "read_at_ts")}
    pattern = PATTERN_TEXT.get(source.get("pattern_code"), "not recorded")
    notebook = f"[{ref}](https://www.kaggle.com/code/{ref})" if ref else "not recorded"
    lines = [
        f"# {ref or slug}: a public config, packaged unchanged",
        "",
        f"The files under `package/` are the submission files that the public Kaggle notebook {notebook} writes. They "
        "were read from its code cells as text (nothing in it was run) and packaged unchanged by "
        "`analysis/idea_package.py` (spec 001, #180). This is not our own config. A score the notebook claims is a "
        "lead, not a result: the live test is a leaderboard draw, which only the owner approves.",
        "",
        "| Field | Value |",
        "|---|---|",
        f"| Notebook | {notebook} |",
        f"| Title | {s['title_text']} |",
        f"| Version | {s['version_text']} |",
        f"| Licence | {s['licence_name']} |",
        f"| Read at | {s['read_at_ts']} |",
        f"| Pattern | {pattern} |",
        f"| Files | {', '.join(f'`{n}`' for n in sorted(files))} |",
        "",
    ]
    for note in source.get("notes") or []:
        lines += [f"- {note}"]
    if source.get("notes"):
        lines.append("")
    lines += [f"Build: `python agents/public/{slug}/build.py OUT.zip`. Check again: "
              f"`python analysis/idea_package.py {ref or '<owner/slug>'} --notebook-dir DIR`.", ""]
    return "\n".join(lines)


def write_package(files: dict[str, str], slug: str, base: Path | str | None = None,
                  source: dict | None = None) -> Path:
    """Write <base>/<slug>/package/<files>, build.py and SOURCE.md; return <base>/<slug>.

    base defaults to agents/public. The package folder is replaced, so a second write leaves no stale file.
    source holds notebook_ref, version_text, licence_name, read_at_ts, title_text, pattern_code and notes.
    """
    if not isinstance(slug, str) or not SLUG_RE.match(slug):
        raise ValueError(f"not a package slug (lowercase letters, digits, '.', '_', '-'): {slug!r}")
    files = _checked(files, need_root=False)
    source = source or {}
    agent_dir = Path(base if base is not None else PUBLIC_DIR) / slug
    pkg = agent_dir / "package"
    if pkg.exists():
        shutil.rmtree(pkg)
    for name, text in sorted(files.items()):
        target = pkg / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(text.encode("utf-8"))
    ref = source.get("notebook_ref") or slug
    (agent_dir / "build.py").write_text(BUILD_PY.replace("@REF@", ref).replace("@SLUG@", slug), encoding="utf-8")
    (agent_dir / "SOURCE.md").write_text(_source_md(slug, files, source), encoding="utf-8")
    return agent_dir


# Checking the package on CPU


def _refused_files(pkg: Path) -> list[str]:
    bad, total = [], 0
    for dirpath, dirnames, filenames in os.walk(pkg, followlinks=False):
        here = Path(dirpath)
        for name in [*dirnames, *filenames]:
            p = here / name
            rel = p.relative_to(pkg).as_posix()
            if p.is_symlink():
                bad.append(f"{rel} (a symlink)")
            elif p.is_file():
                total += p.stat().st_size
                if p.suffix.lower() not in ALLOWED_EXTENSIONS:
                    bad.append(f"{rel} (extension)")
    if total > MAX_UNPACKED_BYTES:
        bad.append(f"{total:,} bytes unpacked (3 GiB at most)")
    return bad


def _build(build_py: Path, out: Path) -> str | None:
    """Run build.py into out, without bytecode; the error's last line, or None when it worked."""
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    done = subprocess.run([sys.executable, "-B", str(build_py), str(out)], cwd=out.parent, env=env,
                          capture_output=True, text=True, timeout=300)
    if done.returncode != 0 or not out.is_file():
        tail = (done.stderr or done.stdout).strip().splitlines()
        return tail[-1] if tail else f"exit code {done.returncode}"
    return None


def _compile(unpacked: Path) -> tuple[bool | None, str]:
    """Run the competition's compiler with its nine tools and four models, and its one-base-model rule."""
    try:
        compiler = importlib.import_module("adk_submission.compiler")
        registry = importlib.import_module("adk_submission.registry")
        discovery = importlib.import_module("adk_submission.discovery")
    except ImportError as e:
        return None, f"compile skipped: adk_submission is not importable ({type(e).__name__})"
    tools = {}
    for name in HARNESS_TOOLS:
        def tool(*args, **kwargs):
            return {}
        tool.__name__ = name
        tools[name] = tool
    models = registry.ModelRegistry()
    for model in ALLOWED_MODELS:
        models.register(model, f"openai/{model}")
    try:
        agent = compiler.compile_submission(unpacked, tool_registry=tools, model_registry=models)
        declared = {m.split("/")[-1] for m in discovery.discover_declared_models(unpacked)}
    except Exception as e:   # noqa: BLE001 - any refusal is the result
        first = (str(e).strip().splitlines() or [""])[0][:300]
        return False, f"the competition's compiler refused it: {type(e).__name__}: {first}"
    if len(declared) != 1 or not declared <= set(ALLOWED_MODELS):
        return False, f"it declares {sorted(declared)}: one allowed base model is required"
    return True, f"compiled by adk_submission.compiler.compile_submission (root agent {agent.name!r}, " \
                 f"model {declared.pop()})"


def check_package(path: Path | str) -> dict:
    """{is_compiled, reason_text, zip_sha256} for <path>/package built by <path>/build.py.

    is_compiled is False when a check fails, None when every check passed but adk_submission isn't installed,
    and True when the competition's compiler also accepted it. path may also be the package folder itself.
    """
    agent_dir = Path(path)
    if agent_dir.name == "package" and not (agent_dir / "build.py").exists():
        agent_dir = agent_dir.parent
    pkg, build_py = agent_dir / "package", agent_dir / "build.py"
    result = {"is_compiled": False, "reason_text": "", "zip_sha256": ""}
    files = sorted(p.relative_to(pkg).as_posix() for p in pkg.rglob("*") if p.is_file()) if pkg.is_dir() else []
    if not files or not build_py.is_file():
        result["reason_text"] = f"no package to check: {pkg} is empty or {build_py.name} is missing"
        return result
    bad = _refused_files(pkg)
    if bad:
        result["reason_text"] = "refused files: " + "; ".join(bad)
        return result
    with tempfile.TemporaryDirectory(prefix="idea_package_") as tmp:
        a, b = Path(tmp) / "a.zip", Path(tmp) / "b.zip"
        for out in (a, b):
            error = _build(build_py, out)
            if error:
                result["reason_text"] = f"build.py failed: {error}"
                return result
        if a.read_bytes() != b.read_bytes():
            result["reason_text"] = "the two builds are not byte-identical"
            return result
        result["zip_sha256"] = hashlib.sha256(a.read_bytes()).hexdigest()
        with zipfile.ZipFile(a) as z:
            names = sorted(z.namelist())
            if names != files:
                result["reason_text"] = f"the zip holds {names}, not the package's files {files}"
                return result
            unpacked = Path(tmp) / "unpacked"
            z.extractall(unpacked)
        compiled, why = _compile(unpacked)
    result["is_compiled"] = compiled
    result["reason_text"] = f"byte-identical build, allowed files only; {why}"
    return result


# analysis/scouted_notebooks.csv (written by analysis/idea_scout.py, #179)


def _version_key(row: dict) -> int:
    v = (row.get("version_num") or "").strip()
    return int(v) if v.isdigit() else -1


def _read_csv(path: Path) -> tuple[list[str], list[dict], str]:
    raw = path.read_bytes()
    newline = "\r\n" if b"\r\n" in raw.split(b"\n", 1)[0] + b"\n" else "\n"
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return list(reader.fieldnames or []), list(reader), newline


def scouted_row(csv_path: Path | str, notebook_ref: str) -> dict | None:
    """The notebook's latest version row in scouted_notebooks.csv (kaggle kernels pull fetches the latest)."""
    path = Path(csv_path)
    if not path.is_file():
        return None
    cols, rows, _ = _read_csv(path)
    mine = [r for r in rows if (r.get("notebook_ref") or "").lower() == notebook_ref.lower()]
    return max(mine, key=_version_key) if mine else None


def mark_compiled(csv_path: Path | str, notebook_ref: str, is_compiled: bool | None) -> str | None:
    """Set is_compiled (true, false, or empty when skipped) on the notebook's latest version row, matched by
    notebook_ref whatever its version. Returns that row's version_num, or None when there is no file or no row."""
    path = Path(csv_path)
    if not path.is_file():
        return None
    cols, rows, newline = _read_csv(path)
    mine = [r for r in rows if (r.get("notebook_ref") or "").lower() == notebook_ref.lower()]
    if not mine:
        return None
    row = max(mine, key=_version_key)
    row["is_compiled"] = {True: "true", False: "false"}.get(is_compiled, "")
    if "is_compiled" not in cols:
        cols.append("is_compiled")
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=cols, restval="", extrasaction="ignore", lineterminator=newline)
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(path)
    return row.get("version_num") or ""


# The command


def _shown(p: Path) -> str:
    try:
        return Path(p).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return str(p)


def _find_notebook(nb_dir: Path, ref: str) -> tuple[Path, dict]:
    if not nb_dir.is_dir():
        raise ValueError(f"{nb_dir} is not a folder; pull the notebook first: kaggle kernels pull {ref} -p {nb_dir} -m")
    meta = {}
    meta_path = nb_dir / "kernel-metadata.json"
    if meta_path.is_file():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        meta = meta if isinstance(meta, dict) else {}
        found_id = meta.get("id")
        if isinstance(found_id, str) and found_id.lower() != ref.lower():
            raise ValueError(f"{meta_path} is {found_id}, not {ref}")
    code_file = meta.get("code_file")
    if isinstance(code_file, str) and code_file.endswith(".ipynb") and Path(code_file).name == code_file \
            and (nb_dir / code_file).is_file():
        return nb_dir / code_file, meta
    found = sorted(nb_dir.glob("*.ipynb"))
    if len(found) != 1:
        raise ValueError(f"{nb_dir} holds {len(found)} .ipynb files; expected one")
    return found[0], meta


def main(argv=None, base: Path | str | None = None, csv_path: Path | str = SCOUTED_CSV) -> int:
    parser = argparse.ArgumentParser(prog="idea_package.py", description=__doc__.split("\n\n")[0])
    parser.add_argument("notebook_ref", help="owner/slug of a pulled public notebook")
    parser.add_argument("--notebook-dir", type=Path,
                        help="folder holding the pulled .ipynb and kernel-metadata.json "
                             "(default: untrusted_nb_<owner>_<slug> in the current folder)")
    args = parser.parse_args(argv)
    ref = args.notebook_ref
    try:
        slug = slug_for(ref)
        owner, name = ref.split("/")
        nb_path, meta = _find_notebook(args.notebook_dir or Path(f"untrusted_nb_{owner}_{name}"), ref)
    except (ValueError, json.JSONDecodeError) as e:
        print(f"stopped: {e}")
        return 2
    try:
        reading = read_notebook(json.loads(nb_path.read_text(encoding="utf-8")))
    except (UnsupportedNotebook, RefusedFile, json.JSONDecodeError) as e:
        print(f"{ref}: {e}. Nothing was packaged.")
        return 2
    row = scouted_row(csv_path, ref) or {}
    source = {
        "notebook_ref": ref,
        "title_text": meta.get("title"),
        "version_text": row.get("version_num") or "not recorded (kernel-metadata.json carries none)",
        "licence_name": row.get("licence_name") or "not recorded (kernel-metadata.json carries none)",
        "read_at_ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "pattern_code": reading.pattern_code,
        "notes": reading.notes,
    }
    agent_dir = write_package(reading.files, slug, base=base, source=source)
    result = check_package(agent_dir)
    shown = _shown(agent_dir / "package")
    print(f"package {shown}: {len(reading.files)} files, read from {PATTERN_TEXT[reading.pattern_code]}")
    print(f"is_compiled {result['is_compiled']}: {result['reason_text']}")
    version = mark_compiled(csv_path, ref, result["is_compiled"])
    if version is not None:
        print(f"is_compiled set in {_shown(Path(csv_path))} for {ref} version {version or '(none)'}")
    elif Path(csv_path).is_file():
        print(f"{_shown(Path(csv_path))} has no row for {ref}; the result is printed only")
    else:
        print(f"{_shown(Path(csv_path))} does not exist yet; the result is printed only")
    if result["is_compiled"] is False:
        print("not proposed: the package failed its CPU check. Nothing was submitted.")
        return 1
    print(f"slot proposal: {shown}, zip sha256 {result['zip_sha256']}: propose for a slot; the owner decides. "
          "Nothing was submitted.")
    return 0


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.exit(main())
