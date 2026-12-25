Changelog
=========

0.3.0 (2026-12-25)
------------------
Changed results:

* every ground is node ``0``.  Separate ground symbols were separate nodes, so many circuits had 0V everywhere
* points with the same label are connected
* labels are the names of nodes, for example ``cct["Vout"]``.  Use ``use_named_nodes=False`` for numbers
* the + and - inputs of the ``opamp`` symbol are no longer swapped
* the output of ``UniversalOpamp2`` is relative to ground, not to its negative supply
* current sources have the same direction as in LTspice
* ``4k7`` is 4700, ``1T`` is 1e12, ``1mil`` is 25.4e-6, and the Greek letter mu is micro
* a symbol that cannot be converted raises ``LTspiceError`` instead of being left out
* batteries are voltage sources, because lcapy cannot analyze its own battery

New:

* read symbols that are mirrored, or in a folder such as ``Misc\\EuropeanResistor``
* add voltmeters, ammeters, ``UniversalOpamp``, ``npn``, ``pnp``, and other symbols
* add ports for each ``IOPIN``
* connect components that touch without a wire
* read the ``AC`` amplitude and phase of a source, and the amplitude of ``SINE()``
* draw circuits with parts that are only connected by labels or grounds
* draw op-amps with their inputs in the same places as LTspice
* add ``parse_value()``, which converts text such as ``3.3k`` to a number

Fixes:

* names and values with an ``x``, like ``Rx``, no longer lose it when nodes are renumbered
* ``circuit()`` works without calling ``make_netlist()``
* ``transfer()`` does not remove the source from the circuit, and avoids an lcapy shortcut that can give nan

Other:

* split the code into modules, and remove ``ComponentMatcher``, ``renumber_grounds()``, and ``renumber_nodes()``
* move the sample files to ``docs/data``
* pyparsing is not needed
* require Python 3.11 or later
* add documentation, JupyterLite, tests of every line, and a comparison with a separate circuit solver

0.2.0 (2025-12-05)
------------------
* can renumber netlist nodes
* simple op-amp circuit works
* no more ``setup.cfg`` or ``setup.py``
* blacked everything

0.1.0 (never released)
----------------------
* basic functionality
