"""Build the combined agent (#27): the public Budget-Fit bundle plus our find.py --tests check before submitting.

The public bundle's four files are read from our private bundle dataset (jcblearning/htlnlp-official-devset-cpub-c1,
`submission/`) and are never committed here: its notebook states no licence. This adds exactly two things:
- section.md, right before the prompt's "### 4." heading (the step that submits), so the targeted test the prompt
  already asks for is the one find.py --tests names for the file changed;
- our edit-fallback skill (gemma-developer-agent skills/edit-fallback, with find.py --tests from #171), listed under
  `skills:` in agent.yaml.
Every other byte is the bundle's own.

    python agents/cpub_tests/build.py <public submission dir> <edit-fallback skill dir> <out dir>
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = ("agent.yaml", "eval_config.yaml", "configs/sampling.yaml", "prompts/system.md")
STEP_4 = "\n### 4."


def build(public_dir: Path, skill_dir: Path, out_dir: Path) -> None:
    public_dir, skill_dir, out_dir = Path(public_dir), Path(skill_dir), Path(out_dir)
    prompt = (public_dir / "prompts" / "system.md").read_text()
    if STEP_4 not in prompt:
        raise ValueError("the public prompt has no '### 4.' heading to put the section before")
    if out_dir.exists():
        shutil.rmtree(out_dir)
    for f in FILES:
        (out_dir / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(public_dir / f, out_dir / f)
    section = (HERE / "section.md").read_text().strip()
    at = prompt.index(STEP_4) + 1
    (out_dir / "prompts" / "system.md").write_text(prompt[:at] + section + "\n\n" + prompt[at:])
    agent = (public_dir / "agent.yaml").read_text().rstrip("\n")
    (out_dir / "agent.yaml").write_text(agent + "\nskills:\n  - skills/edit-fallback\n")
    shutil.copytree(skill_dir, out_dir / "skills" / "edit-fallback",
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__.strip().splitlines()[-1].strip())
    build(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
    print(f"built {sys.argv[3]}")
