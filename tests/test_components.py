"""Tests of finding the type, name, and pins of components."""

import pytest

from ltparser import LTspiceError
from ltparser.components import direction_between, find_symbol, lcapy_name, make_component, rotate_point
from ltparser.config import COMPONENTS_CONFIG


@pytest.mark.parametrize(
    "orientation, expected",
    [
        ("R0", (10, 20)),
        ("R90", (-20, 10)),
        ("R180", (-10, -20)),
        ("R270", (20, -10)),
        ("M0", (-10, 20)),
        ("M90", (20, 10)),
        ("M180", (10, -20)),
        ("M270", (-20, -10)),
    ],
)
def test_rotate_point(orientation, expected):
    """Symbols are rotated clockwise and then mirrored."""
    assert rotate_point(10, 20, orientation) == expected


@pytest.mark.parametrize(
    "end, expected", [((9, 2), "right"), ((-9, 2), "left"), ((2, 9), "down"), ((2, -9), "up"), ((5, 5), "down")]
)
def test_direction(end, expected):
    """Y increases downward."""
    assert direction_between((0, 0), end) == expected


@pytest.mark.parametrize(
    "symbol, expected",
    [
        ("res", "res"),
        ("Res", "res"),
        ("Misc/battery", "battery"),
        ("Misc\\\\EuropeanResistor", "EuropeanResistor"),
        ("Opamps\\UniversalOpamp2", "UniversalOpamp2"),
        ("Ammeter", "Ammeter"),
        ("ammeter", "ammeter"),
    ],
)
def test_find_symbol(symbol, expected):
    """The folder and case of a symbol do not matter, unless there are two."""
    assert find_symbol(symbol) == expected


def test_unknown_symbol():
    """A component that cannot be converted is not left out silently."""
    with pytest.raises(LTspiceError, match="'nmos' cannot be converted"):
        find_symbol("nmos")


@pytest.mark.parametrize(
    "name, prefix, expected",
    [
        ("R1", "R", "R1"),
        ("Rload", "R", "Rload"),
        ("U1", "E", "E1"),
        ("B2", "V", "V2"),
        ("load", "R", "Rload"),
        ("C_dc_block", "C", "C_dcblock"),
        ("R\u00a71", "R", "R_1"),
    ],
)
def test_lcapy_name(name, prefix, expected):
    """The first letters of a name are the type in lcapy."""
    assert lcapy_name(name, prefix) == expected


def test_config():
    """Each symbol has the pins that are needed for its type."""
    for symbol in COMPONENTS_CONFIG.values():
        if symbol["prefix"] == "E":
            assert set(symbol["pins"]) == {"in+", "in-", "out"}
        elif symbol["prefix"] == "Q":
            assert set(symbol["pins"]) == {"collector", "base", "emitter"}
        else:
            assert list(symbol["pins"]) == ["n1", "n2"]


def test_make_component():
    """Pins are at the corners of the rotated symbol."""
    lines = [["SYMBOL", "opamp", 100, 200, "R0"], ["SYMATTR", "InstName", "U1"], ["SYMATTR", "Value", "x "]]
    part = make_component(lines)
    assert part.name == "U1"
    assert part.prefix == "E"
    assert part.attributes == {"Value": "x"}
    assert part.pins == {"in-": (68, 248), "in+": (68, 280), "out": (132, 264)}
