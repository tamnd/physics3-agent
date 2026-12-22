"""Tests of constants.yaml, \\const{} and \\qty{}{}, and of the faults of the constants (constants.py).

    uv run pytest tests/test_constants.py
"""

from __future__ import annotations

import glob
import os
import re

import pytest
import yaml
from conftest import make

from phb import constants
from phb.book import Book
from phb.check import check

SETS = "content/Y1-counting/01-small-numbers/01-sets.md"
Z0 = os.path.join(os.path.dirname(__file__), "..", "testdata", "handbook")
MS = r"\ \mathrm{m}/\mathrm{s}"
G_UNIT = r"\ \mathrm{m}^{3}\,\mathrm{kg}^{-1}\,\mathrm{s}^{-2}"

CONSTANTS = """
c:
  symbol: c
  name: speed of light in vacuum
  value: "299792458"
  uncertainty: exact
  unit: m/s
  source: SI
  version: "9th edition, 2019"
G:
  symbol: G
  name: Newtonian constant of gravitation
  value: "6.67430e-11"
  uncertainty: "0.00015e-11"
  unit: m^3 kg^-1 s^-2
  source: CODATA
  version: "2022"
hbar:
  symbol: \\hbar
  name: reduced Planck constant
  value: "1.054571817...e-34"
  uncertainty: exact
  unit: J s
  source: SI
  version: "9th edition, 2019"
g_n:
  symbol: g_\\mathrm{n}
  name: standard acceleration of gravity
  value: "9.80665"
  uncertainty: exact
  unit: m/s^2
  source: SI
  version: "9th edition, 2019"
alpha:
  symbol: \\alpha
  name: fine-structure constant
  value: "7.2973525643e-3"
  uncertainty: "0.0000000011e-3"
  unit: 1
  source: CODATA
  version: "2022"
"""


@pytest.fixture
def consts(tmp_path):
    (tmp_path / "constants.yaml").write_text(CONSTANTS, encoding="utf-8")
    got, problems = constants.load(str(tmp_path))
    assert problems == []
    return got


# ------------------------------------------------------------------ the digits of a level
@pytest.mark.parametrize("key,level,option,tex", [
    ("c", "elementary", None, r"3.0\times 10^{8}" + MS),
    ("c", "middle", None, r"3.00\times 10^{8}" + MS),
    ("c", "high", None, r"2.998\times 10^{8}" + MS),
    ("c", "undergraduate", None, r"299\,792\,458" + MS),
    ("c", "middle", "full", r"299\,792\,458" + MS),
    ("c", "research", "3", r"3.00\times 10^{8}" + MS),
    ("G", "middle", None, r"6.67\times 10^{-11}" + G_UNIT),
    ("G", "graduate", None, r"6.674\,30(15)\times 10^{-11}" + G_UNIT),
    ("hbar", "undergraduate", None, r"1.054\,571\,817\ldots\times 10^{-34}\ \mathrm{J}\,\mathrm{s}"),
    ("hbar", "high", None, r"1.055\times 10^{-34}\ \mathrm{J}\,\mathrm{s}"),
    ("g_n", "middle", None, r"9.81\ \mathrm{m}/\mathrm{s}^{2}"),
    ("g_n", "elementary", None, r"9.8\ \mathrm{m}/\mathrm{s}^{2}"),
    ("g_n", "undergraduate", None, r"9.806\,65\ \mathrm{m}/\mathrm{s}^{2}"),
    ("alpha", "high", None, r"7.297\times 10^{-3}"),
    ("alpha", "graduate", None, r"7.297\,352\,564\,3(11)\times 10^{-3}"),
])
def test_the_digits_of_each_level(consts, key, level, option, tex):
    assert constants.const_tex(consts[key], level, "en", option) == tex


def test_the_decimal_mark_of_the_language(consts):
    assert constants.const_tex(consts["g_n"], "middle", "vi") == r"9{,}81\ \mathrm{m}/\mathrm{s}^{2}"
    assert constants.const_tex(consts["G"], "graduate", "vi").startswith(r"6{,}674\,30(15)")
    assert constants.const_tex(consts["g_n"], "middle", "zh-CN").startswith("9.81")
    md = r"A drop falls at \qty{9.81}{m/s^2}."
    assert constants.expand(md, consts, "middle", "vi") == r"A drop falls at $9{,}81\ \mathrm{m}/\mathrm{s}^{2}$."


@pytest.mark.parametrize("src, vi", [
    (r"$\mathrm{Re} = 4.7 \times 10^{3}$", r"$\mathrm{Re} = 4{,}7 \times 10^{3}$"),
    ("$$\nx = \\frac{0.5}{1.25^{0.75}} . $$", "$$\nx = \\frac{0{,}5}{1{,}25^{0{,}75}} . $$"),
    (r"| $1.5$ | $10^{-0.4 m}$, $0.125\,48$ |", r"| $1{,}5$ | $10^{-0{,}4 m}$, $0{,}125\,48$ |"),
    (r"$1.5 \times \qty{2.5}{m} = 3.75\ \mathrm{m}$", r"$1{,}5 \times 2{,}5\ \mathrm{m} = 3{,}75\ \mathrm{m}$"),
    (r"$x = 0.5\text{ (Go 1.25) and } y = 1.5$", r"$x = 0{,}5\text{ (Go 1.25) and } y = 1{,}5$"),
    (r"$10^{-0.4 (2.64 - M_{X,\odot})}$", r"$10^{-0{,}4 (2{,}64 - M_{X,\odot})}$"),
    (r"$\left(\frac{1.0167}{0.9833}\right)^2, \quad 2.5$", r"$\left(\frac{1{,}0167}{0{,}9833}\right)^2, \quad 2{,}5$"),
    (r"$a = 1.5, b = 2.5$", r"$a = 1{,}5, b = 2{,}5$"),
    (r"$(1.5; 2)$ and $(1{,}5 + 0.5)$", r"$(1{,}5; 2)$ and $(1{,}5 + 0{,}5)$"),
    ("$$ a = 1.5 \\tag{4.1}$$", "$$ a = 1{,}5 \\tag{4.1}$$"),
])
def test_the_decimal_mark_of_the_plain_numbers_of_a_formula(consts, src, vi):
    """In Vietnamese the plain numbers of the mathematics have the comma of \\qty and \\const. The English text stays
    to the byte."""
    assert constants.expand(src, consts, "middle", "vi") == vi
    if "\\qty" not in src:
        assert constants.expand(src, consts, "middle", "en") == src


@pytest.mark.parametrize("src", [
    pytest.param("`$1.5$`", id="code"),
    pytest.param("```text\n$x = 1.5$\n```\n", id="a block of code"),
    pytest.param("In 1.5 m, \\$1.50 and \\$2.50.", id="prose"),
    pytest.param(r"$1{,}496$ and $10{,}5 + 2$", id="a number that has the comma"),
    pytest.param(r"$\text{Go 1.25}$ and $\text{a \textbf{1.5}}$", id="text"),
    pytest.param(r"$a \hspace{0.5em} b \kern 0.5pt c \mspace{1.5mu} \rule[0.5ex]{1.5em}{0.4pt}$", id="lengths"),
    pytest.param("$$\na \\\\[0.5ex] b\n$$", id="the space after a row"),
    pytest.param(r"$\begin{array}[t]{p{1.5cm}l} a & b \end{array}$", id="options and columns"),
    pytest.param(r"$\color[gray]{0.5} x$", id="a colour"),
    pytest.param(r"$v1.2.3$", id="a version"),
    pytest.param("Section 4.1, Mục 4.1, Hình 2.3 and [(4.1)](#eq-x).", id="the numbers of parts"),
    pytest.param("$$ x = y \\tag{4.1}$$", id="the number of an equation"),
    pytest.param(r"$\label{eq:1.5} \ref{fig:2.5} \eqref{4.1}$", id="label and ref"),
    pytest.param(r"$f(1.5, 2)$", id="arguments"),
    pytest.param(r"$(0.707, -1, 0.707)$ and $\left(x, \frac{1.5}{2}\right)$", id="coordinates"),
    pytest.param(r"$[0.5, 1.5)$, $\{1.5, 2\}$ and $x_{1.5, 2}$", id="an interval, a set and an index"),
    pytest.param(r"$x = 0.5, 1.5,\ 2.5$", id="a list with no brackets"),
    pytest.param(r"$x = 2.$ and $1.\,5$", id="a full stop"),
    pytest.param(r"$\qty{1.5}{furlongs}$ and $\num{1.5}$", id="a macro that phb does not write"),
])
def test_what_the_decimal_comma_does_not_touch(consts, src):
    assert constants.expand(src, consts, "middle", "vi") == src


def test_expand_in_prose_math_and_code(consts):
    md = ("Light runs at \\const{c}, and $v \\ll \\const{c}$.\n\n$$\nF = \\qty{1.5e3}{N}\n$$\n\n"
          "```text\n\\const{c}\n```\n\nWrite `\\const{c}` in the source; \\const{nothing} stays.\n")
    out = constants.expand(md, consts, "middle")
    assert out == ("Light runs at $3.00\\times 10^{8}" + MS + "$, and $v \\ll 3.00\\times 10^{8}" + MS + "$.\n\n"
                   "$$\nF = 1.5\\times 10^{3}\\ \\mathrm{N}\n$$\n\n```text\n\\const{c}\n```\n\n"
                   "Write `\\const{c}` in the source; \\const{nothing} stays.\n")
    assert constants.expand(r"\qty{30}{\degree} and \qty{50}{\%}", consts, "high") == \
        r"$30{}^{\circ}$ and $50\ \%$"
    assert constants.expand(r"\qty{2}{} apples", consts, "high") == "$2$ apples"
    assert constants.expand(r"A field of \qty{10^{4}}{N/C}, $E \sim \qty{10^4}{N/C}$.", consts, "high", "vi") == \
        r"A field of $10^{4}\ \mathrm{N}/\mathrm{C}$, $E \sim 10^{4}\ \mathrm{N}/\mathrm{C}$."



def test_expand_a_unit(consts):
    """\\unit{unit} is the unit of \\qty with no number, in the same LaTeX: the forms of M2 ch2 that stopped the PDF."""
    for src, tex in [("$\\unit{1/s}$", "$1/\\mathrm{s}$"),
                     ("$\\unit{N}/(\\unit{m/s})$", "$\\mathrm{N}/(\\mathrm{m}/\\mathrm{s})$"),
                     ("$\\sqrt{2}\\,\\unit{rad/s}$", "$\\sqrt{2}\\,\\mathrm{rad}/\\mathrm{s}$"),
                     ("$\\ln(A/\\unit{mm})$", "$\\ln(A/\\mathrm{mm})$"),
                     ("a rate in \\unit{1/s}, `\\unit{s}` stays", "a rate in $1/\\mathrm{s}$, `\\unit{s}` stays"),
                     ("$\\unit{kg\\,m\\,s^{-2}}$", "$\\mathrm{kg}\\,\\mathrm{m}\\,\\mathrm{s}^{-2}$")]:
        assert constants.expand(src, consts, "high") == tex, src
    # the unit part of \qty, written by the same code
    unit = constants.expand("$\\qty{2}{N s/m}$", consts, "high")[1:-1].split("\\ ", 1)[1]
    assert constants.expand("$\\unit{N s/m}$", consts, "high") == f"${unit}$"
    assert constants.expand("$\\unit{furlongs}$", consts, "high") == "$\\unit{furlongs}$"   # U005 tells


def test_the_faults_of_unit(tmp_path):
    body = "A rate in $\\unit{1/s}$ and $\\unit{N}/(\\unit{m/s})$.\n\nA rate in $\\unit{furlongs}$ and $\\unit$.\n"
    root = make(str(tmp_path), {"constants.yaml": CONSTANTS, SETS: page(body)})
    got = [d for d in check(Book(root)) if d.code in ("U005", "S013")]
    assert [(d.code, d.level, d.line) for d in got] == [("U005", "fault", 21), ("U005", "fault", 21)]
    assert "\\unit needs a unit in braces" in [d.msg for d in got]


LOCAL_G = """
g:
  symbol: g
  name: acceleration of free fall, a typical value at the surface of the Earth
  value: "9.81"
  uncertainty: exact
  unit: m/s^2
  source: CODATA
  version: "2022"
  digits: 3
  note: g_n rounded to 3 digits
"""


@pytest.mark.parametrize("level", ["elementary", "middle", "high", "undergraduate", "research"])
def test_the_local_g_has_3_digits_at_each_level(tmp_path, level):
    (tmp_path / "constants.yaml").write_text(CONSTANTS + LOCAL_G, encoding="utf-8")
    got, problems = constants.load(str(tmp_path))
    assert problems == [] and got["g"].digits == 3 and got["g"].note == "g_n rounded to 3 digits"
    unit = r"\ \mathrm{m}/\mathrm{s}^{2}"
    assert constants.const_tex(got["g"], level) == "9.81" + unit
    assert constants.const_tex(got["g"], level, "vi") == "9{,}81" + unit
    assert constants.const_tex(got["g"], level, "en", "2") == "9.8" + unit
    assert constants.const_tex(got["g"], level, "en", "full") == "9.81" + unit
    assert constants.const_tex(got["g_n"], level, "en", "full") == r"9.806\,65" + unit


def test_a_value_of_g_typed_by_hand(tmp_path):
    body = ("Take $g = 9.81$ m/s^2, $g = \\qty{9.81}{m/s^2}$ or $|\\mathbf{g}| \\approx 9.81$ here.\n\n"
            "But $a = 9.81$ is typed by hand.\n\nSo is $g_\\mathrm{n} = 9.81$.\n\nAnd $g = 9.807$ too.\n")

    def got(root):
        return [(d.line, d.msg.split(" (")[0]) for d in check(Book(root)) if d.code == "U008"]

    root = make(str(tmp_path), {"constants.yaml": CONSTANTS + LOCAL_G, SETS: page(body)})
    assert got(root) == [(21, "9.81 is the value of the constant g"), (23, "9.81 is the value of the constant g"),
                         (25, "9.807 is the value of the constant g_n")]
    # without the constant g, 9.81 is g_n, and still passes right after the symbol g
    root = make(str(tmp_path / "b"), {"constants.yaml": CONSTANTS, SETS: page(body)})
    assert got(root) == [(21, "9.81 is the value of the constant g_n"), (23, "9.81 is the value of the constant g_n"),
                         (25, "9.807 is the value of the constant g_n")]


ATM = """
atm:
  symbol: p_\\mathrm{atm}
  name: standard atmosphere
  value: "101325"
  uncertainty: exact
  unit: Pa
  source: CGPM
  version: "1954"
"""


def test_a_constant_matches_by_its_number_and_its_unit(tmp_path):
    body = ("A field of \\qty{1.0e5}{N/C}, $E = 1.0 \\times 10^{5}\\ \\mathrm{N/C}$ "
            "or $1.0 \\times 10^5$ N/C passes.\n\n"
            "So does \\qty{7.30e-3}{m} and $299\\,792\\,458\\ \\mathrm{m}$.\n\n"
            "But \\qty{1.0e5}{Pa}, $p = 1.0 \\times 10^{5}\\ \\mathrm{Pa}$ and 1.0e5 Pa are atm.\n\n"
            "So are \\qty{101.325}{kPa}, $1.0 \\times 10^{5}\\ \\mathrm{N}/\\mathrm{m}^{2}$ and 1.0e5 at sea level.\n\n"
            "And \\qty{7.30e-3}{}, \\qty{299792.458}{km/s} and 299 792 458 m/s.\n")

    def got(root):
        return [(d.line, d.msg.split(" (")[0].split()[-1]) for d in check(Book(root)) if d.code == "U008"]

    root = make(str(tmp_path), {"constants.yaml": CONSTANTS + ATM, SETS: page(body)})
    # \qty{1.0e5}{Pa} and 1.0e5 Pa give the same message on line 23, so the line has two
    assert got(root) == [(23, "atm")] * 2 + [(25, "atm")] * 3 + [(27, "c"), (27, "c"), (27, "alpha")]
    u = constants.unit_of
    assert u(r"\qty{1.0e5}{N/C}", 5, 10).dim == u("1.0e5 N/C", 0, 5).dim
    assert u("$2.0 m$", 1, 4) is None and u("2.0 at noon", 0, 3) is None and u("2.0, m", 0, 3) is None


AU = """
au:
  symbol: au
  name: astronomical unit
  value: "149597870700"
  uncertainty: exact
  unit: m
  source: IAU
  version: "2012"
"""


def test_one_in_the_unit_of_a_constant(tmp_path):
    """1.000 00 au is one astronomical unit, not the value of au typed by hand; 1.496e11 m is."""
    body = ("The Earth has $a = 1.000\\,00\\ \\mathrm{au}$, or \\qty{1.00000}{au}.\n\n"
            "But $a = 1.496 \\times 10^{11}\\ \\mathrm{m}$ is typed by hand.\n")

    def got(root):
        return [(d.line, d.msg.split(" (")[0].split()[-1]) for d in check(Book(root)) if d.code == "U008"]

    root = make(str(tmp_path), {"constants.yaml": CONSTANTS + AU, SETS: page(body)})
    assert got(root) == [(21, "au")]


R_E = r"""
R_E:
  symbol: 'R_\oplus'
  name: nominal equatorial radius of the Earth
  value: "6.3781e6"
  uncertainty: exact
  unit: m
  source: IAU
  version: "2015 Resolution B3"
"""


def test_an_integer_with_the_unit_of_a_constant(tmp_path):
    """6378 km is R_E typed by hand: an integer of 3 or 4 significant digits is the value of a constant when the
    text gives it the unit of the constant. Its zeros at the end do not count, so 100 kPa and 6400 km pass, and a
    number with no unit, a pure number or another value passes too."""
    body = ("The radius is $R = 6378\\ \\mathrm{km}$.\n\nIt is \\qty{6378}{km}.\n\nIt is 6378 km.\n\n"
            "It is \\qty{6380}{km}.\n\nThe air has \\qty{101}{kPa} at sea level.\n\n"
            "These pass: \\qty{100}{kPa}, \\qty{6400}{km}, the mean radius \\qty{6371}{km}, \\qty{6378}{}, "
            "\\qty{6378}{s}, 6378 people, the year 2019 and $\\const{R_E}$.\n\n"
            "<!-- phb:allow U008 the radius of a paper of 1900 -->\n"
            "The paper gives \\qty{6378}{km}.\n\nIt is \\qty{6.3781e6}{m}.\n")

    def got(root):
        return [(d.line, d.msg.split(" (")[0].split()[-1]) for d in check(Book(root)) if d.code == "U008"]

    root = make(str(tmp_path), {"constants.yaml": CONSTANTS + ATM + R_E, SETS: page(body)})
    assert got(root) == [(19, "R_E"), (21, "R_E"), (23, "R_E"), (25, "R_E"), (27, "atm"), (34, "R_E")]
    d = [x for x in check(Book(root)) if x.code == "U008"]
    assert d[0].msg.startswith("6378 is the value of the constant R_E") and "\\const{R_E}" in d[0].hint
    assert d[3].msg.startswith("6380 is") and d[5].msg.startswith("6.3781e6 is")    # not 6.3781e6}
    c = constants.load(root)[0]
    assert constants.unit_digits(constants.unit_of("6378 km", 0, 4), c["R_E"], "6378") == 4
    assert constants.unit_digits(constants.unit_of("6378 s", 0, 4), c["R_E"], "6378") == 0
    assert constants.unit_digits(constants.unit_of("100 kPa", 0, 3), c["atm"], "100") == 1
    assert constants.unit_digits(constants.unit_of(r"\qty{137}{}", 5, 8), c["alpha"], "137") == 0
    assert not constants.matches(6.4e6, 4, False, False, c["R_E"], 2)
    assert constants.matches(6.378e6, 4, False, False, c["R_E"], 4)
    assert not constants.matches(6.378e6, 4, False, False, c["R_E"])

def test_typed_numbers():
    got = [(shown, sig) for _, shown, _, sig, _, _ in constants.typed(
        r"It is 299\,792\,458 or 299 792 458, 6.674e-11, $6.674 \times 10^{-11}$ and 3.0e8, in 2019.")]
    assert got == [(r"299\,792\,458", 9), ("299 792 458", 9), ("6.674e-11", 4), (r"6.674 \times 10^{-11}", 4),
                   ("3.0e8", 2), ("2019", 4)]


# ------------------------------------------------------------------ the check of a handbook
def page(body: str) -> str:
    base = ("A **set** is a collection of things, and @thm:three counts one [@euclid300, Book VII].\n\n"
            "::: definition def:set (Set)\nA set is a collection of distinct objects.\n:::\n\n"
            "::: theorem thm:three (Three dots)\nThe row has three dots, as @eq:sum shows.\n:::\n\n"
            "$$\n1 + 1 + 1 = 3\n$$ {#eq:sum}\n\n")
    return f"---\ntitle: Sets\n---\n\n{base}{body}\n"


def faults(root: str) -> list[tuple[str, int]]:
    return [(d.code, d.line) for d in check(Book(root)) if d.code[0] in "KU"]


def test_a_constant_typed_by_hand_fails(tmp_path):
    body = ("Light runs at 299 792 458 m/s, or about $3.00 \\times 10^8$ m/s.\n\n"
            "Here $G = 6.674\\times 10^{-11}$, and $g = \\qty{9.81}{m/s^2}$.\n\n"
            "The year 2019, the numbers 1.5, 3.14, 7 and 100000, and the label {#eq:sum} pass.\n\n"
            "This one is right: \\const{c}, $\\const[4]{G}$ and \\const[full]{G}.\n")
    root = make(str(tmp_path), {"constants.yaml": CONSTANTS, SETS: page(body)})
    # g = 9.81 is a local value of g
    assert faults(root) == [("U008", 19), ("U008", 19), ("U008", 21)]
    d = [x for x in check(Book(root)) if x.code == "U008"]
    assert "the constant c (speed of light in vacuum)" in d[0].msg and "\\const{c}" in d[0].hint
    assert "the constant G" in d[2].msg
    md = Book(root).markdown(Book(root).volume("Y1"))[0]
    assert r"$3.0\times 10^{8}" + MS + "$" in md and r"6.674\times 10^{-11}" in md
    # an allowance names the reason
    body = "<!-- phb:allow U008 the value of a historical paper -->\nLight runs at 299 792 458 m/s.\n"
    root = make(str(tmp_path / "b"), {"constants.yaml": CONSTANTS, SETS: page(body)})
    assert faults(root) == []


def test_the_faults_of_const_and_qty(tmp_path):
    body = ("Here \\const{nothing}, \\const[two]{G}, \\const and \\const[3]{G}.\n\n"
            "A wall is \\qty{3}{furlongs} long, a road \\qty{3 km}{m} long, and \\qty{3} is bad.\n")
    root = make(str(tmp_path), {"constants.yaml": CONSTANTS, SETS: page(body)})
    assert faults(root) == [("U007", 19), ("U007", 19), ("U007", 19), ("U005", 21), ("U005", 21), ("U005", 21)]
    # without constants.yaml each \const is a fault
    root = make(str(tmp_path / "b"), {SETS: page("Light runs at \\const{c}.")})
    assert faults(root) == [("U007", 19)]
    # U005 and U007 are faults while the other units codes are warnings: expand leaves the macro, and TeX stops
    assert {d.level for d in check(Book(root)) if d.code == "U007"} == {"fault"}
    body = "A field of \\qty{20}{\\micro T}, \\qty{20}{\\micro X} and $B = \\qty{5}{\\milli\\tesla}$.\n"
    root = make(str(tmp_path / "c"), {"constants.yaml": CONSTANTS, SETS: page(body)})
    got = [d for d in check(Book(root)) if d.code == "U005"]
    assert [(d.level, d.line) for d in got] == [("fault", 19), ("fault", 19)]
    md = Book(root).markdown(Book(root).volume("Y1"))[0]
    assert r"$20\ \mu\mathrm{T}$" in md and r"\qty{20}{\micro X}" in md


def test_the_faults_of_constants_yaml(tmp_path):
    bad = yaml.safe_load(CONSTANTS)
    del bad["c"]["source"]
    bad["G"]["value"] = "six"
    bad["hbar"]["unit"] = "furlong"
    bad["g_n"]["uncertainty"] = "small"
    bad["two words"] = bad["alpha"]
    bad["alpha"]["digits"] = 0
    root = make(str(tmp_path), {"constants.yaml": yaml.safe_dump(bad, sort_keys=False)})
    got = [x for x in check(Book(root)) if x.code == "U006"]
    assert len(got) == 6 and all(x.path == "constants.yaml" for x in got)
    assert "the digits of the constant alpha must be a number from 1 to 17" in got[4].msg
    assert "no source" in got[0].msg and "`six` is not a number" in got[1].msg


def test_z0_uses_each_constant():
    with open(os.path.join(Z0, "constants.yaml"), encoding="utf-8") as f:
        keys = list(yaml.safe_load(f))
    text = "".join(open(p, encoding="utf-8").read()
                   for p in glob.glob(os.path.join(Z0, "content", "Z0-even-and-odd", "**", "*.md"), recursive=True))
    for k in keys:
        assert re.search(r"\\const(\[[^\]]*\])?\{" + re.escape(k) + r"\}", text), k
    assert "\\qty{" in text
    book = Book(Z0)
    assert not [x for x in check(book) if x.code[0] in "KU"]
    md = book.markdown(book.volume("Z0"))[0]
    assert r"$3.00\times 10^{8}" + MS + "$" in md and r"299\,792\,458" in md and r"6.674\,30(15)" in md


def test_z0_fails_with_a_constant_typed_by_hand(tmp_path):
    import shutil
    root = str(tmp_path / "handbook")
    shutil.copytree(Z0, root, ignore=shutil.ignore_patterns("build", ".cache"))
    p = os.path.join(root, "content", "Z0-even-and-odd", "01-parity", "notes.md")
    with open(p, encoding="utf-8") as f:
        text = f.read()
    with open(p, "w", encoding="utf-8") as f:
        f.write(text.replace("\\const[full]{c}", "299 792 458 m/s"))
    assert [x.code for x in check(Book(root)) if x.code[0] in "KU"] == ["U008"]
