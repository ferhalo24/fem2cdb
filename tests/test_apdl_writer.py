"""Tests for the APDL (.inp) writer."""

from pathlib import Path

import pytest

from fem2cdb.inout.ansys_common import ansys_name
from fem2cdb.inout.apdl_writer import format_apdl, write_apdl
from fem2cdb.inout.fem_reader import read_fem
from fem2cdb.mesh import Element, Mesh, Node

DATA = Path(__file__).parent / "data"


def test_one_hex(tmp_path):
    mesh = read_fem(DATA / "one_hex_free.fem")
    lines = format_apdl(mesh)

    assert lines[1:4] == ["/NOPR", "/PREP7", "ET,1,SOLID185"]
    assert lines[-1] == "/GOPR"
    assert "N,2,10.0,0.0,0.0" in lines
    assert "N,4,1e-14,10.0,0.0" in lines
    assert "TYPE,1" in lines
    assert "EN,1,1,2,3,4,5,6,7,8" in lines
    assert not any(l.startswith("EMORE") for l in lines)
    i = lines.index("CM,C_3D,ELEM")
    assert lines[i - 2 : i] == ["ESEL,NONE", "ESEL,A,ELEM,,1,1"]
    assert lines[i + 1] == "ALLSEL,ALL"

    out = tmp_path / "one_hex.inp"
    write_apdl(mesh, out)
    assert out.read_text(encoding="utf-8").splitlines() == lines


def _hex20_mesh():
    mesh = Mesh()
    for i in range(1, 21):
        mesh.add_node(Node(i, (float(i), 0.0, 0.0)))
    nodes = (*range(1, 9), 9, 0, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20)
    mesh.add_element(Element(7, "CHEXA", nodes, component=1))
    mesh.add_element(Element(3, "CHEXA", tuple(range(1, 9)), component=1))
    mesh.add_element(Element(4, "CHEXA", tuple(range(1, 9)), component=2))
    mesh.add_element(Element(5, "CHEXA", tuple(range(1, 9)), component=1))
    mesh.components.update({1: "solid part", 2: "SOLID-PART"})
    return mesh


def test_quadratic_hex_uses_emore_in_ansys_order():
    lines = format_apdl(_hex20_mesh())

    assert lines[3:5] == ["ET,1,SOLID185", "ET,2,SOLID186"]
    i = lines.index("EN,7,1,2,3,4,5,6,7,8")
    # Q R S T U V W X <- G9 G10 G11 G12 G17 G18 G19 G20; blank G10 stays 0.
    assert lines[i + 1] == "EMORE,9,0,11,12,17,18,19,20"
    # Y Z A B <- G13 G14 G15 G16
    assert lines[i + 2] == "EMORE,13,14,15,16"
    assert lines[i - 1] == "TYPE,2"


def test_components_use_id_ranges_and_unique_names():
    lines = format_apdl(_hex20_mesh())

    i = lines.index("CM,solid_part,ELEM")
    assert lines[i - 4 : i] == [
        "ESEL,NONE", "ESEL,A,ELEM,,3,3", "ESEL,A,ELEM,,5,5", "ESEL,A,ELEM,,7,7",
    ]
    assert "CM,SOLID_PART_2,ELEM" in lines


def test_consecutive_ids_collapse_to_one_range():
    mesh = Mesh()
    for i in range(1, 9):
        mesh.add_node(Node(i, (0.0, 0.0, 0.0)))
    for eid in (1, 2, 3, 4, 10):
        mesh.add_element(Element(eid, "CHEXA", tuple(range(1, 9)), component=1))
    mesh.components[1] = "all"

    lines = format_apdl(mesh)

    i = lines.index("CM,all,ELEM")
    assert lines[i - 2 : i] == ["ESEL,A,ELEM,,1,4", "ESEL,A,ELEM,,10,10"]


def test_ansys_name():
    taken = set()
    assert ansys_name("3D", taken) == "C_3D"
    assert ansys_name("my part.1", taken) == "my_part_1"
    assert ansys_name("MY_PART_1", taken) == "MY_PART_1_2"
    assert len(ansys_name("x" * 40, taken)) == 32
    assert ansys_name("", taken) == "COMP"


def test_nodes_must_be_global():
    mesh = Mesh()
    mesh.add_node(Node(1, (1.0, 0.0, 0.0), cp=5))
    with pytest.raises(ValueError, match="to_global"):
        format_apdl(mesh)
