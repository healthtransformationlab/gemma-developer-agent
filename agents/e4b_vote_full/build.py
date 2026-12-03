"""Build the E4B-vote-full submission zip from agents/e4b_vote_full/package, byte for byte the same every time (#170).

E4B-vote-full is E4B-vote (#168) with full attempts: each of the three is E4B-pub's own attempt (its prompt and its
sampling, thinking budget 4096), the task gets 100 calls and 9 minutes, attempt 2 starts only by 170 s and attempt 3
only by 330 s. One-call starter agents reset the tree before each attempt; a voter applies the change most attempts
agree on, and a separate submitter submits it. The starters, voter and submitter run at thinking budget 0.

usage: python agents/e4b_vote_full/build.py OUT.zip   (prints "sha256 <hex>")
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
