"""Write a Mesh as an APDL macro (.inp): ET, N, EN/EMORE and CM commands.

Mesh only: element types, nodes, elements and one element component per
HyperMesh component. No materials, real constants, sections, loads or BCs;
those are set up in Ansys. Run it in MAPDL with ``/INPUT,file,inp`` and
save a blocked .cdb with ``CDWRITE`` if needed.

Nodes must already be in the global system (CP = 0); convert them first
with ``core.coordinates.to_global``.
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterator, Sequence
from pathlib import Path

from fem2cdb.core.element_map import ansys_nodes, mapping_for, type_numbers
from fem2cdb.mesh import Mesh

# EN takes the element ID and up to 8 nodes; each EMORE adds up to 8 more.
_NODES_PER_COMMAND = 8
# Ansys names: up to 32 characters, letters, digits and _, starting with a letter.
_NAME_MAX = 32
_BAD_NAME_CHARS = re.compile(r"[^A-Za-z0-9_]")


def _real(value: float) -> str:
    """Shortest text that reads back to exactly the same float."""
    if not math.isfinite(value):
        raise ValueError(f"cannot write non-finite real {value!r}")
    return repr(float(value))


def ansys_name(name: str, taken: set[str]) -> str:
    """A valid, unique (case-insensitive) Ansys component name for ``name``.

    Invalid characters become ``_``, a name not starting with a letter gets
    a ``C_`` prefix, and clashes get ``_2``, ``_3``, ... The result is added
    to ``taken`` (stored upper case).
    """
    base = _BAD_NAME_CHARS.sub("_", name.strip()) or "COMP"
    if not base[0].isalpha():
        base = "C_" + base
    base = base[:_NAME_MAX]
    candidate, n = base, 1
    while candidate.upper() in taken:
        n += 1
        suffix = f"_{n}"
        candidate = base[: _NAME_MAX - len(suffix)] + suffix
    taken.add(candidate.upper())
    return candidate


def _ranges(ids: Sequence[int]) -> Iterator[tuple[int, int]]:
    """Consecutive runs of sorted IDs as (first, last)."""
    it = iter(ids)
    first = last = next(it)
    for i in it:
        if i != last + 1:
            yield first, last
            first = i
        last = i
    yield first, last


def format_apdl(mesh: Mesh) -> list[str]:
    """Lines (without line endings) of an APDL macro for ``mesh``."""
    for nid, node in mesh.nodes.items():
        if node.cp != 0:
            raise ValueError(
                f"node {nid} is in coordinate system {node.cp}; "
                "convert with core.coordinates.to_global first"
            )

    elements = [e for _, e in sorted(mesh.elements.items())]
    types = type_numbers(elements)

    lines = [
        "! Written by fem2cdb: mesh only (nodes, elements, components).",
        "/NOPR",
        "/PREP7",
    ]
    lines += [f"ET,{num},{name}" for name, num in types.items()]

    for _, node in sorted(mesh.nodes.items()):
        lines.append(",".join(["N", str(node.id), *map(_real, node.xyz)]))

    current_type = None
    for element in elements:
        etype = types[mapping_for(element).ansys_type]
        if etype != current_type:
            lines.append(f"TYPE,{etype}")
            current_type = etype
        nodes = [str(n) for n in ansys_nodes(element)]
        head, rest = nodes[:_NODES_PER_COMMAND], nodes[_NODES_PER_COMMAND:]
        lines.append(",".join(["EN", str(element.id), *head]))
        for i in range(0, len(rest), _NODES_PER_COMMAND):
            lines.append(",".join(["EMORE", *rest[i : i + _NODES_PER_COMMAND]]))

    taken: set[str] = set()
    used = sorted({e.component for e in elements} - {None})
    for comp in used:
        name = ansys_name(mesh.components.get(comp, f"COMP_{comp}"), taken)
        ids = [e.id for e in mesh.elements_in_component(comp)]
        lines.append("ESEL,NONE")
        lines += [f"ESEL,A,ELEM,,{a},{b}" for a, b in _ranges(ids)]
        lines.append(f"CM,{name},ELEM")
    if used:
        lines.append("ALLSEL,ALL")

    lines.append("/GOPR")
    return lines


def write_apdl(mesh: Mesh, path: str | Path) -> None:
    """Write ``mesh`` to an APDL macro file."""
    with open(path, "w", encoding="utf-8") as f:
        f.writelines(line + "\n" for line in format_apdl(mesh))
