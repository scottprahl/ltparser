"""Tests of changing a netlist."""

from ltparser import NetlistTransformer
from ltparser.transformations import netlist_nodes

NETLIST = """W 5 out; right
Rx 5 9 {Rx}; down
E1 7 0 opamp 5 9; right
Q1 20 30 40 npn; right
P1 out 0; down, v=out
;autoground=true
"""


def test_netlist_nodes():
    """Values and names are not nodes."""
    assert netlist_nodes(NETLIST) == ["5", "out", "9", "7", "0", "20", "30", "40"]


def test_renumber_nodes():
    """Numbers are in order of appearance, and names and ground do not change."""
    nodes = {"a": 5, "b": "out", "c": 9, "d": 7, "e": 0, "f": 20, "g": 30, "h": 40, "i": 50}
    netlist, nodes = NetlistTransformer.renumber_nodes(NETLIST, nodes)
    assert netlist == (
        "W 1 out; right\nRx 1 2 {Rx}; down\nE1 3 0 opamp 1 2; right\nQ1 4 5 6 npn; right\n"
        "P1 out 0; down, v=out\n;autoground=true\n"
    )
    assert nodes == {"a": 1, "b": "out", "c": 2, "d": 3, "e": 0, "f": 4, "g": 5, "h": 6, "i": 7}


def test_renumber_nodes_with_number_as_name():
    """A label that is a number keeps it."""
    netlist, nodes = NetlistTransformer.renumber_nodes("W 1 5; right\nW 5 7; right\n", {"a": "1", "b": 5, "c": 7})
    assert netlist == "W 1 2; right\nW 2 3; right\n"
    assert nodes == {"a": "1", "b": 2, "c": 3}


def test_renumber_nodes_only():
    """The nodes are optional."""
    assert NetlistTransformer.renumber_nodes("R1 5 0 1; down\n") == ("R1 1 0 1; down\n", {})


def test_convert_named_nodes():
    """Names become numbers after the last one."""
    netlist, nodes = NetlistTransformer.convert_named_nodes_to_numbers(NETLIST, {"a": 40, "b": "out", "c": 0})
    assert netlist.splitlines()[0] == "W 5 41; right"
    assert netlist.splitlines()[4] == "P1 41 0; down, v=out"
    assert nodes == {"a": 40, "b": 41, "c": 0}


def test_reorient_rlc():
    """Passive components and wires go right or down, and others do not change."""
    netlist = "W 1 2; left\nR1 3 4 {a}; up\nC1 5 6 1; right\nV1 7 8 5; up\nW 1 9; ignore\n"
    expected = "W 2 1; right\nR1 4 3 {a}; down\nC1 5 6 1; right\nV1 7 8 5; up\nW 1 9; ignore\n"
    assert NetlistTransformer.reorient_rlc(netlist) == expected
