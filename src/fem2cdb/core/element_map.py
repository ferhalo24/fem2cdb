"""Nastran element cards -> Ansys element types and node order.

Each mapping gives the Ansys element type and, for every Ansys node slot,
the index of the Nastran node that goes there (``order[ansys_slot] =
nastran_index``).

CHEXA (Nastran)
    G1-G4    bottom corners       G5-G8    top corners
    G9-G12   bottom edges 1-2, 2-3, 3-4, 4-1
    G13-G16  vertical edges 1-5, 2-6, 3-7, 4-8
    G17-G20  top edges 5-6, 6-7, 7-8, 8-5

SOLID185 / SOLID186 (Ansys)
    I J K L  bottom corners       M N O P  top corners
    Q R S T  bottom edges I-J, J-K, K-L, L-I
    U V W X  top edges M-N, N-O, O-P, P-M
    Y Z A B  vertical edges I-M, J-N, K-O, L-P

So Ansys puts the top edges before the vertical ones; Nastran does the
opposite. A blank Nastran midside node is 0 in the Mesh and stays 0: Ansys
reads a 0 midside node as "no midside node on this edge".

DO NOT change these tables unless the geometric midside test in
``tests/test_element_map.py`` passes for every element type.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from fem2cdb.mesh import Element


@dataclass(frozen=True)
class ElementMapping:
    ansys_type: str
    order: tuple[int, ...]


_HEX8 = tuple(range(8))
_HEX20 = (
    *range(8),          # I..P   <- G1..G8
    8, 9, 10, 11,       # Q R S T <- G9..G12  (bottom edges)
    16, 17, 18, 19,     # U V W X <- G17..G20 (top edges)
    12, 13, 14, 15,     # Y Z A B <- G13..G16 (vertical edges)
)

# (Nastran card, number of nodes) -> mapping
MAPPINGS: dict[tuple[str, int], ElementMapping] = {
    ("CHEXA", 8): ElementMapping("SOLID185", _HEX8),
    ("CHEXA", 20): ElementMapping("SOLID186", _HEX20),
}


def mapping_for(element: Element) -> ElementMapping:
    """The Ansys mapping of one element. Raises ValueError if unsupported."""
    key = (element.etype, len(element.nodes))
    if key not in MAPPINGS:
        raise ValueError(
            f"element {element.id}: {element.etype} with {len(element.nodes)} nodes "
            "has no Ansys mapping"
        )
    return MAPPINGS[key]


def ansys_nodes(element: Element) -> tuple[int, ...]:
    """The element's node IDs in Ansys order (0 = missing midside node)."""
    order = mapping_for(element).order
    return tuple(element.nodes[i] for i in order)


def type_numbers(elements: Iterable[Element]) -> dict[str, int]:
    """Ansys element type numbers (ET) for the types used, 1, 2, ... in
    alphabetical order of the Ansys type name."""
    names = sorted({mapping_for(e).ansys_type for e in elements})
    return {name: i for i, name in enumerate(names, start=1)}
