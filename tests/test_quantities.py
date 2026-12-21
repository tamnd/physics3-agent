"""Tests of the units check: the dimensions and units of dims.py, quantities.yaml, and the check of the formulas of a
volume (quantities.py).

    uv run pytest tests/test_quantities.py
"""

from __future__ import annotations

import functools
import os
import tempfile
from fractions import Fraction

import pytest
from conftest import make

from phb import dims, quantities
from phb.book import Book
from phb.check import check

SETS = "content/Y1-counting/01-small-numbers/01-sets.md"
Z0 = os.path.join(os.path.dirname(__file__), "..", "testdata", "handbook")

QUANTITIES = """
- {symbol: t, name: time, dim: T, unit: s, home: Y1}
- {symbol: x, name: position, dim: L, unit: m, home: Y1}
- {symbol: v, name: speed, dim: L T^-1, unit: m/s, home: Y1}
- {symbol: a, name: acceleration, dim: L T^-2, unit: m/s^2, home: Y1}
- {symbol: g, name: free-fall acceleration, dim: L T^-2, unit: m/s^2, home: Y1}
- {symbol: m, name: mass, dim: M, unit: kg, home: Y1}
- {symbol: F, name: force, dim: M L T^-2, unit: N, home: Y1}
- {symbol: E, name: energy, dim: M L^2 T^-2, unit: J, home: Y1}
- {symbol: 'E_\\mathrm{k}', name: kinetic energy, dim: M L^2 T^-2, unit: J, home: Y1}
- {symbol: \\ell, name: length, dim: L, unit: m, home: Y1}
- {symbol: T, name: period, dim: T, unit: s, home: Y1}
- {symbol: \\omega, name: angular frequency, dim: T^-1, unit: rad/s, home: Y1}
- {symbol: \\theta, name: angle, dim: 1, unit: rad, home: Y1}
- {symbol: \\phi, name: phase, dim: 1, unit: rad, home: Y1}
- {symbol: \\tau, name: time constant, dim: T, unit: s, home: Y1}
- {symbol: k, name: spring constant, dim: M T^-2, unit: N/m, home: Y1}
- {symbol: k, name: wave number, dim: L^-1, unit: m^-1, home: Y1/01-small-numbers}
- {symbol: \\rho, name: density, dim: M L^-3, unit: kg/m^3, home: Y1}
- {symbol: p, name: pressure, dim: M L^-1 T^-2, unit: Pa, home: Y1}
- {symbol: h, name: height, dim: L, unit: m, home: Y1}
- {symbol: r, name: distance, dim: L, unit: m, home: Y1}
- {symbol: M, name: mass of a star, dim: M, unit: kg, home: Y1}
- {symbol: V, name: electric potential, dim: M L^2 T^-3 I^-1, unit: V, home: Y1}
- {symbol: U, name: potential energy, dim: M L^2 T^-2, unit: J, home: Y1}
"""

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
g:
  symbol: g
  name: acceleration of free fall
  value: "9.81"
  uncertainty: exact
  unit: m/s^2
  source: SI
  version: "9th edition, 2019"
  digits: 3
e:
  symbol: e
  name: elementary charge
  value: "1.602176634e-19"
  uncertainty: exact
  unit: C
  source: SI
  version: "9th edition, 2019"
hbar:
  symbol: \\hbar
  name: reduced Planck constant
  value: "1.054571817...e-34"
  uncertainty: exact
  unit: J s
  source: SI
  version: "9th edition, 2019"
"""


@functools.cache
def qs() -> quantities.Quantities:
    root = tempfile.mkdtemp()
    for name, text in (("quantities.yaml", QUANTITIES), ("constants.yaml", CONSTANTS)):
        with open(os.path.join(root, name), "w", encoding="utf-8") as f:
            f.write(text)
    return quantities.load(root)


def faults(tex: str, place: str = "Y1/02-other", root: str | None = None) -> list[str]:
    """The codes of the faults of one formula."""
    q = qs()
    if root:
        q = quantities.load(root)
    scope = quantities.Scope(q, place, {"Y1"})
    dims.read(tex, scope)
    return [c for c, _ in scope.faults]


# ------------------------------------------------------------------ dimensions and units
def test_dimensions():
    assert str(dims.parse_dim("M L^2 T^-2")) == "L^2 M T^-2"
    assert dims.parse_dim("1") == dims.ONE
    assert dims.parse_dim("L^1/2") == dims.L ** Fraction(1, 2)
    assert dims.parse_dim("Θ") == dims.parse_dim("Theta") == dims.TH
    for bad in ("", "X", "L^a", "kg"):
        with pytest.raises(ValueError):
            dims.parse_dim(bad)


@pytest.mark.parametrize("unit,dim,factor", [
    ("m/s^2", "L T^-2", 1), ("kg m^2 s^-2", "M L^2 T^-2", 1), ("J/(kg K)", "L^2 T^-2 Θ^-1", 1),
    ("km/h", "L T^-1", 1 / 3.6), ("km h^-1", "L T^-1", 1 / 3.6), ("\\mu s", "T", 1e-6), ("µs", "T", 1e-6),
    ("kJ", "M L^2 T^-2", 1e3), ("N.m", "M L^2 T^-2", 1), ("N \\cdot m", "M L^2 T^-2", 1), ("eV", "M L^2 T^-2",
    1.602176634e-19), ("\\Omega", "M L^2 T^-3 I^-2", 1), ("kOhm", "M L^2 T^-3 I^-2", 1e3), ("1", "1", 1),
    ("", "1", 1), ("m^{1/2}", "L^1/2", 1), ("°", "1", 0.017453292519943295), ("GeV", "M L^2 T^-2",
    1.602176634e-10), ("mol^-1", "N^-1", 1), ("W/(m^2 K^4)", "M T^-3 Θ^-4", 1), ("au", "L", 149597870700),
    ("\\micro T", "M T^-2 I^-1", 1e-6), ("\\micro{}s", "T", 1e-6), ("\\kilo\\ohm", "M L^2 T^-3 I^-2", 1e3),
    ("\\milli m", "L", 1e-3), ("\\mega eV", "M L^2 T^-2", 1.602176634e-13), ("\\nano m", "L", 1e-9),
    ("\\pico F", "M^-1 L^-2 T^4 I^2", 1e-12), ("\\deca m", "L", 10), ("\\quetta g", "M", 1e27),
])
def test_units(unit, dim, factor):
    u = dims.parse_unit(unit)
    assert u.dim == dims.parse_dim(dim)
    assert u.factor == pytest.approx(factor)


def test_bad_units():
    for bad in ("furlong", "m/", "(m", "kmin", "m^x", "m s)", "\\micro", "\\kilo min", "\\microT", "\\micros"):
        with pytest.raises(ValueError):
            dims.parse_unit(bad)


def test_the_prefix_macros_of_siunitx():
    # \micro T is written as \mu T, so TeX and KaTeX need no siunitx
    assert dims.qty_tex("20", "\\micro T") == dims.qty_tex("20", "\\mu T") == r"20\ \mu\mathrm{T}"
    assert dims.qty_tex("3", "\\kilo m") == dims.qty_tex("3", "km")
    assert set(dims.SI_PREFIX_MACROS.values()) == set(dims.PREFIXES)


def test_numbers():
    n = dims.parse_number("9.807(3)")
    assert n.value == 9.807 and n.unc == "3" and n.ulp == pytest.approx(1e-3) and n.sig == 4
    assert dims.parse_number("6.02e23").value == 6.02e23
    assert dims.parse_number("6.02\\times 10^{23}").value == 6.02e23
    assert dims.parse_number("-1.5e-3").value == -1.5e-3
    assert dims.parse_number("0.0050").sig == 2
    with pytest.raises(ValueError):
        dims.parse_number("abc")


def test_a_bare_power_of_ten():
    """\\qty{10^4}{N/C} is 10^{4} N/C, with one significant digit and no 1 \\times."""
    n = dims.parse_number("10^4")
    assert n.value == 1e4 and n.bare and n.sig == 1 and n.ulp == 1e4
    assert dims.parse_number("10^{-3}").value == 1e-3 and dims.parse_number("-10^{5}").value == -1e5
    assert not dims.parse_number("1e4").bare
    assert dims.qty_tex("10^4", "N/C") == "10^{4}\\ \\mathrm{N}/\\mathrm{C}"
    assert dims.qty_tex("10^{-3}", "m", ",") == "10^{-3}\\ \\mathrm{m}"
    assert dims.qty_tex("-10^{5}", "") == "-10^{5}"
    assert dims.qty_tex("1e4", "N/C") == "1\\times 10^{4}\\ \\mathrm{N}/\\mathrm{C}"
    assert dims.format_number("1", 4, bare=True) == "10^{4}"
    for bad in ("10^x", "100^2", "10^{4", "10^4.5"):
        with pytest.raises(ValueError):
            dims.parse_number(bad)
    assert faults("x = \\qty{10^{-3}}{m}") == [] and faults("x = \\qty{10^3}{s}") == ["U003"]


def test_a_vector_in_components():
    assert [n.value for n in dims.parse_values("(3, -2)")] == [3, -2]
    assert [n.value for n in dims.parse_values("(3{,}5, 4, 0)")] == [3.5, 4, 0]
    assert [n.value for n in dims.parse_values("9.81")] == [9.81]
    for bad in ("(3)", "(3, x)", "()"):
        with pytest.raises(ValueError):
            dims.parse_values(bad)
    assert dims.qty_tex("(3, -2)", "m") == "(3, -2)\\ \\mathrm{m}"
    assert dims.qty_tex("(3.5, 4)", "m/s", ",") == "(3{,}5; 4)\\ \\mathrm{m}/\\mathrm{s}"


def test_symbol_keys():
    assert dims.symbol_key("v_\\mathrm{max}") == ("v_max", "v")
    assert dims.symbol_key("E_\\mathrm{k}") == ("E_k", "E")
    assert dims.symbol_key("\\mathbf{F}") == ("F", "F")
    assert dims.symbol_key("\\varepsilon_0") == ("\\epsilon_0", "\\epsilon")
    assert dims.symbol_key("m_{1}") == ("m_1", "m")
    with pytest.raises(ValueError):
        dims.symbol_key("a b")


def test_a_mark_is_part_of_the_key():
    """A dot, a bar, a hat, a tilde and a prime make a symbol of its own: \\dot m is a mass rate, not a mass."""
    assert dims.symbol_key("\\dot{m}") == ("\\dot m", "\\dot m")
    assert dims.symbol_key("\\dot m_1") == ("\\dot m_1", "\\dot m")
    assert dims.symbol_key("\\ddot{x}") == ("\\ddot x", "\\ddot x")
    assert dims.symbol_key("\\bar{v}") == dims.symbol_key("\\overline{v}") == ("\\bar v", "\\bar v")
    assert dims.symbol_key("\\bar{v_1}") == ("\\bar v_1", "\\bar v")
    assert dims.symbol_key("\\hat{\\mathbf{x}}") == ("\\hat x", "\\hat x")
    assert dims.symbol_key("\\tilde{x}") == ("\\tilde x", "\\tilde x")
    assert dims.symbol_key("v'") == dims.symbol_key("v^\\prime") == ("v'", "v'")
    assert dims.symbol_key("v'_1") == dims.symbol_key("v_1'") == ("v_1'", "v'")
    assert dims.symbol_key("\\mathbf{v}'") == ("v'", "v'")
    assert dims.symbol_key("x^*") == ("x", "x")


# ------------------------------------------------------------------ formulas
@pytest.mark.parametrize("tex", [
    "F = m a",
    "E = m c^2",
    "E_\\mathrm{k} = \\frac{1}{2} m v^2",
    "E_\\mathrm{k} = \\tfrac12 m v^2",
    "v = \\frac{dx}{dt}",
    "a = \\frac{\\mathrm{d}^2 x}{\\mathrm{d}t^2} = \\ddot{x}",
    "\\mathbf{F} = m \\mathbf{a} = m \\dot{\\mathbf{v}}",
    "T = 2\\pi \\sqrt{\\frac{\\ell}{g}}",
    "x(t) = x_0 \\cos(\\omega t + \\phi_0)",
    "x(t) = x_0 e^{-t/\\tau}",
    "x = x_0 \\exp\\left(-\\frac{t}{\\tau}\\right)",
    "\\omega = \\sqrt{k/m}",
    "x = v_0 t + \\tfrac{1}{2} a t^2",
    "v^2 = v_0^2 + 2 a (x - x_0)",
    "\\Delta x = v \\, \\Delta t",
    "x = \\int_0^t v \\, dt'",
    "x = \\int_0^t v(t') \\, \\mathrm{d}t'",
    "p = \\rho g h",
    "F = \\frac{G M m}{r^2}",
    "g \\approx \\qty{9.81}{m/s^2}",
    "v \\ll c",
    "x \\propto t^2",
    "E = \\hbar \\omega",
    "\\ln\\frac{x}{x_0} = -\\frac{t}{\\tau}",
    "T^2 \\propto r^3",
    "\\frac{d}{dt}\\left(\\tfrac12 m v^2\\right) = F v",
    "\\Delta\\left(\\tfrac12 m v^2\\right) = F x",
    "\\begin{aligned} x &= v t \\\\ &= \\qty{3}{m} \\end{aligned}",
    "x = v t, \\quad t > 0",
    "\\frac{\\partial p}{\\partial x} = -\\rho g",
    "\\sum_{i=1}^{n} m_i = M",
    "\\left| x \\right| \\le \\ell",
    "\\displaystyle x = v t",
    "\\theta = 30^\\circ",
    "x := v t",
    "\\phi = \\qty{30}{\\degree}",
    "v = \\qty{1.5e3}{km/h}",
    "x = 0",
    "\\mathbf{v} = \\qty{(3, 4)}{m/s}",
    "\\mathbf{x} = \\qty{(3, -2)}{m}",
    "\\mathbf{v} = (3, 4)\\ \\mathrm{m/s}",
    "\\mathbf{v} = \\left(3, 4\\right)\\,\\mathrm{m/s}",
    "\\mathbf{F} = (\\qty{0}{N}, \\qty{10}{N})",
    "\\mathbf{x} = (x, 0, v t)",
    "\\mathbf{v} = \\dot{\\mathbf{x}}",
    "\\bar{v} = x / t",
    "v' = v - \\qty{3}{m/s}",
    "F = \\dot{m} v",
    "a = \\frac{d}{dt} v",
    "a = \\frac{d^2 x}{dt^2}",
    "x = \\left[v t\\right]_{-\\ell/2}^{\\ell/2}",
    "x = \\left[\\frac{v t^2}{t}\\right]_0^\\ell",
    "x = \\Big[v t\\Big]^{\\ell}_{x}",
    "x = [v t]_0^t = v t",
    "\\omega = 3\\,\\unit{1/s}",
    "F = 2\\,\\unit{N}/(\\unit{m/s})\\, v",
    "\\omega = \\sqrt{2}\\,\\unit{rad/s}",
])
def test_good_formulas(tex):
    assert faults(tex) == []


@pytest.mark.parametrize("tex,code", [
    ("E = m c", "U003"),
    ("F = m v", "U003"),
    ("x = v_0 t + a t", "U003"),
    ("x = \\exp(x)", "U004"),
    ("x = x_0 e^{x}", "U004"),
    ("x = \\ell \\sin(t)", "U004"),
    ("E = \\ln m", "U004"),
    ("x = t^{v}", "U004"),
    ("x = z t", "U002"),
    ("g = \\qty{9.81}{furlongs}", "U005"),
    ("g = \\qty{9,81 x}{m/s^2}", "U005"),
    ("g = \\qty{9.81}{m/s}", "U003"),
    ("E = \\tfrac12 m v", "U003"),
    ("T = 2\\pi\\sqrt{\\ell g}", "U003"),
    ("\\displaystyle x = v", "U003"),
    ("x := v", "U003"),
    ("\\theta = x^\\circ", "U004"),
    ("\\mathbf{v} = \\qty{(3, 4)}{m}", "U003"),
    ("\\mathbf{v} = (3, 4)\\ \\mathrm{m}", "U003"),
    ("\\mathbf{F} = (\\qty{0}{N}, \\qty{10}{N})\\, t", "U003"),
    ("\\mathbf{x} = \\qty{(3)}{m}", "U005"),
    ("\\mathbf{x} = \\qty{(3, y)}{m}", "U005"),
    ("x = \\bar{v}", "U003"),
    ("x = \\left[v t\\right]^{\\ell}", "U004"),
    ("x = \\left[v\\right]_0^t", "U003"),
    ("\\omega = 3\\,\\unit{m/s}", "U003"),
    ("\\omega = 3\\,\\unit{furlongs}", "U005"),
])
def test_wrong_formulas(tex, code):
    assert code in faults(tex)


def test_a_symbol_takes_the_entry_of_its_chapter():
    # k is a spring constant in Y1, and a wave number in its first chapter
    assert faults("\\omega = \\sqrt{k/m}", "Y1/02-other") == []
    assert faults("\\omega = \\sqrt{k/m}", "Y1/01-small-numbers/01-sets") == ["U003"]
    assert faults("\\omega t = k x", "Y1/01-small-numbers/01-sets") == []


def test_unknown_forms_are_left_out():
    assert faults("\\begin{cases} x & t > 0 \\\\ 0 & t \\le 0 \\end{cases}") == []
    assert faults("(x, t) = (\\qty{3}{m}, \\qty{2}{s})") == []   # components with different dimensions
    assert faults("x \\in \\mathbb{R}") == []
    assert faults("\\{ x : x > 0 \\}") == []


def test_formulas_of_a_body():
    body = ("Text $x = v t$ and $x$.\n\n::: law law:n2 (Second law)\nThen $F = m a$ and $m$.\n\n$$\nF = m v\n"
            "$$\n:::\n\n```text\n$$ E = m $$ {#eq:no}\n```\n\n$$ E = m c^2 $$ {#eq:e}\n")
    got = [(f.line, f.tex.strip(), quantities.checked(f)) for f in quantities.formulas(body, 1)]
    assert got == [(1, "x = v t", False), (1, "x", False), (4, "F = m a", True), (4, "m", False),
                   (6, "F = m v", True), (15, "E = m c^2", True)]


# ------------------------------------------------------------------ the check of a handbook
def page(body: str) -> str:
    return f"---\ntitle: Sets\n---\n\n{body}\n"


def codes(root: str) -> list[tuple[str, str, int]]:
    return [(d.code, d.path, d.line) for d in check(Book(root)) if d.code.startswith("U")]


def test_a_wrong_equation_fails_the_check(tmp_path):
    body = ("A **set** is a collection of things, and @thm:three counts one [@euclid300, Book VII].\n\n"
            "::: definition def:set (Set)\nA set is a collection of distinct objects.\n:::\n\n"
            "::: theorem thm:three (Three dots)\nThe row has three dots, as @eq:sum shows.\n:::\n\n"
            "$$\nE = m c\n$$ {#eq:sum}\n\n$$\nx = \\exp(x)\n$$ {#eq:exp}\n\n$$ E = m c^2 $$ {#eq:right}\n\n"
            "::: proof\nCount them one by one.\n:::\n\n::: check chk:count\nHow many dots are there?\n:::\n")
    root = make(str(tmp_path), {"quantities.yaml": QUANTITIES, "constants.yaml": CONSTANTS, SETS: page(body)})
    assert codes(root) == [("U003", SETS, 15), ("U003", SETS, 19), ("U004", SETS, 19)]
    d = [x for x in check(Book(root)) if x.code == "U003"][0]
    assert "`E` is L^2 M T^-2" in d.msg and "`m c` is L M T^-1" in d.msg
    # a volume in natural units has no units check
    vol = os.path.join(root, "content", "Y1-counting", "volume.yaml")
    with open(vol, "a", encoding="utf-8") as f:
        f.write("units: natural\n")
    assert codes(root) == []


def test_no_quantities_yaml_no_check(tmp_path):
    body = "$$\nE = m c\n$$ {#eq:sum}\n"
    root = make(str(tmp_path), {SETS: page(body)})
    assert quantities.load(root) is None
    assert not [x for x in check(Book(root)) if x.code.startswith("U")]


def test_the_faults_of_quantities_yaml(tmp_path):
    bad = """
- {symbol: v, name: speed, dim: L T^-1, unit: m/s, home: Y1}
- {symbol: v, name: speed again, dim: L T^-1, unit: m/s, home: Y1}
- {symbol: x, name: position, dim: L, unit: s, home: Y1}
- {symbol: y, name: position, dim: Q, unit: m, home: Y1}
- {symbol: z, name: position, dim: L, unit: m, home: mechanics}
- {symbol: w, name: width, dim: L, unit: m}
- {symbol: a b, name: two, dim: L, unit: m, home: Y1}
- {symbol: u, name: speed, dim: L T^-1, unit: m/s, home: Y1, note: extra}
- just a string
"""
    root = make(str(tmp_path), {"quantities.yaml": bad})
    d = Book(root).diags
    q = quantities.load(root, d)
    got = [(x.code, x.line) for x in d]
    assert got == [("U001", n) for n in (2, 3, 4, 5, 6, 7, 8, 9)]
    assert sorted(q.by_key) == ["u", "v", "x"]
    root = make(str(tmp_path), {"quantities.yaml": "a: 1\n"})
    d = Book(root).diags
    quantities.load(root, d)
    assert [x.code for x in d] == ["U001"]


def test_the_constants_give_their_dimensions(tmp_path):
    root = make(str(tmp_path), {"quantities.yaml": QUANTITIES, "constants.yaml": CONSTANTS})
    assert faults("E = m c^2", root=root) == []
    assert faults("E = m c", root=root) == ["U003"]
    assert faults("F = \\frac{G M m}{r^2}", root=root) == []
    assert faults("F = \\frac{G M m}{r}", root=root) == ["U003"]
    assert faults("E = \\const{hbar} \\omega", root=root) == []
    assert faults("E = \\const{hbar}", root=root) == ["U003"]


def test_z0_passes_the_units_check():
    book = Book(Z0)
    q = quantities.load(Z0, book.diags)
    assert q is not None and not list(book.diags)
    v = book.volume("Z0")
    read = 0
    for f in v.files:
        scope = quantities.Scope(q, quantities.place_of(v, f.rel), {"Z0"})
        for fm in quantities.formulas(f.body, f.line0):
            if quantities.checked(fm):
                read += len(dims.read(book.notation.expand(f"$${fm.tex}$$")[2:-2], scope))
                assert scope.faults == [], (f.rel, fm.tex)
    assert read >= 2
    assert not [x for x in check(book) if x.code.startswith("U")]


@pytest.mark.parametrize("tex, codes", [
    ("\\Delta t = 1.89\\ \\mathrm{s} - 0.146\\ \\mathrm{s}", []),
    ("t = 2\\ \\mathrm{s}", []),
    ("a = 5.0\\ \\text{m/s}^2", []),
    ("v = 12~\\mathrm{m/s}", []),
    ("F = 1200\\ \\text{kg} \\times 5.0\\ \\text{m/s}^2", []),
    ("x = 3\\ \\mathrm{s}", ["U003"]),
    ("x = 3\\ \\mathrm{m} \\text{ and } t = 4\\ \\mathrm{s}", []),
    ("x = 3 \\text{ at } t = 4\\ \\mathrm{s}", ["U003"]),
    ("v = 12.3 \\pm 0.4\\ \\mathrm{m/s}", []),
    ("t = \\sqrt{0.02^2 + 0.02^2}\\ \\mathrm{s} = 0.028\\ \\mathrm{s}", []),
    ("x = \\frac{30^2}{2 \\times 9.81}\\,\\mathrm{m}", []),
    ("x = v \\cos\\theta\\; t - \\tfrac12 g t^2", []),
    ("x = v \\cos\\theta t", ["U004", "U003"]),
])
def test_a_number_with_its_unit_in_roman(tex, codes):
    assert faults(tex) == codes


# ------------------------------------------------------------------ the notation of the shelf
NOTATION = """
symbols:
  - {latex: '\\mathbf{a}', meaning: acceleration, volume: Y1/01-small-numbers, local: false}
  - {latex: k, meaning: wave number, volume: Y1/02-other, local: true}
  - {latex: 'm, M', meaning: 'mass; M for a large body', volume: Y1/01-small-numbers, local: false}
"""

BOHR = """a_0:
  symbol: a_0
  name: Bohr radius
  value: "5.29177210544e-11"
  uncertainty: "0.00000000082e-11"
  unit: m
  source: CODATA
  version: "2022"
"""

OTHER_SHELF = """
- {symbol: B, name: bulk modulus, dim: M L^-1 T^-2, unit: Pa, home: Y2}
- {symbol: B, name: surface tension, dim: M T^-2, unit: N/m, home: X1}
"""


def test_the_notation_of_the_shelf_comes_first(tmp_path):
    files = {"quantities.yaml": QUANTITIES + OTHER_SHELF, "constants.yaml": CONSTANTS + BOHR}
    bare = make(str(tmp_path / "bare"), files)
    root = make(str(tmp_path / "shelf"), {**files, "notation/Y.yaml": NOTATION})
    q = quantities.load(root)
    assert [n.meaning for n in q.notes["Y"]["M"]] == ["mass; M for a large body"]
    # a_0 is the Bohr radius without the notation, and \mathbf{a}_0 an initial acceleration where the notation gives
    # \mathbf{a}; the bold a of the notation does not give its meaning to the plain a
    assert faults("\\mathbf{v} = \\mathbf{a}_0 t", root=bare) == ["U003"]
    assert faults("\\mathbf{v} = \\mathbf{a}_0 t", root=root) == []
    assert faults("\\mathbf{x} = \\mathbf{a}_0", root=root) == ["U003"]
    assert faults("v = a_0 t", root=root) == ["U003"]
    # the meaning that the notation gives in the chapter picks the entry of k
    assert faults("k x = \\theta", root=bare) == ["U003"]
    assert faults("k x = \\theta", root=root) == []
    assert faults("k x = \\theta", place="Y1/03-more", root=root) == ["U003"]
    # the entries of another shelf count only when the shelf has none
    assert faults("B = p", root=root) == []
    assert faults("B = k", place="Y1/03-more", root=root) == ["U003"]


def test_an_entry_of_the_chapter_comes_before_a_meaning_of_the_shelf(tmp_path):
    """k is a spring constant in the notation of the whole shelf, and quantities.yaml gives it as a wave number in
    Y1/01-small-numbers: the entry of the chapter wins there, as k of M1/12-orbits does over the spring constant."""
    spring = NOTATION + "  - {latex: k, meaning: spring constant, volume: Y1/01-small-numbers, local: false}\n"
    root = make(str(tmp_path), {"quantities.yaml": QUANTITIES, "constants.yaml": CONSTANTS,
                                "notation/Y.yaml": spring})
    assert faults("k x = \\theta", place="Y1/01-small-numbers/01-sets", root=root) == []
    assert faults("k x = \\theta", place="Y1/03-more", root=root) == ["U003"]
    assert faults("\\omega = \\sqrt{k/m}", place="Y1/03-more", root=root) == []
    # the meaning local to Y1/02-other comes first
    assert faults("k x = \\theta", place="Y1/02-other", root=root) == []


LOCAL = QUANTITIES + """
- {symbol: m, name: magnetic moment of a current loop, dim: L^2 I, unit: A m^2, home: Y1/08-sources}
- {symbol: c, name: distance from the centre of an ellipse to a focus, dim: L, unit: m, home: Y1/12-orbits}
"""


def test_an_entry_of_a_chapter_holds_in_that_chapter_only(tmp_path):
    """m is a mass in Y1 and a magnetic moment in Y1/08-sources only, as m of E1/08-sources-of-field: in the chapters
    before and after it m is the mass. An entry of a chapter does not hide a constant elsewhere: c is the distance to a
    focus in Y1/12-orbits and the speed of light in the other chapters."""
    root = make(str(tmp_path), {"quantities.yaml": LOCAL, "constants.yaml": CONSTANTS})
    for place in ("Y1/02-other", "Y1/07-field/01-x", "Y1/13-late/02-y", "Y1"):
        assert faults("m = F/a", place=place, root=root) == [], place
        assert faults("x = c t", place=place, root=root) == [], place
    assert faults("m = F/a", place="Y1/08-sources/01-loop", root=root) == ["U003"]
    assert faults("m = \\qty{2}{A m^2}", place="Y1/08-sources/01-loop", root=root) == []
    assert faults("m = \\qty{2}{A m^2}", place="Y1/13-late", root=root) == ["U003"]
    assert faults("x = c t", place="Y1/12-orbits/01-kepler", root=root) == ["U003"]
    assert faults("x = c", place="Y1/12-orbits/01-kepler", root=root) == []


def test_a_bold_symbol_is_not_its_plain_letter(tmp_path):
    """The notation of E gives \\mathbf{m} as the magnetic dipole moment in the whole shelf: that is not a meaning of
    the plain m, which stays the mass in E1/07, as \\mathbf{m} stays a moment in E1/08 and in the other chapters. A
    bold symbol with no meaning of its own takes those of its plain letter, as \\mathbf{B} of B (here the surface
    tension of another shelf, not the bulk modulus of the shelf)."""
    moment = "symbols:\n  - {latex: '\\mathbf{m}', meaning: magnetic moment, volume: Y1/08-sources, local: false}\n" \
        "  - {latex: B, meaning: surface tension, volume: Y1, local: false}\n"
    root = make(str(tmp_path), {"quantities.yaml": LOCAL + OTHER_SHELF, "constants.yaml": CONSTANTS,
                                "notation/Y.yaml": moment})
    q = quantities.load(root)
    assert "m" not in q.notes["Y"] and [n.meaning for n in q.notes["Y"]["\\mathbf m"]] == ["magnetic moment"]
    assert faults("m = F/a", place="Y1/07-field/02-motion", root=root) == []
    assert faults("m = \\qty{2}{A m^2}", place="Y1/07-field/02-motion", root=root) == ["U003"]
    assert faults("\\mathbf{m} = \\qty{2}{A m^2}", place="Y1/08-sources/01-loop", root=root) == []
    assert faults("\\boldsymbol{m} = \\qty{2}{A m^2}", place="Y1/07-field/02-motion", root=root) == []
    assert faults("\\mathbf{m} = F/a", place="Y1/08-sources/01-loop", root=root) == ["U003"]
    assert faults("\\mathbf{B} = \\qty{2}{N/m}", place="Y1/07-field", root=root) == []
    assert faults("\\mathbf{B} = p", place="Y1/07-field", root=root) == ["U003"]


def test_an_entry_of_a_chapter_can_name_other_chapters_or_be_global(tmp_path):
    """`chapters` lists the other chapters where an entry of a chapter holds, and `global: true` makes it hold
    everywhere, as an entry of a volume. With no entry that holds at the place, an entry of another chapter is the
    last resort."""
    named = LOCAL.replace("home: Y1/08-sources}", "home: Y1/08-sources, chapters: [Y1/09-matter]}")
    root = make(str(tmp_path / "named"), {"quantities.yaml": named, "constants.yaml": CONSTANTS})
    assert faults("m = \\qty{2}{A m^2}", place="Y1/09-matter/01-x", root=root) == []
    assert faults("m = F/a", place="Y1/09-matter/01-x", root=root) == ["U003"]
    assert faults("m = F/a", place="Y1/10-after", root=root) == []
    # an entry of a volume of another shelf does not hide the entries of the shelf, as sigma of E1 in M1/01
    other = named + "- {symbol: \\sigma, name: charge per unit area, dim: L^-2 T I, unit: C/m^2, home: X1}\n" \
        "- {symbol: \\sigma, name: mass per unit area, dim: M L^-2, unit: kg/m^2, home: Y1/05-five}\n"
    root = make(str(tmp_path / "other"), {"quantities.yaml": other, "constants.yaml": CONSTANTS})
    assert faults("\\sigma = \\qty{2}{kg/m^2}", place="Y1/02-other", root=root) == []
    assert faults("\\sigma = \\qty{2}{C/m^2}", place="Y1/02-other", root=root) == ["U003"]
    # an index of another shelf does not hide the letter of the shelf, as I_1 of M2/12 (an intensity) in E1
    index = QUANTITIES + "- {symbol: I, name: electric current, dim: I, unit: A, home: Y1}\n" \
        "- {symbol: I_1, name: intensity of one source, dim: M T^-3, unit: W/m^2, home: X1/12-interference}\n"
    root = make(str(tmp_path / "index"), {"quantities.yaml": index, "constants.yaml": CONSTANTS})
    assert faults("I_1 = \\qty{2}{A}", place="Y1/02-other", root=root) == []
    assert faults("I_1 = \\qty{2}{W/m^2}", place="Y1/02-other", root=root) == ["U003"]
    assert faults("I_1 = \\qty{2}{W/m^2}", place="X1/12-interference", root=root) == []
    # nor does an entry of another chapter of the shelf that does not hold here, as I_1 of M2/12 in M1/09, where the
    # letter I is the moment of inertia; in its chapter, and with a meaning in the notation, the index comes first
    inertia = QUANTITIES + "- {symbol: I, name: moment of inertia, dim: M L^2, unit: kg m^2, home: Y1}\n" \
        "- {symbol: I_1, name: intensity of one source, dim: M T^-3, unit: W/m^2, home: Y1/12-interference}\n"
    root = make(str(tmp_path / "inertia"), {"quantities.yaml": inertia, "constants.yaml": CONSTANTS})
    assert faults("I_1 = \\qty{3.5}{kg m^2}", place="Y1/09-spin/02-x", root=root) == []
    assert faults("I_1 = \\qty{2}{W/m^2}", place="Y1/09-spin/02-x", root=root) == ["U003"]
    assert faults("I_1 = \\qty{2}{W/m^2}", place="Y1/12-interference/01-x", root=root) == []
    assert faults("I_1 = \\qty{3.5}{kg m^2}", place="Y1/12-interference/01-x", root=root) == ["U003"]
    noted = "symbols:\n  - {latex: I_1, meaning: intensity of one source, volume: Y1, local: false}\n"
    root = make(str(tmp_path / "noted"), {"quantities.yaml": inertia, "constants.yaml": CONSTANTS,
                                          "notation/Y.yaml": noted})
    assert faults("I_1 = \\qty{2}{W/m^2}", place="Y1/09-spin/02-x", root=root) == []
    # an index that is not a number names another quantity, as A_\mathrm{c} (an area of M2/06) in M2/07
    area = inertia + "- {symbol: 'I_\\mathrm{c}', name: area of a cross-section, dim: L^2, unit: m^2, " \
        "home: Y1/06-rods}\n"
    root = make(str(tmp_path / "area"), {"quantities.yaml": area, "constants.yaml": CONSTANTS})
    assert faults("I_\\mathrm{c} = \\qty{2}{m^2}", place="Y1/07-waves/02-x", root=root) == []
    # a number as index is a value of the entry of the index n of the letter where that entry holds, as b_3 of the
    # Fourier coefficient b_n in M2/08 (with b the drag of M1, and b_1 of another shelf)
    fourier = QUANTITIES + "- {symbol: b, name: coefficient of linear drag, dim: M T^-1, unit: kg/s, home: Y1}\n" \
        "- {symbol: b_n, name: Fourier coefficient of the mode n, dim: L, unit: m, home: Y1/08-standing}\n" \
        "- {symbol: b_1, name: bond of a molecule, dim: 1, unit: 1, home: X1/01-vectors}\n"
    root = make(str(tmp_path / "fourier"), {"quantities.yaml": fourier, "constants.yaml": CONSTANTS})
    for b in ("b_1", "b_3"):
        assert faults(b + " = \\qty{2.29}{mm}", place="Y1/08-standing/05-timbre", root=root) == [], b
        assert faults(b + " = \\qty{2}{kg/s}", place="Y1/08-standing/05-timbre", root=root) == ["U003"], b
        assert faults(b + " = \\qty{2}{kg/s}", place="Y1/02-other", root=root) == [], b
    # a constant with an index stays the constant where the letter has another entry, as \varepsilon_0 in E1, which
    # has an entry in F3/02: here a_0 (the Bohr radius) with an entry of another chapter or of another shelf
    for home in ("Y1/12-interference", "X1/12-interference"):
        bohr = QUANTITIES + f"- {{symbol: a_0, name: speed of a wave, dim: L T^-1, unit: m/s, home: {home}}}\n"
        root = make(str(tmp_path / ("bohr" + home[0])), {"quantities.yaml": bohr, "constants.yaml": CONSTANTS + BOHR})
        assert faults("x = a_0", place="Y1/09-spin/02-x", root=root) == [], home
    wide = QUANTITIES + "- {symbol: H, name: height of a tower, dim: L, unit: m, home: Y1/03-more}\n"
    root = make(str(tmp_path / "wide"), {"quantities.yaml": wide, "constants.yaml": CONSTANTS})
    assert faults("H = \\qty{3}{m}", place="Y1/05-five", root=root) == []
    glob = LOCAL.replace("home: Y1/12-orbits}", "home: Y1/12-orbits, global: true}")
    root = make(str(tmp_path / "global"), {"quantities.yaml": glob, "constants.yaml": CONSTANTS})
    assert faults("x = c", place="Y1/02-other", root=root) == []
    assert faults("x = c t", place="Y1/02-other", root=root) == ["U003"]


@pytest.mark.parametrize("extra, ok", [
    ("chapters: [Y1/09-matter, Y1/10-after]", True),
    ("global: true", True),
    ("chapters: Y1/09-matter", False),
    ("chapters: [Y1]", False),
    ("global: maybe", False),
    ("scope: Y1", False),
])
def test_the_fields_chapters_and_global(tmp_path, extra, ok):
    root = make(str(tmp_path), {"quantities.yaml": QUANTITIES + "- {symbol: m, name: magnetic moment, dim: L^2 I, "
                                f"unit: A m^2, home: Y1/08-sources, {extra}}}\n", "constants.yaml": CONSTANTS})
    d = Book(root).diags
    quantities.load(root, d)
    assert [x.code for x in d if x.code == "U001"] == ([] if ok else ["U001"])


MARKED = """
- {symbol: '\\dot{q}', name: heat flux, dim: M T^-3, unit: W/m^2, home: Y1}
- {symbol: '\\tilde{x}', name: position in units of the length, dim: 1, unit: '1', home: Y1}
- {symbol: "x'", name: position in units of the length, dim: 1, unit: '1', home: Y1}
"""


def test_a_symbol_with_a_mark_has_its_own_entry(tmp_path):
    """A symbol with a dot, a bar, a hat, a tilde or a prime takes its own entry first; without one it is its letter,
    and a dot is a time derivative."""
    bare = make(str(tmp_path / "bare"), {"quantities.yaml": QUANTITIES, "constants.yaml": CONSTANTS})
    root = make(str(tmp_path / "marked"), {"quantities.yaml": QUANTITIES + MARKED, "constants.yaml": CONSTANTS})
    for tex in ("\\tilde{x} = x / \\ell", "x' = x / \\ell", "\\tilde{x}_1 = x / \\ell", "x'_1 = x / \\ell"):
        assert faults(tex, root=bare) == ["U003"], tex
        assert faults(tex, root=root) == [], tex
    assert faults("\\dot{q} = \\qty{3}{W/m^2}", root=bare) == ["U002"]
    assert faults("\\dot{q} = \\qty{3}{W/m^2}", root=root) == []
    # the letter without the mark keeps its own entry, and a dot without an entry is a derivative
    assert faults("x = \\qty{3}{m}", root=root) == []
    assert faults("\\dot{x} = v", root=root) == []
    assert faults("\\Delta \\tilde{x} = \\Delta x / \\ell", root=root) == []


def test_a_d_alone_over_a_number_is_a_symbol(tmp_path):
    """d/2 and d^2/4z^2 are the distance d, not the operator d/dt: a d alone is a derivative only over a part that
    starts with d (E1/02-electric-field, the torque on a dipole). So is a d before an operator, as d^2/4 - x^2/4."""
    root = make(str(tmp_path), {"quantities.yaml": QUANTITIES + "- {symbol: d, name: distance, dim: L, unit: m, "
                                "home: Y1}\n", "constants.yaml": CONSTANTS})
    for tex in ("F x = 2 F \\frac{d}{2}", "x^2 = \\frac{d^2}{4}", "\\frac{d^2}{4 x^2} = \\theta",
                "a = \\frac{d}{dt} v", "a = \\frac{d^2 x}{dt^2}", "v = \\frac{\\mathrm{d}x}{\\mathrm{d}t}"):
        assert faults(tex, root=root) == [], tex
    assert faults("F = 2 F \\frac{d}{2}", root=root) == ["U003"]
    # a d with a power before an operator is the distance too: x^2/(d^2/4 - x^2/4) of M2/12, the quiet lines
    for tex in ("\\theta = \\frac{x^2}{d^2/4 - x^2/4}", "\\theta = \\frac{x^2}{d^2 + x^2}",
                "\\theta = \\frac{x}{d/2 - x}"):
        assert faults(tex, root=root) == [], tex
    assert faults("\\theta = \\frac{x^2}{d^2/4 - x^2/4} + x", root=root) == ["U003"]
    assert faults("\\theta = \\frac{x}{d^2/4}", root=root) == ["U003"]


# ------------------------------------------------------------------ warnings until v0.2.0
@pytest.mark.parametrize("fault", [False, True])
def test_the_units_are_warnings_until_v0_2_0(tmp_path, monkeypatch, fault):
    """U001 to U008 and N001 to N003 are warnings while the writers convert the text; the commit of phb v0.2.0 sets
    constants.UNITS_ARE_FAULTS and makes them faults. U005 and U007 are faults at all times: phb cannot write the
    macro, and TeX stops on it. N004, a new value of a symbol, is a warning at all times."""
    from phb import constants
    monkeypatch.setenv("PHB_NO_CHECK_CACHE", "1")
    monkeypatch.setattr(constants, "UNITS_ARE_FAULTS", fault)
    body = ("::: example ex:drop (A drop)\nA stone falls through $h = \\qty{20.0}{m}$, with $g = \\qty{9.81}{m/s^2}$."
            "\n$$\nv = \\sqrt{2 g h} = \\qty{19.0}{m/s}\n$$\nA new value is "
            "$v = \\qty{25.0}{m/s}$.\n:::\n\n$$\nE = m c\n$$ {#eq:wrong}\n\n"
            "Here \\const{nothing}, \\qty{3}{furlongs} and $G = 6.674\\times 10^{-11}$.\n")
    consts = CONSTANTS + "bad:\n  symbol: b\n"
    root = make(str(tmp_path), {"quantities.yaml": QUANTITIES + "- {symbol: q}\n", "constants.yaml": consts,
                                SETS: page(body)})
    got = sorted((d.code, d.level) for d in check(Book(root)) if d.code[0] in "NU")
    level = "fault" if fault else "warning"
    assert got == [(c, "fault" if c in ("U005", "U007") else "warning" if c == "N004" else level)
                   for c in ("N002", "N004", "U001", "U003", "U005", "U006", "U007", "U008")]


@pytest.mark.parametrize("tex, codes", [
    (r"F = -U'(x)", []),
    (r"k = U''(x)", []),
    (r"F = -U'(t)", ["U003"]),
    (r"U'(x) = (3U/x)(1 - x^2/\ell^2)", []),
    (r"v' = v", []),
])
def test_a_prime_with_an_argument_is_a_derivative(tex, codes):
    """U'(x) with no entry U' is the derivative of U by x, so U over x; U''(x) is U over x^2."""
    assert faults(tex) == codes


def faults_in_order(*texs: str, place: str = "Y1/02-other") -> list[list[str]]:
    """The codes of the faults of each formula of one file, read in order with one scope."""
    scope = quantities.Scope(qs(), place, {"Y1"})
    out = []
    for tex in texs:
        scope.faults = []
        dims.read(tex, scope)
        out.append([c for c, _ in scope.faults])
    return out


@pytest.mark.parametrize("texs, codes", [
    ((r"F = -U'",), [["U003"]]),
    ((r"U = U(x)", r"F = -U'", r"k = U''"), [[], [], []]),
    ((r"U = U(x, t)", r"F = -U'"), [[], []]),
    ((r"U = U(2x)", r"F = -U'"), [[], ["U003"]]),
    ((r"U = U(t)", r"F = -U'"), [[], ["U003"]]),
    ((r"v = v(t)", r"v' = v", r"a = v'"), [[], [], []]),
    ((r"F = -U'\left(1 + \frac{x}{x}\right)",), [["U003"]]),
    ((r"U = U(x)", r"F = -U'\left(1 + \frac{x}{x}\right)"), [[], []]),
    ((r"U = U(x)", r"F = -U'(t)"), [[], ["U003"]]),
    ((r"F = (x U)''",), [["U003"]]),
    ((r"U = U(x)", r"F = (x U)''"), [[], []]),
    ((r"U = U(x)", r"F = (x v)''"), [[], ["U003"]]),
])
def test_a_prime_after_a_function_of_one_variable(texs, codes):
    """When the file used U before as U(x), or U(x, t), U' and U'' with no argument can be its derivatives by x. They
    can still be a value of U, as v' is a value of v. U' before a bracket that is not one symbol can also be U' times
    the bracket, and a prime after a bracket with U in it, as (x U)'', can be a derivative by x."""
    assert faults_in_order(*texs) == codes


@pytest.mark.parametrize("tex, codes", [
    (r"x = \mathrm{Re}\left[x\,e^{\mathrm{i}\omega t}\right]", []),
    (r"x = \mathrm{Re}\,x\,e^{\mathrm{i}\omega t} + v t", []),
    (r"x = \operatorname{Re}(v\,e^{\mathrm{i}\omega t})", ["U003"]),
    (r"v = \operatorname{Im}(v)", []),
    (r"x = \Re\, x", []),
    (r"\mathrm{Re} = 2", ["U002"]),
])
def test_the_real_and_the_imaginary_part(tex, codes):
    """\\mathrm{Re} and \\operatorname{Im} before a factor are the real and the imaginary part, with the dimension of
    the factor. \\mathrm{Re} with no factor after it is a symbol, as the Reynolds number."""
    assert faults(tex) == codes


@pytest.mark.parametrize("tex, codes", [
    (r"OB = v t", []),
    (r"OP = OB\cos\theta", []),
    (r"OB^2 = x^2 + h^2", []),
    (r"OB = t", ["U003"]),
    (r"FT = x", ["U003"]),
    (r"O = x", ["U002"]),
    (r"O B = x", ["U002", "U002"]),
    (r"OB_1 = x", ["U002", "U002"]),
])
def test_a_segment_between_two_points(tex, codes):
    """OB in a figure: two or three capital letters with no space, one of which has no entry, are a length. FT, with
    an entry for each letter, is still a product."""
    assert faults(tex) == codes


@pytest.mark.parametrize("tex, codes", [
    (r"\mathrm{d}m = \rho\,\mathrm{d}V", []),
    (r"m = \int \rho\, dV", []),
    (r"\mathrm{d}U = q\,\mathrm{d}V", ["U002"]),
    (r"\mathrm{d}m = \rho\,\mathrm{d}x", ["U003"]),
    (r"\frac{\mathrm{d}V}{\mathrm{d}x} = x^2", ["U003"]),
    (r"\frac{\partial V}{\partial x} = x^2", ["U003"]),
])
def test_dv_is_an_element_of_volume(tex, codes):
    """dV is an element of volume also when V is the electric potential: dm = \\rho\\,dV."""
    assert faults(tex) == codes



# ------------------------------------------------------------------ the appendix of the quantities
BACK = "content/Y1-counting/99-back/quantities.md"
APPENDIX_QUANTITIES = """
- {symbol: x, name: position, dim: L, unit: m, home: Y1}
- {symbol: v, name: speed, dim: L T^-1, unit: m/s, home: Y1}
- {symbol: m, name: mass, dim: M, unit: kg, home: Y1}
- {symbol: k, name: spring constant, dim: M T^-2, unit: N/m, home: Y1/01-small-numbers}
- {symbol: \\theta, name: angle; phase, dim: 1, unit: rad, home: Y1}
- {symbol: T, name: temperature, dim: Theta, unit: K, home: Y1}
"""


def test_the_cells_of_the_table():
    assert quantities.dim_tex(dims.parse_dim("M L^2 T^-2")) == r"\mathsf{L}^{2}\,\mathsf{M}\,\mathsf{T}^{-2}"
    assert quantities.dim_tex(dims.parse_dim("Theta")) == r"\mathsf{\Theta}"
    assert quantities.dim_tex(dims.parse_dim("L^1/2")) == r"\mathsf{L}^{1/2}"
    assert quantities.dim_tex(dims.ONE) == "1"
    assert quantities.unit_tex("m/s") == dims.parse_unit("m/s").tex
    assert quantities.unit_tex("1") == "1"
    table = {"speed": "tốc độ", "angle": "góc", "phase": "pha"}
    assert quantities.name_in("speed", None) == "speed"
    assert quantities.name_in("Speed", table) == "tốc độ"
    assert quantities.name_in("angle; phase", table) == "góc; pha"
    # a name with no word in the language stays English, in italics (the rule of the glossary)
    assert quantities.name_in("angle; mass", table) == "*angle; mass*"
    assert quantities.name_in("mass", table) == "*mass*"


def test_the_names_in_a_language(tmp_path):
    root = make(str(tmp_path), {
        "i18n/vi/glossary.yaml": "entries:\n  - {en: speed, vi: tốc độ, home: M1, source: GDPT 2018}\n"
                                 "  - {en: Mass, vi: khối lượng, home: M1, source: GDPT 2018}\n",
        "i18n/vi/quantities.yaml": "speed: tốc độ (của vật)\nangle: góc\nphase:\n"})
    # the names of the language come first, then the glossary; an empty name counts for nothing
    assert quantities.names(root, "vi") == {"speed": "tốc độ (của vật)", "mass": "khối lượng", "angle": "góc"}
    assert quantities.names(root, "fr") == {}


def test_the_entries_that_a_volume_uses(tmp_path):
    body = "The speed is $v = x / t$, and $m$ is a mass.\n\n$$\nv = 2 x\n$$ {#eq:v}\n"
    root = make(str(tmp_path), {"quantities.yaml": APPENDIX_QUANTITIES, SETS: page(body)})
    book = Book(root)
    v = book.volume("Y1")
    got = quantities.used(book, v, quantities.load(root))
    # the order of quantities.yaml; k has its home in the chapter, and T is not used
    assert [(ch.num, [e.symbol for e in es]) for ch, es in got] == [(1, ["x", "v", "m", "k"])]
    md = quantities.appendix(got, book.s, lambda ch: ch.title, None)
    assert md.startswith("### Chapter 1: Small numbers {.unnumbered}\n\n| Symbol | Name | SI unit | Dimension |\n")
    assert "| $v$ | speed | $" + dims.parse_unit("m/s").tex + r"$ | $\mathsf{L}\,\mathsf{T}^{-1}$ |" in md
    assert quantities.appendix([], book.s, lambda ch: ch.title, None) == ""


def test_a_quantities_block_in_the_back_matter(tmp_path):
    back = "---\ntitle: Quantities\n---\n\nThe quantities of the volume.\n\n::: quantities\n:::\n"
    root = make(str(tmp_path), {"quantities.yaml": APPENDIX_QUANTITIES, SETS: page("A speed $v$ and $x$."),
                                BACK: back})
    book = Book(root)
    md = book.markdown(book.volume("Y1"))[0]
    assert "| Symbol | Name | SI unit | Dimension |" in md and "| $v$ | speed |" in md
    assert "::: quantities" not in md and "{.quantities" not in md
    assert not [d for d in check(Book(root)) if d.code == "S004"]
    # the block is empty, has no title, and belongs in a file of 99-back/
    bad = {BACK: back.replace("::: quantities\n:::", "::: quantities (All)\nSome text.\n:::"),
           SETS: page("A speed $v$.\n\n::: quantities\n:::\n")}
    root = make(str(tmp_path / "bad"), {"quantities.yaml": APPENDIX_QUANTITIES, **bad})
    got = sorted((d.path, d.msg) for d in check(Book(root)) if d.code == "S004")
    assert got == [(SETS, "a quantities block belongs in a file of 99-back/"),
                   (BACK, "a quantities block has no title and no attributes: write ::: quantities"),
                   (BACK, "a quantities block is empty: phb fills it from quantities.yaml")]
    # without quantities.yaml the block gives nothing
    root = make(str(tmp_path / "none"), {SETS: page("A speed $v$."), BACK: back})
    book = Book(root)
    assert "| Symbol |" not in book.markdown(book.volume("Y1"))[0]


def test_a_quantities_block_with_a_function_of_a_variable(tmp_path):
    """The check and the book read x(t) and then x: dims.py keeps the variable t of x in the scope (#69), and the
    table keeps its entries apart from it. Before, the two shared the attribute used, and the table met a frozenset."""
    qs = APPENDIX_QUANTITIES + "- {symbol: t, name: time, dim: T, unit: s, home: Y1}\n"
    back = "---\ntitle: Quantities\n---\n\nThe quantities of the volume.\n\n::: quantities\n:::\n"
    body = "The position is $x(t)$ at the time $t$.\n\n$$\nv = \\frac{x}{t}\n$$ {#eq:v}\n"
    root = make(str(tmp_path), {"quantities.yaml": qs, SETS: page(body), BACK: back})
    # the check runs to the end; the base tree of conftest has its own faults (C002, R002), none of the units
    assert not [d for d in check(Book(root)) if d.code.startswith("U") or d.code == "S004"]
    book = Book(root)
    md = book.markdown(book.volume("Y1"))[0]
    assert "| $x$ | position |" in md and "| $v$ | speed |" in md and "| $t$ | time |" in md


def test_z0_has_the_table_of_its_quantities_in_english_and_vietnamese():
    book = Book(Z0)
    md = book.markdown(book.volume("Z0"))[0]
    assert "| Symbol | Name | SI unit | Dimension |" in md
    assert "| $n$ | an integer | $1$ | $1$ |" in md
    vi = Book(Z0, "vi")
    md = vi.markdown(vi.volume("Z0"))[0]
    assert "| Ký hiệu | Tên | Đơn vị SI | Thứ nguyên |" in md and "### Chương 1: " in md
    assert "| $n$ | một số nguyên | $1$ | $1$ |" in md


@pytest.mark.parametrize("tex, codes", [
    (r"x = r\left( \frac{T}{\tau} \right)^{2/3}", []),
    (r"x = r\left( \frac{T}{\tau} \right)^{2/3} t", ["U003"]),
    (r"x^{2/3} = r(t)^{2/3}", []),
    (r"x = r(t)", []),
])
def test_a_power_after_a_bracket_after_a_symbol(tex, codes):
    """r(T'/T)^{2/3} is r(T'/T) to the power 2/3, or r times (T'/T)^{2/3}: the power of a product takes only the
    bracket."""
    assert faults(tex) == codes


@pytest.mark.parametrize("tex, codes", [
    (r"T = 365.256\ \mathrm{d} \times 1.880\,81", []),
    (r"T = 2\ \mathrm{d}", []),
    (r"v = 2\ \mathrm{d}", ["U003"]),
    (r"x = \int v \, \mathrm{d}t", []),
])
def test_a_d_with_nothing_after_it_is_the_day(tex, codes):
    """365.256\\ \\mathrm{d} is a time in days; \\mathrm{d}t is still a differential."""
    assert faults(tex) == codes


@pytest.mark.parametrize("tex, codes", [
    (r"\mathbf{v} = v_1\mathbf{e}_1 + v_2\mathbf{e}'_2", []),
    (r"\mathbf{x} = x\,\boldsymbol{e}_r", []),
    (r"x = \mathbf{e}_1", ["U003"]),
])
def test_a_bold_e_is_a_unit_vector(tex, codes):
    """\\mathbf{e}_1 and \\mathbf{e}'_2 are unit vectors with no dimension, not the elementary charge."""
    assert faults(tex) == codes


@pytest.mark.parametrize("tex, codes", [
    (r"v_\perp = \omega r", []),
    (r"v_\perp = \omega", ["U003"]),
    (r"v_\parallel = v \cos\theta", []),
])
def test_a_perp_in_a_subscript_is_a_name(tex, codes):
    """v_\\perp is a speed with a subscript, not a sign of geometry: phb reads the formula."""
    assert faults(tex) == codes

