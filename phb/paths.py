"""Where phb finds its own files: the LaTeX style, the pandoc filter and the EPUB style.

In a checkout they are tex/, filters/ and web/ next to the package. In an installed wheel they are in phb/assets/
(see the force-include of pyproject.toml).
"""

from __future__ import annotations

import os

HERE = os.path.dirname(os.path.abspath(__file__))
_CHECKOUT = os.path.dirname(HERE)
ASSETS = _CHECKOUT if os.path.isdir(os.path.join(_CHECKOUT, "tex")) else os.path.join(HERE, "assets")


def asset(*parts: str) -> str:
    """The path of a file of phb, as asset("tex", "physics3.sty")."""
    return os.path.join(ASSETS, *parts)
