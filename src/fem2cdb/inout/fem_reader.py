"""Read the mesh of a HyperMesh / OptiStruct .fem deck into a Mesh.

Mesh only: GRID, the solid elements CHEXA, CPENTA and CTETRA, and the
CORD2R/C/S systems that GRIDs refer to.
Properties, materials, loads and everything else are skipped (and counted).

Elements are grouped by HyperMesh component comments instead of PID,
because PIDs may be 0 in HyperMesh exports::

    $HMCOMP ID                     2      -> following elements are in comp 2
    $HMNAME COMP                   2"3D"  -> comp 2 is called "3D"
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from fem2cdb.inout.nastran_fields import Card, Comment, parse_int, parse_real, read_entries
from fem2cdb.mesh import CoordSystem, Element, Mesh, Node

_HMCOMP_RE = re.compile(r"^HMCOMP\s+ID\s+(\d+)", re.IGNORECASE)
_HMNAME_RE = re.compile(r'^HMNAME\s+COMP\s+(\d+)\s*"([^"]*)"', re.IGNORECASE)

# Solid cards: (corner nodes, nodes of the quadratic form). A card with more
# nodes than corners is quadratic; its blank midside nodes are stored as 0.
_SOLIDS = {
    "CHEXA": (8, 20),
    "CPENTA": (6, 15),
    "CTETRA": (4, 10),
}


def _require_int(card: Card, index: int, what: str) -> int:
    value = parse_int(card.field(index))
    if value is None:
        raise ValueError(f"line {card.line}: {card.name} is missing {what}")
    return value


def _read_grid(card: Card) -> Node:
    nid = _require_int(card, 0, "the node ID")
    cp = parse_int(card.field(1), 0)
    xyz = tuple(parse_real(card.field(i), 0.0) for i in (2, 3, 4))
    cd = parse_int(card.field(5), 0)
    return Node(nid, xyz, cp, cd)


def _read_solid(card: Card, component: int | None) -> Element:
    corners, quadratic = _SOLIDS[card.name]
    eid = _require_int(card, 0, "the element ID")
    pid = parse_int(card.field(1), 0)
    raw = card.fields[2:]
    if len(raw) > quadratic:
        raise ValueError(f"line {card.line}: {card.name} {eid} has more than {quadratic} nodes")
    nodes = [parse_int(f, 0) for f in raw]
    if len(nodes) < corners or 0 in nodes[:corners]:
        raise ValueError(f"line {card.line}: {card.name} {eid} needs {corners} corner nodes")
    if len(nodes) > corners:
        nodes += [0] * (quadratic - len(nodes))
    return Element(eid, card.name, tuple(nodes), pid, component)


def _read_cord2(card: Card) -> CoordSystem:
    cid = _require_int(card, 0, "the coordinate system ID")
    rid = parse_int(card.field(1), 0)
    values = [parse_real(card.field(i)) for i in range(2, 11)]
    if None in values:
        raise ValueError(f"line {card.line}: {card.name} {cid} needs points A, B and C")
    a, b, c = (tuple(values[i : i + 3]) for i in (0, 3, 6))
    return CoordSystem(cid, card.name[-1], rid, a, b, c)


def parse_fem(lines: Sequence[str], skipped: Counter | None = None) -> Mesh:
    """Build a Mesh from the lines of a .fem deck.

    Cards that are not read are counted by name in ``skipped`` if given.
    """
    mesh = Mesh()
    component: int | None = None
    for entry in read_entries(lines):
        if isinstance(entry, Comment):
            if m := _HMCOMP_RE.match(entry.text):
                component = int(m.group(1))
                mesh.components.setdefault(component, f"COMP_{component}")
            elif m := _HMNAME_RE.match(entry.text):
                mesh.components[int(m.group(1))] = m.group(2)
            continue

        card = entry
        if card.name == "GRID":
            mesh.add_node(_read_grid(card))
        elif card.name in _SOLIDS:
            mesh.add_element(_read_solid(card, component))
        elif card.name in ("CORD2R", "CORD2C", "CORD2S"):
            mesh.add_coord_system(_read_cord2(card))
        elif skipped is not None:
            skipped[card.name] += 1
    return mesh


def read_fem(path: str | Path, skipped: Counter | None = None) -> Mesh:
    """Read a .fem file. Coordinates stay in each node's CP system; use
    ``core.coordinates.to_global`` to convert them."""
    with open(path, encoding="utf-8", errors="replace") as f:
        return parse_fem(f.readlines(), skipped)
