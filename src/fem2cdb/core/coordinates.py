"""Convert node coordinates from CORD2R/C/S systems to the basic system.

A CORD2x system is defined by points A (origin), B (on local z) and C (in
local xz plane), given in its reference system RID, which may itself be any
CORD2x system. Local coordinates are:

* R: (x, y, z)
* C: (r, theta [deg], z)
* S: (r, theta [deg], phi [deg]), theta measured from local z
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

from fem2cdb.mesh import CoordSystem, Mesh, Point


def _sub(p: Point, q: Point) -> Point:
    return (p[0] - q[0], p[1] - q[1], p[2] - q[2])


def _cross(p: Point, q: Point) -> Point:
    return (
        p[1] * q[2] - p[2] * q[1],
        p[2] * q[0] - p[0] * q[2],
        p[0] * q[1] - p[1] * q[0],
    )


def _unit(p: Point, what: str) -> Point:
    n = math.sqrt(p[0] ** 2 + p[1] ** 2 + p[2] ** 2)
    if n == 0.0:
        raise ValueError(what)
    return (p[0] / n, p[1] / n, p[2] / n)


def local_to_rectangular(kind: str, p: Point) -> Point:
    """Local (x,y,z), (r,theta,z) or (r,theta,phi) -> local rectangular."""
    if kind == "R":
        return p
    if kind == "C":
        r, t = p[0], math.radians(p[1])
        return (r * math.cos(t), r * math.sin(t), p[2])
    if kind == "S":
        r, t, f = p[0], math.radians(p[1]), math.radians(p[2])
        return (r * math.sin(t) * math.cos(f), r * math.sin(t) * math.sin(f), r * math.cos(t))
    raise ValueError(f"unknown coordinate system kind {kind!r}")


@dataclass(frozen=True)
class Frame:
    """A resolved system: origin and unit axes in basic, plus its kind."""

    kind: str
    origin: Point
    e1: Point
    e2: Point
    e3: Point

    def to_basic(self, p: Point) -> Point:
        x, y, z = local_to_rectangular(self.kind, p)
        o, e1, e2, e3 = self.origin, self.e1, self.e2, self.e3
        return tuple(o[i] + x * e1[i] + y * e2[i] + z * e3[i] for i in range(3))


BASIC = Frame("R", (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def resolve_frames(systems: dict[int, CoordSystem]) -> dict[int, Frame]:
    """Resolve every system (following RID chains) into a basic-system Frame."""
    frames: dict[int, Frame] = {0: BASIC}

    def resolve(cid: int, chain: tuple[int, ...]) -> Frame:
        if cid in frames:
            return frames[cid]
        if cid in chain:
            raise ValueError(f"circular coordinate system reference: {chain + (cid,)}")
        if cid not in systems:
            raise ValueError(f"coordinate system {cid} is not defined")
        cs = systems[cid]
        ref = resolve(cs.rid, chain + (cid,))
        a, b, c = ref.to_basic(cs.a), ref.to_basic(cs.b), ref.to_basic(cs.c)
        e3 = _unit(_sub(b, a), f"coordinate system {cid}: A and B coincide")
        e2 = _unit(_cross(e3, _sub(c, a)), f"coordinate system {cid}: A, B and C are collinear")
        e1 = _cross(e2, e3)
        frames[cid] = Frame(cs.kind, a, e1, e2, e3)
        return frames[cid]

    for cid in systems:
        resolve(cid, ())
    return frames


def to_global(mesh: Mesh) -> Mesh:
    """Rewrite every node's coordinates in the basic system (CP = 0), in place.

    Raises ValueError if a node refers to an undefined system.
    """
    frames = resolve_frames(mesh.coord_systems)
    for nid, node in mesh.nodes.items():
        if node.cp == 0:
            continue
        if node.cp not in frames:
            raise ValueError(f"node {nid} uses undefined coordinate system {node.cp}")
        mesh.nodes[nid] = replace(node, xyz=frames[node.cp].to_basic(node.xyz), cp=0)
    return mesh
