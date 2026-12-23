"""Tests of the circuit returned by ltparser."""

import lcapy
import pytest


@pytest.mark.parametrize("minimal", [True, False])
def test_transfer(load, minimal):
    """The transfer function of a filter is right, however often it is found."""
    lt = load("passive_filter_band_pass")
    lt.make_netlist(minimal=minimal)
    cct = lt.circuit()
    expected = lcapy.transfer("25000000/(s**2 + 200*s + 25000000)")
    assert cct.transfer("V1", "P1") == expected
    assert cct.transfer("V1", "C1") == expected


@pytest.mark.filterwarnings("error:Removing voltage source")
def test_transfer_keeps_the_source(load):
    """Finding a transfer function does not change the circuit."""
    cct = load("voltage_divider_1").circuit()
    assert cct.transfer("V", "R2") == 0.2
    assert "V" in cct.elements
    assert cct["A"].V.dc.fval == pytest.approx(2)


def test_draw_ground(load, monkeypatch):
    """Ground symbols are drawn unless something else is asked for."""
    options = []
    monkeypatch.setattr(lcapy.Circuit, "draw", lambda self, filename=None, **kwargs: options.append((filename, kwargs)))
    cct = load("simple1").circuit()
    cct.draw(scale=0.5)
    cct.draw("a.png", autoground="false")
    assert options == [(None, {"autoground": "true", "scale": 0.5}), ("a.png", {"autoground": "false"})]
