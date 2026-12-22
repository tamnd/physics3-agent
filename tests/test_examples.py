"""Tests of the check of the computed examples and the estimates (examples.py): a correct example, a wrong example,
a result that cannot be computed, and an estimate within and outside a factor of 3.

    uv run pytest tests/test_examples.py
"""

from __future__ import annotations

import pytest
from conftest import make
from test_quantities import CONSTANTS, QUANTITIES, SETS, page, qs

from phb import dims, examples, quantities
from phb.book import Book
from phb.check import check

DROP = """::: example ex:drop (A stone falls from a bridge)
A stone falls from rest through $h = \\qty{20}{m}$, with $g = \\qty{9.81}{m/s^2}$. It hits the water at
$$
v = \\sqrt{2 g h} = \\qty{%s}{m/s},
$$
that is $v = \\qty{%s}{km/h}$, after $t = v / g = \\qty{%s}{s}$. So $v \\approx \\qty{%s}{m/s}$.
:::
"""


def run(md: str) -> list[tuple[int, str]]:
    """(line, code) of the faults of the example and estimate blocks of `md`."""
    out = []
    for kind, fs in examples.blocks(quantities.formulas(md, 1)):
        scope = examples.Values(qs(), "Y1/02-other", {"Y1"})
        out += [(line, code) for line, code, _ in examples.check_block(fs, kind == "estimate", scope, lambda s: s)]
    return out


def msgs(md: str) -> list[str]:
    out = []
    for kind, fs in examples.blocks(quantities.formulas(md, 1)):
        scope = examples.Values(qs(), "Y1/02-other", {"Y1"})
        out += [m for _, _, m in examples.check_block(fs, kind == "estimate", scope, lambda s: s)]
    return out


# ------------------------------------------------------------------ examples

def test_a_correct_example():
    # v = 19.809... m/s = 71.31 km/h, t = v/g = 2.0193 s with v in full precision
    assert run(DROP % ("19.8", "71.3", "2.02", "20")) == []
    assert run(DROP % ("19.81", "71.31", "2.019", "19.8")) == []


@pytest.mark.parametrize("values, line", [
    (("19.7", "71.3", "2.02", "20"), 3),          # the result
    (("19.80", "71.3", "2.02", "20"), 3),         # the right number to too many digits
    (("19.8", "71.4", "2.02", "20"), 6),          # in another unit
    (("19.8", "71.3", "2.01", "20"), 6),          # a result from a result
    (("19.8", "71.3", "2.02", "19"), 6),          # the result again
])
def test_a_wrong_example(values, line):
    assert run(DROP % values) == [(line, "N002")]


def test_the_message_gives_the_computed_value():
    (m,) = msgs(DROP % ("19.7", "71.3", "2.02", "20"))
    assert "\\qty{19.7}{m/s}" in m and "19.809" in m and "±0.05" in m


def test_constants_and_inputs():
    md = ("::: example ex:orbit (The speed of the Earth)\nThe Sun has $M = \\qty{1.989e30}{kg}$ and the Earth is at "
          "$r = \\qty{1.496e11}{m}$, so\n$$ v = \\sqrt{\\frac{G M}{r}} = \\qty{2.98e4}{m/s}. $$\n"
          "With $c = \\const{c}$, light takes $t = r / c = \\qty{499}{s}$, or $t = \\qty{8.32}{min}$.\n:::\n")
    assert run(md) == []
    assert run(md.replace("2.98e4", "2.97e4").replace("{499}", "{498}")) == [(3, "N002"), (4, "N002")]
    # a constant as an input after its use
    md = "::: example ex:flash (A flash)\nLight crosses $x = \\qty{3.0e8}{m}$ in $t = x / v = \\qty{1.0}{s}$%s.\n:::\n"
    assert run(md % ", with $v = \\const{c}$") == []
    assert run(md % "") == [(2, "N001")]


def test_a_new_input_holds_from_where_it_is():
    md = DROP % ("19.8", "71.3", "2.02", "20") + (
        "\n::: example ex:higher (A higher bridge)\nA stone hits the water at "
        "$v = \\sqrt{2 g h} = \\qty{19.8}{m/s}$.\n:::\n")
    # the second block does not see the h of the first
    assert run(md) == [(10, "N001")]
    md = md.replace("A stone hits the water at", "From $h = \\qty{40}{m}$ a stone hits at").replace(
        "\\qty{19.8}{m/s}$.\n", "\\qty{28.0}{m/s}$.\n")
    assert run(md) == []        # g with no input is the constant g


def test_a_second_value_holds_from_where_it_is():
    """A block that gives a symbol a second value: the later results use the value in force there, the last one
    given before them. A printed value with = in the unit of the last value, after a result of the symbol, is a new
    value when it is not that result, as B of another string in M2/10 03-dsp-stiff-string. phb says so with the
    warning N004, and a writer marks a true new value with an allow."""
    # an input given again
    md = ("::: example ex:two (Two bridges)\nFrom $h = \\qty{20}{m}$ a stone hits the water at "
          "$v = \\sqrt{2 g h} = \\qty{19.8}{m/s}$. From $h = \\qty{40}{m}$ it hits at "
          "$v = \\sqrt{2 g h} = \\qty{%s}{m/s}$.\n:::\n")
    assert run(md % "28.0") == []
    assert run(md % "19.8") == [(2, "N002")]
    # a result given a new value: the later result uses it, not the computed one
    md = ("::: example ex:fast (A faster stone)\nFrom $h = \\qty{20}{m}$ a stone hits the water at "
          "$v = \\sqrt{2 g h} = \\qty{19.8}{m/s}$. A stone thrown down hits at $v = \\qty{25.0}{m/s}$, "
          "after $t = v / g = \\qty{%s}{s}$ of a fall from rest at that speed.\n:::\n")
    assert run(md % "2.55") == [(2, "N004")]
    assert run(md % "2.02") == [(2, "N004"), (2, "N002")]
    # a value with no unit, as B of a string
    md = ("::: example ex:b (Two strings)\nWith $v = \\qty{2.0}{m/s}$ and $t = \\qty{3.0}{s}$, "
          "$x = v t = \\qty{6.0}{m}$, and $\\theta = x / h = 0.30$ with $h = \\qty{20}{m}$. "
          "Another string has $\\theta = 0.50$, so $x = \\theta h = \\qty{%s}{m}$.\n:::\n")
    assert run(md % "10.0") == [(2, "N004")]
    assert run(md % "6.0") == [(2, "N004"), (2, "N002")]
    # the same number again, with = or \\approx, is the result again and is checked
    assert run(DROP.replace("So $v \\approx", "So $v =") % ("19.8", "71.3", "2.02", "19.81")) == []
    assert run(DROP % ("19.8", "71.3", "2.02", "25")) == [(6, "N002")]
    # with =, in another unit than the last value of v (km/h), it is still the result again
    assert run(DROP.replace("So $v \\approx", "So $v =") % ("19.8", "71.3", "2.02", "25.0")) == [(6, "N002")]


ROUNDED = ("::: example ex:far (How far)\nFrom $h = \\qty{20}{m}$ a stone hits the water at "
           "$v = \\sqrt{2 g h} = \\qty{19.8}{m/s}$. At that speed for $t = \\qty{7.00}{s}$ it goes "
           "$x = v t = %s = \\qty{%s}{%s}$.\n:::\n")


@pytest.mark.parametrize("side, value, unit, codes", [
    ("19.8 \\times 7.00", "138.7", "m", ["N005"]),        # v is 19.809: the formula gives 138.66, the page 138.6
    ("19.8 \\times 7.00", "138.6", "m", ["N002"]),        # the page, not the formula
    ("19.8 \\times 7.00", "139", "m", []),                # both at the printed precision
    ("19.81 \\times 7.00", "138.7", "m", []),             # more digits on the page
    ("\\qty{19.8}{m/s} \\times \\qty{7.00}{s}", "138.7", "m", ["N005"]),
    ("19.8 \\times 7.00", "0.1387", "km", ["N005"]),      # bare numbers in metres, the result in km
    ("v \\times 7.00", "138.7", "m", []),                 # a symbol: not the numbers of the page
    ("20 \\times 7", "138.7", "m", ["N005"]),
])
def test_a_result_that_the_numbers_of_the_page_do_not_give(side, value, unit, codes):
    """N005 (a warning): a printed result that is the computed one, from the values in full precision, but that the
    numbers of the page in the same relation do not give: the step before printed v rounded to 19.8, and the
    result used 19.809. A reader who does the arithmetic gets another number."""
    assert [c for _, c in run(ROUNDED % (side, value, unit))] == codes
    # after \\approx the numbers are rough on purpose: M2/10 04-dsp-water, g T / (2 \\pi) \\approx 10 \\times 10 / 6
    rough = (ROUNDED % (side, value, unit)).replace(f"= {side} =", f"\\approx {side} \\approx")
    assert [c for _, c in run(rough)] == [c for c in codes if c != "N005"]


def test_the_numbers_of_the_page_in_the_message(tmp_path, monkeypatch):
    """The message gives the side of the page and its value, and N005 is a warning in the check of a volume."""
    (m,) = msgs(ROUNDED % ("19.8 \\times 7.00", "138.7", "m"))
    assert m == "the printed result \\qty{138.7}{m} is the computed one, but the numbers of the page, " \
                "19.8 \\times 7.00, give 138.6 \\mathrm{m}"
    monkeypatch.setenv("PHB_NO_CHECK_CACHE", "1")
    root = make(str(tmp_path), {"quantities.yaml": QUANTITIES, "constants.yaml": CONSTANTS,
                                SETS: page(ROUNDED % ("19.8 \\times 7.00", "138.7", "m"))})
    assert [(d.code, d.level) for d in check(Book(root)) if d.code[0] == "N"] == [("N005", "warning")]


def steps(md: str, every: bool = True) -> list[tuple[int, str]]:
    """(line, message) of N005 outside the example and estimate blocks of `md` (page_steps)."""
    scope = examples.Values(qs(), "Y1/02-other", {"Y1"})
    return examples.page_steps(quantities.formulas(md, 1), scope, lambda s: s, every, md.split("\n"))


@pytest.mark.parametrize("tex, hit", [
    ("$6653 - 6378 = \\qty{274}{km}$", True),           # M1 12 solutions: the numbers give 275 km
    ("$6653 - 6378 = \\qty{275}{km}$", False),
    ("$\\qty{6653}{km} - \\qty{6378}{km} = \\qty{274}{km}$", True),
    ("$17.68 \\times 3.60 = 63.7$", True),               # M1 13 solutions: 63.65, so 63.6
    ("$4 \\times 0.174 = 0.69$", True),                  # E1 02 solutions: 0.696, so 0.70
    ("$4 \\times 0.174 = 0.70$", False),
    ("$x = 17.68 \\times 3.60 = \\qty{63.6}{m}$", False),
    ("$1.2 \\times 3.0 = \\qty{3.6}{mm}$", False),      # bare numbers in the unit of the result
    ("$1.2 \\times 10^{-3} \\times 3.0 = \\qty{3.6}{mm}$", False),   # or times a power of ten
    ("$\\qty{7200}{s} = \\qty{2.0}{h}$", False),         # a conversion
    ("$\\qty{2.372e6}{s} = \\qty{27.45}{d}$", False),
    ("$\\qty{2.0}{m} \\times \\qty{3.0}{m} = \\qty{6.0}{s}$", False),   # another dimension: U003
    ("$12 \\times 25 = 300$", False),                    # the zeros of an integer are places
    ("$12 \\times 26 = 300$", False),
    ("$12 \\times 30 = 300$", True),
    ("$\\qty{5}{mm}/\\qty{60}{mm} = 8.3$ % of it", False),   # a percent
    ("$0.01183/7.15455 = 0.17$ percent", False),
    ("$(5.19/25)^2 = 4\\%$", False),
    ("$3 \\times 8.3 \\approx 25$", False),               # 24.9 at the printed precision
    ("$3 \\times 8.3 \\approx 26$", True),
    ("$g T \\approx 10 \\times 10 \\approx 99$", False),  # after \\approx the numbers are rough on purpose
    ("$v = 2 g h = 7$", False),                           # symbols
])
def test_a_relation_of_the_solutions_with_only_numbers(tex, hit):
    """N005 in the solutions and the labs (agent issue #66): a side with only numbers and the printed value after it.
    The cases of the issue are lines of handbook main at 71b4a08."""
    assert bool(steps(f"Then {tex}.\n")) == hit


def test_the_numbers_of_the_solutions_in_the_message_and_the_places(tmp_path, monkeypatch):
    md = "::: solution exr:a\nIt is $6653 - 6378 = \\qty{274}{km}$ above the ground.\n:::\n"
    assert steps(md) == [(2, "the numbers of the page, 6653 - 6378, give 275 \\mathrm{km}, not the printed "
                             "\\qty{274}{km}")]
    example = "::: example ex:a (A)\nIt is $6653 - 6378 = \\qty{274}{km}$ up.\n:::\n"
    assert steps(example) == []                       # an example block has its own check
    lab = "::: lab lab:a (A lab) {kind=home kit=phone adult=false}\nIt is $6653 - 6378 = \\qty{274}{km}$.\n:::\n"
    assert steps(md, every=False) == [] and [x for x, _ in steps(lab, every=False)] == [2]
    assert examples.page_file("content/Y1-counting/01-small-numbers/solutions.md")
    assert examples.page_file("content/E1-electricity-and-magnetism/11-inductance-ac/07-lac-transformer-lab.md")
    assert not examples.page_file(SETS)
    monkeypatch.setenv("PHB_NO_CHECK_CACHE", "1")
    root = make(str(tmp_path), {"quantities.yaml": QUANTITIES, "constants.yaml": CONSTANTS,
                                SETS: page("It is $6653 - 6378 = \\qty{274}{km}$ up.\n\n" + lab)})
    assert [(d.code, d.line, d.level) for d in check(Book(root)) if d.code[0] == "N"] == [("N005", 8, "warning")]


def test_a_new_value_is_a_warning_with_both_values():
    """N004 shows a wrong restatement of a result, which phb takes as a new value: v = 18.9 m/s after the computed
    19.8 m/s. The message gives the new value and the last one."""
    md = ("::: example ex:again (Again)\nFrom $h = \\qty{20}{m}$ a stone hits the water at "
          "$v = \\sqrt{2 g h} = \\qty{19.8}{m/s}$, so it hits at $v = \\qty{%s}{m/s}$.\n:::\n")
    assert run(md % "19.81") == []
    assert run(md % "18.9") == [(2, "N004")]
    (m,) = msgs(md % "18.9")
    assert m.startswith("v gets a new value here: \\qty{18.9}{m/s} after 19.8") and "m/s" in m


def test_a_value_given_again_in_a_later_block():
    """Each block has its own values: a later block that gives v again uses its own value, and a later block that
    does not give v has none."""
    first = DROP % ("19.8", "71.3", "2.02", "20")
    md = first + ("\n::: example ex:faster (A faster stone)\nA stone hits the water at $v = \\qty{25.0}{m/s}$, after "
                  "$t = v / g = \\qty{%s}{s}$.\n:::\n")
    assert run(md % "2.55") == []
    assert run(md % "2.02") == [(10, "N002")]
    md = first + "\n::: example ex:time (The time)\nThe stone falls for $t = v / g = \\qty{2.02}{s}$.\n:::\n"
    assert run(md) == [(10, "N001")]


def test_a_symbol_whose_entry_names_a_constant_is_the_constant(tmp_path):
    """e has the entry "elementary charge" in Y1, as in E1: with no input in the block it is the constant e. Where its
    entry is another quantity (the coefficient of restitution of Y2), it has no value."""
    entries = QUANTITIES + "- {symbol: e, name: elementary charge, dim: T I, unit: C, home: Y1}\n" \
        "- {symbol: e, name: coefficient of restitution, dim: 1, unit: 1, home: Y2}\n"
    q = quantities.load(make(str(tmp_path), {"quantities.yaml": entries, "constants.yaml": CONSTANTS}))
    md = ("::: example ex:push (A push)\nA field of $\\qty{2.0e3}{V/m}$ pushes an electron with "
          "$F = e \\times \\qty{2.0e3}{V/m} = \\qty{%s}{N}$.\n:::\n")

    def run_at(text: str, place: str, volumes: set[str]) -> list[str]:
        out = []
        for _, fs in examples.blocks(quantities.formulas(text, 1)):
            scope = examples.Values(q, place, volumes)
            out += [code for _, code, _ in examples.check_block(fs, False, scope, lambda s: s)]
        return out

    assert run_at(md % "3.2e-16", "Y1/02-other", {"Y1"}) == []
    assert run_at(md % "3.0e-16", "Y1/02-other", {"Y1"}) == ["N002"]
    assert run_at(md % "3.2e-16", "Y2/01-bounce", {"Y2"}) == ["N001"]


def test_a_bold_left_side_is_not_its_plain_letter():
    """\\mathbf{v} = v\\hat{\\mathbf{y}} gives the vector, not a formula for the speed v: v stays the input of the
    block, as \\ell of a span in E1/07 03-mag-force-on-wire."""
    md = ("::: example ex:walk (A walk)\nA girl walks at $v = \\qty{1.5}{m/s}$ to the north, so "
          "$\\mathbf{v} = v\\hat{\\mathbf{y}}$. In $t = \\qty{20}{s}$ she goes $x = v t = \\qty{%s}{m}$.\n:::\n")
    assert run(md % "30") == []
    assert run(md % "31") == [(2, "N002")]
    # a plain left side with a formula is still a result, and the bold symbol takes the value of its letter
    assert run(md.replace("$\\mathbf{v} = v\\hat{\\mathbf{y}}$", "$v = x/t$") % "30") == [(2, "N001")]
    assert run(md.replace("v t =", "|\\mathbf{v}| t =") % "30") == []


def test_a_symbol_at_a_quantity_is_its_value_there():
    """v(\\qty{20}{s}) is the value of v at 20 s, not v times 20 s, as v_g of a period in M2/10 05-dsp-swell-wake."""
    md = ("::: example ex:swell (Swell)\nThe period is $T = \\qty{20}{s}$. "
          "As an estimate, $v \\approx \\qty{16}{m/s}$. "
          "Then $v(\\qty{20}{s}) = \\frac{gT}{4\\pi} = \\qty{%s}{m/s}$.\n:::\n")
    assert run(md % "15.61") == []
    assert run(md % "16.61") == [(2, "N002")]


def test_g_with_no_input_is_the_constant_g():
    md = "::: example ex:fall (A fall)\nA ball falls for $t = \\qty{2.0}{s}$, so $v = g t = \\qty{%s}{m/s}$.\n:::\n"
    assert run(md % "19.6") == []
    assert run(md % "20.6") == [(2, "N002")]
    # an input of g in the block comes first: the Moon
    moon = md.replace("A ball falls", "With $g = \\qty{1.62}{m/s^2}$, a ball falls")
    assert run(moon % "3.24") == []
    assert run(moon % "19.6") == [(2, "N002")]


def test_a_product_of_brackets_and_a_quotient_of_values():
    """(\\qty{3.0e-3}{kg})(\\const[3]{g})(0.204) is a product, and \\qty{1.00e-7}{C} over \\const[full]{e} is a
    number of charges."""
    md = ("::: example ex:push (A push)\nThe push is $F = m g\\tan\\theta = "
          "(\\qty{3.0e-3}{kg})(\\const[3]{g})(0.204) = \\qty{%s}{N}$.\n:::\n")
    assert run(md % "6.0e-3") == []
    assert run(md % "7.0e-3") == [(2, "N002")]
    md = ("::: example ex:count (A count)\nA balloon has $q = -\\qty{100}{nC}$, so\n$$\nN = \\frac{|q|}{e} = "
          "\\frac{\\qty{1.00e-7}{C}}{\\const[full]{e}} = %s.\n$$\n:::\n")
    assert run(md % "6.24 \\times 10^{11}") == []
    assert run(md % "\\qty{6.24e11}{}") == []
    assert run(md % "6.42 \\times 10^{11}") == [(3, "N002")]   # the line of the $$


def test_a_perp_in_a_subscript_and_a_time_in_days():
    """v_\\perp is a symbol, and 365.256\\ \\mathrm{d} is a time in days."""
    md = ("::: example ex:perp (A part across)\nWith $\\omega = \\qty{20}{rad/s}$ and $r = \\qty{0.20}{m}$, "
          "the part across is $v_\\perp = \\omega r = \\qty{%s}{m/s}$.\n:::\n")
    assert run(md % "4.0") == []
    assert run(md % "5.0") == [(2, "N002")]
    md = ("::: example ex:mars (Mars)\nSo $T = 365.256\\ \\mathrm{d} \\times 1.880\\,81 = "
          "\\qty{%s}{d}$.\n:::\n")
    assert run(md % "686.98") == []
    assert run(md % "668.98") == [(2, "N002")]


def test_a_mass_parameter_is_an_input_of_the_mass():
    """$GM = \\qty{3.986e14}{m^3/s^2}$ gives M the value GM/G, so GM in a later formula is the value of the block."""
    md = ("::: example ex:orbit (An orbit)\nTake $GM = \\qty{3.986e14}{m^3/s^2}$ and $r = \\qty{7000}{km}$. Then "
          "$v = \\sqrt{GM/r} = \\qty{%s}{m/s}$.\n:::\n")
    assert run(md % "7.55e3") == []
    assert run(md % "7.65e3") == [(2, "N002")]


def test_an_input_after_the_result():
    md = ("::: example ex:late (A stone)\nIt hits the water at $v = \\sqrt{2 g h} = \\qty{19.8}{m/s}$, with "
          "$h = \\qty{20}{m}$ and $g = \\qty{9.81}{m/s^2}$.\n:::\n")
    assert run(md) == []
    assert run(md.replace("{19.8}", "{19.6}")) == [(2, "N002")]
    # a value before the input is the old one: h is 20 m for the first result and 40 m for the second
    md = ("::: example ex:two (Two bridges)\nWith $g = \\qty{9.81}{m/s^2}$ and $h = \\qty{20}{m}$, "
          "$v = \\sqrt{2 g h} = \\qty{19.8}{m/s}$.\nFrom $h = \\qty{40}{m}$, $v = \\sqrt{2 g h} = "
          "\\qty{%s}{m/s}$.\n:::\n")
    assert run(md % "28.0") == []
    assert run(md % "19.8") == [(3, "N002")]


def test_a_change_as_an_input():
    md = ("::: example ex:speed (A mean speed)\nIn $\\Delta t = \\qty{2.5}{s}$ the car goes "
          "$\\Delta x = \\qty{50}{m}$, so $v = \\Delta x / \\Delta t = \\qty{%s}{m/s}$.\n:::\n")
    assert run(md % "20.0") == []
    assert run(md % "21.0") == [(2, "N002")]
    md = md.replace("$\\Delta t = \\qty{2.5}{s}$", "a while") % "20.0"
    assert run(md) == [(2, "N001")]
    assert "\\Delta t has no value in the block" in msgs(md)[0]


def test_a_symbol_with_a_dot_is_an_input_of_its_own():
    """\\dot m = \\qty{20}{kg/s} gives the value of \\dot m, not of m, before and after its use."""
    md = ("::: example ex:jet (A jet)\nA jet brings $\\dot{m} = \\qty{2.0}{kg/s}$ at $v = \\qty{10}{m/s}$, so "
          "$F = \\dot{m} v = \\qty{%s}{N}$.\n:::\n")
    assert run(md % "20") == []
    assert run(md % "21") == [(2, "N002")]
    md = ("::: example ex:jet (A jet)\nThe jet pushes with $F = \\dot{m} v = \\qty{%s}{N}$, with "
          "$\\dot{m} = \\qty{2.0}{kg/s}$ and $v = \\qty{10}{m/s}$. A second jet has $\\bar{v} = \\qty{5.0}{m/s}$ "
          "and $F = \\dot{m} \\bar{v} = \\qty{10}{N}$.\n:::\n")
    assert run(md % "20") == []
    assert run(md % "19") == [(2, "N002")]
    # the mass is not the mass rate
    md = "::: example ex:jet (A jet)\nWith $m = \\qty{2.0}{kg}$, $F = \\dot{m} v = \\qty{20}{N}$.\n:::\n"
    assert msgs(md) == ["the result \\qty{20}{N} cannot be computed: v has no value in the block"]


def test_a_vector_in_components_is_not_computed():
    """phb reads the unit of a vector in components, and does not compute with vectors: a result that uses one is not
    checked and gives no N001. The results with numbers stay checked."""
    md = ("::: example ex:walk (A walk)\nShe walks $\\Delta\\mathbf{r} = \\qty{(3.0, 4.0)}{m}$ in "
          "$\\Delta t = \\qty{2.0}{s}$, so $\\mathbf{v} = \\Delta\\mathbf{r} / \\Delta t = \\qty{(1.5, 2.0)}{m/s}$ "
          "and $v = \\lvert\\mathbf{v}\\rvert = \\qty{2.5}{m/s}$. Her momentum is $\\mathbf{p} = m\\mathbf{v} = "
          "(\\qty{90}{kg m/s}, \\qty{120}{kg m/s})$ with $m = \\qty{60}{kg}$, and $\\mathbf{x} = (3.0, 4.0)\\ "
          "\\mathrm{m}$. In numbers $v = \\sqrt{1.5^2 + 2.0^2}\\ \\mathrm{m/s} = \\qty{%s}{m/s}$.\n:::\n")
    assert run(md % "2.5") == []
    assert run(md % "2.6") == [(2, "N002")]


def test_a_constant_with_its_digits_is_an_input():
    """\\const[4]{c} gives the value of the constant: the option sets the digits that it prints."""
    md = ("::: example ex:flash (A flash)\nWith $v = \\const[4]{c}$, light crosses $x = \\qty{3.0e8}{m}$ in "
          "$t = x / v = \\qty{%s}{s}$.\n:::\n")
    assert run(md % "1.0") == []
    assert run(md % "1.1") == [(2, "N002")]


def test_a_result_that_cannot_be_computed():
    md = "::: example ex:push (A push)\nThe force is $F = m a = \\qty{6}{N}$.\n:::\n"
    assert run(md) == [(2, "N001")]
    (m,) = msgs(md)
    assert "m, a have no value in the block" in m
    assert run(md.replace("The force", "With $m = \\qty{2}{kg}$ and $a = \\qty{3}{m/s^2}$, the force")) == []


def test_a_condition_and_an_equation_for_an_unknown_are_left():
    md = ("::: example ex:still (A box at rest)\nThe box is at rest, so $F_N - m g = 0$, and the roots are "
          "$\\tan\\theta = 2.941$ and $\\tan\\theta = %s$.\n:::\n")
    assert run(md % "0.8816") == []
    # with a \qty the relation is a result to check
    assert run(md % "\\qty{0.8816}{}") == [(2, "N001")]
    # a condition is left also when phb can compute it: its symbols are the unknowns, not their values so far
    md = "::: example ex:net (Two forces)\nWith $F = \\qty{3}{N}$, $F - F = %s$.\n:::\n"
    assert run(md % "0") == []
    assert run(md % "1") == []
    # M1/06-work-and-energy/05-energy-diagrams: s = x/b was +1 before, and the turning points solve s^3 - 3s = 0
    md = ("::: example ex:cubic (A cubic potential)\nWith $b = \\qty{1.0}{m}$ and $x = \\qty{1.0}{m}$, "
          "$s = x/b$. For $E = 0$ the turning points solve $s^3 - 3s = 0$: $x = 0$ and "
          "$x = \\sqrt3\\,b = \\qty{%s}{m}$.\n:::\n")
    assert run(md % "1.7") == []
    assert run(md % "1.9") == [(2, "N002")]


def test_a_number_with_groups_of_digits():
    md = ("::: example ex:mars (Mars)\nWith $a = \\qty{1.523\\,69}{m}$, $r = a^{3/2} / \\qty{1}{m^{3/2}} = %s$ "
          "and $1.523\\,69^{3/2} = %s$.\n:::\n")
    assert run(md % ("1.880\\,81", "1.880\\,81")) == []
    assert run(md % ("1.880\\,91", "1.880\\,81")) == [(2, "N002")]
    assert [t.text for t in dims.tokens("384\\,400 + 6.674\\,30 + 12\\,345.5 + 2\\,x + 1.5\\,23")] == [
        "384400", "+", "6.67430", "+", "12345.5", "+", "2", "x", "+", "1.5", "23"]


def test_a_value_in_a_unit_of_another_dimension_is_left_to_the_units_check():
    assert run(DROP.replace("{m/s},", "{m},") % ("19.8", "71.3", "2.02", "20")) == []


def test_numbers_and_their_precision():
    p = examples.printed("\\qty{300}{m}")
    assert p is not None and p.tolerance() == 50
    assert examples.printed("3.00e2").tolerance() == pytest.approx(0.5)
    assert examples.printed("\\qty{9.81(2)}{m/s^2}").tolerance() == pytest.approx(0.02)
    assert examples.printed("6.0\\times 10^{23}").number.value == 6.0e23
    assert examples.printed("\\qty{10^4}{N/C}").tolerance() == 5000     # a bare power of ten has one digit
    assert examples.printed("\\sqrt{2}") is None
    # a pure number: the number of moles in 18 g of water
    md = ("::: example ex:moles (Moles)\nWith $m = \\qty{18}{g}$ and $M = \\qty{0.018}{kg}$, $N = m / M = 1.0$, "
          "not $N = m / M = 1.2$.\n:::\n")
    assert run(md) == [(2, "N002")]


# ------------------------------------------------------------------ estimates

ESTIMATE = """::: estimate est:run (The energy of a runner)
A runner has $m = \\qty{70}{kg}$ and runs at $v = \\qty{3}{m/s}$, so
$$ E = \\tfrac12 m v^2 \\sim \\qty{%s}{J}. $$
:::
"""


@pytest.mark.parametrize("value, ok", [("300", True), ("1e2", False), ("110", True), ("900", True), ("1000", False)])
def test_an_estimate_within_a_factor_of_3(value, ok):
    # E = 315 J: 105 J to 945 J pass
    assert run(ESTIMATE % value) == ([] if ok else [(3, "N003")])


def test_sim_in_an_example_is_a_factor_of_3():
    md = (ESTIMATE % "1000").replace("estimate est:", "example ex:")
    assert run(md) == [(3, "N002")]
    assert run((ESTIMATE % "500").replace("estimate est:", "example ex:")) == []


# ------------------------------------------------------------------ the check of a handbook

def test_the_check_of_a_handbook(tmp_path):
    wrong = DROP % ("19.7", "71.3", "2.02", "20")
    allowed = wrong.replace("ex:drop", "ex:drop-3").replace(
        "water at\n$$", "water at\n<!-- phb:allow N002 a value rounded by the source -->\n$$")
    body = DROP % ("19.8", "71.3", "2.02", "20") + "\n" + wrong.replace("ex:drop", "ex:drop-2") + "\n" + allowed
    root = make(str(tmp_path), {"quantities.yaml": QUANTITIES, "constants.yaml": CONSTANTS, SETS: page(body)})
    got = [(d.code, d.path, d.line) for d in check(Book(root)) if d.code[0] in "NU"]
    assert got == [("N002", SETS, 15)]
    # no quantities.yaml: no check
    root = make(str(tmp_path / "b"), {"constants.yaml": CONSTANTS, SETS: page(body)})
    assert not [d for d in check(Book(root)) if d.code[0] == "N"]
