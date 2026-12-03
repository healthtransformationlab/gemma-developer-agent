"""Build the E4B-vote submission zip from agents/e4b_vote/package, byte for byte the same every time (#168).

E4B-vote is E4B-pub (kawh1111/g4-e4b-v10's prompt, the public Budget-Fit agent files, the model E4B) run as three
short, independent attempts and an agreement vote over their patches, at thinking budget 0 with thoughts kept:
a SequentialAgent of three solvers (fresh context each, no submit_patch) and a voter. Skill `attempt` saves each
attempt's diff, resets the tree, and applies the change most attempts agree on.

usage: python agents/e4b_vote/build.py OUT.zip   (prints "sha256 <hex>")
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
