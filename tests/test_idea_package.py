"""#180: a scouted public notebook becomes a package we can check on CPU, in one command (spec 001, US2).

The fixtures are two real public notebooks, copied unchanged with their kernel-metadata.json:
kawh1111/g4-e4b-v3b writes its files from an embedded FILES JSON dict, and
robinamirbahar/gemma-4-e4b-loop-breaker-developer-agent writes them with (AGENT_DIR / ...).write_text(...).
Run: python -m pytest -q tests/test_idea_package.py (the compiler tests need adk_submission installed).
"""
import csv
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures" / "package"
V3B = FIX / "kawh1111_g4-e4b-v3b"
LOOP = FIX / "robinamirbahar_gemma-4-e4b-loop-breaker-developer-agent"
PUB = ROOT / "agents" / "e4b_pub" / "package"
FOUR = ["agent.yaml", "configs/sampling.yaml", "eval_config.yaml", "prompts/system.md"]
E4B_PUB_ZIP = "5de17be106d03d0e"   # tests/test_e4b_pub_build.py: the E4B-pub zip's sha256, first 16 hex

sys.dont_write_bytecode = True   # a .pyc under agents/ would be refused by the competition
_spec = importlib.util.spec_from_file_location("idea_package", ROOT / "analysis" / "idea_package.py")
ip = importlib.util.module_from_spec(_spec)
sys.modules["idea_package"] = ip
_spec.loader.exec_module(ip)


def notebook(folder):
    return json.loads(next(folder.glob("*.ipynb")).read_text())


def make_nb(*cells):
    return {"cells": [{"cell_type": "code", "source": c, "outputs": []} for c in cells], "nbformat": 4}


def files_cell(files):
    return f"import json\nFILES = json.loads({json.dumps(files)!r})\n"


def package_files(pkg):
    return sorted(p.relative_to(pkg).as_posix() for p in pkg.rglob("*") if p.is_file())


# extract_files: read the notebook's code cells as text, never run them


def test_the_files_json_pattern_gives_the_e4b_pub_files():
    files = ip.extract_files(notebook(V3B))
    assert sorted(files) == FOUR
    for name, text in files.items():
        assert text == (PUB / name).read_text(), name


def test_the_write_text_pattern_resolves_names_and_f_strings():
    files = ip.extract_files(notebook(LOOP))
    # It copies the sample submission first, deletes its adapters, sub_agents and every prompt but system.md, and
    # writes these four over the rest (the sample submission holds nothing else), so the four are its whole zip.
    assert sorted(files) == FOUR
    assert "model: gemma-4-e4b-it-qat-w4a16-ct\n" in files["agent.yaml"], "the f-string's {MODEL_NAME}"
    assert "{" not in files["agent.yaml"]
    assert files["configs/sampling.yaml"] == ("temperature: 0.2\ntop_p: 0.95\nmax_output_tokens: 4096\n"
                                              "thinking_config:\n  thinking_budget: 2048\n  include_thoughts: true\n")
    assert "  max_tool_calls: 24\n" in files["eval_config.yaml"]
    assert files["prompts/system.md"].startswith("You are an autonomous software developer agent."), "SYSTEM_PROMPT"


def test_the_reading_names_its_pattern_and_the_template_it_copies():
    assert ip.read_notebook(notebook(V3B)).pattern_code == "files_json"
    loop = ip.read_notebook(notebook(LOOP))
    assert loop.pattern_code == "write_text"
    assert any("copytree" in n for n in loop.notes), loop.notes


def test_a_notebook_with_neither_pattern_stops_with_a_reason():
    tiny = make_nb("%pip install -q something\nprint('hello')\n")
    tiny["cells"].append({"cell_type": "markdown", "source": files_cell({"agent.yaml": "name: a\n"})})
    with pytest.raises(ip.UnsupportedNotebook, match="unsupported notebook"):
        ip.extract_files(tiny)


def test_cells_that_do_not_parse_are_skipped_and_magics_are_dropped():
    nb = make_nb("def broken(:\n", "!pip install x\n" + files_cell({"agent.yaml": "name: a\n"}))
    assert ip.extract_files(nb) == {"agent.yaml": "name: a\n"}


def test_nothing_in_the_notebook_is_executed(tmp_path):
    marker = tmp_path / "ran"
    nb = make_nb(f"open({str(marker)!r}, 'w').write('x')\n" + files_cell({"agent.yaml": "name: a\n"}))
    ip.extract_files(nb)
    assert not marker.exists()


@pytest.mark.parametrize("path, why", [
    ("../agent.yaml", "outside the package"),
    ("/etc/agent.yaml", "outside the package"),
    ("configs/../../x.yaml", "outside the package"),
    ("configs/run.sh", "extension"),
    ("prompts/system.md.bak", "extension"),
])
def test_a_file_outside_the_package_or_with_a_refused_extension_is_refused(path, why):
    with pytest.raises(ip.RefusedFile, match=why):
        ip.extract_files(make_nb(files_cell({"agent.yaml": "name: a\n", path: "x"})))


def test_a_write_text_path_that_escapes_is_refused():
    cell = ("from pathlib import Path\nAGENT_DIR = Path('/tmp/sub')\n"
            "(AGENT_DIR / 'agent.yaml').write_text('name: a\\n')\n"
            "(AGENT_DIR / '..' / 'x.yaml').write_text('x')\n")
    with pytest.raises(ip.RefusedFile, match="outside the package"):
        ip.extract_files(make_nb(cell))


def test_write_text_content_it_cannot_read_as_text_stops_naming_the_file():
    cell = ("from pathlib import Path\nAGENT_DIR = Path('/tmp/sub')\n"
            "(AGENT_DIR / 'agent.yaml').write_text(make_yaml())\n")
    with pytest.raises(ip.UnsupportedNotebook, match="agent.yaml"):
        ip.extract_files(make_nb(cell))


def test_write_text_follows_folder_aliases_and_ignores_other_roots():
    cell = ("from pathlib import Path\nAGENT_DIR = Path('/tmp/sub')\nOUT = Path('/kaggle/working')\n"
            "cfg = AGENT_DIR / 'configs'\nNAME = 'sampling'\n"
            "(AGENT_DIR / 'agent.yaml').write_text('name: a\\n')\n"
            "(cfg / f'{NAME}.yaml').write_text('temperature: 0.2\\n', encoding='utf-8')\n"
            "(OUT / 'notes.md').write_text('not part of the package')\n")
    assert ip.extract_files(make_nb(cell)) == {"agent.yaml": "name: a\n", "configs/sampling.yaml": "temperature: 0.2\n"}


# write_package: agents/public/<slug>/package, build.py, SOURCE.md


def test_write_package_writes_the_files_a_build_and_its_source(tmp_path):
    files = ip.extract_files(notebook(V3B))
    source = {"notebook_ref": "kawh1111/g4-e4b-v3b", "version_text": "3", "licence_name": "Apache 2.0",
              "read_at_ts": "2026-11-26T23:00:00Z", "title_text": "G4 e4b v3b", "pattern_code": "files_json"}
    out = ip.write_package(files, "kawh1111-g4-e4b-v3b", base=tmp_path, source=source)
    assert out == tmp_path / "kawh1111-g4-e4b-v3b"
    assert package_files(out / "package") == FOUR
    for name, text in files.items():
        assert (out / "package" / name).read_text() == text
    assert "def build(out)" in (out / "build.py").read_text()
    src = (out / "SOURCE.md").read_text()
    for need in ("kawh1111/g4-e4b-v3b", "3", "Apache 2.0", "2026-11-26T23:00:00Z", "packaged unchanged"):
        assert need in src, need


def test_writing_again_leaves_no_stale_file(tmp_path):
    ip.write_package(ip.extract_files(notebook(V3B)), "x", base=tmp_path)
    out = ip.write_package({"agent.yaml": "name: a\n"}, "x", base=tmp_path)
    assert package_files(out / "package") == ["agent.yaml"]


@pytest.mark.parametrize("slug", ["../x", "a/b", "", "UPPER"])
def test_a_bad_slug_is_refused(tmp_path, slug):
    with pytest.raises(ValueError):
        ip.write_package({"agent.yaml": "name: a\n"}, slug, base=tmp_path)


def test_the_slug_comes_from_the_notebook_ref():
    assert ip.slug_for("kawh1111/g4-e4b-v3b") == "kawh1111-g4-e4b-v3b"
    with pytest.raises(ValueError):
        ip.slug_for("not a ref")


# check_package: byte-identical build, allowed files, the competition's compiler


def test_check_package_builds_byte_identically_with_allowed_files_only(tmp_path):
    out = ip.write_package(ip.extract_files(notebook(V3B)), "kawh1111-g4-e4b-v3b", base=tmp_path)
    result = ip.check_package(out)
    assert set(result) == {"is_compiled", "reason_text", "zip_sha256"}
    assert result["zip_sha256"].startswith(E4B_PUB_ZIP), "the same zip as E4B-pub's"
    assert result["is_compiled"] in (True, None), result["reason_text"]
    assert "byte-identical" in result["reason_text"]
    assert not list(tmp_path.rglob("__pycache__")) and not list(tmp_path.rglob("*.pyc"))


def test_check_package_skips_the_compiler_when_adk_submission_is_missing(tmp_path, monkeypatch):
    for name in ("adk_submission", "adk_submission.compiler", "adk_submission.registry"):
        monkeypatch.setitem(sys.modules, name, None)   # makes the import fail
    out = ip.write_package(ip.extract_files(notebook(V3B)), "v3b", base=tmp_path)
    result = ip.check_package(out)
    assert result["is_compiled"] is None
    assert "skipped" in result["reason_text"] and "adk_submission" in result["reason_text"]
    assert result["zip_sha256"].startswith(E4B_PUB_ZIP)


def test_check_package_fails_a_package_holding_a_refused_file(tmp_path):
    out = ip.write_package({"agent.yaml": "name: a\n"}, "x", base=tmp_path)
    (out / "package" / "run.sh").write_text("echo hi\n")
    result = ip.check_package(out)
    assert result["is_compiled"] is False and "run.sh" in result["reason_text"]


def test_check_package_fails_a_build_that_is_not_byte_identical(tmp_path):
    out = ip.write_package({"agent.yaml": "name: a\n"}, "x", base=tmp_path)
    (out / "build.py").write_text("import os, sys\nopen(sys.argv[1], 'wb').write(os.urandom(16))\nprint('sha256 x')\n")
    result = ip.check_package(out)
    assert result["is_compiled"] is False and "byte-identical" in result["reason_text"]


def test_the_competition_compiler_accepts_both_public_packages(tmp_path):
    pytest.importorskip("adk_submission.compiler")
    for folder in (V3B, LOOP):
        out = ip.write_package(ip.extract_files(notebook(folder)), folder.name.lower().replace("_", "-"),
                               base=tmp_path)
        result = ip.check_package(out)
        assert result["is_compiled"] is True, result["reason_text"]
        assert "compiled" in result["reason_text"]


def test_the_competition_compiler_refuses_an_unknown_model(tmp_path):
    pytest.importorskip("adk_submission.compiler")
    out = ip.write_package({"agent.yaml": "name: swe_agent\nmodel: not-a-model\ninstruction: hi\n"}, "bad",
                           base=tmp_path)
    result = ip.check_package(out)
    assert result["is_compiled"] is False and "ModelNotFound" in result["reason_text"], result["reason_text"]


# is_compiled in analysis/scouted_notebooks.csv


def write_rows(path, rows):
    cols = ["notebook_ref", "version_num", "model_code", "is_compiled", "read_at_ts"]
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    return cols


def read_rows(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def test_is_compiled_goes_to_the_notebooks_latest_version_row(tmp_path):
    path = tmp_path / "scouted_notebooks.csv"
    cols = write_rows(path, [
        {"notebook_ref": "kawh1111/g4-e4b-v3b", "version_num": "2", "model_code": "e4b", "is_compiled": "",
         "read_at_ts": "2026-11-26T22:00:00Z"},
        {"notebook_ref": "kawh1111/g4-e4b-v3b", "version_num": "10", "model_code": "e4b", "is_compiled": "",
         "read_at_ts": "2026-11-26T22:00:00Z"},
        {"notebook_ref": "someone/else", "version_num": "1", "model_code": "31b", "is_compiled": "",
         "read_at_ts": "2026-11-26T22:00:00Z"},
    ])
    assert ip.mark_compiled(path, "kawh1111/g4-e4b-v3b", True) == "10"
    rows = read_rows(path)
    assert [r["is_compiled"] for r in rows] == ["", "true", ""]
    assert list(rows[0]) == cols, "columns keep their order"
    ip.mark_compiled(path, "kawh1111/g4-e4b-v3b", False)
    assert read_rows(path)[1]["is_compiled"] == "false"
    ip.mark_compiled(path, "kawh1111/g4-e4b-v3b", None)
    assert read_rows(path)[1]["is_compiled"] == ""


def test_marking_without_the_file_or_the_row_changes_nothing(tmp_path):
    assert ip.mark_compiled(tmp_path / "missing.csv", "a/b", True) is None
    assert not (tmp_path / "missing.csv").exists()
    path = tmp_path / "scouted_notebooks.csv"
    write_rows(path, [{"notebook_ref": "someone/else", "version_num": "1", "model_code": "31b", "is_compiled": "",
                       "read_at_ts": "2026-11-26T22:00:00Z"}])
    before = path.read_bytes()
    assert ip.mark_compiled(path, "a/b", True) is None
    assert path.read_bytes() == before


# the command


def test_the_command_packages_checks_and_proposes_a_slot_without_submitting(tmp_path, capsys):
    code = ip.main(["kawh1111/g4-e4b-v3b", "--notebook-dir", str(V3B)], base=tmp_path,
                   csv_path=tmp_path / "scouted_notebooks.csv")
    out = capsys.readouterr().out
    assert code == 0, out
    assert package_files(tmp_path / "kawh1111-g4-e4b-v3b" / "package") == FOUR
    assert "propose for a slot; the owner decides" in out and E4B_PUB_ZIP in out
    assert "Nothing was submitted" in out
    assert "G4 e4b v3b" in (tmp_path / "kawh1111-g4-e4b-v3b" / "SOURCE.md").read_text()
    text = (ROOT / "analysis" / "idea_package.py").read_text()
    assert "competitions submit" not in text and "kernels push" not in text, "the command submits nothing"


def test_the_command_fills_is_compiled_when_the_scout_file_exists(tmp_path, capsys):
    path = tmp_path / "scouted_notebooks.csv"
    write_rows(path, [{"notebook_ref": "kawh1111/g4-e4b-v3b", "version_num": "3", "model_code": "e4b",
                       "is_compiled": "", "read_at_ts": "2026-11-26T22:00:00Z"}])
    ip.main(["kawh1111/g4-e4b-v3b", "--notebook-dir", str(V3B)], base=tmp_path, csv_path=path)
    assert read_rows(path)[0]["is_compiled"] in ("true", "")   # "" where adk_submission is not installed
    assert "| Version | 3 |" in (tmp_path / "kawh1111-g4-e4b-v3b" / "SOURCE.md").read_text()


def test_the_command_stops_on_an_unsupported_notebook(tmp_path, capsys):
    folder = tmp_path / "nb"
    folder.mkdir()
    (folder / "tiny.ipynb").write_text(json.dumps(make_nb("print('hello')\n")))
    (folder / "kernel-metadata.json").write_text(json.dumps({"id": "someone/tiny", "code_file": "tiny.ipynb"}))
    code = ip.main(["someone/tiny", "--notebook-dir", str(folder)], base=tmp_path / "public",
                   csv_path=tmp_path / "c.csv")
    assert code == 2
    assert "unsupported notebook" in capsys.readouterr().out
    assert not (tmp_path / "public").exists()


def test_the_command_stops_when_the_folder_holds_another_notebook(tmp_path, capsys):
    code = ip.main(["someone/else", "--notebook-dir", str(V3B)], base=tmp_path, csv_path=tmp_path / "c.csv")
    assert code == 2
    assert "kawh1111/g4-e4b-v3b" in capsys.readouterr().out
