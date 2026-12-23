"""Generate the images in README.rst, using the code shown there.  This needs LaTeX."""

from pathlib import Path

import ltparser

DOCS = Path(__file__).resolve().parent.parent

for name in (
    "passive_filter_band_pass",
    "voltage_divider_6",
    "inverting_opamp_simple",
    "twin_t",
    "amm_test_6",
    "volt_test_6",
):
    lt = ltparser.LTspice()
    lt.read(DOCS / "data" / f"{name}.asc")
    lt.circuit().draw(str(DOCS / "images" / f"{name}.png"), scale=0.5)
