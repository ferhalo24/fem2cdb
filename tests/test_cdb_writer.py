"""Tests for the blocked CDB writer.

``_read_cdb`` reads the blocks back with the fixed field widths of their
Fortran format lines, the way Ansys does, so the tests check the column
layout and not just the text.
"""

from pathlib import Path

import pytest

from fem2cdb.core.element_map import ansys_nodes
from fem2cdb.inout.cdb_writer import format_cdb, write_cdb
from fem2cdb.inout.fem_reader import read_fem
from fem2cdb.mesh import Element, Mesh, Node

DATA = Path(__file__).parent / "data"


def _fields(line, width):
    return [line[i : i + width] for i in range(0, len(line), width)]


def _read_cdb(lines):
    """Parse NBLOCK / EBLOCK / CMBLOCK into plain dicts."""
    nodes, elements, components, ets = {}, {}, {}, {}
    it = iter(lines)
    for line in it:
        if line.startswith("ET,"):
            _, num, code = line.split(",")
            ets[int(num)] = int(code)
        elif line.startswith("NBLOCK"):
            assert next(it) == "(3i9,6e21.13e3)"
            for row in it:
                if row.startswith("N,R5.3,LOC"):
                    break
                nid, solid, loc = (int(f) for f in _fields(row[:27], 9))
                xyz = tuple(float(f) for f in _fields(row[27:], 21))
                assert (solid, loc) == (0, 0) and len(xyz) == 3
                nodes[nid] = xyz
        elif line.startswith("EBLOCK"):
            assert next(it) == "(19i9)"
            for row in it:
                values = [int(f) for f in _fields(row, 9)]
                if values == [-1]:
                    break
                assert len(values) <= 19
                count = values[8]
                node_ids = values[11:]
                while len(node_ids) < count:
                    node_ids += [int(f) for f in _fields(next(it), 9)]
                assert len(node_ids) == count
                elements[values[10]] = {
                    "mat": values[0], "type": values[1], "real": values[2],
                    "sec": values[3], "esys": values[4], "nodes": tuple(node_ids),
                }
        elif line.startswith("CMBLOCK"):
            name, kind, count = (p.strip() for p in line.split("!")[0].split(",")[1:4])
            assert kind == "ELEM" and next(it) == "(8i10)"
            values = []
            while len(values) < int(count):
                values += [int(f) for f in _fields(next(it), 10)]
            ids = []
            for v in values:
                if v < 0:
                    ids += range(ids[-1] + 1, -v + 1)
                else:
                    ids.append(v)
            components[name] = ids
    return ets, nodes, elements, components


def test_one_hex(tmp_path):
    mesh = read_fem(DATA / "one_hex_free.fem")
    lines = format_cdb(mesh)

    assert lines[:3] == ["/COM,Written by fem2cdb: mesh only (nodes, elements, components)",
                         "/PREP7", "/NOPR"]
    assert lines[3] == "ET,       1,185"
    assert lines[4] == "NBLOCK,6,SOLID,         8,         8"
    assert lines[6] == ("        1        0        0"
                        " 0.0000000000000E+000 0.0000000000000E+000 0.0000000000000E+000")
    assert lines[9] == ("        4        0        0"
                        " 1.0000000000000E-014 1.0000000000000E+001 0.0000000000000E+000")
    assert "N,R5.3,LOC,       -1," in lines
    i = lines.index("EBLOCK,19,SOLID,         1,         1")
    assert lines[i + 1] == "(19i9)"
    assert lines[i + 2] == ("        1        1        1        1        0        0        0        0"
                            "        8        0        1"
                            "        1        2        3        4        5        6        7        8")
    assert lines[i + 3] == "       -1"
    assert lines[i + 4] == "CMBLOCK,C_3D    ,ELEM,       1  ! users element component definition"
    assert lines[i + 5 :] == ["(8i10)", "         1", "/GOPR", "FINISH"]

    out = tmp_path / "one_hex.cdb"
    write_cdb(mesh, out)
    assert out.read_text(encoding="ascii").splitlines() == lines


def test_blocks_read_back_with_fixed_widths():
    mesh = read_fem(DATA / "one_hex_free.fem")
    ets, nodes, elements, components = _read_cdb(format_cdb(mesh))

    assert ets == {1: 185}
    assert nodes == {n.id: pytest.approx(n.xyz) for n in mesh.nodes.values()}
    assert elements[1] == {"mat": 1, "type": 1, "real": 1, "sec": 1, "esys": 0,
                           "nodes": (1, 2, 3, 4, 5, 6, 7, 8)}
    assert components == {"C_3D": [1]}


def _mixed_mesh():
    mesh = Mesh()
    for i in range(1, 21):
        mesh.add_node(Node(i, (float(i), -0.5 * i, 1.0e-14 * i)))
    mesh.add_node(Node(123456789, (-1.0e5, 2.5e-3, 0.0)))
    hex20 = (*range(1, 9), 9, 0, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20)
    mesh.add_element(Element(7, "CHEXA", hex20, component=1))
    for eid in (1, 2, 3, 5):
        mesh.add_element(Element(eid, "CHEXA", tuple(range(1, 9)), component=1))
    mesh.add_element(Element(4, "CHEXA", tuple(range(1, 9)), component=2))
    mesh.add_element(Element(9, "CHEXA", tuple(range(1, 9))))
    mesh.components.update({1: "solid part", 2: "SOLID-PART"})
    return mesh


def test_mixed_linear_and_quadratic_hexes():
    mesh = _mixed_mesh()
    lines = format_cdb(mesh)
    ets, nodes, elements, components = _read_cdb(lines)

    assert ets == {1: 185, 2: 186}
    assert nodes[123456789] == pytest.approx((-1.0e5, 2.5e-3, 0.0))
    assert set(elements) == {1, 2, 3, 4, 5, 7, 9}
    hex20 = elements[7]
    assert hex20["type"] == 2
    assert hex20["nodes"] == ansys_nodes(mesh.elements[7])
    assert hex20["nodes"][9] == 0          # blank G10 stays 0
    assert elements[1]["type"] == 1
    assert components == {"solid_part": [1, 2, 3, 5, 7], "SOLID_PART_2": [4]}


def test_quadratic_hex_continues_on_second_line():
    lines = format_cdb(_mixed_mesh())
    i = next(k for k, l in enumerate(lines) if l.startswith("EBLOCK"))
    rows = lines[i + 2 :]
    first = next(r for r in rows if int(r[90:99]) == 7)
    second = rows[rows.index(first) + 1]
    assert len(first) == 19 * 9 and len(second) == 12 * 9
    assert int(first[72:81]) == 20                     # node count


def test_cmblock_writes_runs_as_negative_ends():
    mesh = _mixed_mesh()
    lines = format_cdb(mesh)
    i = lines.index("CMBLOCK,solid_part,ELEM,       4  ! users element component definition")
    assert lines[i + 1 : i + 3] == ["(8i10)", "         1        -3         5         7"]


def test_cmblock_wraps_at_eight_values():
    mesh = Mesh()
    for i in range(1, 9):
        mesh.add_node(Node(i, (0.0, 0.0, 0.0)))
    for eid in range(1, 40, 2):           # 20 isolated IDs
        mesh.add_element(Element(eid, "CHEXA", tuple(range(1, 9)), component=1))
    mesh.components[1] = "odd"

    lines = format_cdb(mesh)
    i = lines.index("CMBLOCK,odd     ,ELEM,      20  ! users element component definition")
    assert [len(l) for l in lines[i + 2 : i + 5]] == [80, 80, 40]
    assert _read_cdb(lines)[3] == {"odd": list(range(1, 40, 2))}


def test_errors():
    mesh = Mesh()
    mesh.add_node(Node(1, (1.0, 0.0, 0.0), cp=3))
    with pytest.raises(ValueError, match="to_global"):
        format_cdb(mesh)

    mesh = Mesh()
    mesh.add_node(Node(10**9, (0.0, 0.0, 0.0)))
    with pytest.raises(ValueError, match="does not fit"):
        format_cdb(mesh)

    mesh = Mesh()
    mesh.add_node(Node(1, (float("inf"), 0.0, 0.0)))
    with pytest.raises(ValueError, match="non-finite"):
        format_cdb(mesh)
