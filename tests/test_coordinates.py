"""Tests for CORD2R/C/S -> basic coordinate conversion."""

import pytest

from fem2cdb.core.coordinates import resolve_frames, to_global
from fem2cdb.inout.fem_reader import parse_fem
from fem2cdb.mesh import CoordSystem, Mesh, Node

O, Z, X = (0.0, 0.0, 0.0), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0)


def one_node(cp, xyz, *systems):
    mesh = Mesh()
    for cs in systems:
        mesh.add_coord_system(cs)
    mesh.add_node(Node(1, xyz, cp=cp, cd=cp))
    to_global(mesh)
    node = mesh.nodes[1]
    assert node.cp == 0 and node.cd == cp  # CD is kept, only CP changes
    return node.xyz


def test_basic_nodes_untouched():
    assert one_node(0, (1.0, 2.0, 3.0)) == (1.0, 2.0, 3.0)


def test_rectangular_translated_and_rotated():
    # Origin at (10,0,0), local z = basic z, local x = basic y.
    cs = CoordSystem(1, "R", 0, (10.0, 0.0, 0.0), (10.0, 0.0, 1.0), (10.0, 1.0, 0.0))
    assert one_node(1, (2.0, 3.0, 4.0), cs) == pytest.approx((7.0, 2.0, 4.0))


def test_cylindrical():
    cs = CoordSystem(2, "C", 0, O, Z, X)
    assert one_node(2, (2.0, 90.0, 5.0), cs) == pytest.approx((0.0, 2.0, 5.0), abs=1e-12)


def test_spherical():
    cs = CoordSystem(3, "S", 0, O, Z, X)
    # r=2, theta=90 (from z), phi=180 -> (-2, 0, 0)
    assert one_node(3, (2.0, 90.0, 180.0), cs) == pytest.approx((-2.0, 0.0, 0.0), abs=1e-12)
    # theta=0 -> on the z axis
    assert one_node(3, (2.0, 0.0, 33.0), cs) == pytest.approx((0.0, 0.0, 2.0), abs=1e-12)


def test_reference_chain_through_cylindrical():
    # System 5 is rectangular, its points given in cylindrical system 4 that
    # is shifted to z=1. A=(r=1, 90deg, 0) -> basic (0,1,1).
    cyl = CoordSystem(4, "C", 0, (0.0, 0.0, 1.0), (0.0, 0.0, 2.0), (1.0, 0.0, 1.0))
    rect = CoordSystem(5, "R", 4, (1.0, 90.0, 0.0), (1.0, 90.0, 1.0), (2.0, 90.0, 0.0))
    # Local x of system 5 points along basic y.
    assert one_node(5, (1.0, 0.0, 0.0), cyl, rect) == pytest.approx((0.0, 2.0, 1.0), abs=1e-12)


def test_undefined_and_circular_systems():
    mesh = Mesh()
    mesh.add_node(Node(1, O, cp=9))
    with pytest.raises(ValueError, match="undefined coordinate system 9"):
        to_global(mesh)

    with pytest.raises(ValueError, match="circular"):
        resolve_frames({
            1: CoordSystem(1, "R", 2, O, Z, X),
            2: CoordSystem(2, "R", 1, O, Z, X),
        })
    with pytest.raises(ValueError, match="collinear"):
        resolve_frames({1: CoordSystem(1, "R", 0, O, Z, (0.0, 0.0, 5.0))})


def test_from_deck():
    mesh = parse_fem([
        "BEGIN BULK",
        "CORD2C,1,0,0.,0.,0.,0.,0.,1.,",
        "+,1.,0.,0.",
        "GRID,1,1,10.0,180.0,2.0",
        "ENDDATA",
    ])
    to_global(mesh)
    assert mesh.nodes[1].xyz == pytest.approx((-10.0, 0.0, 2.0), abs=1e-12)
