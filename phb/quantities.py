"""The units check: quantities.yaml and the dimensions of the mathematics of the text (docs/content-format.md of the
handbook, section 6, and docs/plan/44-numbers-and-data.md).

quantities.yaml is a list of entries with `symbol`, `name`, `dim`, `unit` and `home`. The check reads each labelled
display of a volume, and each display and each inline formula with a relation inside a block of the kinds of
`CHECKED` (law, model, definition, derivation, example, estimate). It finds the dimension of each symbol (`Scope`) and
checks each statement with dims.read: both sides of a relation and all the terms of a sum have one dimension, and the
argument of a function and an exponent are pure numbers.

A handbook without quantities.yaml has no units check. A volume with `units: natural` in its volume.yaml has none
either: its table puts the units back (a later check).

The codes:

- U001: an entry of quantities.yaml that is not right: a field is missing, the dimension or the unit does not parse,
  the unit has another dimension, the home is not a volume or a chapter folder, or the entry is there twice;
- U002 to U004: the faults of dims.py, at the line of the formula. constants.py gives U005 for each `\\qty` of the
  text.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field

import yaml

from . import constants, dims
from .concepts import closure
from .content import Volume
from .diag import Diags

FIELDS = ("symbol", "name", "dim", "unit", "home")
HOME = re.compile(r"^[A-Z][0-9]+(?:/[0-9]{2}-[a-z0-9-]+)?$")
CHECKED = {"law", "model", "definition", "derivation", "example", "estimate"}
_OPEN = re.compile(r"^(:{3,})\s*(\S.*?)\s*$")
_CLOSE = re.compile(r"^:{3,}\s*$")
_FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
_LABEL = re.compile(r"\{#([a-z]+:[a-z0-9]+(?:-[a-z0-9]+)*)\}\s*$")
_INLINE = re.compile(r"(?<![\\$])\$(?!\$)([^$\n]+?)(?<!\\)\$(?!\$)")
_CODE = re.compile(r"`[^`\n]*`")
_RELATION = re.compile(r"(?<![\\<>])=|\\(?:approx|simeq|sim|equiv|le|leq|ge|geq|ll|gg|ne|neq|lesssim|gtrsim)"
                       r"(?![A-Za-z])|[<>]")


@dataclass
class Entry:
    symbol: str
    key: str            # the key of the symbol, as E_k for E_\mathrm{k}
    name: str
    dim: dims.Dim
    unit: str
    home: str
    line: int


@dataclass
class Quantities:
    entries: list[Entry] = field(default_factory=list)
    by_key: dict[str, list[Entry]] = field(default_factory=dict)
    constants: dict[str, constants.Constant] = field(default_factory=dict)
    const_by_symbol: dict[str, constants.Constant] = field(default_factory=dict)


def load(root: str, diags: Diags | None = None) -> Quantities | None:
    """The entries of `root`/quantities.yaml and the constants of constants.yaml; None without quantities.yaml. The
    faults of quantities.yaml go to `diags` (U001)."""
    path = os.path.join(root, "quantities.yaml")
    if not os.path.exists(path):
        return None
    diags = diags if diags is not None else Diags()
    rel = "quantities.yaml"
    out = Quantities()
    got = constants.load(root)
    if got is not None:
        out.constants = got[0]
        for c in out.constants.values():
            if c.sym_key and c.sym_key not in out.const_by_symbol:
                out.const_by_symbol[c.sym_key] = c
    text = open(path, encoding="utf-8").read()
    try:
        node = yaml.compose(text)
        data = yaml.safe_load(text)
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        constants.say(diags)(rel, (mark.line + 1) if mark else 1, 1, "U001", f"quantities.yaml is not YAML: {e}")
        return out
    if data is None:
        return out
    if not isinstance(data, list):
        constants.say(diags)(rel, 1, 1, "U001", "quantities.yaml must be a list of entries",
                             "each entry is `- symbol: ...` with name, dim, unit and home")
        return out
    lines = [n.start_mark.line + 1 for n in node.value] if isinstance(node, yaml.SequenceNode) else []
    seen: dict[tuple[str, str], int] = {}
    for k, e in enumerate(data):
        line = lines[k] if k < len(lines) else 1

        def bad(msg: str, hint: str = "", line=line):
            constants.say(diags)(rel, line, 1, "U001", msg, hint)

        if not isinstance(e, dict):
            bad("an entry of quantities.yaml must be a mapping", f"give {', '.join(FIELDS)}")
            continue
        missing = [f for f in FIELDS if e.get(f) in (None, "")]
        extra = sorted(set(map(str, e)) - set(FIELDS))
        sym = str(e.get("symbol", ""))
        if missing:
            bad(f"the entry {sym or k + 1} has no {', no '.join(missing)}", f"each entry has {', '.join(FIELDS)}")
            continue
        if extra:
            bad(f"the entry {sym} has the unknown field {', '.join(extra)}", f"the fields are {', '.join(FIELDS)}")
        try:
            key = dims.symbol_key(sym)[0]
        except ValueError:
            bad(f"`{sym}` is not one symbol", "write the symbol as the text writes it, as v, E_\\mathrm{k} or \\omega")
            continue
        try:
            dim = dims.parse_dim(e["dim"])
        except ValueError as err:
            bad(f"the dimension of {sym}: {err}")
            continue
        unit = str(e["unit"])
        try:
            u = dims.parse_unit(unit)
            if u.dim != dim:
                bad(f"the unit {unit} of {sym} has the dimension {u.dim}, not {dim}",
                    "give the SI unit of the dimension")
        except ValueError as err:
            bad(f"the unit of {sym}: {err}")
        home = str(e["home"])
        if not HOME.match(home):
            bad(f"the home {home} of {sym} is not a volume or a chapter folder", "write M1 or M1/12-orbits")
            continue
        if (key, home) in seen:
            bad(f"{sym} has two entries with the home {home} (the first at line {seen[key, home]})",
                "keep one entry for a symbol in a home")
            continue
        seen[key, home] = line
        ent = Entry(sym, key, str(e["name"]), dim, unit, home, line)
        out.entries.append(ent)
        out.by_key.setdefault(key, []).append(ent)
    return out


class Scope(dims.Ctx):
    """The symbols of one file: the entry of its chapter first, then of its volume, then of a prerequisite volume, then
    of any volume. When the entries of the first of these that has one differ in dimension, a symbol has all their
    dimensions."""

    def __init__(self, qs: Quantities, place: str, volumes: set[str]):
        super().__init__()
        self.qs = qs
        self.place = place          # M1/12-orbits/03-kepler
        self.volumes = volumes      # the volume and its prerequisites

    def _entries(self, key: str) -> dims.Q | None:
        es = self.qs.by_key.get(key)
        if not es:
            return None
        here = [e for e in es if self.place == e.home or self.place.startswith(e.home + "/")]
        if here:
            best = max(len(e.home) for e in here)
            es = [e for e in here if len(e.home) == best]
        else:
            es = [e for e in es if e.home.split("/")[0] in self.volumes] or es
        return dims.Q(frozenset(e.dim for e in es))

    def symbol(self, key: str, base: str, text: str) -> dims.Q | None:
        q = self._entries(key)
        if q is None and key in self.qs.const_by_symbol:
            q = self.qs.const_by_symbol[key].q
        if q is None and base != key:
            q = self._entries(base)
            if q is None and base in self.qs.const_by_symbol:
                q = self.qs.const_by_symbol[base].q
        return None if q is None else dims.Q(q.dims, q.val if self.values else None)

    def const(self, key: str) -> dims.Q | None:
        c = self.qs.constants.get(key)
        if c is None:
            return None
        q = c.q
        return dims.Q(q.dims, q.val if self.values else None)


@dataclass
class Formula:
    line: int           # the line in the file
    tex: str            # the mathematics, without the dollars and the label
    display: bool
    labelled: bool
    kinds: tuple[str, ...]      # the kinds of the blocks around it, outside in
    opens: tuple[int, ...] = ()  # the lines of the fences that open these blocks


def formulas(body: str, line0: int) -> list[Formula]:
    """The displays of a Markdown body, and the inline formulas of its blocks, outside code."""
    out: list[Formula] = []
    stack: list[str] = []
    opens: list[int] = []
    fence = ""
    disp: list[str] | None = None
    start = 0
    for i, ln in enumerate(body.split("\n")):
        n = line0 + i
        if fence:
            if ln.strip().startswith(fence):
                fence = ""
            continue
        if disp is not None:
            if "$$" in ln:
                head, _, tail = ln.partition("$$")
                disp.append(head)
                out.append(Formula(start, "\n".join(disp), True, bool(_LABEL.search(tail)), tuple(stack),
                                   tuple(opens)))
                disp = None
            else:
                disp.append(ln)
            continue
        m = _FENCE.match(ln)
        if m:
            fence = m.group(1)[0] * 3
            continue
        s = ln.strip()
        if _CLOSE.match(s):
            if stack:
                stack.pop()
                opens.pop()
            continue
        m = _OPEN.match(s)
        if m:
            stack.append(m.group(2).split()[0].lstrip("{.").rstrip("}"))
            opens.append(n)
            continue
        if s.startswith("$$"):
            rest = s[2:]
            if "$$" in rest:
                tex, _, tail = rest.partition("$$")
                out.append(Formula(n, tex, True, bool(_LABEL.search(tail)), tuple(stack), tuple(opens)))
            else:
                disp, start = [rest], n
            continue
        for mm in _INLINE.finditer(_CODE.sub(lambda x: " " * len(x.group(0)), ln)):
            out.append(Formula(n, mm.group(1), False, False, tuple(stack), tuple(opens)))
    return out


def natural(root: str, v: Volume) -> bool:
    """Whether volume.yaml of `v` says `units: natural`."""
    try:
        y = yaml.safe_load(open(os.path.join(root, v.yaml_rel), encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return False
    return isinstance(y, dict) and str(y.get("units", "SI")).strip().lower() == "natural"


def place_of(v: Volume, rel: str) -> str:
    """The place of a file for the homes: M1/12-orbits/03-kepler, M1/12-orbits for index.md, M1 for the front."""
    parts = rel.split("/")
    try:
        k = parts.index(os.path.basename(v.dir))
    except ValueError:
        return v.code
    rest = parts[k + 1:]
    if len(rest) >= 2 and re.match(r"^\d{2}-", rest[0]):
        stem = rest[-1][:-3] if rest[-1].endswith(".md") else rest[-1]
        return f"{v.code}/{rest[0]}" if stem == "index" else f"{v.code}/{rest[0]}/{stem}"
    return v.code


def checked(f: Formula) -> bool:
    """Whether the check reads the formula: a labelled display, a display of a checked block, or an inline formula
    with a relation in a checked block."""
    if f.display:
        return f.labelled or any(k in CHECKED for k in f.kinds)
    return any(k in CHECKED for k in f.kinds) and bool(_RELATION.search(f.tex))


def check_volume(book, v: Volume, diags: Diags, qs: Quantities | None = None) -> None:
    """The units check of the volume `v`: U002 to U005 at the line of each formula."""
    qs = qs if qs is not None else getattr(book, "quantities", None)
    if qs is None or natural(book.root, v):
        return
    vols = closure(book.volumes, v.code)
    expand = book.notation.expand
    for f in v.files:
        if not f.rel.endswith(".md"):
            continue
        scope = Scope(qs, place_of(v, f.rel), vols)
        for fm in formulas(f.body, f.line0):
            if not checked(fm):
                continue
            tex = expand(f"$${fm.tex}$$")[2:-2]
            scope.faults = []
            dims.read(tex, scope)
            for code, msg in scope.faults:
                if code == "U005":
                    continue        # constants.py gives it, for each \\qty of the text
                hint = {"U002": "add the symbol to quantities.yaml, with its dimension and its home",
                        "U003": "each side of a relation and each term of a sum has one dimension",
                        "U004": "the argument of a function, and an exponent, are pure numbers"}[code]
                constants.say(diags)(f.rel, fm.line, 1, code, msg, hint)
