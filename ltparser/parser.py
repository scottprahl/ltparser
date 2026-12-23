"""
Main LTspice parser class.

Handles reading and parsing LTspice .asc files and coordinates
netlist generation.
"""

import re
import warnings
from pathlib import Path

import matplotlib.pyplot as plt

from .circuit import Circuit
from .components import ORIENTATIONS
from .netlist import NetlistGenerator
from .utils import LTspiceError

# LTspice has used all of these
ENCODINGS = ("utf-8-sig", "utf-16", "utf-16-le", "utf-16-be", "latin-1")


def parse_line(line):
    """
    Parse one line of a schematic.

    Args:
        line (str): the line

    Returns:
        list: the type of line and its values, or None if the line does not affect the circuit

    Raises:
        ValueError: if the line is not complete
    """
    word, _, rest = line.strip().partition(" ")
    if word == "WIRE":
        x1, y1, x2, y2 = rest.split()
        return [word, int(x1), int(y1), int(x2), int(y2)]
    if word == "SYMBOL":
        name, x, y, orientation = rest.rsplit(maxsplit=3)
        orientation = "R0" if orientation == "R" else orientation
        if orientation not in ORIENTATIONS:
            raise ValueError(f"unknown orientation {orientation}")
        return [word, name.strip(), int(x), int(y), orientation]
    if word == "SYMATTR":
        name, _, value = rest.partition(" ")
        return [word, name, value]
    if word in ("FLAG", "IOPIN"):
        x, y, name = rest.split(maxsplit=2)
        return [word, int(x), int(y), name]
    return [word, rest] if word == "TEXT" else None


class LTspice:
    """
    Main class for parsing and processing LTspice files.

    Attributes:
        filename (str): name of the file
        contents (str): contents of the file
        parsed (list): parsed lines of the file.  A symbol is a list of its lines.
        nodes (dict): node of each point, by key
        netlist (str): the netlist
    """

    def __init__(self):
        """Initialize LTspice parser."""
        self.filename = None
        self.contents = None
        self.parsed = None
        self.nodes = {}
        self.netlist = None

    def read(self, filename):
        """
        Read an LTspice .asc file, whatever its encoding.

        Args:
            filename (str or Path): name of the file

        Raises:
            LTspiceError: if the file is not an LTspice schematic
        """
        raw = Path(filename).read_bytes()
        for encoding in ENCODINGS:
            try:
                text = raw.decode(encoding)
            except UnicodeDecodeError:
                continue
            if text.lstrip("\ufeff \t\r\n").startswith("Version"):
                self.filename = filename
                self.contents = text
                self.parsed = None
                self.nodes = {}
                self.netlist = None
                return
        raise LTspiceError(f"{filename} is not an LTspice schematic")

    def parse(self):
        """
        Parse the contents of the file.

        Raises:
            LTspiceError: if no file has been read or a line is not complete
        """
        if self.contents is None:
            raise LTspiceError("use read() first")

        parsed = []
        symbol = None
        for number, line in enumerate(self.contents.splitlines(), start=1):
            try:
                values = parse_line(line)
            except ValueError as error:
                raise LTspiceError(f"line {number} cannot be read: {line.strip()} ({error})") from error
            if values is None:
                continue
            if values[0] == "SYMBOL":
                symbol = [values]
                parsed.append(symbol)
            elif values[0] == "SYMATTR":
                if symbol:
                    symbol.append(values)
            elif values[0] == "FLAG":
                parsed.append([values])
            else:
                parsed.append(values)
                if values[0] == "TEXT" and re.search(r"!\s*K\w*\s", values[1], re.IGNORECASE):
                    warnings.warn("coupling between inductors is not included", UserWarning, stacklevel=2)
        self.parsed = parsed

    def print_parsed(self):
        """Print parsed data in readable format."""
        for i, line in enumerate(self.parsed or []):
            print(f"{i}: {line}")

    def print_nodes(self):
        """Print nodes dictionary."""
        print(self.nodes)

    def plot_nodes(self):
        """
        Plot circuit nodes using matplotlib.

        Creates a scatter plot showing node positions and labels.
        """
        if not self.nodes:
            print("No nodes to plot.")
            return

        plt.figure(figsize=(12, 8))
        for key, node in self.nodes.items():
            x, y = (int(value) for value in key.split("_"))
            plt.plot(x, y, "o", color="black" if node == 0 else "blue", alpha=0.6, markersize=10)
            plt.annotate(str(node), (x, y), xytext=(5, 5), textcoords="offset points", fontsize=8, color="red")

        plt.xlabel("X")
        plt.ylabel("Y")
        plt.title("Circuit Nodes")
        plt.grid(True, alpha=0.3)
        plt.gca().invert_yaxis()  # LTspice has Y increasing downward
        plt.show()

    def make_netlist(
        self,
        use_named_nodes=True,
        include_directions=True,
        minimal=False,
        reorient_rlc=True,
        renumber_nodes=True,
    ):
        """
        Generate netlist from the file, which is parsed first if needed.

        Args:
            use_named_nodes (bool): use labels as the names of nodes, instead of numbers
            include_directions (bool): include how to draw each wire and component
            minimal (bool): only include components, with one node for everything that is connected
            reorient_rlc (bool): reorient R/L/C and wires to go right or down only
            renumber_nodes (bool): renumber nodes in order of appearance

        Returns:
            str: Generated netlist

        Raises:
            LTspiceError: if something in the schematic cannot be converted
        """
        if self.parsed is None:
            self.parse()

        generator = NetlistGenerator(self.parsed)
        self.netlist = generator.generate(
            use_named_nodes=use_named_nodes,
            include_directions=include_directions,
            minimal=minimal,
            reorient_rlc=reorient_rlc,
            renumber_nodes=renumber_nodes,
        )
        self.nodes = generator.nodes
        return self.netlist

    def circuit(self):
        """
        Create an lcapy circuit from the netlist, which is made first if needed.

        Returns:
            Circuit: an ``lcapy.Circuit`` that is drawn with ground symbols
        """
        if self.netlist is None:
            self.make_netlist()

        cct = Circuit()
        for line in self.netlist.splitlines():
            cct.add(line)
        return cct
