"""The check of the computed examples and the estimates (docs/content-format.md of the handbook, section 5, and
docs/plan/44-numbers-and-data.md).

An `example` or an `estimate` block gives its inputs and its formula in its mathematics, and phb computes the result:

    ::: example ex:drop (A stone falls from a bridge)
    A stone falls from rest through $h = \\qty{20}{m}$, with $g = \\qty{9.81}{m/s^2}$. It hits the water at
    $$v = \\sqrt{2 g h} = \\qty{19.8}{m/s}.$$
    :::

- An input is a relation whose left side is one symbol and whose right side is a `\\qty{value}{unit}`, a
  `\\const{key}` or a number: $h = \\qty{20}{m}$, or $\\Delta t = \\qty{2.5}{s}$ for a change. The value holds to
  the end of the block, or to the next input of the same symbol. A result before the first input of a symbol uses
  that input, so the text can give the formula first and its inputs after it.
- A result is a relation with a formula and a printed value, `\\qty{value}{unit}` or a number, as its last sides:
  $v = \\sqrt{2 g h} = \\qty{19.8}{m/s}$. phb computes the first formula of the relation that it can compute, from
  the inputs of the block, the results before it and the constants of constants.yaml (a symbol of constants.yaml that
  is not a symbol of quantities.yaml, as $G$). When the left side is one symbol, it keeps the computed value, in full
  precision, for the next results.
- In an example, each printed value after `=`, `\\approx` or `\\simeq` is the computed one at the printed precision:
  they differ by at most half of the last printed digit. An integer that ends in zeros, as 300, has its zeros as
  places (300 is 3 hundreds); write 3.00e2 to give three digits. A value after `\\sim` is within a factor of 3.
- In an estimate, each printed value is within a factor of 3 of the computed one.
- A symbol with a dot, a bar, a hat, a tilde or a prime is an input of its own: $\\dot{m} = \\qty{20}{kg/s}$ gives
  the value of \\dot m, not of m.
- The symbol g with no input in the block is the constant g of constants.yaml, as if the block gave
  $g = \\const{g}$ (9.81 m/s^2). An input of g in the block comes first.
- A vector in components, as $\\mathbf{v} = \\qty{(3, 4)}{m/s}$, has no one value: phb does not compute with
  vectors, and a result that uses one is not checked. Its unit is the business of the units check.

The units of the values are the business of the units check (U003): a value whose unit has another dimension than
the formula is not compared. A handbook without quantities.yaml, and a volume with `units: natural`, have neither
check.

The codes:

- N001: a printed result that phb cannot compute: a symbol of the formula has no value in the block, or the reader
  does not know the form of the formula. A relation with the value 0, as $F_N - mg = 0$, is a condition, and a
  relation whose left side is not one symbol and that has no `\\qty`, as $\\tan\\theta = 2.941$, is an equation
  for an unknown: phb does not check them, because their symbols are the unknowns, as s in
  $s^3 - 3s = 0$, and not the values that the block gave them before;
- N002: a printed result of an example that is not the computed one at the printed precision;
- N003: a printed result of an estimate that is not within a factor of 3 of the computed one;
- N004, a warning at all times: a new value of a symbol, a printed value with = after a result of the symbol, in the
  unit of its last printed value, that is not that value. phb takes it as a new value, which holds from there, as B
  of another string. A wrong restatement of the result looks the same, so phb says so, and the writer marks a true
  new value with `phb:allow N004` and a reason;
- N005, a warning at all times: a printed result that is the computed one, but that a side of the same relation with
  only numbers, as $17.68 \\times 3.60$, does not give at the printed precision. A step before printed a value
  rounded (3.60), and the formula used it unrounded (3.604): the reader who does the arithmetic of the page gets
  63.6, not the 63.7 of the page. Print the value with more digits. In the solutions (solutions.md), the lab
  sections (*-lab.md) and the lab blocks, outside the example and estimate blocks, N005 reads each relation whose
  side holds only numbers and whose next side, after = or \\approx, is a printed value: $6653 - 6378 = \\qty{274}{km}$
  gives 275 km. phb needs no inputs there, only the numbers of the page. A side after \\approx is rough on purpose
  and is not read; bare numbers are in the unit of the printed value, or that unit times a power of ten.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

from . import constants, dims, notation, quantities
from .concepts import closure
from .content import Volume
from .diag import Diags

KINDS = ("example", "estimate")
PAGE_KINDS = ("lab",)               # the blocks whose numbers-only relations N005 reads outside the solutions
WARNINGS = ("N004", "N005")         # the codes that are warnings at all times
DEFAULTS = {"g": "g"}               # a symbol with no input in the block that takes the value of a constant
FACTOR = 3.0
_EXACT = {"=", "≈", "≃"}            # the relations that print the result at its precision
_ROUGH = {"~"}                      # of the order of: within a factor of 3
_QTY = re.compile(r"^\\qty\s*\{((?:[^{}]|\{[^{}]*\})*)\}\s*\{(.*)\}$", re.S)
_HINTS = {"N001": "give each input in the block as $x = \\qty{value}{unit}$, or write the formula in a form that phb "
                  "reads",
          "N002": "compute the result again from the inputs of the block, and round it only at the end",
          "N003": "an estimate is within a factor of 3 of the value that its inputs give",
          "N004": "if this is the result again, compute it again; if it is a new value of the symbol, say so with "
                  "`<!-- phb:allow N004 reason -->`",
          "N005": "print the value that this step uses to more digits, so that the numbers on the page give the "
                  "printed result; round only the result"}


@dataclass
class Printed:
    """A printed value: the number as written, its unit, and the value in SI units."""
    text: str
    number: dims.Number
    unit: dims.Unit

    @property
    def si(self) -> float:
        return self.number.value * self.unit.factor + self.unit.offset

    def tolerance(self) -> float:
        """Half of the last printed digit, in the printed unit; the zeros at the end of an integer are places."""
        n = self.number
        ulp = n.ulp
        if "." not in n.digits:
            d = n.digits.lstrip("0")
            if d:
                ulp *= 10.0 ** (len(d) - len(d.rstrip("0")))
        if n.unc:
            return max(ulp / 2, int(n.unc) * n.ulp)
        return ulp / 2


def printed(tex: str) -> Printed | None:
    """The printed value of a side: `\\qty{19.8}{m/s}` or a number as 6.0\\times 10^{23}. None for anything else."""
    tex = tex.strip()
    m = _QTY.match(tex)
    value, unit = (m.group(1), m.group(2)) if m else (tex, "")
    try:
        return Printed(tex, dims.parse_number(value), dims.parse_unit(unit))
    except ValueError:
        return None


class Values(quantities.Scope):
    """The symbols of a block with their values: the inputs and the results so far, then the constants."""

    def __init__(self, qs: quantities.Quantities, place: str, volumes: set[str]):
        super().__init__(qs, place, volumes)
        self.values = True
        self.known: dict[str, dims.Q] = {}
        self.results: set[str] = set()     # the symbols whose value is a computed result
        self.missing: list[str] = []
        self.later: dict[str, dims.Q] = {}  # the inputs that the block gives after their first use
        self.vectors: set[str] = set()      # the symbols whose value is a vector in components
        self.vec = False                    # the statement reads a vector
        self.units: dict[str, str] = {}     # the unit of the last printed value of each symbol, as `\mathrm{m}`

    def saw_vector(self) -> None:
        self.vec = True

    def own(self, key: str) -> bool:
        return key in self.known or key in self.later or key in self.vectors or super().own(key)

    def symbol(self, key: str, base: str, text: str) -> dims.Q | None:
        # a bold symbol takes its own value first (\boldsymbol{\ell} = \ell\hat{\mathbf{x}}), else that of its letter
        bold = quantities.bold_key(key) if text in quantities.BOLD else None
        mine = bold if bold is not None and (bold in self.known or bold in self.later or bold in self.vectors) else key
        if mine in self.vectors:
            self.vec = True                 # phb does not compute with vectors: no value, and no N001
            q = self.known.get(mine) or super().symbol(key, base, text)
            return None if q is None else dims.Q(q.dims, None)
        if mine in self.known:
            return self.known[mine]
        q = super().symbol(key, base, text)
        if (q is None or q.val is None) and mine in self.later:
            return self.later[mine]
        c = self.qs.constants.get(DEFAULTS.get(key, "")) or self._named(key, text)
        if (q is None or q.val is None) and c is not None:
            return dims.Q(c.q.dims, c.q.val)    # g or e with no input in the block: \const{g}, \const{e}
        if (q is None or q.val is None) and key not in self.missing:
            self.missing.append(key)
        return q

    def _named(self, key: str, text: str) -> constants.Constant | None:
        """The constant with the symbol `key` when each entry of `key` at the place names it: e, the entry "elementary
        charge" of E1, is the constant e."""
        c = self.qs.const_by_symbol.get(key)
        if c is None:
            return None
        bold = text in quantities.BOLD
        es = self.pick(key, self.meanings(key, bold), bold)
        return c if es and all(notation.same_meaning(e.name, c.name) for e in es) else None

    def change(self, key: str, base: str) -> float | None:
        """The value of a change as \\Delta t, when the block gives it: $\\Delta t = \\qty{2.5}{s}$."""
        if base in self.missing:
            self.missing.remove(base)       # the change needs a value, not the symbol: the reader read t first
        if key in self.vectors:
            self.vec = True                 # a change of a vector in components: no value, and no N001
            return None
        for got in (self.known, self.later):
            if key in got:
                return got[key].val
        if key not in self.missing:
            self.missing.append(key)
        return None


def vector(tex: str) -> bool:
    """Whether a side is a vector in components: \\qty{(3, -2)}{m}, (3, 4)\\ \\mathrm{m/s} or
    (\\qty{3}{m}, \\qty{4}{m})."""
    t = tex.strip()
    m = _QTY.match(t)
    if m:
        return m.group(1).strip().startswith("(")
    t = re.sub(r"^\\left\s*", "", t)
    if not t.startswith("("):
        return False
    depth = 0
    for k, ch in enumerate(t):
        depth += {"(": 1, "{": 1, "[": 1, ")": -1, "}": -1, "]": -1}.get(ch, 0)
        if ch == "," and depth == 1:
            return True
        if depth == 0 and k > 0:
            return False
    return False


_CHANGE = re.compile(r"^\s*\\(Delta|delta)(?![a-zA-Z])\s*(.+)$", re.S)


def _key(tex: str) -> str | None:
    """The key of a left side that is one symbol, or a change of one symbol as \\Delta t (key `\\Delta t`). A bold
    symbol is not its plain letter: \\boldsymbol{\\ell} = \\ell\\hat{\\mathbf{x}} is not a result for \\ell."""
    m = _CHANGE.match(tex)
    try:
        if m:
            return f"\\{m.group(1)} {dims.symbol_key(m.group(2))[0]}"
        key = dims.symbol_key(tex)[0]
    except ValueError:
        return None
    return quantities.bold_key(key) if quantities.is_bold(tex) else key


_GM = re.compile(r"^\s*G\s*(.+)$", re.S)


def _mass_parameter(r: dims.Result, scope: Values) -> tuple[str, dims.Q] | None:
    """$GM_E = \\const{GM_E}$ or $GM = \\qty{3.986e14}{m^3/s^2}$: an input of the mass M_E, the value over the
    constant G, so that GM_E in a later formula has the value of the block."""
    m = _GM.match(r.side_tex[0])
    side = r.side_tex[1].lstrip()
    if not m or not (printed(side) is not None or side.startswith("\\const")):
        return None
    key = _key(m.group(1))
    g, q = scope.const("G"), r.sides[1]
    if key is None or g is None or not g.val or q.val is None or g.dims is None or q.dims is None:
        return None
    return key, dims.Q(frozenset(d / e for d in q.dims for e in g.dims), q.val / g.val)


def _later(fs: list[quantities.Formula], scope: Values, expand) -> dict[str, dims.Q]:
    """The inputs of a block, as $g = \\qty{9.81}{m/s^2}$, by key: the first value that the block gives to each
    symbol. A symbol that is also the left side of a result of the block is not an input."""
    inputs: dict[str, dims.Q] = {}
    results: set[str] = set()
    vectors: set[str] = set()
    for fm in fs:
        for s in dims.statements(expand(f"$${fm.tex}$$")[2:-2]) or []:
            scope.faults, scope.missing = [], []
            for r in dims.read(s, scope) or []:
                key = _key(r.side_tex[0]) if r.side_tex else None
                if key is None and len(r.sides) == 2 and r.rels[0] in _EXACT | _ROUGH:
                    mass = _mass_parameter(r, scope)
                    if mass is not None:
                        inputs.setdefault(*mass)
                if key is None or len(r.sides) < 2:
                    continue
                if len(r.sides) == 2 and vector(r.side_tex[1]) and r.rels[0] in _EXACT | _ROUGH:
                    vectors.add(key)
                    continue
                given = printed(r.side_tex[1]) is not None or r.side_tex[1].lstrip().startswith("\\const")
                if len(r.sides) == 2 and given and r.rels[0] in _EXACT | _ROUGH:
                    inputs.setdefault(key, r.sides[1])
                else:
                    results.add(key)
    scope.faults, scope.missing, scope.vec = [], [], False
    scope.vectors = vectors - results
    return {k: q for k, q in inputs.items() if k not in results and q.val is not None}


# the parts of a side that are no symbol: an operator, a space, a unit, a printed quantity or pi
_NO_SYMBOL = re.compile(r"\\qty\s*\{(?:[^{}]|\{[^{}]*\})*\}\s*\{(?:[^{}]|\{[^{}]*\})*\}|\\(?:mathrm|text)\s*\{"
                        r"(?:[^{}]|\{[^{}]*\})*\}|\\(?:times|cdot|[dt]?frac|sqrt|left|right|pi|[Bb]ig[lr]?|q?quad)"
                        r"(?![a-zA-Z])|\\[,;:! ]")
_UNIT_TEX = re.compile(r"\\(?:qty|mathrm|text)(?![a-zA-Z])")


def numbers_only(tex: str) -> bool:
    """Whether a side holds numbers and no symbol: $17.68 \\times 3.60$, $\\qty{6653}{km} - \\qty{6378}{km}$ or
    $2\\pi \\sqrt{0.80 / 9.81}$. A \\const is a symbol: the page does not show its digits."""
    t = _NO_SYMBOL.sub(" ", tex)
    return bool(re.search(r"\d", tex)) and not re.search(r"[A-Za-z\\]", t)


def _on_page(q: dims.Q, tex: str, p: Printed, x: float) -> float | None:
    """The value of the numbers-only side `tex` in the unit of the printed value `p`, where the computed value is `x`.
    Bare numbers are in the unit of the result or in that unit times a power of ten: $6653 - 6378 = \\qty{274}{km}$
    is 275 km, and $1.2 \\times 3.0 = \\qty{3.6}{mm}$ can be in metres. None when phb cannot tell the unit."""
    if q.val is None or q.val == 0 or x == 0:
        return None
    if _UNIT_TEX.search(tex):
        if q.dims is not None and p.unit.dim not in q.dims:
            return None                 # another dimension: the business of the units check (U003)
        return _in_unit(q, p)
    if q.val * x < 0:
        return None
    k = math.log10(x / q.val)
    return q.val * 10.0 ** round(k) if abs(k - round(k)) < 0.01 else None


def _show(x: float, p: Printed) -> str:
    sig = max(p.number.sig + 2, 3)
    u = f" {p.unit.tex}" if p.unit.tex else ""
    return f"{x:.{sig}g}{u}"


def check_block(fs: list[quantities.Formula], estimate: bool, scope: Values, expand) -> list[tuple[int, str, str]]:
    """The faults (line, code, message) of the formulas of one block, in the order of the text."""
    out: list[tuple[int, str, str]] = []
    scope.later = _later(fs, scope, expand)
    for fm in fs:
        tex = expand(f"$${fm.tex}$$")[2:-2]
        parts = dims.statements(tex)
        for s in parts or []:
            scope.faults = []
            scope.missing = []
            scope.vec = False
            res = dims.read(s, scope)
            if not res:
                if r"\qty" in s and re.search(r"=|\\approx|\\simeq|\\sim(?![a-z])", s):
                    out.append((fm.line, "N001", f"phb cannot read the result `{' '.join(s.split())}`"))
                continue
            for r in res:
                out.extend((fm.line, c, m) for c, m in _result(r, estimate, scope))
    return out


def _equation(key: str | None, p: Printed, sides: list[str]) -> bool:
    """A relation that phb cannot compute and that is not a result to check: a condition as $F_N - mg = 0$, or an
    equation for an unknown with bare numbers, as $\\tan\\theta = 2.941$."""
    if p.number.value == 0:
        return True
    return key is None and not any(t.lstrip().startswith("\\qty") for t in sides)


def _in_unit(ref: dims.Q, p: Printed) -> float:
    """The computed value `ref` in the unit of the printed value `p`."""
    return (ref.val - p.unit.offset) / p.unit.factor


def _matches(ref: dims.Q, p: Printed) -> bool:
    """Whether the printed value `p` is the computed value `ref` at the printed precision."""
    return abs(_in_unit(ref, p) - p.number.value) <= p.tolerance() * (1 + 1e-9) + 1e-300


def _new_value(r: dims.Result, shown: list[Printed], ref: dims.Q, unit: str | None) -> bool:
    """Whether a printed value of a symbol that the block computed before is a new value of the symbol, which holds
    from here: $B = 3.5 \\times 10^{-4}$ for another string after $B = ... = 7.2 \\times 10^{-4}$, or the landing point
    $x = \\qty{141}{m}$ after the top $x = \\qty{70.6}{m}$. It is one when it is given with =, in the unit of the last
    printed value of the symbol, and is not that value at the printed precision. In another unit it is the result
    again, as $v = \\qty{71.3}{km/h}$ after $v = \\qty{19.8}{m/s}$, and with \\approx or ~ it is the result
    rounded: phb checks both."""
    if ref.val is None or any(rel != "=" for rel in r.rels) or any(p.unit.tex != unit for p in shown):
        return False
    if ref.dims is not None and any(p.unit.dim not in ref.dims for p in shown):
        return False                    # another dimension: the business of the units check (U003)
    return not all(_matches(ref, p) for p in shown)


def _result(r: dims.Result, estimate: bool, scope: Values) -> list[tuple[str, str]]:
    if len(r.sides) < 2:
        return []
    key = _key(r.side_tex[0])
    first = 1 if key is not None else 0
    shown = [printed(t) for t in r.side_tex]
    ref: dims.Q | None = None
    faults: list[tuple[str, str]] = []
    if key is not None and key in scope.results and all(p is not None for p in shown[1:]):
        ref = scope.known[key]          # v \approx \qty{20}{m/s} after the result v = ...: the result again
        if not estimate and _new_value(r, shown[1:], ref, scope.units.get(key)):
            # B = 3.5 \times 10^{-4} after B = ... = 7.2 \times 10^{-4}: a new value, or a wrong restatement
            p = shown[-1]
            faults.append(("N004", f"{r.side_tex[0].strip()} gets a new value here: {p.text} after "
                                   f"{_show(_in_unit(ref, p), p)}"))
            ref = None
    missing = [k for k in scope.missing if k != key]
    page: list[int] = []                # the sides after the formula that phb computes that hold only numbers
    for i in range(first, len(r.sides)):
        q = r.sides[i]
        if shown[i] is None:
            if ref is None and q.val is not None:
                ref = q
            elif q.val is not None and r.rels[i - 1] == "=" and numbers_only(r.side_tex[i]):
                page.append(i)          # = 17.68 \times 3.60; after \approx the numbers are rough on purpose
            continue
        if ref is None:
            if scope.vec:
                continue                # a formula with a vector in components: phb does not compute it
            if i > first and not _equation(key, shown[i], r.side_tex):
                miss = ", ".join(missing)
                why = f"{miss} {'has' if len(missing) == 1 else 'have'} no value in the block" if miss else \
                    "phb cannot compute its formula"
                faults.append(("N001", f"the result {shown[i].text} cannot be computed: {why}"))
                break
            continue                    # an input: x = \qty{2}{m}
        p = shown[i]
        if key is None and _equation(key, p, r.side_tex):
            continue                    # a condition or an equation: its symbols are the unknowns, not their values
        if ref.dims is not None and p.unit.dim not in ref.dims:
            continue                    # the units check gives U003
        rel = r.rels[i - 1]
        x = _in_unit(ref, p)
        if estimate or rel in _ROUGH:
            ok = ref.val != 0 and 1 / FACTOR <= p.si / ref.val <= FACTOR
            if not ok:
                faults.append(("N003" if estimate else "N002", f"the printed result {p.text} is not within a factor "
                               f"of 3 of the computed {_show(x, p)}"))
        elif rel in _EXACT:
            tol = p.tolerance()
            if not _matches(ref, p):
                faults.append(("N002", f"the printed result {p.text} is not the computed {_show(x, p)} at the "
                               f"printed precision (±{tol:.2g})"))
            elif not estimate:
                faults.extend(_rounded_step(r, page, p, x))
    if key is not None and shown[-1] is not None:
        scope.units[key] = shown[-1].unit.tex
    if key is not None and not (key in scope.results and ref is scope.known.get(key)):
        scope.results.discard(key)
        if ref is not None:
            scope.known[key] = dims.Q(ref.dims, ref.val)
            scope.results.add(key)
        elif vector(r.side_tex[-1]) and r.rels[-1] in _EXACT | _ROUGH:
            scope.vectors.add(key)                  # a vector: its unit, and no one value
            scope.known[key] = dims.Q(r.sides[-1].dims, None)
        elif shown[-1] is not None and r.rels[-1] in _EXACT | _ROUGH:
            scope.known[key] = r.sides[-1]          # an input: its value as written
        else:
            scope.known.pop(key, None)              # a formula with no value: the old value no longer holds
    return faults


def _rounded_step(r: dims.Result, page: list[int], p: Printed, x: float) -> list[tuple[str, str]]:
    """N005 (a warning): the printed result `p` is the computed one, but a side with the numbers of the page before it
    gives another value at the printed precision: a step before printed a value rounded, and this step used it
    unrounded. A reader who does the arithmetic of the page gets another number. Only a side after = counts: after
    \\approx, as $g T / (2\\pi) \\approx 10 \\times 10 / 6$, the numbers are rough on purpose."""
    tol = p.tolerance() * (1 + 1e-9) + 1e-300
    for i in page:
        y = _on_page(r.sides[i], r.side_tex[i], p, x)
        if y is not None and abs(y - p.number.value) > tol:
            return [("N005", f"the printed result {p.text} is the computed one, but the numbers of the page, "
                             f"{' '.join(r.side_tex[i].split())}, give {_show(y, p)}")]
    return []


PAGE_HINT = ("print the result that the numbers of the page give, or print the numbers of the step to more digits "
             "when the result comes from the unrounded values")


def page_file(rel: str) -> bool:
    """A file whose numbers-only relations N005 reads, outside the example and estimate blocks: the solutions of a
    chapter and a lab section."""
    name = rel.rsplit("/", 1)[-1]
    return name == "solutions.md" or name.endswith("-lab.md")


_PERCENT = re.compile(r"\s*(?:\\?%|per\s*cent)")


def _percent(fm: quantities.Formula, lines: list[str], line0: int) -> bool:
    """Whether the inline formula is followed by % or "percent": $\\qty{5}{mm}/\\qty{60}{mm} = 8.3$ % is a fraction."""
    k = fm.line - line0
    if fm.display or not 0 <= k < len(lines):
        return False
    ln, at = lines[k], f"${fm.tex}$"
    i = ln.find(at)
    while i >= 0:
        if _PERCENT.match(ln, i + len(at)):
            return True
        i = ln.find(at, i + 1)
    return False


def page_steps(fs: list[quantities.Formula], scope: Values, expand, every: bool, lines: list[str] | None = None,
               line0: int = 1) -> list[tuple[int, str]]:
    """N005 (a warning) outside the example and estimate blocks, as (line, message): a side with only numbers that
    does not give the printed value after it at the printed precision. With `every`, each formula of the file counts
    (a solutions file or a lab section), else only the formulas of a lab block. `lines` are the lines of the body
    from `line0`: a formula followed by % or "percent" is not read."""
    out: list[tuple[int, str]] = []
    for fm in fs:
        if any(k in KINDS for k in fm.kinds) or not (every or any(k in PAGE_KINDS for k in fm.kinds)):
            continue
        if lines is not None and _percent(fm, lines, line0):
            continue
        tex = expand(f"$${fm.tex}$$")[2:-2]
        for s in dims.statements(tex) or []:
            if not re.search(r"\d", s):
                continue
            scope.faults, scope.missing, scope.vec = [], [], False
            for r in dims.read(s, scope) or []:
                msg = _page_step(r)
                if msg:
                    out.append((fm.line, msg))
    return out


def _page_step(r: dims.Result) -> str | None:
    """The message of N005 for the first side of `r` with only numbers that does not give the printed value just
    after it, or None."""
    shown = [printed(t) for t in r.side_tex]
    for i in range(len(r.sides) - 1):
        p, q, tex = shown[i + 1], r.sides[i], r.side_tex[i]
        if p is None or shown[i] is not None or r.rels[i] not in _EXACT or (i > 0 and r.rels[i - 1] != "="):
            continue                    # after \approx the numbers are rough on purpose
        if q.val is None or p.number.value == 0 or not numbers_only(tex):
            continue
        if _UNIT_TEX.search(tex):
            if q.dims is not None and p.unit.dim not in q.dims:
                continue                # another dimension: the business of the units check (U003)
            y = _in_unit(q, p)
        else:
            y = q.val                   # bare numbers: in the unit of the printed value, or times a power of ten
            if y and y * p.number.value > 0:
                k = math.log10(y / p.number.value)
                if abs(k - round(k)) < 0.01:
                    y /= 10.0 ** round(k)
        if abs(y - p.number.value) > p.tolerance() * (1 + 1e-9) + 1e-300:
            return (f"the numbers of the page, {' '.join(tex.split())}, give {_show(y, p)}, not the printed "
                    f"{p.text}")
    return None


def blocks(fs: list[quantities.Formula]) -> list[tuple[str, list[quantities.Formula]]]:
    """The formulas of each example and estimate block, by block (the innermost one when they nest)."""
    by: dict[int, tuple[str, list[quantities.Formula]]] = {}
    for fm in fs:
        for kind, line in zip(reversed(fm.kinds), reversed(fm.opens), strict=False):
            if kind in KINDS:
                by.setdefault(line, (kind, []))[1].append(fm)
                break
    return [by[k] for k in sorted(by)]


def check_volume(book, v: Volume, diags: Diags, qs: quantities.Quantities | None = None) -> None:
    """N001 to N005 at the line of each result of the example and estimate blocks of `v`, and N005 in the solutions
    and the labs (page_steps()). N004 and N005 are warnings at all times."""
    if qs is None or quantities.natural(book.root, v):
        return
    vols = closure(book.volumes, v.code)
    expand = book.notation.expand
    for f in v.files:
        if not f.rel.endswith(".md"):
            continue
        place = quantities.place_of(v, f.rel)
        every = quantities.formulas(f.body, f.line0)
        for line, msg in page_steps(every, Values(qs, place, vols), expand, page_file(f.rel), f.body.split("\n"),
                                    f.line0):
            diags.warn(f.rel, line, 1, "N005", msg, PAGE_HINT)
        for kind, fs in blocks(every):
            scope = Values(qs, place, vols)
            for line, code, msg in check_block(fs, kind == "estimate", scope, expand):
                (diags.warn if code in WARNINGS else constants.say(diags))(f.rel, line, 1, code, msg, _HINTS[code])

