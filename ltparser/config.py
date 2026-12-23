"""
Configuration management for ltparser.

Handles loading and accessing component configuration data.
"""

import json
from pathlib import Path


def load_components_config():
    """
    Load the symbols that can be converted.

    Returns:
        dict: prefix and pins of each symbol, by name
    """
    path = Path(__file__).with_name("components_config.json")
    return json.loads(path.read_text(encoding="utf-8"))["symbols"]


# Load configuration on module import
COMPONENTS_CONFIG = load_components_config()
