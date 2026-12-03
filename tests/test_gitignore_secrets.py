"""Secrets and machine-local state can't be committed from a clean checkout (#82)."""
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("path", [".env", ".env.local", "kaggle.json", ".kaggle/kaggle.json", "sub/kaggle.json",
                                  "analysis/pending_approvals.json", "analysis/colab_launches.json",
                                  "analysis/approval_log.csv"])
def test_secret_and_local_state_paths_are_ignored(path):
    out = subprocess.run(["git", "-C", str(ROOT), "check-ignore", "--no-index", "-q", path])
    assert out.returncode == 0, f"{path} is not git-ignored"


def test_the_env_example_stays_committable():
    out = subprocess.run(["git", "-C", str(ROOT), "check-ignore", "--no-index", "-q", ".env.example"])
    assert out.returncode == 1
