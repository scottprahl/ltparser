"""
ltparser - LTspice circuit file parser.

A Python library for parsing LTspice .asc files and generating netlists
compatible with lcapy for symbolic circuit analysis.
"""

from .netlist import NetlistGenerator
from .nodes import NodeManager
from .parser import LTspice
from .transformations import NetlistTransformer
from .utils import LTspiceError, parse_value

__version__ = "0.3.0"
__author__ = "Scott Prahl"
__email__ = "scott.prahl@oit.edu"
__copyright__ = "2022-2026, Scott Prahl"
__license__ = "MIT"
__url__ = "https://github.com/scottprahl/ltparser"

__all__ = [
    "LTspice",
    "LTspiceError",
    "NetlistGenerator",
    "NetlistTransformer",
    "NodeManager",
    "parse_value",
]
