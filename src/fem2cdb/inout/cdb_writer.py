"""Write a Mesh as an Ansys blocked CDB file, laid out like CDWRITE,DB.

Mesh only: ETBLOCK, NBLOCK, EBLOCK (solid format) and one element CMBLOCK
per HyperMesh component. No materials, real constants, sections, loads or
BCs; those are set up in Ansys. Every element gets material 1, real
constant 1 and section 1, as CDWRITE writes for a mesh without attributes.

The header and blocks follow a CDWRITE file of the same mesh (Ansys 2026 R1)
so Workbench External Model accepts it with "Check Valid Blocked CDB File"
on::

    /COM,ANSYS RELEASE 2026 R1           BUILD 26.1      UP20260202       22:27:26
    /PREP7
    /NOPR
    /TITLE,
    *IF,_CDRDOFF,EQ,1,THEN     !if solid model was read in
    ...  NUMOFF,NODE / ELEM / TYPE with the largest IDs
    *ENDIF
    DOF,DELETE
    ETBLOCK,        1,        1
    (2i9,19a9)
            1      185        0 ...  (19 KEYOPTs)
           -1
    NBLOCK,6,SOLID,      1331,      1331
    (3i9,6e21.13e3)
            2        0        0 1.0000000000000E+001     (trailing 0.0 omitted)
    N,UNBL,LOC,       -1,
    EBLOCK,19,SOLID,      1100,      1000
    (19i10)
             1         1         1         1         0 ...       101        55 ...
            -1
    CMBLOCK,C_3D    ,ELEM,       2  ! users element component definition
    (8i10)
           101     -1100
    /GO
    FINISH

Left out on purpose: CDWRITE's ``*SET,_GUI_...`` lines (GUI colours and
fonts of the session that wrote it) and its trailer of solution defaults
(EXTOPT, TREF, BFUNIF, ACEL, OMEGA, TIME, damping, CRPLIM, NCNV, ...),
which are not mesh.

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
import time
from collections.abc import Iterator, Sequence
from pathlib import Path

from fem2cdb.core.element_map import ansys_nodes, mapping_for, type_numbers
from fem2cdb.inout.ansys_common import element_components, id_ranges, require_global
from fem2cdb.mesh import Mesh

# Release line of the CDWRITE file this layout copies.
RELEASE = "2026 R1"
BUILD = "26.1"
UPDATE = "UP20260202"

_NBLOCK_WIDTH = 9               # (3i9,...)
_EBLOCK_WIDTH = 10              # (19i10)
_MAX_ID = 10**_NBLOCK_WIDTH - 1
_EBLOCK_FIELDS = 19
_EBLOCK_HEADER_FIELDS = 11      # fields before the node list
_ETBLOCK_KEYOPTS = 19           # (2i9,19a9)
_CM_PER_LINE = 8                # (8i10)
_CM_WIDTH = 10
_TITLE_WIDTH = 79


def _e21(value: float) -> str:
    """Fortran e21.13e3: ``-1.7763568394003E-015`` right-justified in 21."""
    if not math.isfinite(value):
        raise ValueError(f"cannot write non-finite real {value!r}")
    mantissa, exponent = f"{value + 0.0:.13E}".split("E")   # + 0.0: -0.0 -> 0.0
    return f"{mantissa}E{int(exponent):+04d}".rjust(21)


def _ints(values: Sequence[int], width: int) -> str:
    return "".join(f"{v:{width}d}" for v in values)


def _check_id(kind: str, ident: int) -> None:
    if not 0 < ident <= _MAX_ID:
        raise ValueError(f"{kind} ID {ident} does not fit a blocked CDB (1..{_MAX_ID})")


def _et_number(ansys_type: str) -> int:
    """``"SOLID185"`` -> 185, the element routine number."""
    m = re.search(r"(\d+)$", ansys_type)
    if not m:
        raise ValueError(f"no element routine number in {ansys_type!r}")
    return int(m.group(1))


def _header(mesh: Mesh, n_types: int, clock: str) -> list[str]:
    max_node = max(mesh.nodes, default=0)
    max_elem = max(mesh.elements, default=0)
    return [
        f"/COM,ANSYS RELEASE {RELEASE:<18}BUILD {BUILD:<10}{UPDATE:<17}{clock}",
        "/PREP7",
        "/NOPR",
        "/TITLE,".ljust(_TITLE_WIDTH),
        "*IF,_CDRDOFF,EQ,1,THEN     !if solid model was read in",
        "_CDRDOFF=             !reset flag, numoffs already performed",
        "*ELSE              !offset database for the following FE model",
        f"NUMOFF,NODE,{max_node:9d}",
        f"NUMOFF,ELEM,{max_elem:9d}",
        f"NUMOFF,TYPE,{n_types:9d}",
        "*ENDIF",
        "DOF,DELETE",
    ]


def _etblock(types: dict[str, int]) -> Iterator[str]:
    yield f"ETBLOCK,{len(types):9d},{max(types.values(), default=0):9d}"
    yield "(2i9,19a9)"
    for name, num in sorted(types.items(), key=lambda t: t[1]):
        yield _ints((num, _et_number(name), *[0] * _ETBLOCK_KEYOPTS), 9)
    yield _ints((-1,), 9)


def _nblock(mesh: Mesh) -> Iterator[str]:
    nodes = [n for _, n in sorted(mesh.nodes.items())]
    max_id = nodes[-1].id if nodes else 0
    yield f"NBLOCK,6,SOLID,{max_id:10d},{len(nodes):10d}"
    yield "(3i9,6e21.13e3)"
    for node in nodes:
        _check_id("node", node.id)
        xyz = list(node.xyz)
        while xyz and xyz[-1] == 0.0:        # CDWRITE omits trailing zeros
            xyz.pop()
        yield _ints((node.id, 0, 0), _NBLOCK_WIDTH) + "".join(map(_e21, xyz))
    yield "N,UNBL,LOC,       -1,"


def _eblock(mesh: Mesh, types: dict[str, int]) -> Iterator[str]:
    elements = [e for _, e in sorted(mesh.elements.items())]
    max_id = elements[-1].id if elements else 0
    yield f"EBLOCK,19,SOLID,{max_id:10d},{len(elements):10d}"
    yield "(19i10)"
    first_line = _EBLOCK_FIELDS - _EBLOCK_HEADER_FIELDS
    for element in elements:
        _check_id("element", element.id)
        nodes = ansys_nodes(element)
        etype = types[mapping_for(element).ansys_type]
        header = (1, etype, 1, 1, 0, 0, 0, 0, len(nodes), 0, element.id)
        yield _ints(header + nodes[:first_line], _EBLOCK_WIDTH)
        rest = nodes[first_line:]
        for i in range(0, len(rest), _EBLOCK_FIELDS):
            yield _ints(rest[i : i + _EBLOCK_FIELDS], _EBLOCK_WIDTH)
    yield _ints((-1,), _EBLOCK_WIDTH)


def _cmblock(name: str, ids: Sequence[int]) -> Iterator[str]:
    values: list[int] = []
    for a, b in id_ranges(ids):
        values += [a] if a == b else [a, -b]
    yield f"CMBLOCK,{name:<8},ELEM,{len(values):8d}  ! users element component definition"
    yield "(8i10)"
    for i in range(0, len(values), _CM_PER_LINE):
        yield _ints(values[i : i + _CM_PER_LINE], _CM_WIDTH)


def format_cdb(mesh: Mesh, clock: str | None = None) -> list[str]:
    """Lines (without line endings) of a blocked CDB file for ``mesh``.

    ``clock`` is the ``HH:MM:SS`` written in the release line; default now.
    """
    require_global(mesh)
    types = type_numbers(mesh.elements.values())
    if clock is None:
        clock = time.strftime("%H:%M:%S")

    lines = _header(mesh, len(types), clock)
    lines += _etblock(types)
    lines += _nblock(mesh)
    lines += _eblock(mesh, types)
    for name, ids in element_components(mesh):
        lines += _cmblock(name, ids)
    lines += ["/GO", "FINISH"]
    return lines


def write_cdb(mesh: Mesh, path: str | Path, clock: str | None = None) -> None:
    """Write ``mesh`` to a blocked CDB file with CRLF line endings, as
    CDWRITE does on Windows."""
    with open(path, "w", encoding="ascii", newline="\r\n") as f:
        f.writelines(line + "\n" for line in format_cdb(mesh, clock))
