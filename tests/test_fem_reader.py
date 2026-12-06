"""Tests for the .fem reader (GRID, CHEXA, CORD2x, HyperMesh components)."""

from collections import Counter
from pathlib import Path

import pytest

from fem2cdb.inout.fem_reader import parse_fem, read_fem

DATA = Path(__file__).parent / "data"


def deck(*bulk):
    return ["BEGIN BULK", *bulk, "ENDDATA"]


def test_one_hex_free():
    mesh = read_fem(DATA / "one_hex_free.fem")

    assert sorted(mesh.nodes) == list(range(1, 9))
    assert mesh.nodes[2].xyz == (10.0, 0.0, 0.0)
    assert mesh.nodes[4].xyz == pytest.approx((1.0e-14, 10.0, 0.0))
    assert all(n.cp == 0 and n.cd == 0 for n in mesh.nodes.values())

    (hexa,) = mesh.elements.values()
    assert hexa.id == 1 and hexa.etype == "CHEXA"
    assert hexa.nodes == (1, 2, 3, 4, 5, 6, 7, 8)
    assert hexa.pid == 0
    assert hexa.component == 2
    assert mesh.components == {2: "3D"}


def test_components_group_elements_and_default_names():
    mesh = parse_fem(deck(
        *[f"GRID,{i},,0.,0.,0." for i in range(1, 9)],
        "$HMCOMP ID                     7",
        "CHEXA,1,0,1,2,3,4,5,6,", "+,7,8,",
        "$HMCOMP ID                     9",
        "CHEXA,2,0,1,2,3,4,5,6,", "+,7,8,",
        '$HMNAME COMP                   7"solid part"',
    ))
    assert mesh.elements[1].component == 7
    assert mesh.elements[2].component == 9
    assert mesh.components == {7: "solid part", 9: "COMP_9"}


def test_element_without_component():
    mesh = parse_fem(deck("CHEXA,1,3,1,2,3,4,5,6,", "+,7,8,"))
    assert mesh.elements[1].component is None
    assert mesh.elements[1].pid == 3


def test_grid_cp_cd_and_blank_coordinates():
    mesh = parse_fem(deck("GRID,5,2,1.0,,3.0,4"))
    node = mesh.nodes[5]
    assert node.xyz == (1.0, 0.0, 3.0)
    assert (node.cp, node.cd) == (2, 4)


def test_chexa20_with_blank_midside_nodes():
    mesh = parse_fem(deck(
        "CHEXA,1,0,1,2,3,4,5,6,",
        "+,7,8,9,,11,12,13,14,",
        "+,15,16",
    ))
    nodes = mesh.elements[1].nodes
    assert len(nodes) == 20
    assert nodes[:10] == (1, 2, 3, 4, 5, 6, 7, 8, 9, 0)
    assert nodes[16:] == (0, 0, 0, 0)


def test_chexa_missing_corner_raises():
    with pytest.raises(ValueError, match="8 corner nodes"):
        parse_fem(deck("CHEXA,1,0,1,2,3,4,5,6,", "+,7,"))


def test_cord2_read_and_other_cards_skipped():
    skipped = Counter()
    mesh = parse_fem(deck(
        "CORD2C,3,0,1.,2.,3.,1.,2.,4.,",
        "+,2.,2.,3.",
        "PSOLID,1,1",
        "MAT1,1,210000.,,0.3",
        "FORCE,1,1,0,1.0,1.,0.,0.",
    ), skipped)
    cs = mesh.coord_systems[3]
    assert (cs.kind, cs.rid) == ("C", 0)
    assert cs.a == (1.0, 2.0, 3.0) and cs.b == (1.0, 2.0, 4.0) and cs.c == (2.0, 2.0, 3.0)
    assert skipped == Counter({"PSOLID": 1, "MAT1": 1, "FORCE": 1})


def test_duplicate_grid_raises():
    with pytest.raises(ValueError, match="duplicate node ID 1"):
        parse_fem(deck("GRID,1,,0.,0.,0.", "GRID,1,,1.,0.,0."))


def test_tet_and_penta_linear_from_hypermesh():
    mesh = read_fem(DATA / "tet_penta_linear_free.fem")
    tet, penta = mesh.elements[181], mesh.elements[127]
    assert tet.etype == "CTETRA" and tet.nodes == (70, 49, 55, 72)
    assert penta.etype == "CPENTA" and penta.nodes == (7, 8, 6, 73, 74, 75)
    assert (tet.component, penta.component) == (2, 1)
    assert tet.pid == penta.pid == 0
    assert mesh.nodes[6].xyz == pytest.approx((1.7763568394003e-15, 10.0, 0.0))


def test_tet_and_penta_quadratic_continuations():
    mesh = read_fem(DATA / "tet_penta_quadratic_free.fem")
    tet, penta = mesh.elements[181], mesh.elements[127]
    assert tet.nodes == (70, 49, 55, 72, 359, 358, 386, 451, 360, 387)
    assert penta.nodes == (
        7, 8, 6, 73, 74, 75, 157, 154, 153, 158, 163, 156, 458, 463, 459,
    )
    assert mesh.components == {2: "Tetra", 1: "Penta"}


def test_quadratic_tet_and_penta_blank_midsides_padded():
    mesh = parse_fem(deck(
        "CTETRA,1,0,1,2,3,4,5,,",
        "+,7,",
        "CPENTA,2,0,1,2,3,4,5,6,",
        "+,7,8,9,",
    ))
    assert mesh.elements[1].nodes == (1, 2, 3, 4, 5, 0, 7, 0, 0, 0)
    assert mesh.elements[2].nodes == (1, 2, 3, 4, 5, 6, 7, 8, 9, 0, 0, 0, 0, 0, 0)


def test_tet_and_penta_errors():
    with pytest.raises(ValueError, match="CTETRA 1 needs 4 corner nodes"):
        parse_fem(deck("CTETRA,1,0,1,2,3"))
    with pytest.raises(ValueError, match="CPENTA 1 needs 6 corner nodes"):
        parse_fem(deck("CPENTA,1,0,1,2,3,4,,6"))
    with pytest.raises(ValueError, match="more than 10 nodes"):
        parse_fem(deck("CTETRA,1,0,1,2,3,4,5,6,", "+,7,8,9,10,11"))
