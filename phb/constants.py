"""The constants of constants.yaml (docs/content-format.md of the handbook, section 6).

constants.yaml is a mapping from the key that `\\const{key}` takes to an entry with `symbol`, `name`, `value`,
`uncertainty`, `unit`, `source` and `version`. `load` reads it; the units check (quantities.py) takes the dimension and
the value of a constant from it, by its key in `\\const{}` and by its symbol in the mathematics of the text.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass

import yaml

from . import dims

KEY = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")
FIELDS = ("symbol", "name", "value", "uncertainty", "unit", "source", "version")


@dataclass
class Constant:
    key: str
    symbol: str          # LaTeX, as k_\mathrm{B}
    name: str
    value: str           # as written: 6.67430e-11, or 1.054571817...e-34 for an exact value with more digits
    uncertainty: str     # 0.00015e-11, or exact
    unit: str
    source: str
    version: str
    line: int
    number: dims.Number | None = None
    si: dims.Unit | None = None
    sym_key: str = ""    # the key of the symbol, as k_B; empty when the symbol is not one symbol

    @property
    def exact(self) -> bool:
        return self.uncertainty == "exact"

    @property
    def q(self) -> dims.Q:
        if self.si is None:
            return dims.ANY
        return dims.Q.of(self.si.dim, self.number.value * self.si.factor if self.number else None)


def parse_value(s: str) -> dims.Number:
    """A value of constants.yaml: 6.67430e-11, or 1.054571817...e-34 (the dots mark more digits of an exact value)."""
    return dims.parse_number(s.replace("...", ""))


def load(root: str) -> tuple[dict[str, Constant], list[tuple[int, str]]] | None:
    """The constants of `root`/constants.yaml and the problems of the file as (line, message); None without the file."""
    path = os.path.join(root, "constants.yaml")
    if not os.path.exists(path):
        return None
    text = open(path, encoding="utf-8").read()
    problems: list[tuple[int, str]] = []
    try:
        node = yaml.compose(text)
        data = yaml.safe_load(text)
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        return {}, [((mark.line + 1) if mark else 1, f"constants.yaml is not YAML: {e}")]
    if data is None:
        return {}, []
    if not isinstance(data, dict):
        return {}, [(1, "constants.yaml must be a mapping from the key of \\const{} to an entry")]
    lines = {k.value: k.start_mark.line + 1 for k, _ in node.value} if isinstance(node, yaml.MappingNode) else {}
    out: dict[str, Constant] = {}
    for key, e in data.items():
        line = lines.get(str(key), 1)
        if not KEY.match(str(key)):
            problems.append((line, f"`{key}` is not a key of \\const{{}}: use ASCII letters, digits and _"))
            continue
        if not isinstance(e, dict):
            problems.append((line, f"the constant {key} must be a mapping with {', '.join(FIELDS)}"))
            continue
        missing = [f for f in FIELDS if f not in e or e[f] in (None, "")]
        extra = sorted(set(map(str, e)) - set(FIELDS))
        if missing or extra:
            what = "; ".join(x for x in (missing and f"no {', no '.join(missing)}",
                                         extra and f"the unknown field {', '.join(extra)}") if x)
            problems.append((line, f"the constant {key} has {what}"))
            if missing:
                continue
        c = Constant(str(key), str(e["symbol"]), str(e["name"]), str(e["value"]), str(e["uncertainty"]),
                     str(e["unit"]), str(e["source"]), str(e["version"]), line)
        try:
            c.number = parse_value(c.value)
        except ValueError as err:
            problems.append((line, f"the value of the constant {key}: {err}"))
        try:
            c.si = dims.parse_unit(c.unit)
        except ValueError as err:
            problems.append((line, f"the unit of the constant {key}: {err}"))
        if not c.exact:
            try:
                parse_value(c.uncertainty)
            except ValueError as err:
                problems.append((line, f"the uncertainty of the constant {key}: {err}; or write exact"))
        try:
            c.sym_key = dims.symbol_key(c.symbol)[0]
        except ValueError:
            c.sym_key = ""
        out[c.key] = c
    return out, problems
