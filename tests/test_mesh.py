"""Tests for the neutral Mesh model."""

import pytest

from fem2cdb.mesh import Element, Mesh, Node


def test_add_and_lookup():
    mesh = Mesh()
    mesh.add_node(Node(1, (0.0, 0.0, 0.0)))
    mesh.add_node(Node(2, (1.0, 0.0, 0.0), cp=5))
    mesh.add_element(Element(10, "CROD", (1, 2), component=3))
    mesh.components[3] = "rods"

    assert mesh.nodes[2].xyz == (1.0, 0.0, 0.0)
    assert mesh.nodes[2].cp == 5 and mesh.nodes[1].cp == 0
    assert mesh.elements[10].nodes == (1, 2)
    assert mesh.elements[10].pid == 0
    assert len(mesh) == 3


def test_duplicate_ids_rejected():
    mesh = Mesh()
    mesh.add_node(Node(1, (0.0, 0.0, 0.0)))
    with pytest.raises(ValueError, match="duplicate node ID 1"):
        mesh.add_node(Node(1, (1.0, 0.0, 0.0)))
    mesh.add_element(Element(1, "CROD", (1, 1)))
    with pytest.raises(ValueError, match="duplicate element ID 1"):
        mesh.add_element(Element(1, "CROD", (1, 1)))


def test_elements_in_component_sorted():
    mesh = Mesh()
    mesh.add_element(Element(5, "CROD", (1, 2), component=1))
    mesh.add_element(Element(2, "CROD", (1, 2), component=1))
    mesh.add_element(Element(3, "CROD", (1, 2), component=2))
    assert [e.id for e in mesh.elements_in_component(1)] == [2, 5]
    assert [e.id for e in mesh.elements_in_component(None)] == []
