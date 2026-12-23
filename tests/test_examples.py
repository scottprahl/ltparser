"""Tests of the sample files."""

from pathlib import Path

import pytest

DATA = Path(__file__).resolve().parent.parent / "docs" / "data"
EXAMPLES = sorted(path.stem for path in DATA.glob("*.asc"))


@pytest.mark.parametrize("name", EXAMPLES)
def test_example(load, name):
    """Every component is in the circuit, with or without wires."""
    lt = load(name)
    symbols = lt.contents.count("SYMBOL ")
    for minimal in (False, True):
        netlist = lt.make_netlist(minimal=minimal)
        parts = [line for line in netlist.splitlines() if line[0] not in "WPO"]
        assert len(parts) == symbols
        assert set(lt.circuit().elements) >= {line.split()[0] for line in parts}


NETLISTS = {
    "simple0": """W 1 2; right
W 3 4; right
W 3 0; down
V1 1 3 3.3; down
R1 2 4 4700000.0; down
""",
    "simple1": """W 1 2; right
W 1 3; down
W 2 4; down
W 5 6; down
W 7 8; down
W 6 8; right
W 6 0; down
V1 3 5 5; down
R1 4 7 1000.0; down
""",
    "simple2": """W 1 2; right
W 1 3; down
W 2 4; down
V1 3 0 5; down
R1 4 0 1000.0; down
""",
    "resonant_series": """W 1 2; right
W 3 4; right
W 4 5; down
W 1 6; down
W 7 8; down
W 9 0; down
W 10 11; down
W 0 11; right
R1 2 3 2.0; right
L1 5 7 0.001; down
C1 8 10 4e-07; down
V 6 9 ac 20; down
""",
    "voltage_divider_1": """W 1 2; right
W 2 B; right
W 2 3; down
W 1 4; down
W 5 6; down
W 6 A; right
W 6 7; down
W 8 9; down
W 10 11; down
W 9 11; right
W 9 0; down
V 4 8 10; down
R1 3 5 8.0; down
R2 7 10 2.0; down
P1 A 0; down, v=A
P2 B 0; down, v=B
""",
    "inverting_opamp_simple": """W 1 2; right
W 3 4; right
W 5 6; right
W 1 7; down
W 8 7; right
W 7 9; right
W 4 10; down
W 11 10; right
W 10 Vout; right
W 12 13; right
W 5 14; down
W 12 15; down
W 16 0; down
W 17 0; down
R1 6 8 1000.0; right
R2 2 3 5000.0; right
R3 15 17 833.0; down
Vin 14 16 {Vin}; down
E1 11 0 opamp 13 9; right, mirror
P1 Vout 0; down, v=Vout
""",
}


@pytest.mark.parametrize("name", NETLISTS)
def test_netlist(load, name):
    """The whole netlist is as expected."""
    assert load(name).make_netlist() == NETLISTS[name]


def test_minimal_opamp(load):
    """There is one node for everything that is connected."""
    expected = """R1 1 2 1000.0
R2 2 Vout 5000.0
R3 3 0 833.0
Vin 1 0 {Vin}
E1 Vout 0 opamp 3 2
P1 Vout 0; v=Vout
"""
    assert load("inverting_opamp_simple").make_netlist(minimal=True) == expected


def test_opamp_gain(load):
    """The gain of an inverting amplifier is -R2/R1."""
    for name in ("inverting_opamp_simple", "inverting_opamp"):
        gain = load(name).circuit().transfer("Vin", "P1").limit("E1", "oo")
        assert gain == -5


def test_supply_labels(load):
    """The supplies of an op-amp are connected by their labels."""
    cct = load("inverting_opamp").circuit()
    assert cct["+Vs_1"].V.dc.fval == pytest.approx(9)
    assert cct["-Vs_1"].V.dc.fval == pytest.approx(-9)


def test_divider(load):
    """A named node can be used in lcapy."""
    lt = load("voltage_divider_1")
    assert lt.circuit()["A"].V.dc.fval == pytest.approx(2)
    lt.make_netlist(use_named_nodes=False)
    assert "A" not in lt.nodes.values()
    assert lt.circuit().P1.V.dc.fval == pytest.approx(2)


@pytest.mark.parametrize("name, amperes", [("amm_test_1", 1), ("amm_test_6", 1)])
def test_ammeter(load, name, amperes):
    """An ammeter is a short circuit, and its current is positive from the first pin to the second."""
    assert load(name).circuit().AM1.I.dc.fval == pytest.approx(amperes)


@pytest.mark.parametrize("name, volts", [("volt_test_1", 2.5), ("volt_test_6", 5)])
def test_voltmeter(load, name, volts):
    """A voltmeter is an open circuit."""
    assert load(name).circuit().VM1.V.dc.fval == pytest.approx(volts)
