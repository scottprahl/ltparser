"""
Utility functions for ltparser.

Common helper functions used across multiple modules.
"""

import re
from decimal import Decimal

# decimal, so that 6.6 with the prefix u is 6.6e-6 and not 6.5999999999999995e-6
SI_PREFIXES = {
    "t": Decimal("1e12"),
    "g": Decimal("1e9"),
    "meg": Decimal("1e6"),
    "k": Decimal("1e3"),
    "r": Decimal("1"),
    "m": Decimal("1e-3"),
    "mil": Decimal("25.4e-6"),
    "u": Decimal("1e-6"),
    "\u00b5": Decimal("1e-6"),  # micro sign
    "\u03bc": Decimal("1e-6"),  # Greek mu
    "n": Decimal("1e-9"),
    "p": Decimal("1e-12"),
    "f": Decimal("1e-15"),
}

_NUMBER = re.compile(r"([+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?)\s*(.*)", re.IGNORECASE)
_SUFFIX = re.compile(r"(meg|mil|[tgkrmu\u00b5\u03bcnpf])?(\d*)([^\W\d_]*|[\u2126\u03a9])(\s.*)?", re.IGNORECASE)


class LTspiceError(ValueError):
    """Raised when a file is not an LTspice schematic or has something that cannot be converted."""


def parse_value(text):
    """
    Convert an LTspice value to a number.

    A value is a number, an optional SI prefix, and an optional unit that is ignored.
    As in LTspice, case does not matter, so ``M`` is milli and ``Meg`` is mega, and
    the prefix may replace the decimal point.

    Examples:
        ``1mA`` is 0.001, ``3µ`` is 3e-6, ``10k`` is 10000, and ``4k7`` is 4700.

    Args:
        text (str): the value

    Returns:
        float: the number, or None if the text is not a number, for example ``{R}``
    """
    number = _NUMBER.fullmatch(str(text).strip())
    if not number:
        return None
    digits, rest = number.groups()
    suffix = _SUFFIX.fullmatch(rest)
    if not suffix:
        return None
    prefix, decimals = suffix.group(1), suffix.group(2)
    if decimals:
        if not prefix or not digits.lstrip("+-").isdigit():
            return None
        digits += "." + decimals
    return float(Decimal(digits) * SI_PREFIXES[prefix.lower() if prefix else "r"])


def node_key(x, y):
    """
    Create a unique key for a node.

    Args:
        x (int): horizontal coordinate
        y (int): vertical coordinate

    Returns:
        str: the key, for example ``0100_-020``
    """
    return f"{x:04d}_{y:04d}"
