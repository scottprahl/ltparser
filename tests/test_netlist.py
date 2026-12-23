"""Tests of creating a netlist from small schematics."""

import pytest

from ltparser import LTspiceError
from ltparser.netlist import passive_value, source_value


def symbol(kind, x, y, orientation, name, value=""):
    """Return the lines for a component."""
    lines = f"SYMBOL {kind} {x} {y} {orientation}\nSYMATTR InstName {name}\n"
    return lines + (f"SYMATTR Value {value}\n" if value else "")


def last_component(lt):
    """Return the last line of the netlist for a component."""
    return lt.make_netlist().splitlines()[-1]


@pytest.mark.parametrize(
    "text, expected",
    [("1k", "1000.0"), ("{R}", "{R}"), ("R", "R"), ("{R}*2", "{(R)*2}"), ('""', ""), ("", "")],
)
def test_passive_value(text, expected):
    """Expressions have braces."""
    assert passive_value(text) == expected


@pytest.mark.parametrize(
    "value, value2, expected",
    [
        ("5V", "", "5"),
        ("1/3", "", "{1/3}"),
        ("{Vin}", "", "{Vin}"),
        ("", "", ""),
        ("AC 2", "", "ac 2"),
        ('""', "AC 1 0", "ac 1"),
        ("AC 1 90", "", "ac 1 1.57079632679"),
        ("ac {A}", "", "ac {A}"),
        ("SINE()", "AC 5 0", "ac 5"),
        ("SINE()", "", "ac 1"),
        ("SINE(0 20 7958)", "", "ac 20"),
        ("sine(0 1m 1k", "", "ac 0.001"),
    ],
)
def test_source_value(value, value2, expected):
    """The source for AC analysis is used, then a sine wave, and then the constant value."""
    assert source_value("V1", value, value2) == expected


def test_source_offset():
    """Only the sine wave is included."""
    with pytest.warns(UserWarning, match="offset of V1"):
        assert source_value("V1", "SINE(1 2 1k)") == "ac 2"


def test_source_waveform():
    """Other waveforms cannot be converted."""
    with pytest.raises(LTspiceError, match="V1 has the waveform 'PULSE"):
        source_value("V1", "PULSE(0 1 0)")


# the resistor is always between (160, 0) and (160, 80)
@pytest.mark.parametrize(
    "x, y, orientation",
    [(144, -16, "R0"), (176, 96, "R180"), (176, -16, "M0"), (144, 96, "M180")],
)
def test_vertical_orientations(schematic, x, y, orientation):
    """Resistors are connected in every orientation."""
    lt = schematic(symbol("res", x, y, orientation, "R1", "4k7"))
    assert last_component(lt) == "R1 2 0 4700.0; down"


@pytest.mark.parametrize(
    "x, y, orientation", [(256, -16, "R90"), (144, 16, "R270"), (144, -16, "M90"), (256, 16, "M270")]
)
def test_horizontal_orientations(schematic, x, y, orientation):
    """Resistors are connected in every orientation."""
    lt = schematic(symbol("res", x, y, orientation, "R1", "5"))
    assert last_component(lt) == "R1 2 4 5.0; right"


def test_names_are_not_changed(schematic):
    """An x in a name or value does not disappear."""
    lt = schematic(symbol("res", 144, -16, "R0", "Rx", "{Rx}"))
    assert last_component(lt) == "Rx 2 0 {Rx}; down"


def test_parts_that_touch(schematic):
    """Parts can be connected without a wire."""
    parts = symbol("cap", 144, 0, "R0", "C1", "1u") + "WIRE 160 64 160 80\n"
    lt = schematic(parts)
    assert "C1 2 4 1e-06; down" in lt.make_netlist()
    lt = schematic(symbol("res", 144, -96, "R0", "R1", "1") + symbol("res", 144, -16, "R0", "R2", "1"))
    assert last_component(lt) == "R2 2 0 1.0; down"
    assert "R1 4 2 1.0; down" in lt.netlist


def test_current_direction(schematic):
    """Current flows from the first pin to the second inside an LTspice source."""
    start = "Version 4\nWIRE 0 0 160 0\nWIRE 0 80 160 80\nFLAG 160 80 0\n"
    lt = schematic(symbol("current", 0, 0, "R0", "I1", "2") + symbol("res", 144, -16, "R0", "R1", "3"), start)
    assert "I1 3 1 2; up" in lt.make_netlist()
    assert lt.circuit().R1.V.dc.fval == pytest.approx(-6)


def test_meters(schematic):
    """Meters are numbered separately and have no value."""
    parts = symbol("Ammeter", 160, -16, "R0", "X1") + symbol("voltmeter", 200, 48, "R0", "X2", "9")
    netlist = schematic(parts + symbol("voltmeter", 300, 48, "R0", "X3")).make_netlist()
    assert "\nAM1 2 " in netlist
    assert "\nVM1 " in netlist
    assert "\nVM2 " in netlist


@pytest.mark.parametrize(
    "orientation, expected",
    [
        ("R0", "right, mirror"),
        ("M0", "left"),
        ("R180", "left, mirror"),
        ("M180", "right"),
        ("R90", "down, mirror"),
        ("R270", "up, mirror"),
        ("M90", "down"),
        ("M270", "up"),
    ],
)
def test_opamp(schematic, orientation, expected):
    """The inputs are drawn where they are in LTspice."""
    lt = schematic(symbol("Opamps\\\\UniversalOpamp2", 500, 500, orientation, "U1"))
    line = next(line for line in lt.make_netlist(renumber_nodes=False).splitlines() if line[0] == "E")
    # pins are in the order in-, in+, out
    assert line == f"E1 6 0 opamp 5 4; {expected}"


@pytest.mark.parametrize("kind", ["npn", "pnp"])
def test_transistor(schematic, kind):
    """The collector is first, then the base and the emitter."""
    lt = schematic(symbol(kind, 160, -48, "R0", "Q1"))
    assert f"Q1 4 2 5 {kind}; right" in lt.make_netlist()


def test_unknown_symbol(schematic):
    """A component that cannot be converted is an error."""
    with pytest.raises(LTspiceError, match="nmos"):
        schematic(symbol("nmos", 0, 0, "R0", "M1")).make_netlist()


def test_same_name(schematic):
    """Two components cannot have the same name."""
    with pytest.raises(LTspiceError, match="two components named R1"):
        schematic(symbol("res", 0, 0, "R0", "R1") + symbol("res", 144, -16, "R0", "R1")).make_netlist()


def test_labels_are_connected(schematic):
    """Points with the same label are connected, and placed so that they can be drawn."""
    parts = "FLAG 0 0 vcc\nFLAG 400 0 vcc\nFLAG 400 80 0\n" + symbol("res", 384, -16, "R0", "R1", "5")
    lt = schematic(parts)
    netlist = lt.make_netlist()
    assert "W vcc vcc_1; ignore\n" in netlist
    assert "O1 1 vcc_1; right=3\n" in netlist
    assert lt.circuit().R1.V.dc.fval == pytest.approx(10)
    assert lt.make_netlist(minimal=True) == "V1 vcc 0 10\nR1 vcc 0 5.0\n"
    assert lt.make_netlist(use_named_nodes=False, minimal=True) == "V1 1 0 10\nR1 1 0 5.0\n"
    assert lt.circuit().R1.V.dc.fval == pytest.approx(10)
    netlist = lt.make_netlist(include_directions=False)
    assert "O1" not in netlist and "down" not in netlist
    assert lt.circuit().R1.V.dc.fval == pytest.approx(10)


def test_placed_at_an_angle(schematic):
    """Parts that are not in line are placed at an angle."""
    lt = schematic("FLAG 400 280 0\nFLAG 400 200 a\n" + symbol("res", 384, 184, "R0", "R1", "5"))
    assert last_component(lt) == "O1 3 a; rotate=-16.7, size=5.2"


def test_directions_are_kept(schematic):
    """Components can go up or left."""
    lt = schematic(symbol("res", 176, 96, "R180", "R1", "5"))
    assert lt.make_netlist(reorient_rlc=False).endswith("R1 0 2 5.0; up\n")


def test_only_grounds(schematic):
    """There is nothing to place."""
    assert schematic("FLAG 0 0 0\nFLAG 9 9 0\n", "Version 4\n").make_netlist() == ""


def test_port_without_label(schematic):
    """The position is used instead."""
    with pytest.warns(UserWarning, match="has no label"):
        netlist = schematic("WIRE 0 0 0 -80\nIOPIN 0 -80 Out\n").make_netlist()
    assert netlist.endswith("P1 4 0; down, v=PORT_0000_m080\n")
