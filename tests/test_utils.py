"""Tests of converting values."""

import pytest

from ltparser import parse_value
from ltparser.utils import node_key


@pytest.mark.parametrize(
    "text, expected",
    [
        ("10", 10),
        ("-12", -12),
        ("12.", 12),
        ("-.01", -0.01),
        ("  4  ", 4),
        ("1e-3", 1e-3),
        ("1e3k", 1e6),
        ("12f", 12e-15),
        ("7pF", 7e-12),
        ("5nA", 5e-9),
        ("3u", 3e-6),
        ("6.6u", 6.6e-6),
        ("3uV", 3e-6),
        ("3\u00b5A", 3e-6),
        ("3\u03bcA", 3e-6),
        ("1mA", 1e-3),
        ("2M", 2e-3),
        ("1mil", 25.4e-6),
        ("10k", 1e4),
        ("1K", 1e3),
        ("1Meg", 1e6),
        ("1MEG", 1e6),
        ("1G", 1e9),
        ("1T", 1e12),
        ("10R", 10),
        ("5V", 5),
        ("32\u03a9", 32),
        ("32\u2126", 32),
        ("4k7", 4700),
        ("4R7", 4.7),
        ("2Meg2", 2.2e6),
        ("4k7\u03a9", 4700),
        ("-3.3e-2mA", -3.3e-5),
        ("1k tol=5", 1000),
    ],
)
def test_parse_value(text, expected):
    """Prefixes do not depend on case, and units are ignored."""
    assert parse_value(text) == expected


@pytest.mark.parametrize("text", [None, "", " ", "abc", "+", "{R}", "4.5k7", "4V7", "1 2 3"])
def test_not_a_number(text):
    """Anything that is not a number is None."""
    assert parse_value(text) is None


def test_node_key():
    """Coordinates are part of the key."""
    assert node_key(100, 20) == "0100_0020"
    assert node_key(-10, -20) == "-010_-020"
