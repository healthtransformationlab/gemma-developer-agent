"""E4B-pub: the published 0.08 E4B config (kawh1111/g4-e4b-v10 at temperature 0.2), slot A's fallback (#156, #158)."""
import hashlib
import importlib.util
import sys
import zipfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "agents" / "e4b_pub" / "package"
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("e4b_pub_build", ROOT / "agents" / "e4b_pub" / "build.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)

# sha256 (first 16 hex): sampling and eval_config are the public Budget-Fit bundle's own files (as in our
# devset-cpub-* bundles); agent.yaml is Budget-Fit's with the model switched to E4B; the prompt is kawh1111's.
FILES = {
    "agent.yaml": "2b66d4e370e8ed79",
    "configs/sampling.yaml": "571a934e89911734",
    "eval_config.yaml": "916cf6cb34a6cc3d",
    "prompts/system.md": "37dbbed1a8011385",
}


def test_two_builds_are_identical_and_hold_the_four_files(tmp_path):
    a, b = tmp_path / "a.zip", tmp_path / "b.zip"
    assert build.build(a) == build.build(b)
    assert build.build(a).startswith("5de17be106d03d0e"), "the zip the scheduled check submits"
    assert sorted(zipfile.ZipFile(a).namelist()) == sorted(FILES)


def test_every_file_is_the_published_one():
    for name, sha in FILES.items():
        assert hashlib.sha256((PKG / name).read_bytes()).hexdigest()[:16] == sha, name


def test_it_is_the_small_model_at_temperature_0_2_with_no_adapter():
    agent = yaml.safe_load((PKG / "agent.yaml").read_text().replace("!include", "include"))
    assert agent["model"] == "gemma-4-e4b-it-qat-w4a16-ct" and "adapter" not in agent
    assert yaml.safe_load((PKG / "configs" / "sampling.yaml").read_text())["temperature"] == 0.2
    ev = yaml.safe_load((PKG / "eval_config.yaml").read_text())["evaluation"]
    assert (ev["max_tool_calls"], ev["max_time_minutes"], ev["timeout_seconds"]) == (28, 8, 240)
    assert not (PKG / "adapters").exists() and not (PKG / "sub_agents").exists()
