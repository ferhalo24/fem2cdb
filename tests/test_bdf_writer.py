"""Tests for the .bdf writer: round trips through the .fem reader."""

from pathlib import Path

import pytest

from fem2cdb.inout.bdf_writer import format_bdf, write_bdf
from fem2cdb.inout.fem_reader import parse_fem, read_fem
from fem2cdb.mesh import CoordSystem, Element, Mesh, Node

DATA = Path(__file__).parent / "data"


def test_round_trip_one_hex_free(tmp_path):
    original = read_fem(DATA / "one_hex_free.fem")
    out = tmp_path / "one_hex.bdf"

    write_bdf(original, out)
    again = read_fem(out)

    assert again == original


def test_format_one_hex():
    lines = format_bdf(read_fem(DATA / "one_hex_free.fem"))

    assert lines[1] == "BEGIN BULK"
    assert lines[-1] == "ENDDATA"
    assert "GRID,2,,10.0,0.0,0.0" in lines
    assert "GRID,4,,1e-14,10.0,0.0" in lines
    i = lines.index("CHEXA,1,0,1,2,3,4,5,6")
    assert lines[i + 1] == "+,7,8"
    assert lines[i - 1].split() == ["$HMCOMP", "ID", "2"]
    assert lines[i + 2].endswith('2"3D"')


def test_round_trip_quadratic_hex_with_blank_midsides():
    mesh = Mesh()
    for i in range(1, 21):
        mesh.add_node(Node(i, (float(i), 0.5 * i, -i / 3)))
    nodes = (*range(1, 9), 9, 0, 11, 0, 13, 14, 0, 16, 17, 0, 0, 20)
    mesh.add_element(Element(5, "CHEXA", nodes, pid=3, component=1))
    mesh.components[1] = "quad hex"

    again = parse_fem(format_bdf(mesh))

    assert again == mesh
    assert again.elements[5].nodes[9] == 0


def test_round_trip_all_midsides_blank_keeps_20_nodes():
    mesh = Mesh()
    for i in range(1, 9):
        mesh.add_node(Node(i, (0.0, 0.0, 0.0)))
    mesh.add_element(Element(1, "CHEXA", (*range(1, 9), *[0] * 12), component=4))
    mesh.components[4] = "COMP_4"

    assert parse_fem(format_bdf(mesh)) == mesh


def test_round_trip_coord_systems_and_cp_cd():
    mesh = Mesh()
    mesh.add_coord_system(CoordSystem(1, "R", 0, (1.0, 2.0, 3.0), (1.0, 2.0, 4.0), (2.0, 2.0, 3.0)))
    mesh.add_coord_system(CoordSystem(2, "C", 1, (0.0, 0.0, 0.0), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0)))
    mesh.add_coord_system(CoordSystem(3, "S", 0, (0.0, 0.0, 0.0), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0)))
    mesh.add_node(Node(1, (5.0, 30.0, 1.5), cp=2, cd=1))
    mesh.add_node(Node(2, (1.0, 45.0, 60.0), cp=3))

    lines = format_bdf(mesh)
    again = parse_fem(lines)

    assert again == mesh
    assert "CORD2C,2,1,0.0,0.0,0.0,0.0,0.0,1.0" in lines


def test_elements_without_component_come_before_any_hmcomp():
    mesh = Mesh()
    for i in range(1, 9):
        mesh.add_node(Node(i, (0.0, 0.0, 0.0)))
    mesh.add_element(Element(1, "CHEXA", tuple(range(1, 9))))
    mesh.add_element(Element(2, "CHEXA", tuple(range(1, 9)), component=7))
    mesh.components[7] = "COMP_7"

    assert parse_fem(format_bdf(mesh)) == mesh


def test_unsupported_element_and_non_finite_real_raise():
    mesh = Mesh()
    mesh.add_element(Element(1, "CPYRAM", (1, 2, 3, 4, 5)))
    with pytest.raises(ValueError, match="CPYRAM"):
        format_bdf(mesh)

    mesh = Mesh()
    mesh.add_node(Node(1, (float("nan"), 0.0, 0.0)))
    with pytest.raises(ValueError, match="non-finite"):
        format_bdf(mesh)
