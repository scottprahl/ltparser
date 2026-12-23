"""
Node management for ltparser.

Finds the nodes in a schematic and what is connected to what.
"""

import re
from itertools import count

import networkx as nx

from .utils import node_key

GROUND_NAMES = ("0", "GND")


def safe_node_name(label):
    """
    Change a label so that lcapy accepts it as the name of a node.

    Only the first underscore is kept, because lcapy cannot draw a subscript of a subscript.

    Args:
        label (str): label in LTspice, for example ``V_LPF_out``

    Returns:
        str: label with letters, digits, ``+``, ``-``, and one ``_``, for example ``V_LPF-out``
    """
    label = re.sub("[\u2010-\u2015\u2212]", "-", label)  # other kinds of dashes
    first, underscore, rest = re.sub(r"[^A-Za-z0-9_+-]", "_", label).partition("_")
    return first + underscore + rest.replace("_", "-")


def is_inside(point, start, end):
    """Return True if a point is on a wire, but not at an end."""
    (x, y), (x1, y1), (x2, y2) = point, start, end
    return (
        point not in (start, end)
        and (x - x1) * (y2 - y1) == (y - y1) * (x2 - x1)
        and min(x1, x2) <= x <= max(x1, x2)
        and min(y1, y2) <= y <= max(y1, y2)
    )


class NodeManager:
    """
    Finds the nodes of a schematic.

    Every end of a wire, pin, and label is a node, because lcapy needs all of them to draw the
    circuit.  Points are (x, y) coordinates.

    Attributes:
        nodes (dict): node of each point, by key.  Unnamed nodes are integers, and ground is 0.
        graph (networkx.Graph): points that are connected by wires
        wires (list): pairs of points, divided wherever a pin or another wire is attached
        labels (dict): label of each point that has one
        nets (dict): number of the net of each point.  Points with the same label are in the same net.
    """

    def __init__(self):
        """Initialize node manager."""
        self.nodes = {}
        self.graph = nx.Graph()
        self.wires = []
        self.labels = {}
        self.nets = {}

    def node(self, point):
        """Return the node at a point."""
        return self.nodes[node_key(*point)]

    def add_node(self, x, y, name=None):
        """
        Add a node at coordinates (x, y), unless there is one already.

        Args:
            x (int): horizontal coordinate of node
            y (int): vertical coordinate of node
            name (str or int): node name, or the next number if None

        Returns:
            int or str: number or name of the node
        """
        key = node_key(x, y)
        if key not in self.nodes:
            if name is None:
                used = {str(value) for value in self.nodes.values()} | {str(s) for s in self.labels.values()}
                name = max((v for v in self.nodes.values() if isinstance(v, int)), default=0) + 1
                while str(name) in used:
                    name += 1
            self.nodes[key] = name
        return self.nodes[key]

    def _read_labels(self, parsed_data):
        """Read all labels.  LTspice ignores case, so the first spelling is used for all."""
        spelling = {}
        self.labels = {}
        for line in parsed_data:
            if line[0][0] == "FLAG":
                _, x, y, label = line[0]
                name = 0 if label.upper() in GROUND_NAMES else safe_node_name(label)
                self.labels.setdefault((x, y), spelling.setdefault(str(name).lower(), name))

    def _connect(self, parsed_data, pins):
        """Find which points are connected."""
        ends = [((line[1], line[2]), (line[3], line[4])) for line in parsed_data if line[0] == "WIRE"]
        ports = [(line[1], line[2]) for line in parsed_data if line[0] == "IOPIN"]
        points = [*self.labels, *(point for wire in ends for point in wire), *pins, *ports]
        points = list(dict.fromkeys(points))

        self.wires = []
        for start, end in ends:
            inside = sorted(p for p in points if is_inside(p, start, end))
            stops = [start, *(inside if start < end else reversed(inside)), end]
            self.wires.extend((a, b) for a, b in zip(stops, stops[1:]) if a != b)

        self.graph = nx.Graph()
        self.graph.add_nodes_from(points)
        self.graph.add_edges_from(self.wires)

        by_label = nx.Graph(self.graph)
        by_label.add_edges_from((point, ("label", name)) for point, name in self.labels.items())
        self.nets = {}
        for number, net in enumerate(nx.connected_components(by_label)):
            self.nets.update({point: number for point in net if point in self.graph})
        return points

    def make_nodes(self, parsed_data, pins=()):
        """
        Create a node for every end of a wire, pin, label, and port.

        A label is the name of its node.  If the same label is used again then ``_1``, ``_2``,
        and so on are added (``-1``, ``-2`` if the label has an underscore), except that ground is always 0.

        Args:
            parsed_data (list): parsed lines of the schematic
            pins (list): points with a pin of a component
        """
        self._read_labels(parsed_data)
        points = self._connect(parsed_data, pins)
        self.nodes = {}
        taken = set(self.labels.values())
        used = set()
        for (x, y), label in self.labels.items():
            name = label
            if label in used and label != 0:
                mark = "-" if "_" in label else "_"
                name = next(n for i in count(1) if (n := f"{label}{mark}{i}") not in taken)
                taken.add(name)
            used.add(label)
            self.add_node(x, y, name=name)
        for point in points:
            self.add_node(*point)

    def make_nets(self, parsed_data, pins=()):
        """
        Create one node for all points that are connected.

        Args:
            parsed_data (list): parsed lines of the schematic
            pins (list): points with a pin of a component
        """
        self._read_labels(parsed_data)
        points = self._connect(parsed_data, pins)
        self.nodes = {}
        names = {}
        for point, label in self.labels.items():
            net = self.nets[point]
            if label == 0 or net not in names:
                names[net] = label
        for x, y in points:
            net = self.nets[x, y]
            names[net] = self.add_node(x, y, name=names.get(net))

    def links(self):
        """
        Find nodes that are connected only by a label.

        Returns:
            list: pairs of nodes that have to be connected
        """
        pieces = {}
        for piece in nx.connected_components(self.graph):
            nodes = [self.node(point) for point in self.graph if point in piece]
            # ground is best, then a name
            best = min(nodes, key=lambda node: (node != 0, not isinstance(node, str)))
            pieces.setdefault(self.nets[next(iter(piece))], []).append(best)
        pairs = []
        for nodes in pieces.values():
            first = min(nodes, key=lambda node: node != 0)
            pairs.extend((first, node) for node in dict.fromkeys(nodes) if node != first)
        return pairs
