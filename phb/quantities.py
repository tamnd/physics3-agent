"""The units check: quantities.yaml and the dimensions of the mathematics of the text (docs/content-format.md of the
handbook, section 6, and docs/plan/44-numbers-and-data.md).

quantities.yaml is a list of entries with `symbol`, `name`, `dim`, `unit` and `home`, and maybe `chapters` and
`global`. An entry whose home is a volume holds everywhere. An entry whose home is a chapter holds only in that chapter
and in the chapters of its list `chapters`, unless it has `global: true`. The check reads each labelled
display of a volume, and each display and each inline formula with a relation inside a block of the kinds of
`CHECKED` (law, model, definition, derivation, example, estimate). It finds the dimension of each symbol (`Scope`) and
checks each statement with dims.read: both sides of a relation and all the terms of a sum have one dimension, and the
argument of a function and an exponent are pure numbers.

The notation of the shelf comes first: notation/M.yaml for the volumes of shelf M gives the meaning of a symbol in the
shelf (`Note`), and quantities.yaml the dimension. Of the entries of a symbol in quantities.yaml, the check takes those
whose name has the meaning that the notation gives at the place (a meaning that is local to a chapter first). A
letter of the notation with an index is one value of the quantity of the letter, and a constant of constants.yaml only
when the meaning of the letter names that constant: in shelf M, where a is the acceleration, a_0 is an initial
acceleration and not the Bohr radius. A bold symbol and a plain one are not the same symbol: the meaning of
\\mathbf{m} in the notation is not a meaning of m (a bold symbol with no meaning of its own takes those of its plain
letter). The entries of another shelf count only when the shelf has none, so a clash is one inside a shelf. This
holds for an index too: when all the entries of I_1 are of another shelf (an intensity of M2/12) and the letter I has
an entry here, I_1 in E1 takes the entry of I (a current). It holds in the shelf too: when no entry of I_1 of the
shelf holds at the place (the intensity of M2/12 in M1/09), the notation gives I_1 no meaning there and an entry of I
holds (the moment of inertia of M1), I_1 takes the entry of I. This is for an index that is a number only:
A_\\mathrm{c}, the area of a cross-section of M2/06, is not a value of the amplitude A. And when an entry of the letter
with the index n holds at the place, as b_n (a Fourier coefficient) in M2/08, b_3 there is its value for n = 3: b_n
comes before the letter b.

A handbook without quantities.yaml has no units check. A volume with `units: natural` in its volume.yaml has none
either: its table puts the units back (a later check).

The codes:

- U001: an entry of quantities.yaml that is not right: a field is missing, the dimension or the unit does not parse,
  the unit has another dimension, the home is not a volume or a chapter folder, `chapters` is not a list of
  chapter folders, `global` is not true or false, or the entry is there twice;
- U002 to U004: the faults of dims.py, at the line of the formula. constants.py gives U005 for each `\\qty` of the
  text.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field

import yaml

from . import constants, dims, notation
from .concepts import closure
from .content import Volume
from .diag import Diags

FIELDS = ("symbol", "name", "dim", "unit", "home")
OPTIONAL = ("chapters", "global")
HOME = re.compile(r"^[A-Z][0-9]+(?:/[0-9]{2}-[a-z0-9-]+)?$")
CHECKED = {"law", "model", "definition", "derivation", "example", "estimate"}
_OPEN = re.compile(r"^(:{3,})\s*(\S.*?)\s*$")
_CLOSE = re.compile(r"^:{3,}\s*$")
_FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
_LABEL = re.compile(r"\{#([a-z]+:[a-z0-9]+(?:-[a-z0-9]+)*)\}\s*$")
_INLINE = re.compile(r"(?<![\\$])\$(?!\$)([^$\n]+?)(?<!\\)\$(?!\$)")
_CODE = re.compile(r"`[^`\n]*`")
_BOLD = re.compile(r"\s*\\(?:mathbf|boldsymbol|bm|symbf|vec)(?![A-Za-z])")
BOLD = (r"\mathbf", r"\boldsymbol", r"\bm", r"\symbf", r"\vec")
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
    chapters: tuple[str, ...] = ()  # other chapters where an entry of a chapter holds
    is_global: bool = False         # an entry of a chapter that holds everywhere, as an entry of a volume


@dataclass
class Note:
    """A meaning of a symbol in notation/<shelf>.yaml."""
    meaning: str
    scope: str          # the volume or the chapter folder of the entry, as M1/12-orbits
    local: bool         # the meaning holds only in `scope`; else in the whole shelf


@dataclass
class Quantities:
    entries: list[Entry] = field(default_factory=list)
    by_key: dict[str, list[Entry]] = field(default_factory=dict)
    constants: dict[str, constants.Constant] = field(default_factory=dict)
    const_by_symbol: dict[str, constants.Constant] = field(default_factory=dict)
    notes: dict[str, dict[str, list[Note]]] = field(default_factory=dict)    # shelf: key: the meanings


def shelf_of(code: str) -> str:
    """The shelf of a volume code or a place: M for M1 and M1/12-orbits."""
    m = re.match(r"[A-Z]+", code)
    return m.group(0) if m else ""


def is_bold(latex: str) -> bool:
    """Whether a symbol is bold: \\mathbf{m}, \\boldsymbol{\\ell}, \\vec{v}."""
    return _BOLD.match(latex) is not None


def bold_key(key: str) -> str:
    """The key of the notes of a bold symbol: \\mathbf{m} is not m."""
    return "\\mathbf " + key


def _symbols_of(latex: str) -> list[str]:
    """The symbols of a cell of the notation: `m, M` and `\\mathbf{f}; f_s, f_k` give more than one."""
    out, depth, cur = [], 0, ""
    for ch in latex:
        depth += {"{": 1, "}": -1}.get(ch, 0)
        if ch in ",;" and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    return [x.strip() for x in out + [cur] if x.strip()]


def load_notes(root: str) -> dict[str, dict[str, list[Note]]]:
    """The meanings of the symbols of each notation/<shelf>.yaml (a file named by the letters of a shelf, as M.yaml),
    by the key of the symbol. A file that does not read gives nothing here."""
    out: dict[str, dict[str, list[Note]]] = {}
    folder = os.path.join(root, "notation")
    if not os.path.isdir(folder):
        return out
    for name in sorted(os.listdir(folder)):
        m = re.match(r"^([A-Z]+)\.yaml$", name)
        if not m:
            continue
        try:
            data = yaml.safe_load(open(os.path.join(folder, name), encoding="utf-8"))
        except (OSError, yaml.YAMLError):
            continue
        items = data.get("symbols") if isinstance(data, dict) else data
        notes = out.setdefault(m.group(1), {})
        for e in items if isinstance(items, list) else []:
            if not isinstance(e, dict) or not e.get("latex") or not e.get("meaning"):
                continue
            note = Note(str(e["meaning"]), str(e.get("volume") or "").strip(), e.get("local") is True)
            for sym in _symbols_of(str(e["latex"])):
                try:
                    key = dims.symbol_key(sym)[0]
                except ValueError:
                    continue
                notes.setdefault(bold_key(key) if is_bold(sym) else key, []).append(note)
    return out


def load(root: str, diags: Diags | None = None) -> Quantities | None:
    """The entries of `root`/quantities.yaml and the constants of constants.yaml; None without quantities.yaml. The
    faults of quantities.yaml go to `diags` (U001)."""
    path = os.path.join(root, "quantities.yaml")
    if not os.path.exists(path):
        return None
    diags = diags if diags is not None else Diags()
    rel = "quantities.yaml"
    out = Quantities(notes=load_notes(root))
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
        extra = sorted(set(map(str, e)) - set(FIELDS) - set(OPTIONAL))
        sym = str(e.get("symbol", ""))
        if missing:
            bad(f"the entry {sym or k + 1} has no {', no '.join(missing)}", f"each entry has {', '.join(FIELDS)}")
            continue
        if extra:
            bad(f"the entry {sym} has the unknown field {', '.join(extra)}",
                f"the fields are {', '.join(FIELDS)}, and maybe {' and '.join(OPTIONAL)}")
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
        chapters = e.get("chapters") or []
        if not isinstance(chapters, list) or not all(isinstance(c, str) and "/" in c and HOME.match(c)
                                                     for c in chapters):
            bad(f"the field chapters of {sym} is not a list of chapter folders", "write [E1/09-magnetism-in-matter]")
            chapters = []
        is_global = e.get("global", False)
        if not isinstance(is_global, bool):
            bad(f"the field global of {sym} is not true or false")
            is_global = False
        ent = Entry(sym, key, str(e["name"]), dim, unit, home, line, tuple(chapters), is_global)
        out.entries.append(ent)
        out.by_key.setdefault(key, []).append(ent)
    return out


def _names(meaning: str, c: constants.Constant) -> bool:
    """Whether a meaning of the notation names the constant `c`: by its key, as "(the entry G of constants.yaml)", or
    by its name."""
    return f"entry {c.key} " in meaning + " " or notation.same_meaning(meaning, c.name)


class Scope(dims.Ctx):
    """The symbols of one file. The notation of the shelf gives the meaning of a symbol at the place, and the entries of
    quantities.yaml with that meaning give its dimension (all the entries when none has it). Of these, the entries of
    the shelf and of the prerequisite volumes come first (the others only when there are none), and an entry of
    another chapter does not hold here (unless it is global): it counts only when no other of them holds and the
    symbol is not a constant. Then the entry of the chapter comes first, then of the volume, then of a prerequisite
    volume, then of the shelf, then of any volume. When the entries of the first of these that has one differ in
    dimension, a symbol has all their dimensions."""

    def __init__(self, qs: Quantities, place: str, volumes: set[str]):
        super().__init__()
        self.qs = qs
        self.place = place          # M1/12-orbits/03-kepler
        self.volumes = volumes      # the volume and its prerequisites
        self.shelf = shelf_of(place)

    def _in(self, home: str) -> bool:
        return self.place == home or self.place.startswith(home + "/")

    def _depth(self, e: Entry) -> int:
        """The length of the home of `e`, or of a chapter that it names, that holds the place; 0 for none."""
        return max((len(s) for s in (e.home, *e.chapters) if self._in(s)), default=0)

    def _holds(self, e: Entry) -> bool:
        """Whether `e` holds at the place: an entry of a volume, or with `global: true`, holds everywhere, and an
        entry of a chapter only in that chapter and in the chapters of its field `chapters`."""
        return "/" not in e.home or e.is_global or self._depth(e) > 0

    def _notes(self, key: str, bold: bool) -> list[Note]:
        """The notes of `key` in the notation of the shelf. A bold symbol and a plain one are not the same symbol:
        \\mathbf{m} has the notes of \\mathbf{m} (else those of m, as \\mathbf{B} of B), and m only those of m."""
        notes = self.qs.notes.get(self.shelf, {})
        return (notes.get(bold_key(key)) or notes.get(key, [])) if bold else notes.get(key, [])

    def _local(self, key: str, bold: bool = False) -> list[str]:
        ns = self._notes(key, bold)
        return [n.meaning for n in ns if n.local and n.scope and self._in(n.scope)]

    def meanings(self, key: str, bold: bool = False) -> list[str]:
        """The meanings of `key` (bold or not) in the notation of the shelf at the place: those local to the chapter,
        else those of the shelf."""
        ns = self._notes(key, bold)
        return self._local(key, bold) or [n.meaning for n in ns if not n.local]

    def _entries(self, key: str, meanings: list[str] | None = None, bold: bool = False) -> dims.Q | None:
        """The dimensions of `key` at the place (`pick`)."""
        es = self.pick(key, meanings, bold)
        return dims.Q(frozenset(e.dim for e in es)) if es else None

    def pick(self, key: str, meanings: list[str] | None = None, bold: bool = False) -> list[Entry]:
        """The entries of `key` at the place. A meaning local to the chapter in the notation comes first, then an
        entry of quantities.yaml whose home is the chapter, then a meaning of the whole shelf."""
        es = self.qs.by_key.get(key)
        if not es:
            return []
        chapter = [e for e in es if any("/" in s and self._in(s) for s in (e.home, *e.chapters))]
        if meanings and chapter and not self._local(key, bold):
            meanings = None
        if meanings:
            es = [e for e in es if any(notation.same_meaning(m, e.name) for m in meanings)] or es
        own = [e for e in es if e.home.split("/")[0] in self.volumes or shelf_of(e.home) == self.shelf] or es
        held = [e for e in own if self._holds(e)]
        if not held and key in self.qs.const_by_symbol:
            return []       # c of another chapter does not hide the constant c here
        es = held or own    # m of E1/08 is not the mass m of E1/02; with no other entry it is the last resort
        here = [e for e in es if self._depth(e)]
        if here:
            best = max(self._depth(e) for e in here)
            es = [e for e in here if self._depth(e) == best]
        else:
            es = ([e for e in es if e.home.split("/")[0] in self.volumes]
                  or [e for e in es if shelf_of(e.home) == self.shelf] or es)
        return es

    def symbol(self, key: str, base: str, text: str) -> dims.Q | None:
        """The symbol `key` first, then its letter `base`: an entry of quantities.yaml, else a constant. A letter of the
        notation of the shelf with an index, as a_0 or v_1, is one value of the quantity of the letter: it is a
        constant only when the meaning of the letter names the constant."""
        bold = text in BOLD
        letter = self.meanings(base, bold) if base != key else []
        numbered = bool(re.fullmatch(r"_\d+", key[len(base):]))
        indexed = bool(letter) and not self.meanings(key, bold) and numbered
        keys = (key, base)
        # I_1 of M2/12 (an intensity) is not I_1 of E1, where the letter I is a current (another shelf), nor I_1 of
        # M1/09, where the letter I is a moment of inertia (an entry of another chapter that does not hold here; a
        # number as index only, so A_\mathrm{c} of M2/06 stays an area in M2/07); a constant stays first, as
        # \varepsilon_0 in E1 (with an entry in F3/02, where \varepsilon is small)
        if base != key and base in self.qs.by_key and key not in self.qs.const_by_symbol and (
                self._far(key) and not self._far(base) or numbered and self._loose(key, bold) and self._near(base)):
            keys = (base, key)
        # b_3 in M2/08 is the value for n = 3 of the Fourier coefficient b_n, not the drag b of M1: a number as index
        # takes the entry of the index n of the letter first, when that entry holds here and none of the symbol does
        general = base + "_n"
        if (numbered and general in self.qs.by_key and key not in self.qs.const_by_symbol
                and not self.meanings(key, bold) and not self._near(key) and self._near(general)):
            keys = (general, *keys)
        q = None
        for k in dict.fromkeys(keys):
            q = self._entries(k, self.meanings(k, bold), bold)
            c = self.qs.const_by_symbol.get(k)
            if q is None and c is not None and (k != key or not indexed or any(_names(m, c) for m in letter)):
                q = c.q
            if q is not None:
                break
        return None if q is None else dims.Q(q.dims, q.val if self.values else None)

    def _far(self, key: str) -> bool:
        """Whether `key` has entries, and all of them are of volumes that are not the volume, a prerequisite or of the
        shelf: a clash is a clash only inside one shelf."""
        es = self.qs.by_key.get(key)
        return bool(es) and not any(e.home.split("/")[0] in self.volumes or shelf_of(e.home) == self.shelf
                                    for e in es)

    def _loose(self, key: str, bold: bool) -> bool:
        """Whether `key` has entries but no meaning in the notation here, and no entry of it of the volume, a
        prerequisite or the shelf holds at the place: its entries are only the last resort."""
        return key in self.qs.by_key and not self.meanings(key, bold) and not self._near(key)

    def _near(self, key: str) -> bool:
        """Whether an entry of `key` of the volume, a prerequisite or the shelf holds at the place."""
        return any((e.home.split("/")[0] in self.volumes or shelf_of(e.home) == self.shelf) and self._holds(e)
                   for e in self.qs.by_key.get(key, ()))

    def own(self, key: str) -> bool:
        return key in self.qs.by_key or key in self.qs.const_by_symbol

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


# ------------------------------------------------------------------ the appendix of the quantities
# A file of 99-back/ asks for the table with an empty block:
#
#     ::: quantities
#     :::
#
# The build fills it with the entries of quantities.yaml that the volume uses, grouped by chapter. An entry whose home
# is a chapter of the volume is in that chapter. An entry whose home is a volume is in the chapter whose formulas use
# it first, where the symbol has that one entry (a symbol with more than one entry at the place picks none), when
# the home is the volume or one of its prerequisites. In a
# chapter the entries keep the order of quantities.yaml. The columns are the symbol, the name, the SI unit
# and the dimension. In a translated book the name comes from i18n/<folder>/quantities.yaml, a map from the English
# name to the name in the language; else from the glossary of the language (i18n/<folder>/glossary.yaml), for the
# whole name or for each of its parts between semicolons; else it is the English name in italics, as the glossary
# does for a term with no word in the language.

class _Uses(Scope):
    """A scope that keeps the entries of a volume home that it gives, when a symbol has one entry at the place. It keeps
    them in `picked`: `used` is the list of the variables of the functions that dims.py reads (#69)."""

    def __init__(self, qs: Quantities, place: str, volumes: set[str]):
        super().__init__(qs, place, volumes)
        self.picked: list[Entry] = []

    def pick(self, key: str, meanings: list[str] | None = None, bold: bool = False) -> list[Entry]:
        es = super().pick(key, meanings, bold)
        if len(es) == 1 and "/" not in es[0].home and es[0].home in self.volumes:
            self.picked += es
        return es


def used(book, v: Volume, qs: Quantities) -> list[tuple[object, list[Entry]]]:
    """The chapters of `v` with the entries of quantities.yaml that each one brings in."""
    vols = closure(book.volumes, v.code)
    expand = book.notation.expand
    order = {(e.key, e.home): k for k, e in enumerate(qs.entries)}
    seen: set[tuple[str, str]] = set()
    out = []
    for ch in v.chapters:
        place = f"{v.code}/{ch.folder}"
        got: list[Entry] = [e for e in qs.entries if e.home == place]
        scope = _Uses(qs, place, vols)
        texs = dict.fromkeys(fm.tex.strip() for f in ch.files + ([ch.solutions] if ch.solutions else [])
                             for fm in formulas(f.body, f.line0))
        for tex in texs:
            scope.faults = []
            dims.read(expand(f"$${tex}$$")[2:-2], scope)
        got += scope.picked
        new = {}
        for e in got:
            if (e.key, e.home) not in seen:
                new[e.key, e.home] = e
        seen |= set(new)
        if new:
            out.append((ch, sorted(new.values(), key=lambda e: order[e.key, e.home])))
    return out


def _yaml(path: str):
    try:
        return yaml.safe_load(open(path, encoding="utf-8"))
    except (OSError, yaml.YAMLError):
        return None


def names(root: str, folder: str) -> dict[str, str]:
    """The names of the quantities in a language, by the English name: i18n/<folder>/quantities.yaml first, then
    the terms of i18n/<folder>/glossary.yaml, both by the English name in lower case."""
    out: dict[str, str] = {}
    data = _yaml(os.path.join(root, "i18n", folder, "glossary.yaml"))
    items = data.get("entries") if isinstance(data, dict) else data
    for e in items if isinstance(items, list) else []:
        if isinstance(e, dict) and e.get("en") and e.get(folder):
            out[str(e["en"]).strip().lower()] = str(e[folder]).strip()
    own = _yaml(os.path.join(root, "i18n", folder, "quantities.yaml"))
    for k, val in (own.items() if isinstance(own, dict) else []):
        if val not in (None, ""):
            out[str(k).strip().lower()] = str(val).strip()
    return out


def name_in(name: str, table: dict[str, str] | None) -> str:
    """The name of a quantity in the language of `table` (None for English): the whole name, else each part between
    semicolons, else the English name in italics."""
    if table is None:
        return name
    got = table.get(name.strip().lower())
    if got:
        return got
    parts = [p.strip() for p in name.split(";")]
    if len(parts) > 1 and all(p.lower() in table for p in parts):
        return "; ".join(table[p.lower()] for p in parts)
    return f"*{name}*"


def dim_tex(d: dims.Dim) -> str:
    """The LaTeX of a dimension, in the sans serif letters of ISO 80000: \\mathsf{M}\\,\\mathsf{L}^{2}... 1 for a pure
    number."""
    parts = []
    for name, e in zip(dims.BASE, d, strict=True):
        if not e:
            continue
        sym = r"\mathsf{\Theta}" if name == "Θ" else rf"\mathsf{{{name}}}"
        parts.append(sym if e == 1 else f"{sym}^{{{e}}}")
    return r"\,".join(parts) or "1"


def unit_tex(unit: str) -> str:
    """The LaTeX of the SI unit of an entry; 1 for a pure number."""
    try:
        return dims.parse_unit(unit).tex or "1"
    except ValueError:
        return rf"\text{{{unit}}}"


def appendix(groups: list[tuple[object, list[Entry]]], s, title, table: dict[str, str] | None) -> str:
    """The Markdown of the table of the quantities: one heading and one table for each chapter. `title(ch)` gives the
    title of a chapter, `s` the fixed words, and `table` the names in the language (None for English)."""
    out = []
    for ch, es in groups:
        out.append(f"### {s('quantities.chapter', num=ch.num, title=title(ch))} {{.unnumbered}}\n")
        rows = [f"| {s('quantities.symbol')} | {s('quantities.name')} | {s('quantities.unit')} | "
                f"{s('quantities.dimension')} |", "| :--- | :------------ | :--- | :--- |"]
        for e in es:
            rows.append(f"| ${e.symbol}$ | {name_in(e.name, table)} | ${unit_tex(e.unit)}$ | ${dim_tex(e.dim)}$ |")
        out.append("\n".join(rows) + "\n")
    return "\n".join(out)
