"""
Component handling for ltparser.

Finds the type, name, and pins of each symbol in a schematic.
"""

import re
from dataclasses import dataclass

from .config import COMPONENTS_CONFIG
from .utils import LTspiceError

# LTspice rotates clockwise, with y increasing downward, and then mirrors
ORIENTATIONS = {
    "R0": lambda x, y: (x, y),
    "R90": lambda x, y: (-y, x),
    "R180": lambda x, y: (-x, -y),
    "R270": lambda x, y: (y, -x),
    "M0": lambda x, y: (-x, y),
    "M90": lambda x, y: (y, x),
    "M180": lambda x, y: (x, -y),
    "M270": lambda x, y: (-y, -x),
}


@dataclass
class Component:
    """A component in a schematic.

    Attributes:
        kind (str): name of the symbol in the configuration, for example ``res``
        prefix (str): type of component in lcapy, for example ``R``
        name (str): name in LTspice, for example ``R1``
        pins (dict): coordinates of each pin
        attributes (dict): other attributes in LTspice, for example ``Value``
    """

    kind: str
    prefix: str
    name: str
    pins: dict
    attributes: dict


def rotate_point(x, y, orientation):
    """
    Rotate and mirror a point.

    Args:
        x (int): horizontal coordinate of point
        y (int): vertical coordinate of point
        orientation (str): rotation ``R0``, ``R90``, ``R180``, or ``R270``.  The same
            with ``M`` is also mirrored left to right.

    Returns:
        tuple: (x, y) coordinates in the schematic
    """
    return ORIENTATIONS[orientation](x, y)


def direction_between(start, end):
    """
    Describe the direction from one point to another.

    Args:
        start (tuple): (x, y) coordinates
        end (tuple): (x, y) coordinates

    Returns:
        str: ``right``, ``left``, ``down``, or ``up``
    """
    dx, dy = end[0] - start[0], end[1] - start[1]
    if abs(dx) > abs(dy):
        return "right" if dx > 0 else "left"
    return "down" if dy > 0 else "up"


def find_symbol(symbol):
    """
    Find a symbol in the configuration.

    Args:
        symbol (str): name in the schematic, perhaps with a folder such as ``Misc/``

    Returns:
        str: name in the configuration

    Raises:
        LTspiceError: if the symbol cannot be converted
    """
    name = re.split(r"[/\\]+", symbol)[-1]
    if name in COMPONENTS_CONFIG:
        return name
    for known in COMPONENTS_CONFIG:
        if known.lower() == name.lower():
            return known
    raise LTspiceError(f"the symbol '{symbol}' cannot be converted")


def lcapy_name(name, prefix):
    """
    Change a name so that lcapy recognizes the type of component.

    Only the first underscore is kept, because lcapy cannot draw a subscript of a subscript.

    Args:
        name (str): name in LTspice, for example ``U1``
        prefix (str): type in lcapy, for example ``E``

    Returns:
        str: name for lcapy, for example ``E1``
    """
    first, underscore, rest = re.sub(r"\W", "_", name).partition("_")
    name = first + underscore + rest.replace("_", "")
    if name.startswith(prefix):
        return name
    numbered = re.fullmatch(r"[A-Z]+(\d+)", name)
    return prefix + (numbered.group(1) if numbered else name)


def make_component(group):
    """
    Create a component from a parsed SYMBOL.

    Args:
        group (list): the SYMBOL line followed by its SYMATTR lines

    Returns:
        Component: the component

    Raises:
        LTspiceError: if the symbol cannot be converted
    """
    _, symbol, x0, y0, orientation = group[0]
    attributes = {line[1]: line[2].strip() for line in group[1:] if line[0] == "SYMATTR"}
    kind = find_symbol(symbol)
    config = COMPONENTS_CONFIG[kind]
    pins = {}
    for pin, (x, y) in config["pins"].items():
        dx, dy = rotate_point(x, y, orientation)
        pins[pin] = (x0 + dx, y0 + dy)
    return Component(kind, config["prefix"], attributes.pop("InstName", ""), pins, attributes)
