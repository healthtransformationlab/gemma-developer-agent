"""#73: run_repro.py runs /tmp/repro.py and prints PASS or FAIL."""
import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "agents" / "repro_before_edit" / "run_repro.py"


def _run(repro: Path) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["REPRO_PATH"] = str(repro)
    return subprocess.run(
        [sys.executable, str(RUNNER)],
        capture_output=True,
        text=True,
        env=env,
    )


def test_pass_prints_pass_and_exits_zero(tmp_path):
    repro = tmp_path / "repro.py"
    repro.write_text("raise SystemExit(0)\n")
    r = _run(repro)
    assert r.stdout.strip().splitlines()[-1] == "PASS"
    assert r.returncode == 0


def test_fail_prints_fail_and_exits_one(tmp_path):
    repro = tmp_path / "repro.py"
    repro.write_text("raise SystemExit(1)\n")
    r = _run(repro)
    assert r.stdout.strip().splitlines()[-1] == "FAIL"
    assert r.returncode == 1


def test_missing_file_prints_fail(tmp_path):
    r = _run(tmp_path / "nope.py")
    assert r.stdout.strip().splitlines()[-1] == "FAIL"
    assert r.returncode == 1