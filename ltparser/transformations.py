"""
Netlist transformations for ltparser.

Handles renumbering, reorientation, and other netlist transformations.
"""


def node_positions(parts):
    """
    Find which words in a line of a netlist are nodes.

    Args:
        parts (list): words in the line

    Returns:
        tuple: positions of the nodes
    """
    if len(parts) < 3:
        return ()
    if "opamp" in parts[3:4]:
        return (1, 2, 4, 5)
    if parts[0].startswith("Q"):
        return (1, 2, 3)
    return (1, 2)


def netlist_nodes(netlist):
    """
    List the nodes in a netlist.

    Args:
        netlist (str): lines of the netlist

    Returns:
        list: names of nodes as strings, in order of first appearance
    """
    nodes = {}
    for line in netlist.splitlines():
        parts = line.partition(";")[0].split()
        nodes.update(dict.fromkeys(parts[i] for i in node_positions(parts)))
    return list(nodes)


class NetlistTransformer:
    """Handles transformations applied to netlists."""

    @staticmethod
    def rename_nodes(netlist, names):
        """
        Change the names of nodes.

        Args:
            netlist (str): lines of the netlist
            names (dict): new name of each node that changes, both as strings

        Returns:
            str: updated netlist
        """
        lines = []
        for line in netlist.splitlines():
            main, semicolon, options = line.partition(";")
            parts = main.split()
            for i in node_positions(parts):
                parts[i] = names.get(parts[i], parts[i])
            lines.append(" ".join(parts) + semicolon + options + "\n")
        return "".join(lines)

    @staticmethod
    def renumber_nodes(netlist, nodes_dict=None):
        """
        Renumber nodes in order of first appearance.

        Ground and named nodes do not change.

        Args:
            netlist (str): lines of the netlist
            nodes_dict (dict): node of each point, by key.  Nodes that are strings are names.

        Returns:
            tuple: (updated_netlist, updated_nodes_dict)
        """
        nodes_dict = nodes_dict or {}
        named = {node for node in nodes_dict.values() if isinstance(node, str)}
        # nodes that are not in the netlist are last
        order = [*netlist_nodes(netlist), *(str(node) for node in nodes_dict.values())]
        names = {}
        number = 0
        for node in dict.fromkeys(order):
            if node.isdigit() and node != "0" and node not in named:
                number += 1
                while str(number) in named:
                    number += 1
                names[node] = str(number)
        new_nodes = {
            key: node if isinstance(node, str) or node == 0 else int(names[str(node)])
            for key, node in nodes_dict.items()
        }
        return NetlistTransformer.rename_nodes(netlist, names), new_nodes

    @staticmethod
    def convert_named_nodes_to_numbers(netlist, nodes_dict):
        """
        Convert named nodes like '+Vs' and '-Vs' to numbered nodes.

        Args:
            netlist (str): lines of the netlist
            nodes_dict (dict): node of each point, by key.  Nodes that are strings are names.

        Returns:
            tuple: (updated_netlist, updated_nodes_dict)
        """
        number = max((node for node in nodes_dict.values() if isinstance(node, int)), default=0)
        named = dict.fromkeys(node for node in nodes_dict.values() if isinstance(node, str))
        numbers = {name: number + i for i, name in enumerate(named, start=1)}
        new_nodes = {key: numbers.get(node, node) for key, node in nodes_dict.items()}
        return NetlistTransformer.rename_nodes(netlist, {k: str(v) for k, v in numbers.items()}), new_nodes

    @staticmethod
    def reorient_rlc(netlist):
        """
        Reorient resistors, capacitors, inductors, and wires to only go right or down.

        Components going left become right (with swapped nodes),
        and components going up become down (with swapped nodes).

        Args:
            netlist (str): lines of the netlist

        Returns:
            str: updated netlist
        """
        opposite = {"left": "right", "up": "down"}
        lines = []
        for line in netlist.splitlines():
            main, _, options = line.partition(";")
            if line[:1] in ("R", "L", "C", "W") and options.strip() in opposite:
                name, node_1, node_2, *value = main.split()
                line = " ".join([name, node_2, node_1, *value]) + "; " + opposite[options.strip()]
            lines.append(line + "\n")
        return "".join(lines)
