"""Helpers shared by the Ansys writers (APDL .inp and blocked .cdb)."""

from __future__ import annotations

import re
from collections.abc import Iterator, Sequence

from fem2cdb.mesh import Mesh

# Ansys names: up to 32 characters, letters, digits and _, starting with a letter.
_NAME_MAX = 32
_BAD_NAME_CHARS = re.compile(r"[^A-Za-z0-9_]")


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


def id_ranges(ids: Sequence[int]) -> Iterator[tuple[int, int]]:
    """Consecutive runs of sorted IDs as (first, last)."""
    it = iter(ids)
    first = last = next(it)
    for i in it:
        if i != last + 1:
            yield first, last
            first = i
        last = i
    yield first, last


def require_global(mesh: Mesh) -> None:
    """Raise ValueError if any node is not in the global system (CP = 0)."""
    for nid, node in mesh.nodes.items():
        if node.cp != 0:
            raise ValueError(
                f"node {nid} is in coordinate system {node.cp}; "
                "convert with core.coordinates.to_global first"
            )


def element_components(mesh: Mesh) -> Iterator[tuple[str, list[int]]]:
    """(valid unique Ansys name, sorted element IDs) for every component
    that has elements, in component ID order."""
    taken: set[str] = set()
    used = sorted({e.component for e in mesh.elements.values()} - {None})
    for comp in used:
        name = ansys_name(mesh.components.get(comp, f"COMP_{comp}"), taken)
        yield name, [e.id for e in mesh.elements_in_component(comp)]
