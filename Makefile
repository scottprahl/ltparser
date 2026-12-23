PACKAGE         := ltparser

COVERAGE_MIN    := 100
# these notebooks draw circuits, which needs LaTeX
LITE_SKIP_NOTEBOOKS := 01_basics.ipynb 02_basics.ipynb passive_filters.ipynb resistors_sources.ipynb \
                       voltage_dividers.ipynb voltmeter_ammeters.ipynb

include common.mk
