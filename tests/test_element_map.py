"""Tests for the Nastran -> Ansys element map.

The geometric midside test is the guard for the node-order tables: it
builds each element in Nastran order with every midside node placed at the
midpoint of its Nastran edge, maps it, and checks that every Ansys midside
node lands on the midpoint of the edge Ansys defines for that slot. The
edge definitions below are written independently from the documentation
of each program, not derived from the tables under test.
"""

import pytest

from fem2cdb.core.element_map import MAPPINGS, ansys_nodes, mapping_for, type_numbers
from fem2cdb.mesh import Element

# Nastran: corner node count and, per midside slot, the (1-based) corners.
NASTRAN_EDGES = {
    "CHEXA": (8, [
        (1, 2), (2, 3), (3, 4), (4, 1),      # G9-G12
        (1, 5), (2, 6), (3, 7), (4, 8),      # G13-G16
        (5, 6), (6, 7), (7, 8), (8, 5),      # G17-G20
    ]),
}

# Ansys: corner node count and, per midside slot, the (1-based) corners.
ANSYS_EDGES = {
    "SOLID185": (8, []),
    "SOLID186": (8, [
        (1, 2), (2, 3), (3, 4), (4, 1),      # Q R S T
        (5, 6), (6, 7), (7, 8), (8, 5),      # U V W X
        (1, 5), (2, 6), (3, 7), (4, 8),      # Y Z A B
    ]),
}

# Distorted corners, all distinct, so no midpoint is shared by two edges.
CORNERS = [
    (0.0, 0.0, 0.0), (10.0, 0.5, 0.2), (11.0, 9.0, -0.3), (-0.4, 10.5, 0.1),
    (0.3, -0.2, 9.0), (9.5, 0.1, 10.4), (10.6, 10.2, 11.0), (0.2, 9.7, 10.1),
]


def _mid(p, q):
    return tuple((a + b) / 2 for a, b in zip(p, q))


@pytest.mark.parametrize("key", sorted(MAPPINGS))
def test_geometric_midside(key):
    card, nnodes = key
    mapping = MAPPINGS[key]
    n_corners, nastran_edges = NASTRAN_EDGES[card]
    assert n_corners == len(CORNERS)

    # Element in Nastran order, coordinates by node ID (ID = slot + 1).
    xyz = {i + 1: c for i, c in enumerate(CORNERS)}
    for slot, (a, b) in enumerate(nastran_edges[: nnodes - n_corners], start=n_corners + 1):
        xyz[slot] = _mid(xyz[a], xyz[b])
    element = Element(1, card, tuple(range(1, nnodes + 1)))

    mapped = ansys_nodes(element)
    a_corners, a_edges = ANSYS_EDGES[mapping.ansys_type]
    assert len(mapped) == a_corners + len(a_edges) == nnodes
    assert sorted(mapped) == list(range(1, nnodes + 1))

    for slot in range(a_corners):
        assert xyz[mapped[slot]] == CORNERS[slot]
    for slot, (a, b) in enumerate(a_edges, start=a_corners):
        expected = _mid(xyz[mapped[a - 1]], xyz[mapped[b - 1]])
        assert xyz[mapped[slot]] == pytest.approx(expected), f"Ansys slot {slot + 1}"


def test_blank_midside_stays_zero():
    nodes = (*range(1, 9), 9, 0, 11, 12, 13, 14, 15, 0, 17, 18, 19, 20)
    mapped = ansys_nodes(Element(1, "CHEXA", nodes))
    # G10 (edge 2-3) -> R, slot 10; G16 (edge 4-8) -> B, slot 20.
    assert mapped[9] == 0 and mapped[19] == 0
    assert mapped.count(0) == 2


def test_types_and_numbers():
    hex8 = Element(1, "CHEXA", tuple(range(1, 9)))
    hex20 = Element(2, "CHEXA", tuple(range(1, 21)))
    assert mapping_for(hex8).ansys_type == "SOLID185"
    assert mapping_for(hex20).ansys_type == "SOLID186"
    assert type_numbers([hex20, hex8]) == {"SOLID185": 1, "SOLID186": 2}
    assert type_numbers([hex20]) == {"SOLID186": 1}


def test_unsupported_raises():
    with pytest.raises(ValueError, match="CTETRA"):
        mapping_for(Element(1, "CTETRA", (1, 2, 3, 4)))
    with pytest.raises(ValueError, match="12 nodes"):
        mapping_for(Element(1, "CHEXA", tuple(range(1, 13))))
