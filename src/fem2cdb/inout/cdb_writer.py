"""Write a Mesh as an Ansys blocked CDB file (the format of CDWRITE,DB).

Mesh only: ET, NBLOCK, EBLOCK (solid format) and one element CMBLOCK per
HyperMesh component. No materials, real constants, sections, loads or BCs;
those are set up in Ansys. Every element gets material 1, real constant 1
and section 1, as CDWRITE writes for a mesh without attributes.

The layout follows CDWRITE's output so Workbench External Model accepts it
with "Check Valid Blocked CDB File" on::

    ET,       1,185
    NBLOCK,6,SOLID,     max,   count
    (3i9,6e21.13e3)
            1        0        0 1.0000000000000E+001 0.0000000000000E+000 ...
    N,R5.3,LOC,       -1,
    EBLOCK,19,SOLID,    max,   count
    (19i9)
            1        1        1        1        0        0        0        0        8        0      101        1 ...
           -1
    CMBLOCK,NAME    ,ELEM,       2  ! users element component definition
    (8i10)
           101     -1100

EBLOCK solid-format fields: material, type, real, section, ESYS, birth/
death, solid model ref, shape flag, node count, unused, element ID, then
the nodes; nodes past the 8th go on continuation lines. CMBLOCK lists IDs
with a run ``a..b`` written as ``a, -b``.

Nodes must already be in the global system (CP = 0); convert them first
with ``core.coordinates.to_global``.
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterator, Sequence
from pathlib import Path

from fem2cdb.core.element_map import ansys_nodes, mapping_for, type_numbers
from fem2cdb.inout.ansys_common import element_components, id_ranges, require_global
from fem2cdb.mesh import Mesh

_INT_WIDTH = 9                  # i9 in NBLOCK and EBLOCK
_MAX_ID = 10**_INT_WIDTH - 1
_EBLOCK_FIELDS = 19             # (19i9)
_EBLOCK_HEADER_FIELDS = 11      # fields before the node list
_CM_PER_LINE = 8                # (8i10)
_CM_WIDTH = 10


def _e21(value: float) -> str:
    """Fortran e21.13e3: ``-1.7763568394003E-015`` right-justified in 21."""
    if not math.isfinite(value):
        raise ValueError(f"cannot write non-finite real {value!r}")
    mantissa, exponent = f"{value:.13E}".split("E")
    return f"{mantissa}E{int(exponent):+04d}".rjust(21)


def _ints(values: Sequence[int], width: int = _INT_WIDTH) -> str:
    return "".join(f"{v:{width}d}" for v in values)


def _check_id(kind: str, ident: int) -> None:
    if not 0 < ident <= _MAX_ID:
        raise ValueError(f"{kind} ID {ident} does not fit a blocked CDB (1..{_MAX_ID})")


def _et_number(ansys_type: str) -> int:
    """``"SOLID185"`` -> 185, the routine number ET takes."""
    m = re.search(r"(\d+)$", ansys_type)
    if not m:
        raise ValueError(f"no element routine number in {ansys_type!r}")
    return int(m.group(1))


def _nblock(mesh: Mesh) -> Iterator[str]:
    nodes = [n for _, n in sorted(mesh.nodes.items())]
    max_id = nodes[-1].id if nodes else 0
    yield f"NBLOCK,6,SOLID,{max_id:10d},{len(nodes):10d}"
    yield "(3i9,6e21.13e3)"
    for node in nodes:
        _check_id("node", node.id)
        yield _ints((node.id, 0, 0)) + "".join(map(_e21, node.xyz))
    yield "N,R5.3,LOC,       -1,"


def _eblock(mesh: Mesh, types: dict[str, int]) -> Iterator[str]:
    elements = [e for _, e in sorted(mesh.elements.items())]
    max_id = elements[-1].id if elements else 0
    yield f"EBLOCK,19,SOLID,{max_id:10d},{len(elements):10d}"
    yield "(19i9)"
    first_line = _EBLOCK_FIELDS - _EBLOCK_HEADER_FIELDS
    for element in elements:
        _check_id("element", element.id)
        nodes = ansys_nodes(element)
        etype = types[mapping_for(element).ansys_type]
        header = (1, etype, 1, 1, 0, 0, 0, 0, len(nodes), 0, element.id)
        yield _ints(header + nodes[:first_line])
        rest = nodes[first_line:]
        for i in range(0, len(rest), _EBLOCK_FIELDS):
            yield _ints(rest[i : i + _EBLOCK_FIELDS])
    yield _ints((-1,))


def _cmblock(name: str, ids: Sequence[int]) -> Iterator[str]:
    values: list[int] = []
    for a, b in id_ranges(ids):
        values += [a] if a == b else [a, -b]
    yield f"CMBLOCK,{name:<8},ELEM,{len(values):8d}  ! users element component definition"
    yield "(8i10)"
    for i in range(0, len(values), _CM_PER_LINE):
        yield _ints(values[i : i + _CM_PER_LINE], _CM_WIDTH)


def format_cdb(mesh: Mesh) -> list[str]:
    """Lines (without line endings) of a blocked CDB file for ``mesh``."""
    require_global(mesh)
    types = type_numbers(mesh.elements.values())

    lines = [
        "/COM,Written by fem2cdb: mesh only (nodes, elements, components)",
        "/PREP7",
        "/NOPR",
    ]
    lines += [f"ET,{num:8d},{_et_number(name)}" for name, num in types.items()]
    lines += _nblock(mesh)
    lines += _eblock(mesh, types)
    for name, ids in element_components(mesh):
        lines += _cmblock(name, ids)
    lines += ["/GOPR", "FINISH"]
    return lines


def write_cdb(mesh: Mesh, path: str | Path) -> None:
    """Write ``mesh`` to a blocked CDB file."""
    with open(path, "w", encoding="ascii") as f:
        f.writelines(line + "\n" for line in format_cdb(mesh))
