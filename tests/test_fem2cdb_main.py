"""Tests for the main entry point: .fem in, .bdf or .inp out."""

from pathlib import Path

import pytest

from fem2cdb.fem2cdb_main import convert, main
from fem2cdb.inout.apdl_writer import format_apdl
from fem2cdb.inout.cdb_writer import format_cdb
from fem2cdb.inout.fem_reader import read_fem

DATA = Path(__file__).parent / "data"
ONE_HEX = DATA / "one_hex_free.fem"


def test_main_writes_inp(tmp_path, capsys):
    out = tmp_path / "one_hex.inp"

    assert main([str(ONE_HEX), "-o", str(out), "--format", "inp"]) == 0

    lines = out.read_text(encoding="utf-8").splitlines()
    assert lines == format_apdl(read_fem(ONE_HEX))
    assert "EN,1,1,2,3,4,5,6,7,8" in lines
    assert "wrote 8 nodes, 1 elements" in capsys.readouterr().out


def test_main_writes_bdf_that_reads_back(tmp_path):
    out = tmp_path / "one_hex.bdf"

    assert main([str(ONE_HEX), "-o", str(out), "-f", "bdf"]) == 0

    assert read_fem(out) == read_fem(ONE_HEX)


def test_format_from_extension(tmp_path):
    out = tmp_path / "ONE_HEX.INP"
    assert main([str(ONE_HEX), "-o", str(out)]) == 0
    assert out.read_text(encoding="utf-8").startswith("! Written by fem2cdb")


def test_unknown_extension_needs_format(tmp_path, capsys):
    with pytest.raises(SystemExit) as exc:
        main([str(ONE_HEX), "-o", str(tmp_path / "mesh.txt")])
    assert exc.value.code == 2
    assert "--format" in capsys.readouterr().err


def test_explicit_format_overrides_extension(tmp_path):
    out = tmp_path / "mesh.txt"
    assert main([str(ONE_HEX), "-o", str(out), "--format", "bdf"]) == 0
    assert read_fem(out) == read_fem(ONE_HEX)


def test_nodes_converted_to_global_before_writing(tmp_path):
    deck = tmp_path / "shifted.fem"
    deck.write_text(
        "BEGIN BULK\n"
        "CORD2R,5,,100.0,0.0,0.0,100.0,0.0,1.0,\n"
        "+,101.0,0.0,0.0,\n"
        "GRID,1,5,1.0,2.0,3.0,\n"
        "ENDDATA\n"
    )
    out = tmp_path / "shifted.inp"

    mesh = convert(deck, out, "inp")

    assert mesh.nodes[1].cp == 0
    assert mesh.nodes[1].xyz == pytest.approx((101.0, 2.0, 3.0))
    assert "N,1,101.0,2.0,3.0" in out.read_text(encoding="utf-8").splitlines()


def test_missing_input_returns_error(tmp_path, capsys):
    assert main([str(tmp_path / "nope.fem"), "-o", str(tmp_path / "x.inp")]) == 1
    assert "error" in capsys.readouterr().err


def test_skipped_cards_reported(tmp_path, capsys):
    deck = tmp_path / "extra.fem"
    deck.write_text(ONE_HEX.read_text().replace(
        "BEGIN BULK\n", "BEGIN BULK\nMAT1,1,210000.0,,0.3,\nPSOLID,1,1,\n"))

    assert main([str(deck), "-o", str(tmp_path / "x.inp")]) == 0
    assert "MAT1 x1, PSOLID x1" in capsys.readouterr().err


def test_main_writes_cdb_from_extension(tmp_path, capsys):
    out = tmp_path / "one_hex.cdb"

    assert main([str(ONE_HEX), "-o", str(out)]) == 0

    written = out.read_text(encoding="ascii").splitlines()
    clock = written[0][-8:]                 # HH:MM:SS in the release line
    assert written == format_cdb(read_fem(ONE_HEX), clock)
    assert "(cdb)" in capsys.readouterr().out


def test_convert_rejects_unknown_format(tmp_path):
    with pytest.raises(ValueError, match="unknown format"):
        convert(ONE_HEX, tmp_path / "x.vtk", "vtk")


@pytest.mark.parametrize("name", ["tet_penta_linear_free.fem", "tet_penta_quadratic_free.fem"])
def test_tet_and_penta_bdf_reads_back(tmp_path, name):
    out = tmp_path / "out.bdf"
    assert main([str(DATA / name), "-o", str(out)]) == 0
    assert read_fem(out) == read_fem(DATA / name)
