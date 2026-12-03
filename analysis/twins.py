"""Name the unchanged twins of the functions a change touched (#128).

Given a checkout and the functions a change touched (file, qualified name), list the functions that look like the
other half of a pair and were left unchanged:

- ``sync_async``: ``x`` and an ``async def ax`` in the same class or module (read/aread, close/aclose,
  iter_bytes/aiter_bytes; ``__enter__``/``__aenter__``), and same-named methods, or x/ax, in classes named ``C`` and
  ``AsyncC`` (or ``SyncC`` and ``AsyncC``);
- ``sibling_method``: a same-named method, not a dunder, in another class that shares a direct base class with this
  one (generic bases such as ``object``, ``Generic`` or ``Exception`` left out);
- ``shared_params``: a function whose parameter names (self, cls, ``*args`` and ``**kwargs`` left out) overlap this
  one's by a Jaccard share of at least ``param_share``, both having at least ``min_params`` names.

Only library code is indexed: test files and the tests, docs, docs_src, scripts, examples and benchmarks folders are
left out. A method or a module-level function is one unit; a nested function belongs to the function around it. A
second definition of the same name in one file (``if``/``else`` branches) is ``name#2``.

This file reads only a checkout and a change. It never sees a reference fix.

    python analysis/twins.py CHECKOUT FILE::QUALNAME [FILE::QUALNAME ...]
    python analysis/twins.py CHECKOUT --diff PATCH_FILE
"""
from __future__ import annotations

import argparse
import ast
import re
import sys
from dataclasses import dataclass
from pathlib import Path

SKIP_DIRS = {
    "tests", "test", "testing", "docs", "docs_src", "scripts", "examples", "benchmarks",
    "build", "dist", ".git", ".venv", "venv", "node_modules", "site-packages", "__pycache__",
}
TEST_FILE = re.compile(r"(^|/)test_[^/]*\.py$|_test\.py$|(^|/)conftest\.py$")
GENERIC_BASES = {
    "object", "Generic", "Protocol", "ABC", "NamedTuple", "TypedDict", "Enum", "IntEnum",
    "str", "int", "float", "bytes", "dict", "list", "tuple", "set", "Exception", "BaseException",
}
KINDS = ("sync_async", "sibling_method", "shared_params")
NEW_BLOCK = re.compile(r"(async\s+def|def|class)\s|@")


@dataclass(frozen=True)
class Function:
    file: str
    qualname: str
    name: str
    class_qualname: str | None
    class_name: str | None
    class_bases: tuple[str, ...]
    is_async: bool
    params: tuple[str, ...]
    start: int
    end: int
    col: int


@dataclass(frozen=True)
class Twin:
    file: str
    qualname: str
    kind_code: str
    of_file: str
    of_qualname: str


def norm_path(path: str | None) -> str:
    """A repository-relative path from what a tool or a diff wrote."""
    p = (path or "").strip().strip("'\"")
    p = re.sub(r"^/tmp/swegemma_sandbox_[^/]+/workspace/", "", p)
    for prefix in ("/workspace/", "workspace/"):
        if p.startswith(prefix):
            p = p[len(prefix):]
    while p.startswith("./"):
        p = p[2:]
    return p


def is_library_file(rel: str) -> bool:
    parts = rel.split("/")
    if any(part in SKIP_DIRS for part in parts[:-1]):
        return False
    return rel.endswith(".py") and not TEST_FILE.search(rel)


def _base_name(node: ast.expr) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Subscript):
        return _base_name(node.value)
    return None


def _params(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> tuple[str, ...]:
    a = fn.args
    names = [arg.arg for arg in (*a.posonlyargs, *a.args, *a.kwonlyargs)]
    return tuple(name for name in names if name not in ("self", "cls"))


def module_functions(source: str, rel: str) -> list[Function]:
    """Methods and module-level functions of one file, in source order. Raises SyntaxError."""
    tree = ast.parse(source)
    out: list[Function] = []
    seen: dict[str, int] = {}

    def add(fn, cls_qual: str | None, cls: ast.ClassDef | None) -> None:
        qual = f"{cls_qual}.{fn.name}" if cls_qual else fn.name
        seen[qual] = seen.get(qual, 0) + 1
        if seen[qual] > 1:
            qual = f"{qual}#{seen[qual]}"
        bases = tuple(b for b in (_base_name(x) for x in cls.bases) if b) if cls else ()
        start = min([fn.lineno] + [d.lineno for d in fn.decorator_list])
        out.append(Function(rel, qual, fn.name, cls_qual, cls.name if cls else None, bases,
                            isinstance(fn, ast.AsyncFunctionDef), _params(fn), start, fn.end_lineno, fn.col_offset))

    def walk(node: ast.AST, cls_qual: str | None, cls: ast.ClassDef | None) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                add(child, cls_qual, cls)
            elif isinstance(child, ast.ClassDef):
                walk(child, f"{cls_qual}.{child.name}" if cls_qual else child.name, child)
            elif isinstance(child, ast.stmt):
                walk(child, cls_qual, cls)

    walk(tree, None, None)
    return out


def index_functions(root: Path) -> list[Function]:
    """Every method and module-level function in the checkout's library files."""
    root = Path(root)
    out: list[Function] = []
    for path in sorted(root.rglob("*.py")):
        rel = path.relative_to(root).as_posix()
        if not is_library_file(rel):
            continue
        try:
            out.extend(module_functions(path.read_text(encoding="utf-8", errors="replace"), rel))
        except (SyntaxError, ValueError):
            continue
    return out


def _is_dunder(name: str) -> bool:
    return name.startswith("__") and name.endswith("__") and len(name) > 4


def _strip_sync(class_name: str) -> tuple[str, str]:
    for prefix in ("Async", "Sync"):
        rest = class_name[len(prefix):]
        if class_name.startswith(prefix) and rest[:1].isupper():
            return rest, prefix
    return class_name, ""


def _class_pair(a: Function, b: Function) -> bool:
    if not a.class_name or not b.class_name or a.class_name == b.class_name:
        return False
    stem_a, prefix_a = _strip_sync(a.class_name)
    stem_b, prefix_b = _strip_sync(b.class_name)
    return stem_a == stem_b and "Async" in (prefix_a, prefix_b) and prefix_a != prefix_b


def _a_named(sync: Function, other: Function) -> bool:
    """``other`` is the a-prefixed async half of ``sync``."""
    if _is_dunder(sync.name) and _is_dunder(other.name):
        return other.name[2:-2] == "a" + sync.name[2:-2]
    return other.name == "a" + sync.name and other.is_async


def _sync_async(a: Function, b: Function) -> bool:
    named = _a_named(a, b) or _a_named(b, a)
    if _class_pair(a, b):
        return a.name == b.name or named
    same_scope = a.file == b.file and a.class_qualname == b.class_qualname
    return same_scope and named


def _sibling_method(a: Function, b: Function) -> bool:
    if not a.class_name or not b.class_name or a.name != b.name or _is_dunder(a.name):
        return False
    if (a.file, a.class_qualname) == (b.file, b.class_qualname):
        return False
    return bool((set(a.class_bases) & set(b.class_bases)) - GENERIC_BASES)


def _shared_params(a: Function, b: Function, param_share: float, min_params: int) -> bool:
    pa, pb = set(a.params), set(b.params)
    if len(pa) < min_params or len(pb) < min_params:
        return False
    return len(pa & pb) / len(pa | pb) >= param_share


def twin_kind(a: Function, b: Function, *, param_share: float = 0.7, min_params: int = 3) -> str | None:
    """The first rule, in KINDS order, that makes ``b`` a twin of ``a``."""
    if (a.file, a.qualname) == (b.file, b.qualname):
        return None
    if _sync_async(a, b):
        return "sync_async"
    if _sibling_method(a, b):
        return "sibling_method"
    if _shared_params(a, b, param_share, min_params):
        return "shared_params"
    return None


def list_twins(root: Path, changed, *, param_share: float = 0.7, min_params: int = 3,
               index: list[Function] | None = None) -> list[Twin]:
    """Twins of the changed functions that the change left alone, one per twin, sorted by file and name."""
    functions = index if index is not None else index_functions(root)
    changed_set = {(norm_path(f), q) for f, q in changed}
    by_key = {(fn.file, fn.qualname): fn for fn in functions}
    found: dict[tuple[str, str], Twin] = {}
    for key in sorted(changed_set):
        fn = by_key.get(key)
        if fn is None:
            continue
        for other in functions:
            other_key = (other.file, other.qualname)
            if other_key in changed_set or other_key in found:
                continue
            kind = twin_kind(fn, other, param_share=param_share, min_params=min_params)
            if kind:
                found[other_key] = Twin(other.file, other.qualname, kind, fn.file, fn.qualname)
    return sorted(found.values(), key=lambda t: (t.file, t.qualname))


def patch_lines(patch: str) -> dict[str, list[tuple[str, int, str]]]:
    """file -> [(kind, base_line, text)]: '-' a removed base line; '+' text inserted after base_line."""
    out: dict[str, list[tuple[str, int, str]]] = {}
    cur = None
    old = 0
    for line in (patch or "").splitlines():
        if line.startswith("diff --git "):
            m = re.match(r"diff --git a/(\S+) b/(\S+)", line)
            cur = m.group(2) if m else None
            if cur is not None:
                out.setdefault(cur, [])
            continue
        if line.startswith("+++ "):
            if line.startswith("+++ b/"):
                cur = line[6:].strip()
                out.setdefault(cur, [])
            continue
        if line.startswith("--- "):
            continue
        m = re.match(r"@@ -(\d+)(?:,(\d+))? \+\d+(?:,\d+)? @@", line)
        if m:
            old = int(m.group(1))
            if m.group(2) == "0":  # a pure insertion: git numbers it by the line before
                old += 1
            continue
        if cur is None or line.startswith("\\"):
            continue
        if not line or line[0] == " ":
            old += 1
        elif line[0] == "-":
            out[cur].append(("-", old, line[1:]))
            old += 1
        elif line[0] == "+":
            out[cur].append(("+", old - 1, line[1:]))
    return out


def _holder(functions: list[Function], line: int, kind: str, text: str) -> Function | None:
    """The function holding a removed base line, or holding text inserted after that line."""
    indent = len(text) - len(text.lstrip()) if text.strip() else None
    best = None
    for fn in functions:
        inside = fn.start <= line <= fn.end
        if kind == "+" and inside and line == fn.end:
            inside = indent is not None and indent > fn.col  # appended to the body, not after the def
        if inside and (best is None or fn.start >= best.start):
            best = fn
    return best


def functions_in_lines(functions: list[Function], events: list[tuple[str, int, str]]) -> set[str]:
    """Qualified names of the functions a list of (kind, base_line, text) changes touch.

    Lines that belong to a def or class the change adds are left out: a new function is not a changed one.
    """
    names: set[str] = set()
    new_block = None
    last_anchor = None
    for kind, line, text in events:
        if kind != "+" or line != last_anchor:
            new_block = None
        last_anchor = line if kind == "+" else None
        stripped = text.strip()
        if not stripped:
            continue
        indent = len(text) - len(text.lstrip())
        if kind == "+" and new_block is not None:
            if indent > new_block:
                continue
            new_block = None
        fn = _holder(functions, line, kind, text)
        if kind == "+" and NEW_BLOCK.match(stripped) and (fn is None or indent <= fn.col):
            new_block = indent
            continue
        if fn is not None:
            names.add(fn.qualname)
    return names


def changed_functions(root: Path, patch_text: str) -> set[tuple[str, str]]:
    """(file, qualname) of each library function a unified diff changes, read against the checkout it applies to."""
    root = Path(root)
    out: set[tuple[str, str]] = set()
    for rel, events in patch_lines(patch_text).items():
        rel = norm_path(rel)
        path = root / rel
        if not is_library_file(rel) or not path.is_file():
            continue
        try:
            functions = module_functions(path.read_text(encoding="utf-8", errors="replace"), rel)
        except (SyntaxError, ValueError):
            continue
        out.update((rel, name) for name in functions_in_lines(functions, events))
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("checkout", type=Path)
    parser.add_argument("functions", nargs="*", help="FILE::QUALNAME of each changed function")
    parser.add_argument("--diff", type=Path, help="a unified diff against the checkout, instead of FILE::QUALNAME")
    parser.add_argument("--param-share", type=float, default=0.7)
    parser.add_argument("--min-params", type=int, default=3)
    args = parser.parse_args(argv)
    if args.diff:
        changed = sorted(changed_functions(args.checkout, args.diff.read_text(encoding="utf-8", errors="replace")))
    else:
        changed = [tuple(item.split("::", 1)) for item in args.functions if "::" in item]
    if not changed:
        print("No changed library function given.", file=sys.stderr)
        return 2
    twins = list_twins(args.checkout, changed, param_share=args.param_share, min_params=args.min_params)
    if not twins:
        print("No unchanged twins.")
    for twin in twins:
        print(f"{twin.kind_code:15} {twin.file}::{twin.qualname}  (twin of {twin.of_file}::{twin.of_qualname})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
