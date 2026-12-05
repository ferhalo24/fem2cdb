"""Neutral mesh model: the only thing readers produce and writers consume.

Mesh only: nodes, elements and component groups. No materials, properties,
loads or boundary conditions.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Node:
    """A grid point.

    ``xyz`` is given in coordinate system ``cp`` (0 = basic/global) until
    ``core/coordinates.py`` transforms it. ``cd`` is the displacement system,
    kept for information only.
    """

    id: int
    xyz: tuple[float, float, float]
    cp: int = 0
    cd: int = 0


@dataclass(frozen=True)
class Element:
    """An element with its Nastran card name and node IDs in Nastran order.

    ``component`` is the HyperMesh component ID (from ``$HMCOMP``), used for
    grouping because property IDs may be 0 in HyperMesh exports.
    """

    id: int
    etype: str
    nodes: tuple[int, ...]
    pid: int = 0
    component: int | None = None


@dataclass
class Mesh:
    """Nodes and elements keyed by ID, plus component names keyed by ID."""

    nodes: dict[int, Node] = field(default_factory=dict)
    elements: dict[int, Element] = field(default_factory=dict)
    components: dict[int, str] = field(default_factory=dict)

    def add_node(self, node: Node) -> None:
        if node.id in self.nodes:
            raise ValueError(f"duplicate node ID {node.id}")
        self.nodes[node.id] = node

    def add_element(self, element: Element) -> None:
        if element.id in self.elements:
            raise ValueError(f"duplicate element ID {element.id}")
        self.elements[element.id] = element

    def elements_in_component(self, component: int | None) -> list[Element]:
        """Elements of one component, in ascending element ID order."""
        return [
            e for _, e in sorted(self.elements.items())
            if e.component == component
        ]

    def __len__(self) -> int:
        return len(self.nodes) + len(self.elements)
