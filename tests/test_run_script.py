"""The no-install script at the repo root converts a file and reports errors."""

import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "tests" / "data"


def _run():
    return runpy.run_path(str(ROOT / "run_fem2cdb.py"), run_name="not_main")["run"]


def test_script_writes_cdb(tmp_path, capsys):
    out = tmp_path / "one_hex.cdb"
    assert _run()(DATA / "one_hex_free.fem", out) == 0
    assert "NBLOCK" in out.read_text()
    assert "8 nodes and 1 elements" in capsys.readouterr().out


def test_script_rejects_unknown_extension(tmp_path, capsys):
    assert _run()(DATA / "one_hex_free.fem", tmp_path / "x.txt") == 1
    assert ".cdb, .inp or .bdf" in capsys.readouterr().out


def test_script_reports_missing_input(tmp_path, capsys):
    assert _run()(tmp_path / "nope.fem", tmp_path / "x.cdb") == 1
    assert "not found" in capsys.readouterr().out
