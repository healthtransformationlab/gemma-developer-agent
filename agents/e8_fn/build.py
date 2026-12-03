"""Build 31B-e8-fix with find.py's function block (#44).

31B-e8 (gemma-developer-agent af1e006) with two files changed: the scratch-script sentence in prompts/system.md
(agents/e8_scratch, PR 32) and skills/edit-fallback/scripts/find.py replaced by this repository's, which opens its
output with "Functions to read first:". Every other byte is af1e006's.

    git -C gemma-developer-agent archive af1e006 agent.yaml eval_config.yaml configs prompts sub_agents skills \\
        | tar -x -C <31B-e8 dir>
    python agents/e8_fn/build.py <31B-e8 dir> <out dir>
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIND = ROOT / "skills" / "edit-fallback" / "scripts" / "find.py"
OLD = ("code. Put any scratch script in `/tmp`, never in `/workspace`, or delete it before `submit_patch`\n"
       "(untracked files in `/workspace` go into the patch).")
NEW = ("code. Write any scratch script to `/tmp` with `run_command` (`cat > /tmp/check.py <<'EOF'` ... `EOF`), "
       "never with\n`write_file`, which refuses any path outside `/workspace`; a scratch file in `/workspace` must be "
       "deleted before\n`submit_patch` (untracked files in `/workspace` go into the patch).")


def build(e8_dir: Path, out_dir: Path) -> None:
    e8_dir, out_dir = Path(e8_dir), Path(out_dir)
    prompt = (e8_dir / "prompts" / "system.md").read_text()
    if prompt.count(OLD) != 1:
        raise ValueError("the scratch-script sentence is not in the prompt exactly once: is this af1e006?")
    if out_dir.exists():
        shutil.rmtree(out_dir)
    shutil.copytree(e8_dir, out_dir, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    (out_dir / "prompts" / "system.md").write_text(prompt.replace(OLD, NEW))
    shutil.copyfile(FIND, out_dir / "skills" / "edit-fallback" / "scripts" / "find.py")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("python agents/e8_fn/build.py <31B-e8 dir> <out dir>")
    build(Path(sys.argv[1]), Path(sys.argv[2]))
    print(f"built {sys.argv[2]}")
