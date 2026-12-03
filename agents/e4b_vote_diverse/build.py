"""Build the E4B-vote-diverse submission zip from agents/e4b_vote_diverse/package, byte for byte the same every time (#172).

E4B-vote-diverse runs three full attempts with three different small-model setups, then a vote:
  1. E4B-pub's own attempt (its prompt and sampling, thinking budget 4096);
  2. E4B-all's own attempt (gemma-developer-agent a09e97e: its prompt, its copyfix adapter, its edit-fallback skill);
  3. E4B-pub's attempt at thinking budget 0 with thoughts kept.
One-call starter agents reset the tree before each attempt; the voter applies the change most attempts agree on,
leaving out attempts whose changed Python files don't compile, and a separate submitter submits it. The task gets
100 calls and 9 minutes; attempt 2 starts only by 170 s and attempt 3 only by 330 s.

usage: python agents/e4b_vote_diverse/build.py OUT.zip   (prints "sha256 <hex>")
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
