"""Tests of finding nodes."""

import pytest

from ltparser import NodeManager
from ltparser.nodes import is_inside, safe_node_name


@pytest.mark.parametrize(
    "label, expected",
    [
        ("Vout", "Vout"),
        ("+Vs", "+Vs"),
        ("In\u2013", "In-"),
        ("20\u00b5H", "20_H"),
        ("V_LPF_After_Cap", "V_LPF-After-Cap"),
        ("a.b", "a_b"),
    ],
)
def test_safe_node_name(label, expected):
    """Names have only characters that lcapy can read and draw."""
    assert safe_node_name(label) == expected


def test_is_inside():
    """The ends of a wire are not inside it."""
    assert is_inside((5, 0), (0, 0), (10, 0))
    assert is_inside((5, 5), (10, 10), (0, 0))
    assert not is_inside((0, 0), (0, 0), (10, 0))
    assert not is_inside((5, 1), (0, 0), (10, 0))
    assert not is_inside((15, 0), (0, 0), (10, 0))
    assert not is_inside((0, 15), (0, 0), (0, 10))


def test_add_node():
    """A node is only added once, and skips numbers that are used as names."""
    manager = NodeManager()
    assert manager.add_node(0, 0, name=0) == 0
    assert manager.add_node(0, 0) == 0
    assert manager.add_node(1, 0) == 1
    assert manager.add_node(2, 0, name="2") == "2"
    assert manager.add_node(3, 0) == 3
    assert manager.node((3, 0)) == 3


def test_wire_is_divided():
    """A wire is divided where another wire or a pin touches it."""
    manager = NodeManager()
    manager.make_nodes([["WIRE", 30, 0, 0, 0], ["WIRE", 10, 0, 10, 50]], pins=[(20, 0)])
    assert manager.wires == [((30, 0), (20, 0)), ((20, 0), (10, 0)), ((10, 0), (0, 0)), ((10, 0), (10, 50))]
    assert set(manager.nets.values()) == {0}


def test_labels():
    """The same label is the same net, whatever its case, and GND is ground."""
    flags = [(0, 0, "Vs"), (10, 0, "VS"), (20, 0, "0"), (30, 0, "GND"), (40, 0, "Vs_1"), (50, 0, "a_b"), (60, 0, "a_b")]
    manager = NodeManager()
    manager.make_nodes([[["FLAG", *flag]] for flag in flags])
    assert list(manager.nodes.values()) == ["Vs", "Vs_2", 0, 0, "Vs_1", "a_b", "a_b-1"]
    assert manager.links() == [("Vs", "Vs_2"), ("a_b", "a_b-1")]


def test_nets_with_two_labels():
    """Ground is the best name, and then the first label."""
    flags = [(0, 0, "a"), (10, 0, "0"), (0, 50, "b"), (10, 50, "c"), (99, 99, "a")]
    manager = NodeManager()
    manager.make_nets([["WIRE", 0, 0, 10, 0], ["WIRE", 0, 50, 10, 50], *([["FLAG", *flag]] for flag in flags)])
    assert list(manager.nodes.values()) == [0, 0, "b", "b", 0]


def test_label_on_ground_elsewhere():
    """A label that is also on a grounded wire connects the other points to ground."""
    flags = [(0, 0, "a"), (10, 0, "0"), (99, 99, "a")]
    manager = NodeManager()
    manager.make_nodes([["WIRE", 0, 0, 10, 0], *([["FLAG", *flag]] for flag in flags)])
    assert manager.links() == [(0, "a_1")]
