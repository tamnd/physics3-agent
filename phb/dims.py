"""Dimensions, units, and the reading of the mathematics of the text for the units check.

A dimension is a product of powers of the seven base dimensions of ISO 80000: L (length), M (mass), T (time), I
(electric current), Θ (temperature), N (amount of substance) and J (luminous intensity). `parse_dim("M L^2 T^-2")`
reads one, and `Dim.__str__` writes it in the same form; "1" is a pure number.

A unit is written as in `\\qty{9.81}{m/s^2}`: SI symbols with SI prefixes, a space, `*`, `.` or `\\cdot` between two
units, `/` before a unit or a bracket in the denominator, and an integer or a fraction as an exponent: `kg m^2 s^-2`,
`J/(kg K)`, `m^{1/2}`. `parse_unit` gives its factor to SI, its dimension and its LaTeX. A vector in components is
`\\qty{(3, -2)}{m}`, `(3, 4)\\ \\mathrm{m/s}` or `(\\qty{3}{m}, \\qty{-2}{m})`: it has the dimension of its unit, and
no one value.

A symbol with a dot, a bar, a hat, a tilde or a prime is a symbol of its own: `\\dot{m}` has the key `\\dot m`, and
`v'` the key `v'`. When neither it nor its letter with the mark has an entry or a value, it is read as its letter,
and a dot is a time derivative: `\\dot{x}` is a speed.

`evaluate(tex, ctx)` reads a formula of LaTeX: sums, products, fractions, powers, roots, the functions of analysis,
derivatives, integrals and sums, with the symbols that `ctx.symbol` resolves. Each value is a `Q`: the set of the
dimensions it can have (a symbol before a bracket, as `x(t)`, is the value at t or a product) and a number, when the
formula has the numbers of all its symbols. The faults go to `ctx.fault(code, message)`:

- U002: a symbol that `ctx.symbol` does not know;
- U003: two sides of a relation, or two terms of a sum, with different dimensions;
- U004: the argument of exp, log, sin or another function of analysis, or an exponent, with a dimension;
- U005: a `\\qty{value}{unit}` whose value or unit does not parse, or a `\\unit{unit}` whose unit does not parse.

A form that the reader does not know stops the reading of its statement without a fault (`Unsupported`).
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from fractions import Fraction

BASE = ("L", "M", "T", "I", "Θ", "N", "J")
_BASE_NAMES = {"L": 0, "M": 1, "T": 2, "I": 3, "Θ": 4, "Theta": 4, "N": 5, "J": 6}


class Dim(tuple):
    """The exponents of the seven base dimensions, as Fractions."""

    def __new__(cls, exps=(0,) * 7):
        return super().__new__(cls, tuple(Fraction(x) for x in exps))

    def __mul__(self, o: Dim) -> Dim:  # type: ignore[override]
        return Dim(a + b for a, b in zip(self, o, strict=True))

    def __truediv__(self, o: Dim) -> Dim:
        return Dim(a - b for a, b in zip(self, o, strict=True))

    def __pow__(self, k) -> Dim:
        return Dim(a * Fraction(k) for a in self)

    def __str__(self) -> str:
        parts = []
        for name, e in zip(BASE, self, strict=True):
            if e == 1:
                parts.append(name)
            elif e:
                parts.append(f"{name}^{e}")
        return " ".join(parts) or "1"

    def __repr__(self) -> str:
        return f"Dim({self})"


ONE = Dim()


def base(name: str, k=1) -> Dim:
    e = [0] * 7
    e[_BASE_NAMES[name]] = k
    return Dim(e)


L, M, T, I_, TH, N, J = (base(x) for x in BASE)


def parse_dim(s) -> Dim:
    """`M L^2 T^-2` or `1`, with `Theta` for Θ. A ValueError tells what is wrong."""
    s = str(s).strip()
    if s in ("1", ""):
        if s == "":
            raise ValueError("the dimension is empty; write 1 for a pure number")
        return ONE
    out = ONE
    for part in s.replace("*", " ").replace("·", " ").split():
        m = re.fullmatch(r"(Theta|[LMTIΘNJ])(?:\^\{?([+\-−]?\d+(?:/\d+)?)\}?)?", part)
        if not m:
            raise ValueError(f"`{part}` is not a base dimension with a power: write as M L^2 T^-2, with L M T I Θ N J")
        out = out * base(m.group(1), Fraction((m.group(2) or "1").replace("−", "-")))
    return out


# ------------------------------------------------------------------ units

@dataclass(frozen=True)
class Unit:
    factor: float      # the value of one unit in SI units
    dim: Dim
    tex: str           # the LaTeX of the unit
    offset: float = 0.0    # degree Celsius: K = °C + 273.15
    angle: bool = False    # a degree, minute or second of arc: no space after the number


_E = M * L**2 / T**2
UNITS: dict[str, tuple[float, Dim]] = {
    "m": (1, L), "g": (1e-3, M), "s": (1, T), "A": (1, I_), "K": (1, TH), "mol": (1, N), "cd": (1, J),
    "rad": (1, ONE), "sr": (1, ONE), "Hz": (1, ONE / T), "N": (1, M * L / T**2),
    "Pa": (1, M / L / T**2), "J": (1, _E), "W": (1, _E / T), "C": (1, I_ * T), "V": (1, _E / T / I_),
    "F": (1, I_**2 * T**4 / M / L**2), "Ω": (1, _E / T / I_**2), "S": (1, I_**2 * T**3 / M / L**2),
    "Wb": (1, _E / I_), "T": (1, M / T**2 / I_), "H": (1, _E / I_**2), "lm": (1, J), "lx": (1, J / L**2),
    "Bq": (1, ONE / T), "Gy": (1, L**2 / T**2), "Sv": (1, L**2 / T**2), "kat": (1, N / T),
    "eV": (1.602176634e-19, _E), "min": (60, T), "h": (3600, T), "d": (86400, T), "a": (3.15576e7, T),
    "yr": (3.15576e7, T), "L": (1e-3, L**3), "l": (1e-3, L**3), "t": (1e3, M), "Da": (1.66053906892e-27, M),
    "u": (1.66053906892e-27, M), "au": (149597870700, L), "pc": (149597870700 * 648000 / math.pi, L),
    "ly": (9460730472580800, L), "Å": (1e-10, L), "b": (1e-28, L**2), "bar": (1e5, M / L / T**2),
    "atm": (101325, M / L / T**2), "mmHg": (133.322387415, M / L / T**2), "cal": (4.184, _E),
    "erg": (1e-7, _E), "dyn": (1e-5, M * L / T**2), "G": (1e-4, M / T**2 / I_), "°": (math.pi / 180, ONE),
    "′": (math.pi / 10800, ONE), "″": (math.pi / 648000, ONE), "°C": (1, TH), "%": (0.01, ONE),
    "M_⊙": (1.98840987e30, M), "km/h": (1 / 3.6, L / T),
}
# the units that take no SI prefix
_NO_PREFIX = {"min", "h", "d", "a", "yr", "au", "°", "′", "″", "°C", "%", "M_⊙", "km/h", "kg", "ly", "atm", "mmHg"}
PREFIXES = {"Q": 1e30, "R": 1e27, "Y": 1e24, "Z": 1e21, "E": 1e18, "P": 1e15, "T": 1e12, "G": 1e9, "M": 1e6,
            "k": 1e3, "h": 1e2, "da": 1e1, "d": 1e-1, "c": 1e-2, "m": 1e-3, "µ": 1e-6, "n": 1e-9, "p": 1e-12,
            "f": 1e-15, "a": 1e-18, "z": 1e-21, "y": 1e-24, "r": 1e-27, "q": 1e-30}
_UNIT_TEX = {"Ω": r"\Omega", "°": r"{}^{\circ}", "′": r"{}^{\prime}", "″": r"{}^{\prime\prime}",
             "°C": r"{}^{\circ}\mathrm{C}", "%": r"\%", "Å": r"\text{Å}", "M_⊙": r"M_{\odot}"}


def _unit_symbol(sym: str) -> tuple[float, Dim, str]:
    """A unit symbol with an optional prefix: its factor, dimension and LaTeX."""
    if sym in UNITS:
        f, d = UNITS[sym]
        return f, d, _UNIT_TEX.get(sym, rf"\mathrm{{{sym}}}")
    for p in sorted(PREFIXES, key=len, reverse=True):
        rest = sym[len(p):]
        if sym.startswith(p) and rest in UNITS and rest not in _NO_PREFIX:
            f, d = UNITS[rest]
            mu = p == "µ"
            ptex = r"\mu" if mu else p
            utex = _UNIT_TEX.get(rest, rest)
            tex = (r"\mu" + (utex if rest in _UNIT_TEX else rf"\mathrm{{{rest}}}")) if mu else \
                (rf"\mathrm{{{ptex}}}" + utex if rest in _UNIT_TEX else rf"\mathrm{{{p}{rest}}}")
            return PREFIXES[p] * f, d, tex
    raise ValueError(f"`{sym}` is not a unit of phb: write SI symbols with SI prefixes, as km, µs or kJ")


_UNIT_TOKEN = re.compile(r"\s*(?:(\()|(\))|(/)|(\^\s*(?:\{\s*[+-]?\d+(?:/\d+)?\s*\}|[+-]?\d+))|"
                         r"(°C|°|′|″|%|M_⊙|[A-Za-zµΩÅ]+|1(?![0-9])))")


# the prefix macros of siunitx, as \micro in \qty{20}{\micro T}: each is the symbol of its prefix
SI_PREFIX_MACROS = {"quetta": "Q", "ronna": "R", "yotta": "Y", "zetta": "Z", "exa": "E", "peta": "P", "tera": "T",
                    "giga": "G", "mega": "M", "kilo": "k", "hecto": "h", "deca": "da", "deka": "da", "deci": "d",
                    "centi": "c", "milli": "m", "micro": "µ", "nano": "n", "pico": "p", "femto": "f", "atto": "a",
                    "zepto": "z", "yocto": "y", "ronto": "r", "quecto": "q"}
_PREFIX_MACRO = re.compile(r"\\(" + "|".join(SI_PREFIX_MACROS) + r")(?![A-Za-z])\s*(?:\{\s*\}\s*)?")


def _unit_text(s: str) -> str:
    """The unit as plain symbols: \\mu and \\micro are µ, \\kilo is k, \\Omega is Ω, a dot or \\cdot is a space."""
    s = _PREFIX_MACRO.sub(lambda m: SI_PREFIX_MACROS[m.group(1)], s)        # \micro T and \kilo{}m are µT and km
    s = re.sub(r"\\mu\s*(?:\{\s*\}\s*)?", "µ", s)        # \mu s and \mu{}s are µs
    for a, b in ((r"\cdot", " "), (r"\,", " "), (r"\;", " "), ("~", " "), ("*", " "), (r"\mu", "µ"), ("μ", "µ"),
                 (r"\Omega", "Ω"), (r"\ohm", "Ω"), ("ohm", "Ω"), ("Ohm", "Ω"), (r"^\circ", "°"), (r"^{\circ}", "°"),
                 (r"\circ", "°"), (r"\degree", "°"), (r"\%", "%"), (r"\AA", "Å"), (r"M_\odot", "M_⊙"),
                 (r"M_{\odot}", "M_⊙"), (r"\mathrm", ""), (r"\text", ""), ("{", " "), ("}", " ")):
        s = s.replace(a, b)
    s = re.sub(r"\^\s+", "^", s)
    s = re.sub(r"\^\s*(-?)\s*(\d+)\s*/\s*(\d+)", r"^{\1\2/\3}", s)        # m^1/2 is m^{1/2}
    s = re.sub(r"(?<=[A-Za-zµΩ])\.(?=[A-Za-zµΩ])", " ", s)
    return s.replace("−", "-").strip()


def parse_unit(text: str) -> Unit:
    """Read a unit as `kg m^2 s^-2`, `m/s^2` or `J/(kg K)`. `1` and the empty unit are a pure number."""
    s = _unit_text(text)
    if s in ("", "1"):
        return Unit(1.0, ONE, "")
    # the exponent groups as `^{1/2}` keep their braces through _unit_text: put them back
    s = re.sub(r"\^\s*(-?\d+/\d+)", r"^{\1}", s)
    toks: list[tuple[str, str]] = []
    pos = 0
    while pos < len(s):
        m = _UNIT_TOKEN.match(s, pos)
        if not m or m.end() == pos:
            if s[pos:].strip() == "":
                break
            raise ValueError(f"`{text}` is not a unit: phb cannot read `{s[pos:].strip()}`")
        kind = next(i for i in range(1, 6) if m.group(i) is not None)
        toks.append(("()/^u"[kind - 1], m.group(kind)))
        pos = m.end()
    k = 0

    def power() -> Fraction:
        nonlocal k
        if k < len(toks) and toks[k][0] == "^":
            e = toks[k][1][1:].strip().strip("{}").strip()
            k += 1
            return Fraction(e)
        return Fraction(1)

    def factor() -> tuple[float, Dim, str]:
        nonlocal k
        if k >= len(toks):
            raise ValueError(f"`{text}` is not a unit: it ends after `/`")
        kind, t = toks[k]
        if kind == "(":
            k += 1
            f, d, tex = product()
            if k >= len(toks) or toks[k][0] != ")":
                raise ValueError(f"`{text}` is not a unit: a bracket is not closed")
            k += 1
            tex = f"({tex})"
        elif kind == "u":
            k += 1
            if t == "1":
                f, d, tex = 1.0, ONE, "1"
            else:
                f, d, tex = _unit_symbol(t)
        else:
            raise ValueError(f"`{text}` is not a unit: `{t}` is out of place")
        e = power()
        if e != 1:
            f, d = f ** float(e), d ** e
            tex = f"{tex}^{{{e}}}"
        return f, d, tex

    def product() -> tuple[float, Dim, str]:
        nonlocal k
        f, d, tex = factor()
        while k < len(toks) and toks[k][0] in ("u", "(", "/"):
            if toks[k][0] == "/":
                k += 1
                g, e, t2 = factor()
                f, d, tex = f / g, d / e, f"{tex}/{t2}"
            else:
                g, e, t2 = factor()
                f, d, tex = f * g, d * e, rf"{tex}\,{t2}"
        return f, d, tex

    f, d, tex = product()
    if k != len(toks):
        raise ValueError(f"`{text}` is not a unit: `{toks[k][1]}` is out of place")
    off = 273.15 if s == "°C" else 0.0
    return Unit(f, d, tex, off, s in ("°", "′", "″"))


# ------------------------------------------------------------------ numbers

_NUMBER = re.compile(r"^\s*([+\-−]?)(\d+(?:\.\d*)?|\.\d+)(?:\((\d+)\))?(?:\s*(?:[eE]|\\times\s*10\^|×\s*10\^)"
                     r"\s*\{?\s*([+\-−]?\d+)\s*\}?)?\s*$")


@dataclass(frozen=True)
class Number:
    """A number as the text writes it: the digits, the exponent and the digits of the uncertainty."""
    sign: str
    digits: str          # as written: 9.807
    exp: int             # the power of ten
    unc: str = ""        # the digits in brackets: 9.807(3)
    bare: bool = False   # a bare power of ten, 10^4: it prints as 10^{4}, with no 1 \times

    @property
    def value(self) -> float:
        return float(f"{self.sign}{self.digits}e{self.exp}")

    @property
    def ulp(self) -> float:
        """The size of one unit of the last printed digit."""
        frac = self.digits.split(".")[1] if "." in self.digits else ""
        return 10.0 ** (self.exp - len(frac))

    @property
    def sig(self) -> int:
        """The significant digits."""
        d = self.digits.replace(".", "").lstrip("0")
        return max(len(d), 1)


_POWER = re.compile(r"^\s*([+\-−]?)10\s*\^\s*(?:\{\s*([+\-−]?\d+)\s*\}|([+\-−]?\d+))\s*$")


def parse_number(s: str) -> Number:
    """`9.81`, `-1.5e-3`, `6.02e23`, `6.02\\times10^{23}`, `9.807(3)`, and a bare power of ten, `10^4` or `10^{-3}`,
    with one significant digit. A ValueError tells what is wrong."""
    p = _POWER.match(s)
    if p:
        return Number("-" if p.group(1) in ("-", "−") else "", "1", int((p.group(2) or p.group(3)).replace("−", "-")),
                      bare=True)
    m = _NUMBER.match(s.replace("{,}", ".").replace(r"\,", ""))
    if not m:
        raise ValueError(f"`{s}` is not a number: write as 9.81, 6.02e23, 10^4 or 9.807(3)")
    sign = "-" if m.group(1) in ("-", "−") else ""
    return Number(sign, m.group(2), int((m.group(4) or "0").replace("−", "-")), m.group(3) or "")


def parse_values(s: str) -> list[Number]:
    """The value of a `\\qty`: a number, or a vector in components in brackets, `(3, -2)`, one Number for each
    component. A ValueError tells what is wrong."""
    t = s.strip()
    if not (t.startswith("(") and t.endswith(")")):
        return [parse_number(s)]
    parts, cur, depth = [], "", 0
    for ch in t[1:-1]:
        depth += {"{": 1, "}": -1}.get(ch, 0)
        if ch == "," and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    parts.append(cur)
    if len(parts) < 2:
        raise ValueError(f"`{s}` is not a vector: write its components with commas, as (3, -2)")
    return [parse_number(p) for p in parts]


# ------------------------------------------------------------------ the reading of a formula

class Unsupported(Exception):
    """A form that the reader does not know: the statement is not checked."""


@dataclass
class Q:
    """A value of a formula: the dimensions it can have (None: any) and its number in SI units (None: unknown)."""
    dims: frozenset | None
    val: float | None = None

    @staticmethod
    def of(d: Dim | None, val: float | None = None) -> Q:
        return Q(None if d is None else frozenset((d,)), val)


ANY = Q(None)
_CAP = 8


def _combine(a: Q, b: Q, op) -> frozenset | None:
    if a.dims is None or b.dims is None:
        return None
    out = frozenset(op(x, y) for x in a.dims for y in b.dims)
    return out if len(out) <= _CAP else None


def show(dims: frozenset | None) -> str:
    if dims is None:
        return "any"
    return " or ".join(sorted(str(d) for d in dims))


# the differentials that can be an element of volume or of area, whatever the letter stands for: \rho\,dV
ELEMENTS = {"V": L**3, r"\tau": L**3, "A": L**2, "S": L**2}

# the marks over a symbol that make a symbol of its own, with the form of its key: \overline{v} is \bar v
ACCENTS = {r"\dot": r"\dot", r"\ddot": r"\ddot", r"\dddot": r"\dddot", r"\bar": r"\bar", r"\overline": r"\bar",
           r"\hat": r"\hat", r"\widehat": r"\hat", r"\tilde": r"\tilde", r"\widetilde": r"\tilde"}
GREEK = {"alpha", "beta", "gamma", "delta", "epsilon", "varepsilon", "zeta", "eta", "theta", "vartheta", "iota",
         "kappa", "varkappa", "lambda", "mu", "nu", "xi", "omicron", "pi", "varpi", "rho", "varrho", "sigma",
         "varsigma", "tau", "upsilon", "phi", "varphi", "chi", "psi", "omega", "Gamma", "Delta", "Theta", "Lambda",
         "Xi", "Pi", "Sigma", "Upsilon", "Phi", "Psi", "Omega", "hbar", "ell", "eth", "aleph"}
_SAME = {"varepsilon": "epsilon", "vartheta": "theta", "varphi": "phi", "varrho": "rho", "varsigma": "sigma",
         "varkappa": "kappa"}
# the real and the imaginary part, as \mathrm{Re} and \operatorname{Im}, before a factor: \mathrm{Re} alone is a symbol
PARTS = {"Re", "Im"}
FUNCS = {"sin", "cos", "tan", "cot", "sec", "csc", "arcsin", "arccos", "arctan", "sinh", "cosh", "tanh", "coth",
         "exp", "ln", "log", "lg", "arsinh", "arcosh", "artanh", "erf", "sgn", "sign"}
RELATIONS = {"=": "=", r"\approx": "≈", r"\simeq": "≃", r"\sim": "~", r"\equiv": "≡", "<": "<", ">": ">",
             r"\le": "≤", r"\leq": "≤", r"\ge": "≥", r"\geq": "≥", r"\ll": "≪", r"\gg": "≫", r"\ne": "≠",
             r"\neq": "≠", r"\lesssim": "≲", r"\gtrsim": "≳", r"\propto": "∝", r"\coloneqq": "=", r"\doteq": "≐",
             r"\cong": "≅", r"\leqslant": "≤", r"\geqslant": "≥"}
_SPLIT = {r"\quad", r"\qquad", r"\implies", r"\iff", r"\Rightarrow", r"\Leftrightarrow", r"\Longrightarrow",
          r"\Longleftrightarrow", r"\therefore", r"\because", r"\text", r"\textrm", r"\mbox", r"\textbf", r"\textit",
          r"\hspace", r"\forall", r"\land", r"\lor", r"\wedge", r"\vee", r"\impliedby", r"\Leftarrow"}
_SETS = {r"\in", r"\notin", r"\subset", r"\subseteq", r"\supset", r"\cup", r"\cap", r"\mathbb", r"\to", r"\mapsto",
         r"\rightarrow", r"\leftarrow", r"\mid", r"\setminus", r"\emptyset", r"\varnothing", r"\exists", r"\{",
         r"\}", r"\colon", r"\perp", r"\parallel", r"\otimes", r"\oplus", r"\wedge", r"\times"}
_SIZE = re.compile(r"\\(?:left|right|middle|[bB]ig{1,2}[lrm]?|bigg[lrm]?|Bigg[lrm]?)(?![A-Za-z])")
_STYLE = re.compile(r"\\(?:displaystyle|textstyle|scriptstyle|scriptscriptstyle|limits|nolimits)(?![A-Za-z])|\\!")
_ENV = re.compile(r"\\(begin|end)\{(\w+\*?)\}")
_WRAP_ENVS = {"aligned", "align", "align*", "split", "gathered", "gather", "equation", "multline", "alignedat"}
_TOKEN = re.compile(r"(\d+(?:\.\d+)?|\.\d+)|(\\[A-Za-z]+|\\.)|(\s+)|(.)", re.S)


@dataclass
class Tok:
    kind: str      # num, cmd, sp, ch
    text: str
    pos: int       # the offset in the statement
    space: bool = False    # a space or a spacing command before it
    gap: bool = False      # a spacing command before it: \, \; \ ~


def _group(prev: str, digits: str) -> bool:
    """`digits` after a thin space `\\,` is the next group of the number `prev`: 384\\,400, 6.674\\,30, 12\\,345.5."""
    if "." in prev:
        return bool(re.fullmatch(r"\d{1,3}", digits)) and len(prev.split(".")[1]) % 3 == 0
    return bool(re.fullmatch(r"\d{3}(?:\.\d+)?", digits))


def tokens(tex: str) -> list[Tok]:
    out: list[Tok] = []
    space = gap = False
    thin = 0        # the spacing commands since the last token, while they are one \,
    grouped = False
    for m in _TOKEN.finditer(tex):
        if m.group(3) is not None:
            space = True
            thin = 2
            continue
        if m.group(1) is not None:
            prev = out[-1] if out else None
            if thin == 1 and prev is not None and prev.kind == "num" and \
                    (grouped or "." in prev.text or len(prev.text) <= 3) and _group(prev.text, m.group(1)):
                out[-1] = Tok("num", prev.text + m.group(1), prev.pos, prev.space, prev.gap)
                grouped = True
                space = gap = False
                thin = 0
                continue
            out.append(Tok("num", m.group(1), m.start(), space, gap))
            grouped = False
        elif m.group(2) is not None:
            if m.group(2) in (r"\,", r"\;", r"\:", r"\!", r"\ ", r"\>"):
                space = True
                gap = gap or m.group(2) != r"\!"
                thin = 1 if m.group(2) == r"\," and thin == 0 else 2
                continue
            out.append(Tok("cmd", m.group(2), m.start(), space, gap))
        elif m.group(4) == "~":
            space = gap = True
            thin = 2
            continue
        else:
            out.append(Tok("ch", m.group(4), m.start(), space, gap))
        if out and out[-1].kind != "num":
            grouped = False
        space = gap = False
        thin = 0
    return out


def _clean(tex: str) -> str:
    """The formula without the sizes of brackets and the styles, which do not change a value."""
    tex = tex.replace(r"\left.", "").replace(r"\right.", "")
    return _STYLE.sub(" ", _SIZE.sub("", tex))


def statements(tex: str) -> list[str] | None:
    """The statements of a display: its rows, split at the words, the commas and the spaces of a list. None when the
    display has an environment that is not a frame of rows (as cases or matrix): it is not checked."""
    tex = _clean(tex)
    for m in _ENV.finditer(tex):
        if m.group(2) not in _WRAP_ENVS:
            return None
    tex = _ENV.sub(" ", re.sub(r"\\begin\{alignedat\}\{\d+\}", " ", tex))
    tex = re.sub(r"\\(?:label|tag)\{[^{}]*\}|\\(?:nonumber|notag)", " ", tex)
    rows = [r for r in re.split(r"\\\\(?:\[[^\]]*\])?", tex)]
    out: list[str] = []
    for r in rows:
        r = r.replace("&", " ")
        parts = _split_top(r)
        for k, p in enumerate(parts):
            p = p.strip().rstrip(".,;").strip()
            if not p:
                continue
            first = tokens(p)
            starts_rel = bool(first) and (first[0].text in RELATIONS or (first[0].text in "<>=" and
                                                                          first[0].kind == "ch"))
            if starts_rel and k == 0 and out:
                out[-1] = out[-1] + " " + p           # a row of an aligned that goes on with = ...
            else:
                out.append(p)
    return out


_UNIT_WRAPS = (r"\mathrm", r"\text", r"\textrm", r"\mbox")
_NOT_UNITS = {"d", "at", "as", "in", "e", "i"}


def is_unit_text(raw: str, wrap: str) -> bool:
    """Whether the text of \\mathrm{...} or \\text{...} after a number is a unit: `m/s`, ` kg`, not ` at ` or d."""
    if raw.strip() in _NOT_UNITS or not raw.strip():
        return False
    if wrap != r"\mathrm" and raw != raw.rstrip():
        return False                # \text{ and } is a word between two formulas
    try:
        parse_unit(raw)
    except ValueError:
        return False
    return True


def _unit_group(toks: list, k: int) -> bool:
    """Whether toks[k] (\\text and the like) is the unit of a number before it: 5.0\\ \\text{m/s}."""
    j = k - 1
    while j >= 0 and (toks[j].group(0).isspace() or toks[j].group(0) in ("~", r"\ ", r"\,", r"\;")):
        j -= 1
    if j < 0 or not re.fullmatch(r"\d+(?:\.\d+)?|\.\d+", toks[j].group(0)):
        return False
    i = k + 1
    while i < len(toks) and toks[i].group(0).isspace():
        i += 1
    if i >= len(toks) or toks[i].group(0) != "{":
        return False
    d, i0 = 1, i + 1
    i += 1
    while i < len(toks) and d:
        d += {"{": 1, "}": -1}.get(toks[i].group(0), 0)
        i += 1
    if d:
        return False
    raw = "".join(x.group(0) for x in toks[i0:i - 1])
    return is_unit_text(raw, toks[k].group(0))


def _subscript(toks: list, k: int) -> bool:
    """Whether toks[k] (\\text and the like) is a subscript or a superscript: U_\\text{eff}."""
    j = k - 1
    while j >= 0 and toks[j].group(0).isspace():
        j -= 1
    return j >= 0 and toks[j].group(0) in ("_", "^")


def _split_top(s: str) -> list[str]:
    """Split at the commas, semicolons and words at depth 0 of braces and brackets."""
    out, cur, depth, k = [], [], 0, 0
    toks = list(_TOKEN.finditer(s))
    while k < len(toks):
        t = toks[k].group(0)
        if t in ("{", "(", "["):
            depth += 1
        elif t in ("}", ")", "]"):
            depth -= 1
        if depth == 0 and (t in (",", ";") or t in _SPLIT) and not _unit_group(toks, k) and not _subscript(toks, k):
            out.append("".join(cur))
            cur = []
            if t in (r"\text", r"\textrm", r"\mbox", r"\textbf", r"\textit", r"\hspace"):
                # skip the group of the text
                k += 1
                while k < len(toks) and toks[k].group(0).isspace():
                    k += 1
                if k < len(toks) and toks[k].group(0) == "{":
                    d = 1
                    k += 1
                    while k < len(toks) and d:
                        d += {"{": 1, "}": -1}.get(toks[k].group(0), 0)
                        k += 1
                    continue
            k += 1
            continue
        cur.append(t)
        k += 1
    out.append("".join(cur))
    return out


@dataclass
class Ctx:
    """What the reader asks of its caller: the dimension and the value of a symbol, of a constant and of a
    quantity with a unit, and where the faults go."""
    faults: list = field(default_factory=list)        # (code, message)
    values: bool = False                              # read the numbers too
    args: dict = field(default_factory=dict)          # the variable of a function, by key: x of X(x), r of psi(r, t)
    used: list = field(default_factory=list)          # the variables of the functions read, for a prime: (r\psi)''

    def symbol(self, key: str, base: str, text: str) -> Q | None:
        return None

    def saw_vector(self) -> None:
        """The reader read a vector in components, which has no one value."""

    def own(self, key: str) -> bool:
        """Whether the symbol `key` has an entry or a value of its own: a symbol with a mark, as \\dot m or v', that
        has none is read as its letter."""
        return False

    def const(self, key: str) -> Q | None:
        return None

    def change(self, key: str, base: str) -> float | None:
        """The value of a change as \\Delta t (key `\\Delta t`, base `t`), when the caller knows it."""
        return None

    def fault(self, code: str, msg: str) -> None:
        if (code, msg) not in self.faults:
            self.faults.append((code, msg))

    def qty(self, value: str, unit: str) -> Q:
        try:
            ns = parse_values(value)
        except ValueError as e:
            self.fault("U005", str(e))
            return ANY
        try:
            u = parse_unit(unit)
        except ValueError as e:
            self.fault("U005", str(e))
            return ANY
        if len(ns) > 1:
            self.saw_vector()
            return Q.of(u.dim)          # a vector in components: the dimension of the unit, and no one value
        return Q.of(u.dim, ns[0].value * u.factor + u.offset)

    def unit(self, unit: str) -> Q:
        """\\unit{unit}: one of the unit, as \\unit{1/s} in (-0.5 \\pm 3i)\\,\\unit{1/s} or \\ln(A/\\unit{mm})."""
        try:
            u = parse_unit(unit)
        except ValueError as e:
            self.fault("U005", str(e))
            return ANY
        return Q.of(u.dim, u.factor)


def symbol_key(tex: str) -> tuple[str, str]:
    """The key of a symbol as quantities.yaml or the text writes it, and the key of its letter: `v_\\mathrm{max}`
    is ("v_max", "v"), `\\mathbf{F}` is ("F", "F"), `\\varepsilon_0` is ("\\epsilon_0", "\\epsilon")."""
    r = _Reader(tokens(_clean(tex)), tex, Ctx())
    got = r.symbol_only()
    if got is None or r.k != len(r.t):
        raise ValueError(f"`{tex}` is not one symbol")
    return got


class _Reader:
    def __init__(self, toks: list[Tok], src: str, ctx: Ctx, integral: bool = False):
        self.t = toks
        self.k = 0
        self.src = src
        self.ctx = ctx
        self.integral = integral

    # -------------------------------------------------- helpers
    def peek(self, d: int = 0) -> Tok | None:
        return self.t[self.k + d] if self.k + d < len(self.t) else None

    def take(self) -> Tok:
        t = self.t[self.k]
        self.k += 1
        return t

    def at(self, text: str) -> bool:
        t = self.peek()
        return t is not None and t.text == text

    def expect(self, text: str) -> None:
        if not self.at(text):
            raise Unsupported(f"expected {text}")
        self.k += 1

    def group_tokens(self) -> list[Tok]:
        """The tokens of the next argument: a {group} or one token."""
        t = self.peek()
        if t is None:
            raise Unsupported("an argument is missing")
        if t.text == "{":
            return self.balanced("{", "}")
        self.k += 1
        if t.kind == "cmd" and t.text in (r"\mathrm", r"\text", r"\mathbf", r"\boldsymbol", r"\mathit", r"\bm",
                                          r"\operatorname", r"\mathcal", r"\mathsf", r"\vec", r"\hat", r"\bar"):
            return [t, *self.group_tokens_wrapped()]
        return [t]

    def group_tokens_wrapped(self) -> list[Tok]:
        t = self.peek()
        if t is not None and t.text == "{":
            inner = self.balanced("{", "}")
            return [Tok("ch", "{", t.pos), *inner, Tok("ch", "}", t.pos)]
        if t is None:
            raise Unsupported("an argument is missing")
        self.k += 1
        return [t]

    def balanced(self, o: str, c: str) -> list[Tok]:
        self.expect(o)
        depth, start = 1, self.k
        while self.k < len(self.t):
            x = self.t[self.k].text
            if x == o:
                depth += 1
            elif x == c:
                depth -= 1
                if depth == 0:
                    inner = self.t[start:self.k]
                    self.k += 1
                    return inner
            self.k += 1
        raise Unsupported(f"{o} is not closed")

    def sub(self, toks: list[Tok]) -> _Reader:
        return _Reader(toks, self.src, self.ctx, self.integral)

    def text_of(self, toks: list[Tok]) -> str:
        return " ".join(t.text for t in toks)

    # -------------------------------------------------- the grammar
    def statement(self) -> None:
        """A chain of relations: each side has the dimension of the others."""
        sides: list[tuple[Q, int, int]] = []
        rels: list[str] = []
        start = self.k
        q = self.expr()
        sides.append((q, start, self.k))
        while self.k < len(self.t):
            t = self.peek()
            rel = self._relation()
            if rel is None:
                raise Unsupported(f"`{t.text}` after a formula")
            rels.append(rel)
            start = self.k
            q = self.expr()
            sides.append((q, start, self.k))
        for (a, sa, ea), rel, (b, sb, eb) in zip(sides, rels, sides[1:], strict=False):
            if rel == "∝" or a.dims is None or b.dims is None:
                continue
            if not a.dims & b.dims:
                self.ctx.fault("U003", f"the two sides of {rel} have different dimensions: "
                               f"{self._show(sa, ea)} is {show(a.dims)}, {self._show(sb, eb)} is {show(b.dims)}")
        self.sides = sides
        self.rels = rels

    def _show(self, a: int, b: int) -> str:
        if a >= b:
            return "``"
        s = self.src[self.t[a].pos:(self.t[b].pos if b < len(self.t) else len(self.src))].strip()
        s = " ".join(s.split())
        return f"`{s if len(s) <= 60 else s[:57] + '...'}`"

    def _relation(self) -> str | None:
        t = self.peek()
        if t is None:
            return None
        if t.text in (":",) and self.peek(1) is not None and self.peek(1).text == "=":
            self.k += 2
            return "="
        if t.text in RELATIONS:
            self.k += 1
            if t.text in ("<", ">") and self.at("="):
                self.k += 1
            return RELATIONS[t.text]
        return None

    def at_end(self, stop: tuple[str, ...]) -> bool:
        t = self.peek()
        return t is None or t.text in stop or t.text in RELATIONS

    def expr(self, stop: tuple[str, ...] = ()) -> Q:
        sign = None
        if self.peek() is not None and self.peek().text in ("+", "-", r"\pm", r"\mp"):
            sign = self.take().text
        start = self.k
        q = self.term(stop)
        if sign == "-" and q.val is not None:
            q = Q(q.dims, -q.val)
        while self.peek() is not None and self.peek().text in ("+", "-", r"\pm", r"\mp"):
            op = self.take().text
            s2 = self.k
            r = self.term(stop)
            if q.dims is not None and r.dims is not None and not q.dims & r.dims:
                self.ctx.fault("U003", f"the terms of a sum have different dimensions: {self._show(start, s2 - 1)} "
                               f"is {show(q.dims)}, {self._show(s2, self.k)} is {show(r.dims)}")
                dims = q.dims
            else:
                dims = (q.dims & r.dims) if q.dims is not None and r.dims is not None else (q.dims or r.dims)
            val = None
            if q.val is not None and r.val is not None and op in ("+", "-"):
                val = q.val + r.val if op == "+" else q.val - r.val
            q = Q(dims, val)
        return q

    def _starts_factor(self, stop) -> bool:
        t = self.peek()
        if t is None or t.text in stop or t.text in RELATIONS:
            return False
        if t.kind == "ch" and t.text in "+-=<>),]}|&!'^_/*:":
            return False
        if t.text in (r"\cdot", r"\times", r"\div", r"\pm", r"\mp", r"\rangle", r"\rvert", r"\rVert", r"\|"):
            return False
        return True

    def term(self, stop: tuple[str, ...] = ()) -> Q:
        q = self.factor(stop)
        while True:
            t = self.peek()
            if t is None:
                break
            if t.text in ("/", r"\div"):
                self.k += 1
                r = self.factor(stop)
                # a^3/GM and v^2/2g: the factors that follow the divisor with no sign and no space divide too
                while self.peek() is not None and not self.peek().gap and self._starts_factor(stop):
                    r = self._mul(r, self.factor(stop))
                q = Q(_combine(q, r, lambda a, b: a / b), q.val / r.val if q.val is not None and r.val else None)
            elif t.text in (r"\cdot", r"\times", "*"):
                self.k += 1
                r = self.factor(stop)
                q = self._mul(q, r)
            elif self._starts_factor(stop):
                r = self.factor(stop)
                q = self._mul(q, r)
            else:
                break
        return q

    @staticmethod
    def _mul(a: Q, b: Q) -> Q:
        return Q(_combine(a, b, lambda x, y: x * y), a.val * b.val if a.val is not None and b.val is not None
                 else None)

    def factor(self, stop: tuple[str, ...] = ()) -> Q:
        first = self.peek()
        used = len(self.ctx.used)
        q = self.primary(stop)
        if first is not None and first.text == "[":
            self._limits()
        while True:
            t = self.peek()
            if t is None:
                break
            if t.text == "^":
                self.k += 1
                q = self.power(q, self.group_tokens())
            elif t.text == "_":
                self.k += 1
                self.group_tokens()           # a subscript of a bracket or a function: a name, no value
            elif t.text == "'":
                n = self._modifiers()
                if first is not None and first.text == "(" and q.dims is not None:
                    # (r\psi)'': the derivative of the bracket by the variable of a function in it, as r of psi(r, t)
                    q = Q(q.dims | frozenset(d / x**n for d in q.dims for v in self.ctx.used[used:] for x in v), None)
            elif t.text == "!":
                self.k += 1
                self._need_pure(q, "the factorial")
                q = Q.of(ONE, math.gamma(q.val + 1) if q.val is not None and 0 <= q.val < 170 else None)
            else:
                break
        t = self.peek()
        if t is not None and t.gap and q.dims == frozenset((ONE,)) and (u := self._unit_after()) is not None:
            # \sqrt{0.02^2 + 0.02^2}\ \mathrm{s}, 6.378 \times 10^6\ \text{m}: a number and its unit
            q = Q.of(u.dim, q.val * u.factor if q.val is not None else None)
        return q

    def _limits(self) -> bool:
        """Read the limits of an evaluation bracket, [F(x)]_a^b or [F(x)]^b_a, which are not an exponent: the bracket
        is F(b) - F(a) and has the dimension of F. Whether the bracket has limits."""
        save = self.k
        for low, high in (("_", "^"), ("^", "_")):
            self.k = save
            if self.at(low):
                self.k += 1
                self.group_tokens()
                if self.at(high):
                    self.k += 1
                    self.group_tokens()
                    return True
        self.k = save
        return False

    _MARKS = {"*", r"\ast", r"\star", r"\dagger", r"\prime", r"\top", r"\intercal", r"\mathrm", r"\mathsf",
              r"\text", r"\circ", r"\bullet", "+", "-"}

    def power(self, q: Q, toks: list[Tok]) -> Q:
        if toks and toks[0].text in self._MARKS and (len(toks) == 1 or toks[0].text in (r"\mathrm", r"\text",
                                                                                         r"\mathsf")):
            if toks[0].text == r"\circ":          # 30^\circ is an angle
                self._need_pure(q, "a number of degrees")
                return Q.of(ONE, q.val * math.pi / 180 if q.val is not None else None)
            return q                              # a mark: x^*, A^\top, v^\prime
        if toks and toks[0].text == "(":
            return q                              # an order of a derivative: f^{(n)}
        e = self.sub(toks)
        eq = e.expr()
        if e.k != len(e.t):
            raise Unsupported("an exponent")
        if eq.dims is not None and ONE not in eq.dims:
            self.ctx.fault("U004", f"the exponent {self.text_of(toks)} has the dimension {show(eq.dims)}")
            return ANY
        val = None
        if q.val is not None and eq.val is not None:
            try:
                val = q.val ** eq.val
                if isinstance(val, complex):
                    val = None
            except (OverflowError, ZeroDivisionError, ValueError):
                val = None
        if q.dims is None:
            return Q(None, val)
        if q.dims == frozenset((ONE,)):
            return Q(q.dims, val)
        if eq.val is None:
            return Q(None, val)               # x^n: no dimension to compare
        k = Fraction(eq.val).limit_denominator(12)
        return Q(frozenset(d ** k for d in q.dims), val)

    def _need_pure(self, q: Q, what: str, arg: str = "") -> None:
        if q.dims is not None and ONE not in q.dims:
            self.ctx.fault("U004", f"the argument of {what}{' ' + arg if arg else ''} has the dimension "
                           f"{show(q.dims)}; it must be a pure number")

    # -------------------------------------------------- primaries
    def primary(self, stop: tuple[str, ...] = ()) -> Q:
        t = self.peek()
        if t is None:
            raise Unsupported("a formula ends too early")
        if t.kind == "num":
            self.k += 1
            text = t.text
            # 299\,792\,458: the groups of three digits of one number
            while (self.peek() is not None and self.peek().kind == "num" and self.peek().space
                   and re.fullmatch(r"\d{3}(?:\.\d+)?", self.peek().text) and "." not in text):
                text += self.take().text
            if self.at(r"\pm") and self.k + 1 < len(self.t) and self.t[self.k + 1].kind == "num":
                self.k += 2                         # 12.3 \pm 0.4\ \mathrm{m/s}: the uncertainty takes the unit
            u = self._unit_after()
            if u is not None:                      # 1.89\ \mathrm{s}, 5.0\ \text{m/s}^2: a number with its unit
                return Q.of(u.dim, float(text) * u.factor + u.offset)
            if float(text) == 0:
                return Q(None, 0.0)                # 0 has each dimension: x > 0, v = 0
            return Q.of(ONE, float(text))
        if t.kind == "ch":
            if t.text == "(":
                inner = self.balanced("(", ")")
                parts = _split_commas(inner)
                if len(parts) > 1:
                    return self._components(parts)
                return self.whole(inner)
            if t.text == "[":
                inner = self.balanced("[", "]")
                return self.whole(inner)
            if t.text == "{":
                inner = self.balanced("{", "}")
                return self.whole(inner)
            if t.text == "|":
                self.k += 1
                start = self.k
                depth = 0
                while self.k < len(self.t) and not (self.t[self.k].text == "|" and depth == 0):
                    depth += {"(": 1, ")": -1, "{": 1, "}": -1}.get(self.t[self.k].text, 0)
                    self.k += 1
                inner = self.t[start:self.k]
                self.expect("|")
                q = self.whole(inner)
                return Q(q.dims, abs(q.val) if q.val is not None else None)
            if t.text.isalpha():
                return self.letter()
            raise Unsupported(f"`{t.text}`")
        return self.command(t, stop)

    def _components(self, parts: list[list[Tok]]) -> Q:
        """A vector in components, as (3, 4)\\ \\mathrm{m/s} or (\\qty{3}{m}, \\qty{-2}{m}): the dimension that its
        components share, and no one value. Components with no common dimension are not read."""
        common = None
        for p in parts:
            if not p:
                raise Unsupported("an empty component")
            q = self.whole(p)
            if q.dims is None:
                continue                    # 0, or a component of any dimension
            common = q.dims if common is None else common & q.dims
            if not common:
                raise Unsupported("components with different dimensions")
        self.ctx.saw_vector()
        return Q(common, None)

    def whole(self, toks: list[Tok]) -> Q:
        """A bracket or a group: one expression, or a relation inside it."""
        r = self.sub(toks)
        q = r.expr()
        if r.k != len(r.t):
            if r._relation() is not None:
                r.expr()
                return ANY
            raise Unsupported("a group")
        return q

    def _sub_key(self) -> str:
        """The subscript after a symbol, as a key: m_1 is "1", v_\\mathrm{max} is "max"."""
        if not self.at("_"):
            return ""
        self.k += 1
        toks = self.group_tokens()
        out = []
        for x in toks:
            if x.text in (r"\mathrm", r"\text", r"\textrm", r"\rm", r"\mathit", r"\mathsf", r"\operatorname", "{",
                          "}"):
                continue
            out.append(x.text)
        return "".join(out).replace(" ", "")

    def _modifiers(self) -> int:
        """Skip the marks after a symbol, as v', v^\\prime and x^*; the number of primes."""
        primes = 0
        while self.at("'") or (self.at("^") and self.peek(1) is not None and self.peek(1).text in
                                (r"\prime", "*", r"\ast", r"\star", r"\dagger")):
            if self.at("'") or self.peek(1).text == r"\prime":
                primes += 1
            self.k += 1 if self.at("'") else 2
        return primes

    def _own(self, key: str, base: str, text: str) -> Q | None:
        """A symbol with a mark, as \\dot m, \\bar v or v': the entry or the value of the symbol itself, when it or
        its letter with the mark (\\dot m for \\dot m_1) has one. None: read the symbol without the mark."""
        if self.ctx.own(key) or self.ctx.own(base):
            return self.ctx.symbol(key, base, text)
        return None

    def letter(self) -> Q:
        t = self.take()
        name = t.text
        if name == "e" and self.at("^"):
            nxt = self.t[self.k + 1:self.k + 2]
            plain = nxt and (nxt[0].kind == "num" or (nxt[0].text == "{" and self.k + 3 < len(self.t) and
                                                         self.t[self.k + 2].kind == "num" and
                                                         self.t[self.k + 3].text == "}"))
            if not plain:
                return Q.of(ONE, math.e)            # e^{-t/\tau}: the number e
        if name == "d" and self._differential(t):
            return self.differential(element=True)
        if (n := self._segment(name)) > 1:
            self.k += n - 1
            return Q.of(L)
        return self.lookup(name, "", t)

    def _segment(self, name: str) -> int:
        """OB, OP and OE in a figure: two or three capital letters with no space between them, one of which has no
        entry, are the length of a line between two points, as O and B. The number of letters, 0 if they are not."""
        run = [name]
        while len(run) < 4 and (t := self.peek(len(run) - 1)) is not None and not t.space and t.kind == "ch" and \
                _CAPITAL.fullmatch(t.text):
            run.append(t.text)
        nxt = self.peek(len(run) - 1)
        if not 1 < len(run) < 4 or not _CAPITAL.fullmatch(name) or (nxt is not None and nxt.text in ("_", "'")):
            return 0
        return len(run) if not all(self.ctx.own(x) for x in run) else 0

    def _differential(self, t: Tok) -> bool:
        """A bare d is a differential before a symbol in an integral, after a space: \\int f\\,dx."""
        nxt = self.peek()
        if nxt is None or nxt.space:
            return False
        if self.integral and t.space and (nxt.kind == "ch" and nxt.text.isalpha() or nxt.text[1:] in GREEK):
            return True
        return False

    def differential(self, element: bool = False) -> Q:
        """d or \\partial before a symbol: the dimension of the symbol (d^2 x is that of x). With `element`, a d that is
        not in a derivative, dV and d\\tau can also be an element of volume, and dA and dS an element of area, whatever
        V, \\tau, A and S stand for: dq = \\rho\\,dV with V the electric potential. In dV/dx and \\partial V they are
        the letter."""
        if self.at("^"):
            self.k += 1
            self.group_tokens()
        if self.peek() is None or not self._starts_factor(()):
            return Q.of(ONE)
        start = self.k
        q = self.factor()
        el = ELEMENTS.get("".join(t.text for t in self.t[start:self.k])) if element else None
        if el is not None and q.dims is not None:
            return Q(q.dims | {el}, None)
        return Q(q.dims, None)

    def lookup(self, name: str, wrap: str, t: Tok) -> Q:
        sub = self._sub_key()
        primes = self._modifiers()
        if sub == "" and self.at("_"):
            sub = self._sub_key()
        base_key = name
        key = f"{base_key}_{sub}" if sub else base_key
        q = self._own(key + "'" * primes, base_key + "'" * primes, t.text) if primes else None
        if q is not None:
            return self._call(q)
        q = self.ctx.symbol(key, base_key, t.text)
        if key in self.ctx.args:
            self.ctx.used.append(self.ctx.args[key])
        if q is None:
            shown = key if not wrap else f"{wrap}{{{name}}}" + (f"_{sub}" if sub else "")
            self.ctx.fault("U002", f"the symbol {shown} is not in quantities.yaml")
            q = ANY
        return self._derivative(q, primes, key) if primes else self._call(q, key)

    def _derivative(self, q: Q, n: int, key: str = "") -> Q:
        """U'(x) and U''(x) with no entry of their own: the derivatives of U by x, so U over x to the power n. A prime
        with no argument, as v', is a value of the quantity of the letter. When the file used the letter before as a
        function of one variable, as X(x) or psi(r, t), X'' and psi' can also be its derivatives by that variable,
        so both dimensions stay possible."""
        t = self.peek()
        if t is None or t.text != "(" or t.space:
            var = self.ctx.args.get(key) if key else None
            if var is None or q.dims is None:
                return q
            return Q(q.dims | frozenset(d / x**n for d in q.dims for x in var), None)
        inner = self.balanced("(", ")")
        if len(_split_commas(inner)) > 1:
            for p in _split_commas(inner):
                if p:
                    self.whole(p)
            return Q(q.dims, None)
        a = self.whole(inner)
        if q.dims is None or a.dims is None:
            return ANY
        dims = frozenset(d / x**n for d in q.dims for x in a.dims)
        var = self.ctx.args.get(key) if key else None
        if var is not None and not _variable(inner):
            # \psi'\left(\frac{1}{r} - \frac{x^2}{r^3}\right): psi' by its variable r, times the bracket
            dims |= frozenset(d / x**n * b for d in q.dims for x in var for b in a.dims)
        return Q(dims, None)

    def _call(self, q: Q, key: str = "") -> Q:
        """x(t): the value of x at t, or x times (t). Both dimensions stay possible. When the first argument is one
        symbol, as in X(x) or psi(r, t), the file remembers it as the variable of the letter, for X'' and psi'."""
        t = self.peek()
        if t is None or t.text != "(" or t.space:
            return q
        inner = self.balanced("(", ")")
        parts = _split_commas(inner)
        if len(parts) > 1:
            first = None
            for p in parts:
                if p:
                    r = self.whole(p)
                    first = r if first is None else first
            if key and parts[0] and _variable(parts[0]) and first is not None and first.dims is not None:
                self.ctx.args[key] = first.dims
            return Q(q.dims, None)
        a = self.whole(inner)
        if key and _variable(inner) and a.dims is not None:
            self.ctx.args[key] = a.dims
        if inner and inner[0].text in (r"\qty", r"\SI"):
            return Q(q.dims, None)          # v_g(\qty{20}{s}): the value at that point, not v_g times 20 s
        val = q
        if self.at("^"):
            self.k += 1                     # r(T'/T)^{2/3}: (r(T'/T))^{2/3}, or r times (T'/T)^{2/3}
            exp = self.group_tokens()
            val, a = self.power(q, exp), self.power(a, exp)
        prod = self._mul(q, a)
        if val.dims is None or prod.dims is None:
            return Q(None, prod.val)
        return Q(val.dims | prod.dims, prod.val)

    def symbol_only(self, marks: bool = True) -> tuple[str, str] | None:
        """For symbol_key: the key of the one symbol of the tokens, and the key of its letter. A dot, a bar, a hat, a
        tilde and a prime are part of the key (`\\dot m`, `\\bar v`, `v'`), unless `marks` is False."""
        t = self.peek()
        if t is None:
            return None
        wrap = ""
        base = ""
        if t.kind == "cmd" and t.text in (r"\mathbf", r"\boldsymbol", r"\bm", r"\vec", r"\mathit", r"\mathrm",
                                          r"\mathcal", r"\mathscr", r"\mathsf", *ACCENTS):
            self.k += 1
            inner = self.group_tokens()
            r = self.sub(inner)
            got = r.symbol_only(marks)
            if got is None or r.k != len(r.t):
                if t.text == r"\mathrm" and all(x.kind == "ch" and x.text.isalpha() for x in inner):
                    name = "".join(x.text for x in inner)
                    got = (name, name)
                else:
                    return None
            if t.text in (r"\mathcal", r"\mathscr"):
                got = (f"{t.text}{{{got[0]}}}", f"{t.text}{{{got[1]}}}")
            if marks and t.text in ACCENTS:
                got = (f"{ACCENTS[t.text]} {got[0]}", f"{ACCENTS[t.text]} {got[1]}")
            wrap = "x"
            name, base = got
        elif t.kind == "ch" and t.text.isalpha():
            self.k += 1
            name = t.text
        elif t.kind == "cmd" and t.text[1:] in GREEK:
            self.k += 1
            name = "\\" + _SAME.get(t.text[1:], t.text[1:])
        else:
            return None
        sub = self._sub_key()
        primes = "'" * self._modifiers() if marks else ""
        if sub == "" and self.at("_"):
            sub = self._sub_key()           # v'_1
        if wrap and "_" in name:
            return name + sub + primes, base + primes
        return (f"{name}_{sub}" if sub else name) + primes, name + primes

    def command(self, t: Tok, stop) -> Q:
        name = t.text[1:]
        if name in GREEK:
            self.k += 1
            if name in ("Delta", "delta") and self._operand_follows(name):
                return self.factor_operand(name)
            if name == "pi" and not self.at("_"):
                return Q.of(ONE, math.pi)
            return self.lookup("\\" + _SAME.get(name, name), "", t)
        if name in ("mathbf", "boldsymbol", "bm", "vec", "mathit", "bar", "overline", "tilde", "widetilde",
                    "overrightarrow", "hat", "widehat", "dot", "ddot", "dddot", "mathcal", "mathscr", "mathsf",
                    "underline"):
            self.k += 1
            inner = self.group_tokens()
            r = self.sub(inner)
            if name in ("mathcal", "mathscr"):
                got = r.symbol_only()
                if got is None or r.k != len(r.t):
                    raise Unsupported(f"\\{name}")
                return self.lookup(f"\\{name}{{{got[0]}}}", "", t)
            if name in ("hat", "widehat") and inner and inner[0].text in (r"\mathbf", r"\boldsymbol", r"\bm"):
                return self._call(Q.of(ONE))       # a unit vector
            got = r.symbol_only(marks=False)
            if got is not None and r.k == len(r.t):
                key, base_key = got
                sub = self._sub_key()
                primes = "'" * self._modifiers()
                if sub == "" and self.at("_"):
                    sub = self._sub_key()
                if sub:
                    key, base_key = f"{key}_{sub}", key
                mark = ACCENTS.get(t.text)
                if mark or primes:
                    # \dot m, \bar v, \mathbf{v}': the entry of the symbol with its mark, when it has one
                    q = self._own(f"{mark} {key}{primes}" if mark else key + primes,
                                  f"{mark} {base_key}{primes}" if mark else base_key + primes, t.text)
                    if q is not None:
                        return self._call(q)
                if base_key == "e" and name in ("mathbf", "boldsymbol", "bm"):
                    return self._call(Q.of(ONE))    # \mathbf{e}_1, \mathbf{e}'_r: a unit vector, not the charge e
                q = self.ctx.symbol(key, base_key, t.text)
                if q is None:
                    self.ctx.fault("U002", f"the symbol {key} is not in quantities.yaml")
                    q = ANY
            else:
                q = r.whole(inner) if inner else ANY
            if name in ("dot", "ddot", "dddot"):
                n = {"dot": 1, "ddot": 2, "dddot": 3}[name]
                q = Q(None if q.dims is None else frozenset(d / T**n for d in q.dims), None)
            return self._call(q)
        if name == "mathrm" or name == "text" or name == "textrm" or name == "operatorname":
            self.k += 1
            inner = self.group_tokens()
            word = "".join(x.text for x in inner).strip()
            if word in PARTS and self._starts_factor(stop):
                return self.part(stop)
            if name == "operatorname" or word in FUNCS:
                return self.function(word)
            if word == "d":
                return self.differential(element=True)
            if word == "e":
                return Q.of(ONE, math.e)
            if word == "i":
                return Q.of(ONE)
            if name == "mathrm" and is_unit_text(word, name):
                u = parse_unit(word)        # \mathrm{N}\times\mathrm{m} = \mathrm{J}: upright letters are units
                return Q.of(u.dim, u.factor)
            if re.fullmatch(r"[A-Za-z]", word):
                return self.lookup(word, "", t)
            if re.fullmatch(r"[A-Za-z]+", word):
                return self.lookup(word, "", t)
            raise Unsupported(f"\\{name}")
        if name in FUNCS:
            self.k += 1
            return self.function(name)
        if name in PARTS:
            self.k += 1
            return self.part(stop) if self._starts_factor(stop) else ANY
        if name in ("frac", "dfrac", "tfrac", "cfrac"):
            self.k += 1
            nxt = self.peek()
            if nxt is not None and nxt.kind == "num" and re.fullmatch(r"\d\d+", nxt.text):
                # \frac12 is \frac{1}{2}: TeX takes one digit for each argument
                self.t[self.k:self.k + 1] = [Tok("num", nxt.text[0], nxt.pos), Tok("num", nxt.text[1:], nxt.pos + 1)]
            num, den = self.group_tokens(), self.group_tokens()
            a, b = self._frac_part(num, den), self._frac_part(den, num)
            return Q(_combine(a, b, lambda x, y: x / y), a.val / b.val if a.val is not None and b.val else None)
        if name == "sqrt":
            self.k += 1
            n = 2
            if self.at("["):
                idx = self.balanced("[", "]")
                try:
                    n = int("".join(x.text for x in idx))
                except ValueError as e:
                    raise Unsupported("a root") from e
            inner = self.group_tokens()
            q = self.sub(inner).whole(inner) if inner else ANY
            k = Fraction(1, n)
            val = q.val ** (1 / n) if q.val is not None and q.val >= 0 else None
            return Q(None if q.dims is None else frozenset(d ** k for d in q.dims), val)
        if name in ("int", "iint", "iiint", "oint", "sum", "prod", "lim", "max", "min", "sup", "inf", "limsup",
                    "liminf"):
            self.k += 1
            for _ in range(2):
                if self.peek() is not None and self.peek().text in ("_", "^"):
                    self.k += 1
                    self.group_tokens()
            if name in ("max", "min", "sup", "inf") and self.at("("):
                inner = self.balanced("(", ")")
                qs = [self.whole(p) for p in _split_commas(inner) if p]
                dims = None
                for q in qs:
                    if q.dims is not None:
                        if dims is not None and not dims & q.dims:
                            self.ctx.fault("U003", f"the arguments of \\{name} have different dimensions")
                        dims = q.dims if dims is None else (dims & q.dims or dims)
                return Q(dims)
            if name.endswith("int"):
                self.integral = True
            if not self._starts_factor(stop):
                return Q.of(ONE)
            q = self.term(stop)
            if name == "prod" and q.dims is not None and ONE not in q.dims:
                return ANY
            return Q(q.dims, None)
        if name == "partial":
            self.k += 1
            if self.at("_"):
                self.k += 1
                inner = self.group_tokens()
                q = self.sub(inner).whole(inner)
                return Q(None if q.dims is None else frozenset(ONE / d for d in q.dims))
            return self.differential()
        if name == "nabla":
            self.k += 1
            return Q.of(ONE / L)
        if name in ("infty",):
            self.k += 1
            return Q.of(ONE, math.inf)
        if name in ("cdots", "ldots", "dots", "dotsb", "dotsc", "dotsm", "vdots"):
            self.k += 1
            return ANY
        if name in ("langle",):
            self.k += 1
            inner = self._until(r"\rangle")
            return self.whole(inner)
        if name in ("lvert", "lVert", "|", "vert", "Vert"):
            self.k += 1
            close = {"lvert": r"\rvert", "lVert": r"\rVert", "|": r"\|", "vert": r"\vert", "Vert": r"\Vert"}[name]
            inner = self._until(close)
            q = self.whole(inner)
            return Q(q.dims, abs(q.val) if q.val is not None else None)
        if name == "binom":
            self.k += 1
            for _ in range(2):
                inner = self.group_tokens()
                self._need_pure(self.sub(inner).whole(inner), "a binomial coefficient")
            return Q.of(ONE)
        if name == "const":
            self.k += 1
            if self.at("["):
                self.balanced("[", "]")         # \const[4]{R_E}: the digits that it prints, not its value
            key = "".join(x.text for x in self.group_tokens()).strip()
            q = self.ctx.const(key)
            return q if q is not None else ANY
        if name == "qty":
            self.k += 1
            value = self._raw_group()
            unit = self._raw_group()
            return self.ctx.qty(value, unit)
        if name == "unit":
            self.k += 1
            return self.ctx.unit(self._raw_group())
        if name in ("hbar", "ell"):
            self.k += 1
            return self.lookup("\\" + name, "", t)
        if name in ("mathbb", "in", "to", "mapsto", "subset", "forall", "exists"):
            raise Unsupported(f"\\{name}")
        if name in ("begin", "end", "over", "choose", "atop", "operatorname*"):
            raise Unsupported(f"\\{name}")
        # a command that the reader does not know: any dimension, and its argument is read too
        self.k += 1
        if self.at("{"):
            self.balanced("{", "}")
        return ANY

    def _unit_after(self) -> Unit | None:
        """The unit right after a number, as \\mathrm{m/s} or \\text{ m/s}^2, or None (and nothing is read)."""
        save = self.k
        t = self.peek()
        if t is None or t.kind != "cmd" or t.text not in _UNIT_WRAPS:
            self.k = save
            return None
        self.k += 1
        try:
            raw = self._raw_group()
            if self.at("^"):
                k = self.k
                self.k += 1
                e = self.peek()
                if e is not None and e.kind == "num":
                    self.k += 1
                    raw += "^" + e.text
                elif e is not None and e.text == "{":
                    raw += "^{" + self._raw_group() + "}"
                else:
                    self.k = k
            if raw.strip() == "d" and t.text == r"\mathrm" and not self._starts_factor(()):
                return parse_unit("d")      # 365.256\ \mathrm{d} \times 1.88: a d with nothing after it is the day
            if not is_unit_text(raw, t.text):
                raise ValueError(raw)
            return parse_unit(raw)
        except (Unsupported, ValueError):
            self.k = save
            return None

    def _raw_group(self) -> str:
        """The source text of the next {group}, as written (for \\qty{9.81}{m/s^2})."""
        t = self.peek()
        if t is None or t.text != "{":
            raise Unsupported("\\qty needs {value}{unit}")
        inner = self.balanced("{", "}")
        if not inner:
            return ""
        end = self.t[self.k - 1].pos
        return self.src[inner[0].pos:end]

    def _until(self, close: str) -> list[Tok]:
        start, depth = self.k, 0
        while self.k < len(self.t):
            x = self.t[self.k].text
            if x in ("{", "("):
                depth += 1
            elif x in ("}", ")"):
                depth -= 1
            elif x == close and depth == 0:
                inner = self.t[start:self.k]
                self.k += 1
                return inner
            self.k += 1
        raise Unsupported(f"{close} is missing")

    def _operand_follows(self, name: str = "Delta") -> bool:
        """A symbol, or for \\Delta a group in brackets, \\Delta(\\tfrac12 M v^2), follows. \\delta(x) is a function."""
        t = self.peek()
        if t is None or t.space and t.kind == "num":
            return False
        if t.text == "(":
            return name == "Delta"
        if t.kind == "ch" and t.text.isalpha():
            return True
        return t.kind == "cmd" and (t.text[1:] in GREEK or t.text in ACCENTS or
                                    t.text in (r"\mathbf", r"\vec", r"\boldsymbol", r"\mathrm"))

    def factor_operand(self, name: str = "Delta") -> Q:
        """\\Delta x and \\delta x: a change of x, with the dimension of x, and its value when the caller knows it."""
        start = self.k
        q = self.primary()
        val = None
        if self.ctx.values:
            r = self.sub(self.t[start:self.k])
            got = r.symbol_only()
            if got is not None and r.k == len(r.t):
                plain = self.sub(self.t[start:self.k]).symbol_only(marks=False)
                # the key that the reader read: \bar v when it has its own entry or value, else v
                read = got[0] if got[0] == plain[0] or self.ctx.own(got[0]) or self.ctx.own(got[1]) else plain[0]
                val = self.ctx.change(f"\\{name} {got[0]}", read)
        return Q(q.dims, val)

    @staticmethod
    def _starts_d(toks: list[Tok]) -> bool:
        if not toks:
            return False
        return toks[0].text in ("d", r"\partial") or (toks[0].text == r"\mathrm" and len(toks) > 1 and
                                                      "".join(x.text for x in toks[1:4]) in ("{d}", "d"))

    def _frac_part(self, toks: list[Tok], other: list[Tok]) -> Q:
        """A part of a fraction; one that starts with d or \\partial is a derivative: dx/dt. A d alone, or with a power,
        is the operator d/dt only over a part that starts with d too: in d/2 and d^2/4z^2 it is a symbol. So is a d
        before an operator, as in x^2/(d^2/4 - \\Delta^2/4) of M2/12."""
        lone = False
        if toks and toks[0].text == "d":
            r = self.sub(toks)
            r.k = 1
            if r.at("^"):
                r.k += 1
                r.group_tokens()
            lone = r.k == len(r.t) or r.t[r.k].text in ("/", "+", "-")
        if self._starts_d(toks) and (not lone or self._starts_d(other)):
            r = self.sub(toks)
            r.k = 1 if toks[0].text != r"\mathrm" else (4 if toks[1].text == "{" else 2)
            q = r.differential()
            rest = r.term() if r.k < len(r.t) and r._starts_factor(()) else Q.of(ONE)
            if r.k != len(r.t):
                raise Unsupported("a derivative")
            return self._mul(q, rest)
        if not toks:
            return Q.of(ONE)
        r = self.sub(toks)
        return r.whole(toks)

    def part(self, stop) -> Q:
        """Re z and Im z, as \\mathrm{Re}\\,e^{i\\omega t} and \\operatorname{Re}(\\tilde{x}e^{i\\omega t}): the real
        and the imaginary part have the dimension of z."""
        q = self.term(stop)
        return Q(q.dims, None)

    def function(self, name: str) -> Q:
        """sin x, \\sin^2\\theta, \\exp(-t/\\tau), \\ln(x/x_0), \\log_{10} x: the argument is a pure number."""
        power = None
        if self.at("_"):
            self.k += 1
            self.group_tokens()
        if self.at("^"):
            self.k += 1
            power = self.group_tokens()
        start = self.k
        if self.at("("):
            arg = self.whole(self.balanced("(", ")"))
        elif self.at("{"):
            arg = self.whole(self.balanced("{", "}"))
        else:
            arg = self.factor()
            while self.peek() is not None and not self.peek().gap and self._starts_factor(()) and not (
                    self.peek().kind == "cmd" and (self.peek().text[1:] in FUNCS or self.peek().text in
                                                   (r"\mathrm", r"\operatorname", r"\int", r"\sum"))):
                arg = self._mul(arg, self.factor())
        known = name in FUNCS
        if known:
            self._need_pure(arg, f"\\{name}", self._show(start, self.k))
        val = None
        if arg.val is not None and known:
            try:
                f = {"ln": math.log, "lg": math.log10, "log": math.log, "sgn": lambda x: math.copysign(1, x),
                     "sign": lambda x: math.copysign(1, x), "arsinh": math.asinh, "arcosh": math.acosh,
                     "artanh": math.atanh, "arcsin": math.asin, "arccos": math.acos, "arctan": math.atan,
                     "cot": lambda x: 1 / math.tan(x), "sec": lambda x: 1 / math.cos(x),
                     "csc": lambda x: 1 / math.sin(x), "coth": lambda x: 1 / math.tanh(x)}.get(name) or \
                    getattr(math, name)
                val = f(arg.val)
            except (ValueError, ZeroDivisionError, OverflowError, AttributeError):
                val = None
        q = Q.of(ONE, val) if known else ANY
        if power is not None:
            q = self.power(q, power)
        return q


def _split_commas(toks: list[Tok]) -> list[list[Tok]]:
    out, cur, depth = [], [], 0
    for x in toks:
        if x.text in ("(", "{", "["):
            depth += 1
        elif x.text in (")", "}", "]"):
            depth -= 1
        if x.text == "," and depth == 0:
            out.append(cur)
            cur = []
            continue
        cur.append(x)
    out.append(cur)
    return out


_CAPITAL = re.compile(r"[A-Z]")
_VAR = re.compile(r"(?:\\(?:mathbf|boldsymbol|bm|vec)\{)?(?:[A-Za-z]|\\(?:" + "|".join(sorted(GREEK)) + r"))\}?")


def _variable(toks: list[Tok]) -> bool:
    """Whether the tokens are one symbol, as x, \\theta or \\mathbf{r}: the variable of a function."""
    return bool(_VAR.fullmatch("".join(x.text for x in toks if x.kind != "sp")))


@dataclass
class Result:
    """The reading of one statement: its sides with their values, and the relations between them."""
    text: str
    sides: list[Q]
    rels: list[str]
    side_tex: list[str]


def _has_sets(toks: list[Tok]) -> bool:
    """Whether the statement has a sign of sets or logic at depth 0. A sign right after _ is a name, as L_\\perp and
    F_\\parallel."""
    depth = 0
    for i, x in enumerate(toks):
        if x.text in ("{",):
            depth += 1
        elif x.text in ("}",):
            depth -= 1
        elif depth == 0 and x.text in _SETS and x.text not in (r"\times",) and \
                not (i > 0 and toks[i - 1].text == "_"):
            return True
    return False


def read(tex: str, ctx: Ctx) -> list[Result]:
    """Read a formula (the body of $...$ or $$...$$) and check the dimensions of each of its statements. The
    statements that the reader cannot read are left out of the result."""
    out = []
    parts = statements(tex)
    if parts is None:
        return out
    for s in parts:
        toks = tokens(s)
        if not toks or _has_sets(toks):
            continue
        r = _Reader(toks, s, ctx)
        mark = len(ctx.faults)
        try:
            r.statement()
        except (Unsupported, RecursionError):
            del ctx.faults[mark:]
            continue
        side_tex = []
        for _, a, b in r.sides:
            end = toks[b].pos if b < len(toks) else len(s)
            side_tex.append(" ".join(s[toks[a].pos:end].split()) if a < len(toks) else "")
        out.append(Result(s, [q for q, _, _ in r.sides], r.rels, side_tex))
    return out


# ------------------------------------------------------------------ writing numbers and units

def format_number(digits: str, exp: int = 0, decimal: str = ".", unc: str = "", more: bool = False,
                  bare: bool = False) -> str:
    """The LaTeX of a number: groups of three digits with a thin space when a part has more than four digits, the
    decimal mark of the language, \\ldots for an exact value with more digits (`more`), the uncertainty in brackets
    and the power of ten: 6.674\\,30(15)\\times 10^{-11}. A bare power of ten (`bare`) is 10^{4}."""
    if bare:
        return f"10^{{{exp}}}"
    ip, _, fp = digits.partition(".")

    def group(s: str, left: bool) -> str:
        if len(s) <= 4:
            return s
        if left:
            head = len(s) % 3 or 3
            return r"\,".join([s[:head]] + [s[i:i + 3] for i in range(head, len(s), 3)])
        return r"\,".join(s[i:i + 3] for i in range(0, len(s), 3))

    mark = "{,}" if decimal == "," else "."
    out = group(ip, True) + (mark + group(fp, False) if fp else "")
    if more:
        out += r"\ldots"
    if unc:
        out += f"({unc})"
    if exp:
        out += rf"\times 10^{{{exp}}}"
    return out


def qty_tex(value: str, unit: str, decimal: str = ".") -> str:
    """The LaTeX of \\qty{value}{unit}: the number, a space and the unit. A vector in components is written in
    brackets, with a semicolon between the components when the decimal mark is a comma: (3, -2) and (3{,}5; -2)."""
    ns = parse_values(value)
    u = parse_unit(unit)
    nums = [("-" if n.sign else "") + format_number(n.digits, n.exp, decimal, n.unc, bare=n.bare) for n in ns]
    num = nums[0] if len(nums) == 1 else "(" + ("; " if decimal == "," else ", ").join(nums) + ")"
    if not u.tex:
        return num
    return num + (u.tex if u.angle else r"\ " + u.tex)
