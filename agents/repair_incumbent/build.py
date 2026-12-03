"""Build the kept public policy (Repair Lab exp021, on the Patchsmith V7 recipe).

Both source notebooks are Apache 2.0. The prompt here is our wording of the policy they kept:
six tools, no graph tools, 8 minutes, 28 calls, 60-second commands, four calls and 75 seconds held
for the finish, a short unique edit, a compile after the last edit, and one focused check.

Left out, because that same author dropped them after a lower draw: a later status policy (0.17),
a larger output ceiling (0.12) and an extra new-file paragraph (0.12). The call cap of 40 is not
here either: they had not scored it.

    python agents/repair_incumbent/build.py <out dir>
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = ("agent.yaml", "eval_config.yaml", "configs/sampling.yaml", "prompts/system.md")


def build(out_dir: Path) -> None:
    out_dir = Path(out_dir)
    if out_dir.exists():
        shutil.rmtree(out_dir)
    for name in FILES:
        src = HERE / name
        dest = out_dir / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__.strip().splitlines()[-1].strip())
    build(Path(sys.argv[1]))
    print(f"built {sys.argv[1]}")
