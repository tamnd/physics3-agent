"""The constants of constants.yaml, `\\const{}`, `\\qty{}{}` and `\\unit{}` (docs/content-format.md of the handbook,
section 6, and docs/plan/44-numbers-and-data.md).

constants.yaml is a mapping from the key that `\\const{key}` takes to an entry with `symbol`, `name`, `value`,
`uncertainty`, `unit`, `source` and `version`, and two optional fields: `digits`, the significant digits that
`\\const{key}` prints at every level, and `note`. `load` reads it; the units check (quantities.py) takes the dimension
and the value of a constant from it, by its key in `\\const{}` and by its symbol in the mathematics of the text.

`expand` writes each `\\const{key}`, `\\qty{value}{unit}` and `\\unit{unit}` of a Markdown text as LaTeX, in the
mathematics and in the prose (where it is put between dollars). `\\unit{unit}` is the unit of `\\qty` with no number,
as $\\unit{1/s}$ or $\\unit{N}/(\\unit{m/s})$, in the same LaTeX as the unit part of `\\qty`. A constant has the
significant digits of the level of the volume (`DIGITS`); from the undergraduate level on it has all its digits and
its uncertainty. `\\const[4]{G}` asks for 4 digits and `\\const[full]{G}` for all of them. The decimal mark is
that of the language (`DECIMAL`). Where it is a comma, `expand` also writes it in the plain numbers of the mathematics.

`check_volume` gives the faults of the constants:

- U006: an entry of constants.yaml that is not right (a field is missing, or the value, the uncertainty or the unit
  does not parse);
- U007: a `\\const{}` that names no constant, or with an option that is not a number of digits or `full`;
- U008: a number typed by hand that is the value of a constant at its printed digits, as 6.674e-11 or 299792458;
- U005: a `\\qty{}{}` whose value or unit does not parse, or a `\\unit{}` whose unit does not parse (the units check
  does not give it again in the formulas).

`UNITS_ARE_FAULTS` is the one switch for the codes U001 to U008 and N001 to N003: they are warnings while the writers
convert the text, and faults from phb v0.2.0 on. `say` gives the call for the state of the switch. U005 and U007 are
faults at all times: `expand` leaves such a macro as it is, and TeX stops on it ("Undefined control sequence"), so the
PDF cannot be made.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass

import yaml

from . import dims

# U001 to U008 and N001 to N003: warnings while the writers convert the text, faults from phb v0.2.0 on
UNITS_ARE_FAULTS = False


def say(diags):
    """`diags.fault` with UNITS_ARE_FAULTS, else `diags.warn`."""
    return diags.fault if UNITS_ARE_FAULTS else diags.warn


KEY = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")
FIELDS = ("symbol", "name", "value", "uncertainty", "unit", "source", "version")
OPTIONAL = ("digits", "note")     # digits: the significant digits at every level, as 3 for the local g = 9.81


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
    digits: int | None = None   # the significant digits at every level; None: the digits of the level
    note: str = ""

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
        extra = sorted(set(map(str, e)) - set(FIELDS) - set(OPTIONAL))
        if missing or extra:
            what = "; ".join(x for x in (missing and f"no {', no '.join(missing)}",
                                         extra and f"the unknown field {', '.join(extra)}") if x)
            problems.append((line, f"the constant {key} has {what}"))
            if missing:
                continue
        c = Constant(str(key), str(e["symbol"]), str(e["name"]), str(e["value"]), str(e["uncertainty"]),
                     str(e["unit"]), str(e["source"]), str(e["version"]), line)
        c.note = str(e.get("note") or "")
        if "digits" in e:
            d = e["digits"]
            if isinstance(d, int) and not isinstance(d, bool) and 1 <= d <= 17:
                c.digits = d
            else:
                problems.append((line, f"the digits of the constant {key} must be a number from 1 to 17"))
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


# ------------------------------------------------------------------ \const{} and \qty{}{}

DIGITS = {"elementary": 2, "middle": 3, "high": 4}      # the significant digits of a constant; above: all
DECIMAL = {"vi": ","}                                  # the decimal mark of a language that does not use a point
OPTION = re.compile(r"^(?:|full|[1-9][0-9]?)$")
MACRO = re.compile(r"\\const(?:\[([^\]]*)\])?\{([^{}]*)\}|\\qty\{((?:[^{}]|\{[^{}]*\})*)\}\{((?:[^{}]|\{[^{}]*\})*)\}"
                   r"|\\unit\{((?:[^{}]|\{[^{}]*\})*)\}")
_CODE_SPAN = re.compile(r"(`+)[^`\n].*?\1")
_MATH = re.compile(r"\$\$.*?\$\$|(?<![\\$])\$[^$\n]+\$", re.S)


# what keeps its point in a formula (comma_tex): the arguments of the commands of text, tags, references, lengths,
# colours, numbers and units, the options and the columns of an array, a length after \kern and its kin, and the space
# after a row (\\[0.5ex])
_GROUP = r"\{(?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*\}"
_OPTS = r"\s*(?:\[[^\]]*\]\s*)?"
_KEEP = (r"\\(?:text(?:rm|it|bf|sf|tt|normal|up|md)?|mbox|hbox|tag\*?|label|ref|eqref|href|url|[hv]space\*?|mspace|"
         r"rule|raisebox|qty|num|const|unit|SI|si)(?![A-Za-z])" + _OPTS + "(?:" + _GROUP + ")*"
         r"|\\(?:text)?color(?![A-Za-z])" + _OPTS + "(?:" + _GROUP + ")?"
         r"|\\begin\{(?:array|alignedat|subarray|tabular)\}" + _OPTS + "(?:" + _GROUP + ")?"
         r"|\\(?:m?kern|[hm]skip)(?![A-Za-z])\s*-?\s*[\d.]+|\\\\\s*\[[^\]]*\]")
_TOKEN = re.compile(rf"(?P<keep>{_KEEP}|\{{,\}}|\\[A-Za-z]+|\\[^{{}}])|(?P<open>\\?\{{|[(\[])|(?P<close>\\?\}}|[)\]])"
                    r"|(?P<comma>,)|(?P<num>\d+(?:\.\d+)+)")
_LIST_GAP = r"\s*,(?:\s|\\[ ,;:])*"            # the comma of a list, with no wide space after it
_BEFORE = re.compile(r"\d" + _LIST_GAP + r"[-+]?\s*$")
_AFTER = re.compile(_LIST_GAP + r"[-+]?\s*\d")


def decimal_of(lang: str) -> str:
    return DECIMAL.get(lang.split("-")[0], ".")


def comma_tex(tex: str) -> str:
    """The TeX of a formula with a decimal comma in each plain number: 4.7 is 4{,}7, and the braces keep TeX from
    adding a space after the comma. The arguments of _KEEP stay, and a number with two points (1.2.3), a version. A
    number in a list with commas keeps its point too, as in f(1.5, 2), because f(1,5, 2) reads as three numbers: any
    number inside brackets or braces with a comma of their own, and a number next to another one after a comma."""
    out, last = [], 0
    commas = [False]                            # for each group: whether it has a comma of its own
    stack = [0]                                 # the open groups, from the formula itself (0) inwards
    points: list[tuple[int, list[int]]] = []    # the points to replace and the groups round them
    for m in _TOKEN.finditer(tex):
        kind, t = m.lastgroup, m[0]
        if kind == "open":
            commas.append(False)
            stack.append(len(commas) - 1)
        elif kind == "close" and len(stack) > 1:
            stack.pop()
        elif kind == "comma" and len(stack) > 1:
            commas[stack[-1]] = True
        elif kind == "num" and t.count(".") == 1 and not _BEFORE.search(tex[:m.start()]) \
                and not _AFTER.match(tex, m.end()):
            points.append((m.start() + t.index("."), stack[1:]))
    for k, groups in points:
        if not any(commas[g] for g in groups):
            out += [tex[last:k], "{,}"]
            last = k + 1
    return "".join(out) + tex[last:]


def rounded(n: dims.Number, digits: int) -> dims.Number:
    """The number `n` rounded to `digits` significant digits, in the form d.ddd with a power of ten."""
    mant, _, e = f"{abs(n.value):.{digits - 1}e}".partition("e")
    return dims.Number(n.sign, mant, int(e))


def _plain(mant: str, exp: int) -> str:
    """d.ddd times 10^exp without the power: 1.23 and 1 give 12.3, 1.23 and -2 give 0.0123."""
    ip, _, fp = mant.partition(".")
    d = ip + fp
    if exp >= 0:
        d = d.ljust(exp + 1, "0")
        whole, rest = d[:exp + 1], d[exp + 1:]
        return whole + ("." + rest if rest else "")
    return "0." + "0" * (-exp - 1) + d


def number_tex(c: Constant, digits: int | None, decimal: str = ".") -> str:
    """The number of a constant, rounded to `digits` significant digits, or as written (None) with its uncertainty
    in brackets: 6.674\\,30(15)\\times 10^{-11}."""
    n = c.number
    if n is None:
        return r"\mathord{?}"
    sign = "-" if n.sign else ""
    if digits is None:
        unc = "" if c.exact else str(round(parse_value(c.uncertainty).value / n.ulp))
        return sign + dims.format_number(n.digits, n.exp, decimal, unc, more="..." in c.value)
    r = rounded(n, digits)
    if -3 < r.exp < digits:
        return sign + dims.format_number(_plain(r.digits, r.exp), 0, decimal)
    return sign + dims.format_number(r.digits, r.exp, decimal)


def digits_for(level: str, option: str | None, fixed: int | None = None) -> int | None:
    """The significant digits of a constant: from the option (a number, or full), else the `digits` of the constant
    (`fixed`), else from the level."""
    if option == "full":
        return None
    if option:
        return int(option)
    return fixed or DIGITS.get(level)


def const_tex(c: Constant, level: str, lang: str = "en", option: str | None = None) -> str:
    """The LaTeX of `\\const[option]{key}`: the number for the level, a space and the unit."""
    num = number_tex(c, digits_for(level, option, c.digits), decimal_of(lang))
    if c.si is None or not c.si.tex:
        return num
    return num + (c.si.tex if c.si.angle else r"\ " + c.si.tex)


def expand(md: str, consts: dict[str, Constant], level: str, lang: str = "en") -> str:
    """Write each `\\const{}`, `\\qty{}{}` and `\\unit{}` of the Markdown `md` as LaTeX: in the mathematics as it is,
    in the prose between dollars. Code keeps its text. A macro that does not parse stays as it is (the check gives its
    fault). In a language with a decimal comma the plain numbers of the mathematics get it too (comma_tex)."""
    dec = decimal_of(lang)
    if dec == "." and "\\const" not in md and "\\qty" not in md and "\\unit" not in md:
        return md

    def one(m: re.Match) -> str | None:
        try:
            if m.group(2) is not None:
                c = consts.get(m.group(2).strip())
                opt = (m.group(1) or "").strip() or None
                if c is None or not OPTION.match(opt or ""):
                    return None
                return const_tex(c, level, lang, opt)
            if m.group(5) is not None:
                return unit_tex(m.group(5))
            return dims.qty_tex(m.group(3), m.group(4), dec)
        except (ValueError, ZeroDivisionError):
            return None

    def prose(s: str) -> str:
        return MACRO.sub(lambda m: f"${t}$" if (t := one(m)) else m.group(0), s)

    out = []
    for code, part in segments(md):
        if code:
            out.append(part)
            continue
        pos = 0
        for m in _MATH.finditer(part):
            tex = MACRO.sub(lambda m: one(m) or m.group(0), m.group(0))
            out += [prose(part[pos:m.start()]), comma_tex(tex) if dec == "," else tex]
            pos = m.end()
        out.append(prose(part[pos:]))
    return "".join(out)


def unit_tex(unit: str) -> str:
    """The LaTeX of \\unit{unit}: the unit part of \\qty{value}{unit}, as 1/\\mathrm{s} for \\unit{1/s}. A pure number
    is 1."""
    return dims.parse_unit(unit).tex or "1"


def segments(md: str) -> list[tuple[bool, str]]:
    """The text in parts, each with True for code (a fenced block or inline code) and False for the rest. The parts
    joined are the text."""
    blocks: list[tuple[bool, str]] = []
    cur: list[str] = []
    fence = ""
    for ln in md.splitlines(keepends=True):
        m = None if fence else re.match(r"^\s*(`{3,}|~{3,})", ln)
        if m:
            blocks.append((False, "".join(cur)))
            cur, fence = [ln], m.group(1)
            continue
        cur.append(ln)
        if fence and ln.strip().startswith(fence) and len(cur) > 1:
            blocks.append((True, "".join(cur)))
            cur, fence = [], ""
    blocks.append((bool(fence), "".join(cur)))
    out: list[tuple[bool, str]] = []
    for code, text in blocks:
        if code:
            out.append((True, text))
            continue
        pos = 0
        for m in _CODE_SPAN.finditer(text):
            out += [(False, text[pos:m.start()]), (True, m.group(0))]
            pos = m.end()
        out.append((False, text[pos:]))
    return [x for x in out if x[1]]


# ------------------------------------------------------------------ the checks

def check_file(root: str, diags) -> dict[str, Constant] | None:
    """The constants of constants.yaml, with a fault U006 for each problem of the file; None without the file."""
    got = load(root)
    if got is None:
        return None
    consts, problems = got
    for line, msg in problems:
        say(diags)("constants.yaml", line, 1, "U006", msg,
                   f"each constant has {', '.join(FIELDS)}; the value and the uncertainty are numbers as 6.67430e-11, "
                   "the unit is SI")
    return consts


# a number as the text writes it: 299792458, 299\,792\,458, 6.674\,30, 6.674e-11, 6.674 \times 10^{-11}
_NUM = re.compile(r"(?<![\w.^_\\])(\d{1,3}(?:(?:\\,|\u2009|\u202f| )\d{3})+(?![\d])|\d+)"
                  r"((?:\.|\{,\})\d+(?:\\,\d{1,3})*)?"
                  r"(?:\s*(?:[eE]|(?:\\times|\\cdot|×)\s*10\s*\^\s*)\{?\s*([-−+]?\d+)\s*\}?)?(?!\w|\.\d)")
_SKIP = re.compile(r"\\const(?:\[[^\]]*\])?\{[^{}]*\}|\{#[^}]*\}|\{[a-z]+=[^}]*\}|\[@[^\]]*\]|@[a-z]+:[\w-]+|"
                   r"\]\([^)]*\)|<!--.*?-->|https?://\S+|\\(?:tag|label|ref)\{[^}]*\}")


def typed(text: str):
    """The numbers of a text, with their place: (start, digits as written, value, significant digits, exponent
    written)."""
    for m in _NUM.finditer(text):
        ip = re.sub(r"\D", "", m.group(1))
        fp = re.sub(r"\D", "", m.group(2) or "")
        exp = int(m.group(3).replace("−", "-")) if m.group(3) else 0
        digits = (ip + fp).lstrip("0")
        if not digits:
            continue
        value = float(f"{ip}.{fp or '0'}e{exp}")
        yield m.start(), m.group(0), value, len(digits), bool(m.group(3)), bool(fp)


def matches(value: float, sig: int, exp_written: bool, has_point: bool, c: Constant, unit_sig: int = 0) -> bool:
    """Whether a number typed with `sig` significant digits is the value of `c` at those digits. An integer with
    fewer than 5 digits is the value of a constant only when the text gives it the unit of `c`, after it or in its
    \\qty. Then `unit_sig` is its significant digits without the zeros at the end: 4 for 6378 km (R_E), and 1 for
    100 kPa, which is no value of a constant."""
    if c.number is None or c.number.value == 0:
        return False
    if not (has_point or exp_written) and sig < 5:
        if not unit_sig:
            return False
        sig = unit_sig
    if not (sig >= 3 or (sig >= 2 and exp_written)):
        return False
    v = abs(c.number.value)
    sig = min(sig, 17)
    return f"{value:.{sig - 1}e}" == f"{v:.{sig - 1}e}"


# the unit right after a number: `\ \mathrm{N/C}` in math, or `N/C` in the prose after the number or after its `$`
_UNIT_AFTER = re.compile(r"\$?(?:\s*(?:\\[ ,;]|~))?\s*(?:\\(?:mathrm|text|textrm)\{([^{}]*)\}"
                         r"((?:\s*\^\s*(?:\{[^{}]*\}|[-−]?\d))?(?:\s*(?:/|\\cdot|\\,)\s*\\(?:mathrm|text|textrm)\{[^{}]*\}"
                         r"(?:\s*\^\s*(?:\{[^{}]*\}|[-−]?\d))?)*)"
                         r"|(?<=[\s$~])([A-Za-zµΩÅ°%][A-Za-zµΩÅ°%/^\d−-]*)(?![\w{]))")
# English words after a number that read as units: a (year), at (attotonne), as (attosecond), am (attometre)
_NOT_UNITS = dims._NOT_UNITS | {"a", "am", "an"}


def unit_of(text: str, start: int, end: int) -> dims.Unit | None:
    """The unit of the number at text[start:end]: the unit of its \\qty{}{}, or the unit right after it; None when
    the text gives no unit."""
    for m in MACRO.finditer(text):
        if m.group(3) is not None and m.start(3) <= start < m.end(3):
            try:
                return dims.parse_unit(m.group(4))
            except ValueError:
                return None
    m = _UNIT_AFTER.match(text, end)
    if not m:
        return None
    if m.group(3) is not None and not m.group(0).startswith("$") and in_math(text, start):
        return None                 # in math a letter after a number is a symbol: 2 m is 2 times m
    raw = m.group(3) if m.group(3) is not None else m.group(1) + m.group(2)
    raw = raw.rstrip("-−/^")
    if raw.strip() in _NOT_UNITS or not raw.strip():
        return None
    if m.group(3) is None:
        raw = re.sub(r"\\(?:mathrm|text|textrm)\{([^{}]*)\}", r"\1", raw)
    try:
        return dims.parse_unit(raw)
    except ValueError:
        return None


def in_math(text: str, pos: int) -> bool:
    return any(m.start() < pos < m.end() for m in _MATH.finditer(text))


def same_unit(u: dims.Unit | None, c: Constant) -> bool:
    """Whether a number with the unit `u` can be the value of `c`: a number without a unit can be any constant."""
    return u is None or c.si is None or u.dim == c.si.dim


def unit_digits(u: dims.Unit | None, c: Constant, shown: str) -> int:
    """The significant digits of the integer `shown` without its zeros at the end, when its unit `u` has the
    dimension of `c`, the dimension is not that of a pure number, and the unit has no offset; else 0. `matches`
    compares an integer of 3 or 4 digits only with such a unit."""
    if u is None or c.si is None or u.offset or u.dim != c.si.dim or c.si.dim == dims.ONE:
        return 0
    return len(re.sub(r"\D", "", shown).strip("0"))


# the symbol g or its vector, and a relation, right before a number: g = 9.81, g = \qty{9.81}{m/s^2}
_G_BEFORE = re.compile(r"(?<![\\\w])(?:\\mathbf\{g\}|\\vec\{?g\}?|g)\s*\|?\s*(?:=|\\approx|\\simeq)\s*"
                       r"(?:\\qty\{\s*)?$")


def local_g(text: str, pos: int, value: float) -> bool:
    """Whether the number 9.81 at `pos` is the value of the symbol g: a local value of g, which U008 lets pass."""
    return abs(value - 9.81) < 1e-9 and bool(_G_BEFORE.search(text[max(0, pos - 40):pos]))


def check_volume(book, v, diags, consts: dict[str, Constant] | None) -> None:
    """U007, U008 and U005 in the Markdown files of `v`. Without constants.yaml, U005 and U007 only. U005 and U007
    are faults: `expand` cannot write the macro, so it breaks the PDF."""
    for f in v.files:
        if not f.rel.endswith(".md"):
            continue
        text = f.body
        for code, part, start in _parts(text):
            if code:
                continue
            for m in re.finditer(r"\\const(?![A-Za-z])(\[[^\]]*\])?(\{[^{}]*\})?", part):
                line = f.line0 + text.count("\n", 0, start + m.start())
                opt = (m.group(1) or "[]")[1:-1].strip()
                key = (m.group(2) or "")[1:-1].strip()
                if not m.group(2):
                    diags.fault(f.rel, line, 1, "U007", "\\const needs the key of a constant in braces",
                               "write \\const{G}")
                elif consts is None or key not in consts:
                    diags.fault(f.rel, line, 1, "U007", f"\\const{{{key}}} names no constant of constants.yaml",
                               "use a key of constants.yaml, or add the constant there with its source")
                elif not OPTION.match(opt):
                    diags.fault(f.rel, line, 1, "U007", f"\\const[{opt}]{{{key}}}: the option is a number of digits "
                               "or full", "write \\const[4]{G} or \\const[full]{G}")
            for m in MACRO.finditer(part):
                if m.group(3) is None and m.group(5) is None:
                    continue
                line = f.line0 + text.count("\n", 0, start + m.start())
                try:        # as expand writes it
                    if m.group(5) is not None:
                        unit_tex(m.group(5))
                    else:
                        dims.qty_tex(m.group(3), m.group(4))
                except (ValueError, ZeroDivisionError) as e:
                    diags.fault(f.rel, line, 1, "U005", str(e),
                                "write \\unit{unit} with an SI unit, as \\unit{m/s^2}" if m.group(5) is not None else
                                "write \\qty{value}{unit} with a number and an SI unit, as \\qty{9.81}{m/s^2}")
            for m in re.finditer(r"\\qty(?![A-Za-z])(?!\{(?:[^{}]|\{[^{}]*\})*\}\{)", part):
                line = f.line0 + text.count("\n", 0, start + m.start())
                diags.fault(f.rel, line, 1, "U005", "\\qty needs a value and a unit in braces",
                            "write \\qty{9.81}{m/s^2}")
            for m in re.finditer(r"\\unit(?![A-Za-z])(?!\{(?:[^{}]|\{[^{}]*\})*\})", part):
                line = f.line0 + text.count("\n", 0, start + m.start())
                diags.fault(f.rel, line, 1, "U005", "\\unit needs a unit in braces", "write \\unit{m/s^2}")
            if not consts:
                continue
            clean = _SKIP.sub(lambda x: " " * len(x.group(0)), part)
            for pos, shown, value, sig, exp_written, point in typed(clean):
                if local_g(clean, pos, value):
                    continue
                u = unit_of(clean, pos, pos + len(shown))
                if u is not None and value == 1:
                    continue        # 1.000\,00\ \mathrm{au}: one of a unit, which the unit itself defines
                si = value * u.factor if u is not None and not u.offset else value    # 101.325 kPa is 101325 Pa
                hits = [c for c in consts.values()
                        if same_unit(u, c) and matches(si, sig, exp_written, point, c, unit_digits(u, c, shown))]
                if hits:
                    c = min(hits, key=lambda c: abs(abs(c.number.value) - si))   # 9.81 is g, not g_n
                    line = f.line0 + text.count("\n", 0, start + pos)
                    shown = shown.strip()
                    if shown.count("}") > shown.count("{"):
                        shown = shown[:-1]      # the brace that closes the value of \qty{8.85e-12}{F/m}
                    say(diags)(f.rel, line, 1, "U008", f"{shown} is the value of the constant {c.key} "
                               f"({c.name}) typed by hand", f"write \\const{{{c.key}}}; it prints the digits "
                               "that the level asks for")


def _parts(text: str):
    """The parts of `text` with True for code, and the offset of each part."""
    pos = 0
    for code, part in segments(text):
        yield code, part, pos
        pos += len(part)
