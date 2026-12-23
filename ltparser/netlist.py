"""
Netlist generation for ltparser.

Handles conversion of parsed LTspice data to circuit netlists.
"""

import math
import re
import warnings

import networkx as nx

from .components import direction_between, lcapy_name, make_component
from .nodes import NodeManager
from .transformations import NetlistTransformer
from .utils import LTspiceError, node_key, parse_value

_AC = re.compile(r"(?:^|\s)AC\s+(\{.*?\}|\S+)(?:\s+(\S+))?", re.IGNORECASE)
_WAVEFORM = re.compile(r"([A-Za-z]+)\s*\((.*)\)?.*")
_WAVEFORMS = ("PULSE", "EXP", "SFFM", "PWL", "WAVEFILE")


def format_number(value):
    """Return a number with up to 12 digits."""
    return f"{value:.12g}"


def format_symbol(text):
    """Put braces around an expression that lcapy needs to read as one value."""
    return text if re.fullmatch(r"\{.*\}|\w*", text) else "{" + text.replace("{", "(").replace("}", ")") + "}"


def passive_value(text):
    """
    Convert the value of a resistor, capacitor, or inductor.

    Args:
        text (str): value in LTspice

    Returns:
        str: number, expression, or nothing so that lcapy uses the name as the value
    """
    number = parse_value(text)
    return format_symbol(text.strip('"')) if number is None else str(number)


def source_value(name, value, value2=""):
    """
    Convert the value of a voltage or current source.

    A source for AC analysis, or else a sine wave, becomes an lcapy source with an unknown
    frequency.  Otherwise the source is constant.

    Args:
        name (str): name of the source for messages
        value (str): value in LTspice
        value2 (str): second value in LTspice, which often has the amplitude for AC analysis

    Returns:
        str: value for lcapy

    Raises:
        LTspiceError: if the source has another waveform
    """

    def convert(text):
        number = parse_value(text)
        return format_symbol(text) if number is None else format_number(number)

    ac = _AC.search(f"{value} {value2}")
    if ac:
        phase = parse_value(ac.group(2) or "0")
        return f"ac {convert(ac.group(1))}" + (f" {format_number(math.radians(phase))}" if phase else "")

    waveform = _WAVEFORM.fullmatch(value)
    if waveform and waveform.group(1).upper() == "SINE":
        offset, amplitude = [*waveform.group(2).rstrip(")").split(), "", ""][:2]
        if parse_value(offset or "0") != 0:
            warnings.warn(f"the offset of {name} is not included, only its sine wave", UserWarning, stacklevel=2)
        return f"ac {convert(amplitude or '1')}"

    if value.upper().startswith(_WAVEFORMS):
        raise LTspiceError(f"{name} has the waveform '{value}', which cannot be converted")
    return convert(value.strip('"'))


class NetlistGenerator:  # pylint: disable=too-few-public-methods
    """
    Generates netlists from parsed LTspice data.

    Attributes:
        parsed (list): parsed lines of the schematic
        components (list): all components in the schematic
        manager (NodeManager): what is connected to what
        nodes (dict): node of each point, by key
        netlist (str): the netlist
    """

    def __init__(self, parsed_data):
        """
        Initialize netlist generator.

        Args:
            parsed_data (list): parsed lines of the schematic

        Raises:
            LTspiceError: if a component cannot be converted
        """
        self.parsed = parsed_data
        self.components = [make_component(line) for line in parsed_data if line[0][0] == "SYMBOL"]
        self.manager = NodeManager()
        self.nodes = {}
        self.netlist = ""
        self._name_components()

    def _name_components(self):
        """Use names that lcapy recognizes.  Meters are numbered AM1, AM2, and VM1, VM2."""
        meters = {"AM": 0, "VM": 0}
        names = set()
        for part in self.components:
            if part.prefix in meters:
                meters[part.prefix] += 1
                part.name = f"{part.prefix}{meters[part.prefix]}"
            part.name = lcapy_name(part.name, part.prefix)
            if part.name in names:
                raise LTspiceError(f"there are two components named {part.name}")
            names.add(part.name)

    def _component_line(self, part):
        """Return the nodes and value of a component, and how to draw it."""
        node = {pin: self.manager.node(point) for pin, point in part.pins.items()}
        value = part.attributes.get("Value", "")

        if part.prefix == "E":
            center = [(a + b) / 2 for a, b in zip(part.pins["in+"], part.pins["in-"])]
            output = [a - b for a, b in zip(part.pins["out"], center)]
            inputs = [a - b for a, b in zip(part.pins["in+"], part.pins["in-"])]
            # lcapy has the + input on the left when looking toward the output
            mirror = ", mirror" if output[0] * inputs[1] > output[1] * inputs[0] else ""
            direction = direction_between(center, part.pins["out"])
            return f"{part.name} {node['out']} 0 opamp {node['in+']} {node['in-']}", direction + mirror

        if part.prefix == "Q":
            pins = part.pins
            center = [(a + b) / 2 for a, b in zip(pins["collector"], pins["emitter"])]
            direction = direction_between(pins["base"], center)
            return f"{part.name} {node['collector']} {node['base']} {node['emitter']} {part.kind}", direction

        start, end = "n1", "n2"
        if part.prefix == "I":
            # current flows from n1 to n2 inside an LTspice source, and from n2 to n1 in lcapy
            start, end = end, start
        if part.prefix in ("V", "I"):
            value = source_value(part.name, value, part.attributes.get("Value2", ""))
        elif part.prefix in ("AM", "VM"):
            value = ""
        else:
            value = passive_value(value)
        line = f"{part.name} {node[start]} {node[end]} {value}".rstrip()
        return line, direction_between(part.pins[start], part.pins[end])

    def _placement_lines(self):
        """
        Position parts of the drawing that are not connected by wires or components.

        lcapy cannot draw these without knowing where they are.  An open circuit does not
        change the circuit and is not drawn.
        """
        drawn = nx.Graph(self.manager.graph)
        for part in self.components:
            pins = list(part.pins.values())
            drawn.add_edges_from(zip(pins, pins[1:]))
        # ground is drawn separately at each point, so it cannot be used to position anything
        groups = [
            [point for point in self.manager.graph if point in group and self.manager.node(point) != 0]
            for group in nx.connected_components(drawn)
        ]
        first, *others = [group for group in groups if group] or [[]]
        lines = []
        for i, group in enumerate(others, start=1):
            pairs = [(a, b) for a in first for b in group]
            # it is best if they are in line, and then if they are close
            a, b = min(pairs, key=lambda p: (min(abs(p[0][0] - p[1][0]), abs(p[0][1] - p[1][1])), math.dist(*p)))
            size = max(1, round(math.dist(a, b) / 80, 1))
            angle = round(math.degrees(math.atan2(a[1] - b[1], b[0] - a[0])), 1)
            how = f"rotate={angle:g}, size={size:g}" if angle % 90 else f"{direction_between(a, b)}={size:g}"
            lines.append(f"O{i} {self.manager.node(a)} {self.manager.node(b)}; {how}\n")
            first = first + group
        return lines

    def _port_lines(self, minimal):
        """Return a port for each IOPIN."""
        lines = []
        pins = [(line[1], line[2]) for line in self.parsed if line[0] == "IOPIN"]
        for i, (x, y) in enumerate(pins, start=1):
            label = self.manager.labels.get((x, y))
            if label is None:
                label = f"PORT_{node_key(x, y).replace('-', 'm')}"
                warnings.warn(f"the port at ({x}, {y}) has no label, so it is {label}", UserWarning, stacklevel=2)
            direction = "" if minimal else "down, "
            lines.append(f"P{i} {self.manager.node((x, y))} 0; {direction}v={label}\n")
        return lines

    def generate(
        self,
        use_named_nodes=True,
        include_directions=True,
        minimal=False,
        reorient_rlc=True,
        renumber_nodes=True,
    ):
        """
        Generate netlist from parsed data.

        Args:
            use_named_nodes (bool): use labels as the names of nodes, instead of numbers
            include_directions (bool): include how to draw each wire and component
            minimal (bool): only include components, with one node for everything that is connected
            reorient_rlc (bool): reorient R/L/C and wires to go right or down only
            renumber_nodes (bool): renumber nodes in order of appearance

        Returns:
            str: Generated netlist
        """
        pins = [point for part in self.components for point in part.pins.values()]
        if minimal:
            self.manager.make_nets(self.parsed, pins)
        else:
            self.manager.make_nodes(self.parsed, pins)

        node = self.manager.node
        lines = []
        if not minimal:
            for a, b in self.manager.wires:
                lines.append(f"W {node(a)} {node(b)}; {direction_between(a, b)}\n")
        for part in self.components:
            line, direction = self._component_line(part)
            lines.append(f"{line}; {direction}\n")
        netlist = "".join(lines)

        if reorient_rlc:
            netlist = NetlistTransformer.reorient_rlc(netlist)
        if minimal or not include_directions:
            netlist = re.sub(";.*", "", netlist)

        netlist += "".join(self._port_lines(minimal))
        if not minimal:
            netlist += "".join(f"W {a} {b}; ignore\n" for a, b in self.manager.links())
            if include_directions:
                netlist += "".join(self._placement_lines())

        self.nodes = self.manager.nodes
        if not use_named_nodes:
            netlist, self.nodes = NetlistTransformer.convert_named_nodes_to_numbers(netlist, self.nodes)
        if renumber_nodes:
            netlist, self.nodes = NetlistTransformer.renumber_nodes(netlist, self.nodes)
        self.netlist = netlist
        return netlist
