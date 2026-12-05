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
from pathlib import Path

from fem2cdb.core.element_map import ansys_nodes, mapping_for, type_numbers
from fem2cdb.inout.ansys_common import element_components, id_ranges, require_global
from fem2cdb.mesh import Mesh

# EN takes the element ID and up to 8 nodes; each EMORE adds up to 8 more.
_NODES_PER_COMMAND = 8


def _real(value: float) -> str:
    """Shortest text that reads back to exactly the same float."""
    if not math.isfinite(value):
        raise ValueError(f"cannot write non-finite real {value!r}")
    return repr(float(value))


def format_apdl(mesh: Mesh) -> list[str]:
    """Lines (without line endings) of an APDL macro for ``mesh``."""
    require_global(mesh)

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

    components = list(element_components(mesh))
    for name, ids in components:
        lines.append("ESEL,NONE")
        lines += [f"ESEL,A,ELEM,,{a},{b}" for a, b in id_ranges(ids)]
        lines.append(f"CM,{name},ELEM")
    if components:
        lines.append("ALLSEL,ALL")

    lines.append("/GOPR")
    return lines


def write_apdl(mesh: Mesh, path: str | Path) -> None:
    """Write ``mesh`` to an APDL macro file."""
    with open(path, "w", encoding="utf-8") as f:
        f.writelines(line + "\n" for line in format_apdl(mesh))
