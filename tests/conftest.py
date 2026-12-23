"""Settings and sample files for all tests."""

from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import pytest

import ltparser

matplotlib.use("Agg")

DATA = Path(__file__).resolve().parent.parent / "docs" / "data"

# a 10V source from (0, 0) down to (0, 80), with wires to (160, 0) and to (160, 80), which is ground
SOURCE = """Version 4
SHEET 1 880 680
WIRE 0 0 160 0
WIRE 0 80 160 80
FLAG 160 80 0
SYMBOL voltage 0 -16 R0
SYMATTR InstName V1
SYMATTR Value 10
"""


@pytest.fixture
def load():
    """Return a function that reads a sample file."""

    def _load(name):
        lt = ltparser.LTspice()
        lt.read(DATA / f"{name}.asc")
        return lt

    return _load


@pytest.fixture
def schematic():
    """Return a function that creates a schematic from text, after a source and its wires."""

    def _schematic(text, start=SOURCE):
        lt = ltparser.LTspice()
        lt.contents = start + text
        return lt

    return _schematic


@pytest.fixture(autouse=True)
def close_figures():
    """Close every figure after each test."""
    yield
    plt.close("all")
