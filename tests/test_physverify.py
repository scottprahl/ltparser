"""Physics checks of circuits against a separate numerical solver, not against stored ltparser output.

The solver reads the schematic itself.  It shares no code with ltparser: points are joined by wires
and labels, and pin positions are those in the LTspice symbols.  Kirchhoff's laws are then solved with
numbers (modified nodal analysis), and the voltage at every pin must be the same as in lcapy.

* DC: every constant source together, in circuits without a source for AC analysis.
* AC: the response to the AC source at several frequencies, in all other circuits.
* Orientations: a circuit with each component rotated and mirrored every way.

Op-amps are ideal, with a gain of 1e9 in lcapy.
"""

import re
from itertools import product
from pathlib import Path

import numpy as np
import pytest
import sympy

import ltparser

DATA = Path(__file__).resolve().parent.parent / "docs" / "data"
EXAMPLES = sorted(path.stem for path in DATA.glob("*.asc"))

GAIN = 1e9
FREQUENCIES = (0.1, 50, 2e4)

# sources in a loop or in series that contradict each other
CONTRADICTORY = {"amm_test_4", "amm_test_5", "orientation_test", "orientation_test2"}

# rows of rotation matrices, with y downward
TURN = {0: np.array([[1, 0], [0, 1]]), 90: np.array([[0, -1], [1, 0]])}
TURN[180] = TURN[90] @ TURN[90]
TURN[270] = TURN[180] @ TURN[90]
MIRROR = np.array([[-1, 0], [0, 1]])

LONG = [(16, 16), (16, 96)]
SHORT = [(16, 0), (16, 64)]
PINS = {
    "res": ("R", LONG),
    "ind": ("L", LONG),
    "cap": ("C", SHORT),
    "polcap": ("C", SHORT),
    "voltage": ("V", [(0, 16), (0, 96)]),
    "battery": ("V", [(0, 16), (0, 96)]),
    "current": ("I", [(0, 0), (0, 80)]),
    "ammeter": ("short", [(0, -48), (0, 48)]),
    "voltmeter": ("open", [(0, -48), (0, 48)]),
    "opamp": ("opamp", [(32, 64), (-32, 80), (-32, 48)]),  # out, in+, in-
    "universalopamp2": ("opamp", [(32, 0), (-32, 16), (-32, -16)]),
}
PREFIX = {"k": 1e3, "meg": 1e6, "m": 1e-3, "u": 1e-6, "\u00b5": 1e-6, "n": 1e-9, "": 1}


def number(text):
    """Convert a value, with 1 for an unknown one such as {Vin}."""
    match = re.match(r"([\d.]+)(meg|[kmu\u00b5n])?", text, re.IGNORECASE)
    return float(match[1]) * PREFIX[(match[2] or "").lower()] if match else 1.0


class Schematic:
    """Components and nets of a schematic."""

    def __init__(self, text):
        """Join points and find the components."""
        self.parent = {}
        self.parts = []
        for line in text.splitlines():
            word, *rest = line.split() or [""]
            if word == "WIRE":
                self.join(tuple(map(int, rest[:2])), tuple(map(int, rest[2:])))
            elif word == "FLAG":
                self.join(tuple(map(int, rest[:2])), rest[2])
            elif word == "SYMBOL":
                kind, pins = PINS[re.split(r"[\\/]", rest[0])[-1].lower()]
                matrix = TURN[int(rest[3][1:])]
                matrix = MIRROR @ matrix if rest[3][0] == "M" else matrix
                points = [tuple(int(v) for v in matrix @ pin + [int(rest[1]), int(rest[2])]) for pin in pins]
                self.parts.append([kind, points, {}])
            elif word == "SYMATTR":
                self.parts[-1][2][rest[0]] = " ".join(rest[1:])
        self.points = [point for _, points, _ in self.parts for point in points]

    def net(self, point):
        """Return one point that represents everything connected to this one."""
        self.parent.setdefault(point, point)
        while self.parent[point] != point:
            point = self.parent[point]
        return point

    def join(self, a, b):
        """Connect two points."""
        self.parent[self.net(a)] = self.net(b)

    @property
    def ac_source(self):
        """Pins of the source for AC analysis, if any."""
        for kind, points, values in self.parts:
            if kind == "V" and re.search(r"AC|SINE|\{", " ".join(values.values())):
                return points
        return None

    def solve(self, omega=None):
        """
        Find the voltage of each pin.

        With a frequency, the AC source is 1V and the others are off.  Without, it is DC.
        """
        nets = list(dict.fromkeys(self.net(p) for p in [*self.points, "0"]))
        index = {net: i for i, net in enumerate(nets)}
        size = len(nets) + len(self.parts)
        a = np.zeros((size, size), dtype=complex)
        b = np.zeros(size, dtype=complex)
        for row, (kind, points, values) in enumerate(self.parts, start=len(nets)):
            i, j = (index[self.net(p)] for p in points[:2])
            value = number(values.get("Value", ""))
            # the last unknowns are the current through each part, from the first pin to the second
            a[i, row] += 1
            if kind == "opamp":
                a[row, j] += 1
                a[row, index[self.net(points[2])]] -= 1
                continue
            a[j, row] -= 1
            if kind in ("open", "I"):
                a[row, row] = 1
                b[row] = value if kind == "I" and omega is None else 0
            elif kind == "C":
                a[row, [i, j]] = 1j * (omega or 0) * value, -1j * (omega or 0) * value
                a[row, row] = -1
            else:
                a[row, i] += 1
                a[row, j] -= 1
                a[row, row] = {"R": -value, "L": -1j * (omega or 0) * value}.get(kind, 0)
                if kind == "V":
                    b[row] = value if omega is None else points == self.ac_source
        ground = index[self.net("0")]
        a[ground] = 0
        a[ground, ground] = 1
        # values range from pF to MOhm, so every row and column is scaled to have a maximum near 1
        rows = 1 / np.abs(a).max(axis=1)
        columns = np.abs(a * rows[:, None]).max(axis=0)
        columns = 1 / np.where(columns, columns, 1)
        a = a * rows[:, None] * columns
        x, *_ = np.linalg.lstsq(a, b * rows, rcond=None)
        if not np.allclose(a @ x, b * rows, atol=1e-9):
            raise ArithmeticError("the sources contradict each other")
        x = x * columns
        # parts that are not connected to ground do not have a voltage
        _, s, vh = np.linalg.svd(a)
        floating = np.abs(vh[s < 1e-13 * s[0]]).sum(axis=0) > 1e-9
        return {p: x[index[self.net(p)]] for p in self.points if not floating[index[self.net(p)]]}


def check(lt, **options):
    """Compare the voltage of every pin."""
    expected = Schematic(lt.contents)
    lt.make_netlist(**options)
    cct = lt.circuit()

    def node(point):
        return str(lt.nodes[f"{point[0]:04d}_{point[1]:04d}"])

    pins = {}
    for point in expected.points:
        pins.setdefault(expected.net(point), point)

    if expected.ac_source is None:
        volts = expected.solve()
        compared = [p for p in pins.values() if p in volts]
        for point in compared:
            assert cct.Voc(node(point), 0).dc.fval == pytest.approx(volts[point].real, rel=1e-6, abs=1e-9)
    else:
        plus, minus = (node(p) for p in expected.ac_source)
        solved = {f: expected.solve(2 * np.pi * f) for f in FREQUENCIES}
        compared = [p for p in pins.values() if p in solved[FREQUENCIES[0]] and node(p) != "0"]
        for point in compared:
            response = cct.transfer(plus, minus, node(point), 0).sympy
            symbols = sorted(response.free_symbols, key=str)
            function = sympy.lambdify(symbols, response, "numpy")
            for f, volts in solved.items():
                values = {"s": 2j * np.pi * f} | {name: GAIN for name in cct.elements if name.startswith("E")}
                # components without a value are 1
                value = function(*(values.get(str(v), 1) for v in symbols))
                assert value == pytest.approx(volts[point], rel=1e-6, abs=1e-6)
    assert compared


@pytest.mark.parametrize("name", EXAMPLES)
def test_examples(name):
    """Every sample file has the right voltages."""
    lt = ltparser.LTspice()
    lt.read(DATA / f"{name}.asc")
    if name in CONTRADICTORY:
        with pytest.raises(ArithmeticError):
            Schematic(lt.contents).solve()
        return
    check(lt, minimal=True)


@pytest.mark.parametrize("name", ["simple2", "resistors+sources_1", "resistors+sources_2", "amm_test_6"])
def test_with_wires(name):
    """The voltages do not depend on the wires in the netlist, or on the names of nodes."""
    lt = ltparser.LTspice()
    lt.read(DATA / f"{name}.asc")
    check(lt)
    check(lt, use_named_nodes=False, renumber_nodes=False)


@pytest.mark.parametrize("letter, angle", product("RM", (0, 90, 180, 270)))
def test_orientations(letter, angle):
    """Labels connect the pins of components that are rotated and mirrored."""
    nets = {
        "voltage": ("in", "0"),
        "current": ("0", "a"),
        "res": ("in", "a"),
        "opamp": ("out", "a", "b"),
        "Opamps\\\\UniversalOpamp2": ("c", "out", "c"),
    }
    turn = MIRROR @ TURN[angle] if letter == "M" else TURN[angle]
    lines = ["Version 4"]
    for i, (symbol, names) in enumerate(
        [*nets.items(), ("res", ("a", "0")), ("res", ("out", "b")), ("res", ("b", "0"))]
    ):
        x = 1000 * (i + 1)
        lines += [f"SYMBOL {symbol} {x} 0 {letter}{angle}", f"SYMATTR InstName X{i}", f"SYMATTR Value {i + 2}"]
        for pin, label in zip(PINS[symbol.rsplit("\\", maxsplit=1)[-1].lower()][1], names):
            dx, dy = turn @ pin
            lines.append(f"FLAG {x + dx} {dy} {label}")
    lt = ltparser.LTspice()
    lt.contents = "\n".join(lines)
    volts = Schematic(lt.contents).solve()
    lt.make_netlist(minimal=True)
    cct = lt.circuit()
    node = Schematic(lt.contents)
    for point in node.points:
        name = str(lt.nodes[f"{point[0]:04d}_{point[1]:04d}"])
        found = cct.Voc(name, 0).dc.subs({"E3": GAIN, "E4": GAIN}).fval
        assert found == pytest.approx(volts[point].real, rel=1e-6, abs=1e-9)
