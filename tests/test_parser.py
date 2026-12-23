"""Tests of reading and parsing files."""

import pytest

import ltparser
from ltparser import LTspice, LTspiceError
from ltparser.parser import parse_line

RESISTOR = "SYMBOL res 144 -16 R0\nSYMATTR InstName R1\nSYMATTR Value 5\n"


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "utf-16", "utf-16-le", "utf-16-be", "latin-1"])
def test_encodings(tmp_path, encoding):
    """Every encoding used by LTspice is recognized."""
    path = tmp_path / "test.asc"
    path.write_bytes("Version 4\nSYMATTR Value 3\u00b5\n".encode(encoding))
    lt = LTspice()
    lt.read(str(path))
    assert "3\u00b5" in lt.contents


def test_not_a_schematic(tmp_path):
    """Other files are rejected."""
    path = tmp_path / "test.asc"
    path.write_text("hello")
    with pytest.raises(LTspiceError, match="is not an LTspice schematic"):
        LTspice().read(path)


def test_read_again(load):
    """Nothing is left from the last file."""
    lt = load("simple1")
    lt.make_netlist()
    lt.read(lt.filename)
    assert (lt.parsed, lt.nodes, lt.netlist) == (None, {}, None)


def test_nothing_read():
    """There has to be a file."""
    with pytest.raises(LTspiceError, match="read"):
        LTspice().make_netlist()


@pytest.mark.parametrize(
    "line, expected",
    [
        ("WIRE 1 2 3 -4", ["WIRE", 1, 2, 3, -4]),
        ("SYMBOL My Parts\\\\res 1 2 M90", ["SYMBOL", "My Parts\\\\res", 1, 2, "M90"]),
        ("SYMBOL res 1 2 R", ["SYMBOL", "res", 1, 2, "R0"]),
        ("SYMATTR Value 1 k", ["SYMATTR", "Value", "1 k"]),
        ("FLAG 1 2 my label", ["FLAG", 1, 2, "my label"]),
        ("IOPIN 1 2 Out", ["IOPIN", 1, 2, "Out"]),
        ("TEXT 0 0 Left 2 !.op", ["TEXT", "0 0 Left 2 !.op"]),
        ("WINDOW 0 0 56 VBottom 2", None),
        ("", None),
    ],
)
def test_parse_line(line, expected):
    """Lines that do not affect the circuit are ignored."""
    assert parse_line(line) == expected


@pytest.mark.parametrize("line", ["WIRE 1 2 3", "SYMBOL res 1 2 R45", "FLAG 1 2", "IOPIN 1 2"])
def test_bad_line(schematic, line):
    """The message has the number of the line."""
    with pytest.raises(LTspiceError, match="line 9 cannot be read"):
        schematic(line).parse()


def test_attribute_without_symbol(schematic):
    """An attribute before any symbol does nothing."""
    lt = schematic("", start="Version 4\nSYMATTR Value 3\n")
    lt.parse()
    assert lt.parsed == []


def test_coupled_inductors(schematic):
    """Coupling is not converted, so there is a warning."""
    with pytest.warns(UserWarning, match="coupling"):
        schematic("TEXT 0 0 Left 2 !K1 L1 L2 1\n").parse()


def test_print(schematic, capsys):
    """Print what was found."""
    lt = schematic(RESISTOR)
    lt.print_parsed()
    assert capsys.readouterr().out == ""
    lt.make_netlist()
    lt.print_parsed()
    assert capsys.readouterr().out.startswith("0: ['WIRE', 0, 0, 160, 0]\n")
    lt.print_nodes()
    assert capsys.readouterr().out == f"{lt.nodes}\n"


def test_plot_nodes(schematic, capsys, monkeypatch):
    """There is one point for each node."""
    monkeypatch.setattr("matplotlib.pyplot.show", lambda: None)
    lt = schematic(RESISTOR)
    lt.plot_nodes()
    assert capsys.readouterr().out == "No nodes to plot.\n"
    lt.make_netlist()
    lt.plot_nodes()
    axes = ltparser.parser.plt.gca()
    assert len(axes.lines) == len(lt.nodes) == 4
    assert axes.yaxis_inverted()


def test_circuit_needs_nothing(schematic):
    """circuit() works after read(), after parse(), and after make_netlist()."""
    lt = schematic(RESISTOR)
    assert lt.circuit().R1.V.dc.fval == pytest.approx(10)
    lt = schematic(RESISTOR)
    lt.parse()
    assert lt.circuit().R1.V.dc.fval == pytest.approx(10)
    lt.make_netlist(minimal=True)
    assert lt.circuit().R1.V.dc.fval == pytest.approx(10)
