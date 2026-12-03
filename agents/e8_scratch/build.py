"""Build 31B-e8 with its scratch-script sentence fixed (#31).

31B-e8 (gemma-developer-agent af1e006) tells the agent to put scratch scripts in /tmp, but the competition's
write_file refuses any path outside /workspace ("Path traversal detected"): in /Shared/coding-agent-runs 86 of its
129 practice runs wasted at least one call on it. This changes that one sentence, to write scratch scripts to /tmp
with run_command; every other byte of the submission is af1e006's.

    git -C gemma-developer-agent archive af1e006 agent.yaml eval_config.yaml configs prompts sub_agents skills \
        | tar -x -C <31B-e8 dir>
    python agents/e8_scratch/build.py <31B-e8 dir> <out dir>
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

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


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("python agents/e8_scratch/build.py <31B-e8 dir> <out dir>")
    build(Path(sys.argv[1]), Path(sys.argv[2]))
    print(f"built {sys.argv[2]}")
