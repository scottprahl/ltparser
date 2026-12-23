"""
Circuit that is returned by ltparser.

This is an lcapy circuit with corrections for two problems in lcapy 1.27.
"""

import warnings

import lcapy


class Circuit(lcapy.Circuit):
    """An lcapy circuit that is drawn with ground symbols, and with a reliable ``transfer()``."""

    def draw(self, filename=None, **kwargs):
        """
        Draw the circuit, with a ground symbol wherever there is one in LTspice.

        Args:
            filename (str): name of the image to create, or None to show it in a notebook
            **kwargs: any option of ``lcapy.Circuit.draw()``
        """
        return super().draw(filename, **({"autoground": "true"} | kwargs))

    def _ladder(self, *_args, **_kwargs):
        """Do not use the shortcut for ladder networks, because the result can be nan."""
        return None

    def apply_test_voltage_source(self, *args, **kwargs):
        """Replace a source in a copy, because lcapy would remove it from this circuit."""
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", message="Removing voltage source")
            return lcapy.Circuit.apply_test_voltage_source(self.copy(), *args, **kwargs)
