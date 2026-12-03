"""Build the E4B-pub submission zip from agents/e4b_pub/package, byte for byte the same every time (#158).

E4B-pub is the published 0.08 E4B config: kawh1111/g4-e4b-v10's files at temperature 0.2 (the author's v10 is
the same with temperature 0.0). Its agent, sampling and budget files are the public Budget-Fit bundle's, the model
switched to E4B; the prompt is kawh1111's. Slot A's fallback in docs/leaderboard-plan.md (#156).

usage: python agents/e4b_pub/build.py OUT.zip   (prints "sha256 <hex>")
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
