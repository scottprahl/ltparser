.. |test-badge| image:: https://github.com/scottprahl/ltparser/actions/workflows/test.yaml/badge.svg
   :target: https://github.com/scottprahl/ltparser/actions/workflows/test.yaml
   :alt: Testing

.. |coverage-badge| image:: https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/scottprahl/ltparser/badges/coverage.json
   :target: https://github.com/scottprahl/ltparser/actions/workflows/test.yaml
   :alt: Coverage

.. |pypi-badge| image:: https://img.shields.io/pypi/v/ltparser?color=4c1
   :target: https://pypi.org/project/ltparser/
   :alt: PyPI

.. |pyversions-badge| image:: https://img.shields.io/pypi/pyversions/ltparser?color=4c1
   :target: https://pypi.org/project/ltparser/
   :alt: Python versions

.. |conda-badge| image:: https://img.shields.io/conda/vn/conda-forge/ltparser?label=conda&color=4c1
   :target: https://github.com/conda-forge/ltparser-feedstock
   :alt: Conda

.. |downloads-badge| image:: https://img.shields.io/pypi/dm/ltparser?color=4c1
   :target: https://pypi.org/project/ltparser/
   :alt: Downloads

.. |license-badge| image:: https://img.shields.io/github/license/scottprahl/ltparser?color=4c1
   :target: https://github.com/scottprahl/ltparser/blob/main/LICENSE.txt
   :alt: License

.. |readthedocs-badge| image:: https://readthedocs.org/projects/ltparser/badge
   :target: https://ltparser.readthedocs.io
   :alt: Docs

.. |doi-badge| image:: https://img.shields.io/badge/DOI-10.5281%2Fzenodo.25642925-4c1
   :target: https://doi.org/10.5281/zenodo.25642925
   :alt: DOI

.. |lite-badge| image:: https://img.shields.io/badge/try-JupyterLite-4c1.svg
   :target: https://scottprahl.github.io/ltparser/
   :alt: Try JupyterLite


ltparser
========

=================  =====================================================================
**Testing**        |test-badge| |coverage-badge|
**Package**        |pypi-badge| |conda-badge| |pyversions-badge| |downloads-badge|
**Documentation**  |readthedocs-badge| |doi-badge| |license-badge|
**Explore**        |lite-badge|
=================  =====================================================================

``ltparser`` converts schematics drawn with
`LTspice <https://www.analog.com/en/resources/design-tools-and-calculators/ltspice-simulator.html>`_
to netlists for `lcapy <https://lcapy.readthedocs.io>`_, which finds formulas for voltages, currents,
impedances, and transfer functions.  Draw the circuit in LTspice, save it as an ``.asc`` file, and
analyze it in Python.

Usage
-----

Read a schematic and find its transfer function.  The sample files are in ``docs/data``:

.. code-block:: python

    import ltparser

    lt = ltparser.LTspice()
    lt.read("docs/data/passive_filter_band_pass.asc")
    cct = lt.circuit()

    print(cct.transfer("V1", "P1"))    # 25000000/(s**2 + 200*s + 25000000)
    cct.draw()

.. image:: docs/images/passive_filter_band_pass.png
   :alt: Series resonant filter

``V1`` is the source and ``P1`` is the first port, which is a label with a port type in LTspice.
Any two components can be used.  Drawing needs LaTeX, but nothing else does.

Labels are the names of nodes, and ground is always ``0``:

.. code-block:: python

    lt.read("docs/data/voltage_divider_6.asc")
    cct = lt.circuit()
    print(cct["A"].V)
    print(cct.impedance("A", 0))

.. image:: docs/images/voltage_divider_6.png
   :alt: Voltage divider

The gain of an op-amp is a symbol with the name of the op-amp.  Let it go to infinity for an ideal one:

.. code-block:: python

    lt.read("docs/data/inverting_opamp_simple.asc")
    cct = lt.circuit()
    gain = cct.transfer("Vin", "P1")
    print(gain)                        # -5*E1/(E1 + 6)
    print(gain.limit("E1", "oo"))      # -5

.. image:: docs/images/inverting_opamp_simple.png
   :alt: Inverting amplifier

It is much easier to draw a twin-T notch filter than to write its netlist:

.. code-block:: python

    lt.read("docs/data/twin_t.asc")
    lt.circuit().draw()

.. image:: docs/images/twin_t.png
   :alt: Twin-T notch filter

Netlists
--------

``make_netlist()`` returns the netlist.  It has a node for every corner, so that lcapy can draw the
circuit.  With ``minimal=True`` there is one node for everything that is connected:

.. code-block:: python

    lt.read("docs/data/inverting_opamp_simple.asc")
    print(lt.make_netlist(minimal=True))

which prints::

    R1 1 2 1000.0
    R2 2 Vout 5000.0
    R3 3 0 833.0
    Vin 1 0 {Vin}
    E1 Vout 0 opamp 3 2
    P1 Vout 0; v=Vout

What is converted
-----------------

======================  =====================================================================
Component               LTspice symbols
======================  =====================================================================
resistor                ``res``, ``res2``, ``EuropeanResistor``
capacitor               ``cap``, ``polcap``, ``EuropeanCap``, ``EuropeanPolcap``
inductor                ``ind``, ``ind2``
voltage source          ``voltage``, ``signal``, ``battery``, ``cell``
current source          ``current``
op-amp                  ``opamp``, ``UniversalOpamp``, ``UniversalOpamp2``
transistor              ``npn``, ``pnp`` (these can be drawn, but not analyzed)
meter                   ``Ammeter``, and the symbols ``ammeter`` and ``voltmeter`` in the samples
======================  =====================================================================

* Any other symbol raises ``LTspiceError``.
* Symbols may be rotated and mirrored.
* Values are read as in LTspice: ``M`` is milli, ``Meg`` is mega, and ``4k7`` is 4700.
* A source with an ``AC`` value, or else ``SINE()``, is a sine wave of any frequency.  The frequency,
  offset, and delay in ``SINE()`` are not used, and other waveforms raise ``LTspiceError``.
* Op-amps have no supplies or limits, so their supply pins are not connected to anything.
* Coupling between inductors, models, and simulation commands are not converted.
* Only the first ``_`` in a name is kept, because lcapy cannot draw the others: the label
  ``V_LPF_out`` is the node ``V_LPF-out``.
* When a label is used twice, the nodes are ``Vs`` and ``Vs_1`` and they are connected.

Installation
------------

``ltparser`` needs Python 3.11 or later.  Until it is on PyPI, install it from GitHub::

    pip install git+https://github.com/scottprahl/ltparser.git

Citation
--------

If you use ``ltparser`` in academic or technical work, please cite:

Prahl, S. (2026). *ltparser: Convert LTspice schematics to netlists for symbolic circuit analysis with lcapy*
(Version 0.3.0) [Computer software]. Zenodo. https://doi.org/10.5281/zenodo.25642925

BibTeX
^^^^^^

.. code-block:: bibtex

   @software{ltparser_prahl_2026,
     author    = {Scott Prahl},
     title     = {{ltparser}: Convert LTspice schematics to netlists for symbolic circuit analysis with lcapy},
     year      = {2026},
     version   = {0.3.0},
     doi       = {10.5281/zenodo.25642925},
     url       = {https://github.com/scottprahl/ltparser},
     publisher = {Zenodo}
   }

The DOI above always resolves to the newest release.  Zenodo also assigns a separate DOI to every
release.  To cite the exact version you used, choose it from the version list on the
`Zenodo record <https://doi.org/10.5281/zenodo.25642925>`_.

License
-------

``ltparser`` is licensed under the terms of the MIT license.
