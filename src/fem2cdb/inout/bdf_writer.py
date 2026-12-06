"""Write the mesh of a Mesh as a free-field Nastran .bdf deck.

Mesh only: CORD2R/C/S, GRID, CHEXA, CPENTA and CTETRA. No properties, materials, loads or
BCs; those are set up in Ansys. The deck is free-field (comma separated),
the same style ``fem_reader.py`` reads, so a written deck reads back into
an equal Mesh.

Elements are written grouped by component, each group preceded by the
HyperMesh comment ``$HMCOMP ID n`` and followed by ``$HMNAME COMP n"name"``,
so component grouping survives a round trip. Blank midside nodes are
stored as 0 in the Mesh and written as 0 (valid Nastran for G9-G20).
"""

from __future__ import annotations

import math
from collections.abc import Iterator, Sequence
from pathlib import Path

from fem2cdb.inout.nastran_fields import DATA_FIELDS_PER_LINE
from fem2cdb.mesh import CoordSystem, Element, Mesh, Node

_SUPPORTED_ELEMENTS = ("CHEXA", "CPENTA", "CTETRA")


def _real(value: float) -> str:
    """Shortest text that reads back to exactly the same float."""
    if not math.isfinite(value):
        raise ValueError(f"cannot write non-finite real {value!r}")
    return repr(float(value))


def _int_or_blank(value: int) -> str:
    """0 as a blank field (default CP / CD / RID), else the integer."""
    return "" if value == 0 else str(value)


def _card(name: str, fields: Sequence[str]) -> Iterator[str]:
    """Free-field lines of one card, 8 data fields per line, ``+``
    continuations. Trailing blank fields are dropped."""
    fields = list(fields)
    while fields and fields[-1] == "":
        fields.pop()
    first = True
    for i in range(0, max(len(fields), 1), DATA_FIELDS_PER_LINE):
        chunk = fields[i : i + DATA_FIELDS_PER_LINE]
        yield ",".join([name if first else "+", *chunk])
        first = False


def _cord2_lines(cs: CoordSystem) -> Iterator[str]:
    values = [*cs.a, *cs.b, *cs.c]
    return _card(f"CORD2{cs.kind}", [str(cs.id), _int_or_blank(cs.rid), *map(_real, values)])


def _grid_lines(node: Node) -> Iterator[str]:
    return _card("GRID", [
        str(node.id), _int_or_blank(node.cp), *map(_real, node.xyz), _int_or_blank(node.cd),
    ])


def _element_lines(element: Element) -> Iterator[str]:
    if element.etype not in _SUPPORTED_ELEMENTS:
        raise ValueError(f"element {element.id}: {element.etype} is not supported by the .bdf writer")
    return _card(element.etype, [str(element.id), str(element.pid), *map(str, element.nodes)])


def format_bdf(mesh: Mesh) -> list[str]:
    """Lines (without line endings) of a .bdf deck for ``mesh``."""
    lines = ["$ Written by fem2cdb: mesh only (nodes, elements, coordinate systems).", "BEGIN BULK"]

    for _, cs in sorted(mesh.coord_systems.items()):
        lines.extend(_cord2_lines(cs))
    for _, node in sorted(mesh.nodes.items()):
        lines.extend(_grid_lines(node))

    # Elements without a component first (before any $HMCOMP), then by component.
    for element in mesh.elements_in_component(None):
        lines.extend(_element_lines(element))
    used = {e.component for e in mesh.elements.values()} - {None}
    for comp in sorted(used | set(mesh.components)):
        lines.append(f"$HMCOMP ID {comp:>21}")
        for element in mesh.elements_in_component(comp):
            lines.extend(_element_lines(element))
        name = mesh.components.get(comp, f"COMP_{comp}")
        lines.append(f'$HMNAME COMP {comp:>19}"{name}"')

    lines.append("ENDDATA")
    return lines


def write_bdf(mesh: Mesh, path: str | Path) -> None:
    """Write ``mesh`` to a free-field .bdf file."""
    with open(path, "w", encoding="utf-8") as f:
        f.writelines(line + "\n" for line in format_bdf(mesh))
