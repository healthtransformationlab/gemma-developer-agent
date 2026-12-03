"""Build the E4B-mobius-max submission zip from agents/e4b_mobius_max/package, byte for byte the same every time (#183).

E4B-mobius-max is the Mobius AI Project study's "max" scaffold (Apache-2.0; see package/NOTICE.md) on the competition's
E4B: its nine-rule prompt, the graph tools, the competition sample's code_analyzer sub-agent, temperature 1.0, thinking
4096 with thoughts kept, 50 calls and 6 minutes. Slot C in docs/leaderboard-plan.md, after a Kaggle safety run.

usage: python agents/e4b_mobius_max/build.py OUT.zip   (prints "sha256 <hex>")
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
