"""Tests of the problems and of the alt text of the figures (docs/content-format.md of the handbook, section 5):
the level, the kind, lean= and sim= of a problem (S004, E006), its answer, solution and hint (E002, E005), the
printed name "Problem", and the alt text of a figure from the block or from its program (F006).
"""

from __future__ import annotations

import os
import textwrap

import pytest
from test_blocks import SIM, md_of

from phb import figs, md
from phb.book import Book
from phb.check import check
from phb.content import source_hash

EXR = "content/Y1-counting/01-small-numbers/exercises.md"
SOL = "content/Y1-counting/01-small-numbers/solutions.md"
INDEX = "content/Y1-counting/01-small-numbers/index.md"


def problems(body: str) -> str:
    return "---\ntitle: Problems\n---\n\n" + textwrap.dedent(body).strip() + "\n"


def solutions(body: str) -> str:
    return "---\ntitle: Solutions\n---\n\n::: answer chk:count\nThree.\n:::\n\n" + textwrap.dedent(body).strip() + "\n"


ONE = """
    ::: exercise exr:one {level=1 kind=computation}
    Count to one.
    :::

    ::: exercise exr:three {level=3 kind=estimation}
    Count to three.
    :::
"""


def test_a_problem_with_its_answer_solution_and_hint_is_clean(handbook):
    sol = """
        ::: answer exr:one
        One.
        :::

        ::: solution exr:one
        Say one.
        :::

        ::: answer exr:three
        Three.
        :::

        ::: hint exr:three
        Use your fingers.
        :::
    """
    root = handbook({EXR: problems(ONE), SOL: solutions(sol)})
    assert [d for d in check(Book(root)) if d.level in ("fault", "warning")] == []


BLOCKS = {"answer exr:one": "One.", "solution exr:one": "Say one.", "answer exr:three": "Three.",
          "hint exr:three": "Use your fingers."}


def e005(handbook, drop: str) -> list:
    sol = "\n\n".join(f"::: {k}\n{v}\n:::" for k, v in BLOCKS.items() if k != drop)
    root = handbook({EXR: problems(ONE), SOL: solutions(sol)})
    return [d for d in check(Book(root)) if d.code == "E005"]


@pytest.mark.parametrize("drop,line,word", [
    ("solution exr:one", 5, "has no solution"),
    ("hint exr:three", 9, "has no hint"),
])
def test_e005_the_solution_and_the_hint(handbook, drop, line, word):
    got = e005(handbook, drop)
    assert [(d.path, d.line, d.level) for d in got] == [(EXR, line, "fault")] and word in got[0].msg


@pytest.mark.parametrize("fault", [False, True])
def test_e005_the_answer_is_a_warning_until_v0_2_0(handbook, monkeypatch, fault):
    """A problem with no answer is a warning while the writers add the answers; the commit of phb v0.2.0 sets
    md.ANSWER_IS_FAULT and makes it a fault."""
    monkeypatch.setenv("PHB_NO_CHECK_CACHE", "1")
    monkeypatch.setattr(md, "ANSWER_IS_FAULT", fault)
    got = e005(handbook, "answer exr:one")
    assert [(d.path, d.line, d.level) for d in got] == [(EXR, 5, "fault" if fault else "warning")]
    assert got[0].msg == "the problem exr:one (level 1) has no answer in solutions.md"


def test_e005_a_level_3_problem_with_a_solution_and_no_hint(handbook):
    sol = "::: answer exr:one\nOne.\n:::\n\n::: solution exr:one\nOne.\n:::\n\n::: answer exr:three\nThree.\n:::\n\n" \
          "::: solution exr:three\nThree.\n:::"
    got = [d for d in check(Book(handbook({EXR: problems(ONE), SOL: solutions(sol)}))) if d.code == "E005"]
    assert [(d.line, d.msg) for d in got] == [
        (9, "the problem exr:three (level 3) has no hint in solutions.md")]


def test_e002_two_answers(handbook):
    sol = "::: answer exr:one\nOne.\n:::\n\n::: answer exr:one\nOne again.\n:::\n\n::: solution exr:one\nOne.\n:::" \
          "\n\n::: answer exr:three\nThree.\n:::\n\n::: hint exr:three\nThree.\n:::"
    got = [(d.code, d.path) for d in check(Book(handbook({EXR: problems(ONE), SOL: solutions(sol)})))
           if d.code == "E002"]
    assert got == [("E002", SOL)]


def test_an_answer_names_a_check_or_a_problem(handbook):
    root = handbook({SOL: solutions("::: answer thm:three\nThree.\n:::")})
    got = [d for d in check(Book(root)) if d.code == "R001"]
    assert len(got) == 1 and "chk:... or exr:..." in got[0].msg
    root = handbook({SOL: solutions("::: answer exr:nothing\nThree.\n:::")})
    assert [d.code for d in check(Book(root)) if d.code == "R002"] == ["R002"]


def test_the_answer_of_a_problem_goes_to_the_appendix(handbook):
    md = md_of(handbook())
    assert "[]{#ans-exr-million}[[Answer to Problem 1.2](#exr-million){.pageref} ★★★.]" in md
    assert "#ans-exr-million" not in md[md.index("## Answers {#answers-1"):md.index("# Solutions {#solutions}")]
    vi = md_of(handbook(), "vi")
    assert "[Bài tập 1.1 ★.]" in vi and "[[Đáp án Bài tập 1.2](#exr-million){.pageref} ★★★.]" in vi


def test_e006_the_simulation_of_a_problem(handbook):
    body = ONE.replace("{level=1 kind=computation}", "{level=1 kind=computation sim=fall}")
    sol = "::: answer exr:one\nOne.\n:::\n\n::: solution exr:one\nOne.\n:::\n\n::: answer exr:three\nThree.\n:::\n\n" \
          "::: hint exr:three\nThree.\n:::"
    root = handbook({EXR: problems(body), SOL: solutions(sol)})
    got = [d for d in check(Book(root)) if d.code == "E006"]
    assert [(d.path, d.line) for d in got] == [(EXR, 5)]
    assert "sims/Y1/fall/ does not exist" in got[0].msg
    root = handbook({EXR: problems(body), SOL: solutions(sol), **SIM})
    assert [d for d in check(Book(root)) if d.code == "E006"] == []


# ------------------------------------------------------------------ the alt text of a figure
def figure(alt: str = "") -> str:
    a = f' alt="{alt}"' if alt else ""
    return (f"---\ntitle: Small numbers\n---\n\n::: figure fig:dots {{fig=y1-dots width=0.5{a}}}\n"
            "Three dots in a row.\n:::\n\nIn this chapter you count the dots of @fig:dots. At the end you can:\n\n"
            "- count to three.\n")


PROGRAM = '''
from phb.figlib import figure

ALT = {alt!r}


@figure("y1-dots", size=(3, 1), alt=ALT)
def dots(c):
    for x in (0, 1, 2):
        c.point((x, 0))
'''


def picture(root: str, alt: str) -> None:
    """y1-dots as a program of figlib with this alt text, and its picture stamped as `phb figs` stamps it, with the
    alt text in the record."""
    with open(os.path.join(root, "figs", "Y1", "y1-dots.py"), "w", encoding="utf-8") as f:
        f.write(PROGRAM.format(alt=alt))
    p = next(x for x in figs.programs(root) if x.name == "y1-dots")
    svg = '<svg xmlns="http://www.w3.org/2000/svg" width="1pt" height="1pt"></svg>'
    with open(os.path.join(p.folder, p.name + ".svg"), "w", encoding="utf-8") as f:
        f.write(figs.stamp_svg(svg, figs.record(root, p, {}, alt)))


def test_f006_a_figure_with_no_alt_text(handbook):
    root = handbook({INDEX: figure()})
    got = [(d.code, d.path, d.line, d.level) for d in check(Book(root)) if d.code == "F006"]
    assert got == [("F006", INDEX, 5, "warning")]


def test_the_alt_text_of_the_block(handbook):
    md = md_of(handbook({INDEX: figure("Three dots, the first one red.")}))
    assert 'alt="Three dots, the first one red."' in md


def test_the_alt_text_of_the_program(handbook):
    root = handbook({INDEX: figure()})
    picture(root, 'Three "black" dots in a row.')
    assert 'alt="Three \\"black\\" dots in a row."' in md_of(root)
    assert [d for d in check(Book(root)) if d.code == "F006"] == []
    # alt= on the block comes first
    root = handbook({INDEX: figure("Three dots.")})
    picture(root, "Three black dots in a row.")
    assert 'alt="Three dots."' in md_of(root)


def test_the_vietnamese_alt_text_comes_from_the_sidecar(handbook):
    root = handbook({INDEX: figure()})
    picture(root, "Three black dots in a row.")
    md_of(root, "vi")
    vi = "i18n/vi/Y1-counting/01-small-numbers/index.md"
    en = open(os.path.join(root, INDEX), encoding="utf-8").read()
    os.makedirs(os.path.dirname(os.path.join(root, vi)), exist_ok=True)
    with open(os.path.join(root, vi), "w", encoding="utf-8") as f:
        f.write(en.replace("title: Small numbers\n", f"title: Số nhỏ\nsource: {INDEX}\nsource_hash: {source_hash(en)}\n"
                           "translator: t\nreviewed_by: \"\"\n"))
    got = [(d.code, d.path, d.line, d.level) for d in check(Book(root, "vi")) if d.code == "F006"]
    assert got == [("F006", vi, 9, "warning")]
    side = os.path.join(root, "i18n", "vi", "figs", "Y1", "y1-dots.yaml")
    os.makedirs(os.path.dirname(side), exist_ok=True)
    with open(side, "w", encoding="utf-8") as f:
        f.write("'Three black dots in a row.': 'Ba chấm đen trên một hàng.'\n")
    assert 'alt="Ba chấm đen trên một hàng."' in md_of(root, "vi")
    d = check(Book(root, "vi"))
    assert [x for x in d if x.code == "F006"] == []
    # the alt text of the program is an entry of the sidecar, not a stale one (I006 only asks for the picture)
    assert [x.msg for x in d if x.code == "I006" and "y1-dots.vi.svg" not in x.msg] == []
