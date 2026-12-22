"""Tests of the content format: the blocks, their numbers and heads, the labels, the references and the faults.

    uv run pytest
"""

from __future__ import annotations

import json
import os
import re
import shutil

import pytest

from phb.book import Book
from phb.check import check, counts

SETS = "content/Y1-counting/01-small-numbers/01-sets.md"
PAIRS = "content/Y1-counting/01-small-numbers/02-pairs.md"


def page(title: str, body: str) -> str:
    return f"---\ntitle: {title}\n---\n\n{body}\n"


def md_of(root: str, code: str = "Y1") -> str:
    book = Book(root)
    return book.markdown(book.volume(code))[0]


def codes(root: str) -> list[tuple[str, str, int]]:
    """The faults and warnings of a handbook as (code, path, line)."""
    return [(d.code, d.path, d.line) for d in check(Book(root))]


def test_the_sample_has_no_fault(handbook):
    root = handbook()
    assert codes(root) == []
    assert counts(check(Book(root))) == (0, 0)


def test_blocks_get_numbers_and_heads(handbook):
    md = md_of(handbook())
    assert '# Small numbers {#sec-small-numbers num="1"}' in md
    assert '## Sets {#sec-sets num="1.1"}' in md and '## Pairs {#sec-pairs num="1.2"}' in md
    assert '[Definition 1.1 (Set).]{latex-cmd="phbsthead"} A set is' in md
    assert '::: {#thm-three .stmt .theorem latex-env="phbthm"}' in md
    assert "[Theorem 1.2 (Three dots).]" in md
    assert "[Algorithm 1.3 (Count).]" in md and "[Example 1.4.]" in md
    assert '::: {#fig-dots .phbfig num="1.1" word="Figure"' in md and 'width="0.5"' in md
    assert "[]{#eq-sum}\n$$\n1 + 1 + 1 = 3\n\\tag{1.1}$$" in md
    assert "Count them one by one. [∎]{.qed" in md
    assert "#### Counting pairs {.unnumbered}" in md
    assert '## Exercises {#exercises-1 .unnumbered}' in md


def test_a_comment_does_not_split_a_paragraph(handbook):
    body = ("The speed is\n<!-- phb:allow U003 the units of the coefficients are in the text -->\n$$ v = 3 t^2 $$\n"
            "at the time t.\n\n<!-- phb:allow W003 a comment between two paragraphs -->\n\nThe next paragraph.")
    md = md_of(handbook({SETS: page("Sets", body)}))
    assert "phb:allow" not in md
    assert "The speed is\n$$" in md and "v = 3 t^2" in md
    after = md[md.index("v = 3 t^2"):]
    assert "$$\nat the time t." in after and "The next paragraph." in after


def test_exercise_levels_print_as_stars(handbook):
    md = md_of(handbook())
    assert "[Problem 1.1 ★.]" in md
    assert "[Problem 1.2 ★★★ (Compute).]" in md


def test_boxes_have_their_titles(handbook):
    md = md_of(handbook())
    assert '::: {#chk-count .box .check latex-env="phbcheck" title="Check yourself"}' in md
    assert '::: {.box .note latex-env="phbnote" title="For parents"}' in md
    assert '::: {.box .informal latex-env="phbinformal" title="In plain words"}' in md
    assert '::: {#pit-zero .box .pitfall latex-env="phbpitfall" title="Pitfall"}' in md


def test_algorithm_lines(handbook):
    md = md_of(handbook())
    assert '[1]{.ln depth="0"}set $n = 0$' in md
    assert '[3]{.ln depth="1"}add one to $n$ [one more]{.cm latex-cmd="phbalcm"}' in md


def test_references_in_one_volume(handbook):
    md = md_of(handbook())
    assert "the dots of [Figure 1.1](#fig-dots)." in md
    assert "[Theorem 1.2](#thm-three) counts one" in md
    assert "as [(1.1)](#eq-sum) shows" in md
    assert "by [Theorem 1.2(a)](#thm-three) and [Section 1.1](#sec-sets)." in md


def test_a_reference_to_another_volume_has_its_code(handbook):
    md = md_of(handbook(), "Y2")
    assert "By Y1, Theorem 1.2, two and one make three." in md


def test_citations_and_works_cited(handbook):
    md = md_of(handbook())
    assert "counts one [[Euclid -300](#ref-1-euclid300), Book VII]." in md
    assert "## Works cited {#works-1 .unnumbered}" in md
    assert "[]{#ref-1-euclid300}Euclid. *Elements*." in md


def test_a_citation_in_the_front_matter_has_a_list_of_its_own(handbook):
    md = md_of(handbook({"content/Y1-counting/00-front/01-preface.md": """
        ---
        title: Preface
        ---

        The book follows Euclid [@euclid300].
    """}))
    assert "follows Euclid [[Euclid -300](#ref-front-preface-euclid300)]." in md
    assert "## Works cited {#works-preface .unnumbered}" in md
    assert "[]{#ref-front-preface-euclid300}Euclid. *Elements*." in md
    assert "[]{#ref-1-euclid300}Euclid. *Elements*." in md


def test_solutions_hints_and_answers_link_both_ways(handbook):
    md = md_of(handbook())
    assert ("[[Answer](#ans-exr-to-three){.pageref} · [Solution](#sol-exr-to-three){.pageref} · "
            "[Hint](#hint-exr-to-three){.pageref}]") in md
    assert "[[Answer](#ans-chk-count){.pageref}]" in md
    assert "[]{#sol-exr-to-three}[[Solution to Problem 1.1](#exr-to-three){.pageref} ★.]" in md
    assert "[]{#ans-exr-to-three}[[Answer to Problem 1.1](#exr-to-three){.pageref} ★.]" in md
    # the answer of a problem comes first in the appendix, then its hint and its solution
    assert md.index("{#ans-exr-to-three}") < md.index("{#hint-exr-to-three}") < md.index("{#sol-exr-to-three}")
    assert "[]{#ans-chk-count}[[Section 1.1](#chk-count){.pageref}.]" in md
    assert md.index("## Answers {#answers-1") < md.index("## Works cited") < md.index("# Solutions {#solutions}")


def test_the_label_must_have_the_prefix_of_its_kind(handbook):
    root = handbook({SETS: page("Sets", "::: theorem lem:three\nThree.\n:::")})
    assert ("R001", SETS, 5) in codes(root)


def test_a_label_is_unique_in_the_series(handbook):
    root = handbook({"content/Y2-adding/01-sums/01-two-sets.md": page("Two sets", "::: theorem thm:three\nA.\n:::")})
    got = [d for d in check(Book(root)) if d.code == "R001"]
    assert len(got) == 1 and "defined twice" in got[0].msg and SETS in got[0].hint


def test_a_reference_to_no_label(handbook):
    root = handbook({PAIRS: page("Pairs", "By @thm:four and @lem:none, but not by name@mail.org.")})
    got = [(d.code, d.col, d.msg) for d in check(Book(root))]
    assert sorted(got) == [("R002", 1, "@lem:none names no label"), ("R002", 1, "@thm:four names no label")]


Y1_DRAFT = """
    code: Y1
    slug: counting
    title: Counting
    level: elementary
    budget: 20
    prerequisites: []
    chapters:
      - 01-small-numbers
      - 02-later
"""


def test_an_open_reference_in_a_draft_volume(handbook):
    """Y1 lists a chapter that is not written yet, so a reference to no label is R010, a warning, and the text of
    the reference is the kind and the words of the label."""
    root = handbook({PAIRS: page("Pairs", "By @thm:limit-algebra[(b)] and @eq:sum-rule."),
                     "content/Y1-counting/volume.yaml": Y1_DRAFT})
    diags = check(Book(root))
    got = sorted((d.code, d.level) for d in diags if d.code in ("R002", "R010"))
    assert got == [("R010", "warning"), ("R010", "warning")]
    assert any(d.msg.startswith("@thm:limit-algebra names no label yet") for d in diags if d.code == "R010")
    assert counts(diags)[0] == 0
    book = Book(root)
    md = book.markdown(book.volume("Y1"))[0]
    # an equation prints only its name, as it prints only its number once it exists: "(4.1)"
    assert "By Theorem (limit algebra)(b) and (sum rule)." in md
    assert "??" not in md and "limit-algebra" not in md


def test_an_equation_alone_in_round_brackets_has_one_pair(handbook):
    """(@eq:x) prints "(1.1)", not "((1.1))"; with more in the brackets, for other labels, and for an equation of
    another volume, "(Y1, (1.1))", nothing changes."""
    text = ("One (@eq:two), @eq:two, (see @eq:two), (@eq:two, @eq:two), (@eq:two[a]), (@sec:pairs) and "
            "(@eq:sum-rule).\n\n$$\n1 + 1 = 2\n$$ {#eq:two}")
    two = page("Two sets", "By (@eq:sum) and by @eq:sum.")
    root = handbook({PAIRS: page("Pairs", text), "content/Y1-counting/volume.yaml": Y1_DRAFT,
                     "content/Y2-adding/01-sums/01-two-sets.md": two})
    book = Book(root)
    assert "By (Y1, (1.1)) and by Y1, (1.1)." in book.markdown(book.volume("Y2"))[0]
    md = book.markdown(book.volume("Y1"))[0]
    line = next(ln for ln in md.split("\n") if ln.startswith("One ("))
    n = re.search(r"1 \+ 1 = 2\s*\\tag\{([\d.]+)\}", md)[1]
    ref = f"[({n})](#eq-two)"
    assert line.startswith(f"One ([{n}](#eq-two)), {ref}, (see {ref}), ({ref}, {ref}), ([{n}a](#eq-two)), ([")
    assert line.endswith(" and (sum rule).")


def test_an_open_reference_from_a_complete_volume_is_a_fault(handbook):
    """Y1 is a draft, but Y2 is complete: a reference of Y2 to no label stays R002, and its text is still readable."""
    two = "content/Y2-adding/01-sums/01-two-sets.md"
    root = handbook({two: page("Two sets", "By @thm:limit-algebra."), "content/Y1-counting/volume.yaml": Y1_DRAFT})
    got = [(d.code, d.path) for d in check(Book(root)) if d.code in ("R002", "R010")]
    assert got == [("R002", two)]
    book = Book(root)
    assert "By Theorem (limit algebra)." in book.markdown(book.volume("Y2"))[0]


Y1_WRITTEN = Y1_DRAFT.replace("      - 02-later\n", "")


def test_status_draft_makes_a_volume_a_draft(handbook):
    """`status: draft` in volume.yaml makes Y1 a draft when each chapter of its list has a folder, so a reference to no
    label is R010, a warning; `status: complete` makes Y1 complete when a chapter is not written yet, so the same
    reference is R002, a fault. Without the field, the folders of the chapters decide."""
    for yaml, want in ((Y1_WRITTEN + "    status: draft\n", "R010"), (Y1_DRAFT + "    status: complete\n", "R002"),
                       (Y1_WRITTEN, "R002"), (Y1_DRAFT, "R010")):
        root = handbook({PAIRS: page("Pairs", "By @thm:limit-algebra."), "content/Y1-counting/volume.yaml": yaml})
        assert [d.code for d in check(Book(root)) if d.code in ("R002", "R010")] == [want], yaml


def test_a_status_that_is_not_draft_or_complete_is_a_fault(handbook):
    root = handbook({"content/Y1-counting/volume.yaml": Y1_WRITTEN + "    status: drafted\n"})
    got = [(d.code, d.path, d.msg) for d in check(Book(root)) if d.code == "S003"]
    assert got == [("S003", "content/Y1-counting/volume.yaml", "`status` must be one of draft, complete")]


def test_a_reference_in_a_complete_volume_prints_no_question_marks(handbook):
    root = handbook({PAIRS: page("Pairs", "By @thm:four.")})
    book = Book(root)
    md = book.markdown(book.volume("Y1"))[0]
    assert "Theorem (four)" in md and "??" not in md


def test_an_open_reference_prints_names_of_people_as_names(handbook):
    """The words of a label are lower case; the text of an open reference prints a name of a person with its capital
    (from NAMES and from the terms of the concepts registry), and keeps the hyphen between two names."""
    body = ("By @thm:bolzano-weierstrass, @def:cauchy-sequence, @thm:heine-cantor, @alg:gram-schmidt, "
            "@thm:lhopital-rule, @prop:pair-of-sets and @def:lu-decomposition.")
    concepts = "\n- id: lu-decomposition\n  term: {en: LU decomposition}\n  home: promise\n"
    root = handbook({PAIRS: page("Pairs", body), "content/Y1-counting/volume.yaml": Y1_DRAFT})
    with open(os.path.join(root, "concepts", "Y.yaml"), "a", encoding="utf-8") as f:
        f.write(concepts)
    book = Book(root)
    md = book.markdown(book.volume("Y1"))[0]
    assert ("By Theorem (Bolzano-Weierstrass), Definition (Cauchy sequence), Theorem (Heine-Cantor), "
            "Algorithm (Gram-Schmidt), Theorem (L'Hôpital rule), Proposition (pair of sets) and "
            "Definition (LU decomposition).") in md


@pytest.mark.parametrize("text,word", [
    ("as Problem @exr:to-three says", "Problem"),
    ("as in Section @sec:sets", "Section"),
    ("by theorem @thm:three", "theorem"),
    ("by Theorems @thm:three and @thm:four", "Theorems"),
    ("as Pitfall @pit:zero says", "Pitfall"),
])
def test_a_kind_word_before_a_reference_prints_twice(handbook, text, word):
    """R011: the reference prints its kind word, so a kind word right before it prints twice."""
    root = handbook({PAIRS: page("Pairs", f"It is so, {text}."), "content/Y1-counting/volume.yaml": Y1_DRAFT})
    got = [d for d in check(Book(root)) if d.code == "R011"]
    assert [(d.level, d.path, d.line) for d in got] == [("warning", PAIRS, 5)]
    assert got[0].msg.startswith(f"the word {word} before @") and "prints twice" in got[0].msg


@pytest.mark.parametrize("text", [
    "by @thm:three and @exr:to-three",            # no word before
    "by Equation @eq:sum-rule",                 # an equation prints only its number
    "the next Theorem, @thm:three",             # a comma between
    "this exercise and @exr:to-three",              # a word between
])
def test_no_doubled_kind_word(handbook, text):
    root = handbook({PAIRS: page("Pairs", f"It is so, {text}."), "content/Y1-counting/volume.yaml": Y1_DRAFT})
    assert [d for d in check(Book(root)) if d.code == "R011"] == []


def test_a_citation_needs_its_work(handbook):
    root = handbook({PAIRS: page("Pairs", "As [@nobody2020] says.")})
    assert ("R005", PAIRS, 5) in codes(root)


@pytest.mark.parametrize("body,word", [
    ("::: exercise exr:x {level=4 kind=data}\nA.\n:::", "level from 1 to 3"),
    ("::: exercise exr:x {kind=data}\nA.\n:::", "level from 1 to 3"),
    ("::: exercise exr:x {level=1}\nA.\n:::", "needs a kind"),
    ("::: exercise exr:x {level=1 kind=essay}\nA.\n:::", "not essay"),
    ("::: exercise exr:x {level=1 kind=data lean=maybe}\nA.\n:::", "lean=maybe"),
    ("::: exercise exr:x {level=1 kind=data sim=Orbit}\nA.\n:::", "sim=Orbit"),
    ("::: note {for=everyone}\nA.\n:::", "for=parents"),
    ("::: lemmas lem:x\nA.\n:::", "is not a block"),
    ("A <span>word</span>.", "raw HTML"),
    ("A note.[^1]\n\n[^1]: The note.", "footnotes"),
    ("![A dot](dot.png)", "images"),
    ("# A heading", "only ## and ###"),
    ("::: solution exr:to-three\nA.\n:::", "belongs in solutions.md"),
    ("```\ncode\n```", "needs a language"),
    ("::: theorem thm:x\nA.", "is not closed"),
])
def test_forms_that_the_format_does_not_allow(handbook, body, word):
    root = handbook({PAIRS: page("Pairs", body)})
    got = [d for d in check(Book(root)) if d.code == "S004"]
    assert got and word in got[0].msg and got[0].path == PAIRS


def test_an_exercise_has_one_solution(handbook):
    sol = "content/Y1-counting/01-small-numbers/solutions.md"
    two = "::: solution exr:to-three\nA.\n:::\n\n::: solution exr:to-three\nB.\n:::"
    root = handbook({sol: page("Solutions", two)})
    got = [(d.code, d.line) for d in check(Book(root)) if d.code != "E005"]   # E005: no answers here
    assert got == [("E002", 9)]


def test_a_line_of_solutions_md_outside_its_blocks(handbook):
    """S008: the build keeps only the solution, hint and answer blocks of solutions.md. A loose paragraph or code
    block is lost; a heading, a blank line and the lines inside a block are right."""
    sol = "content/Y1-counting/01-small-numbers/solutions.md"
    body = ("## Exercises\n\n::: solution exr:to-three\nOne, two, three.\n\n```text\n1 2 3\n```\n:::\n\n"
            "A loose paragraph.\n\n```text\nloose\n```\n\n::: answer chk:count\nThree.\n:::")
    root = handbook({sol: page("Solutions", body)})
    got = [(d.code, d.level, d.line) for d in check(Book(root)) if d.code == "S008"]
    assert got == [("S008", "fault", 15), ("S008", "fault", 17)]


def test_a_solution_names_an_exercise(handbook):
    sol = "content/Y1-counting/01-small-numbers/solutions.md"
    root = handbook({sol: page("Solutions", "::: solution exr:none\nA.\n:::")})
    assert [d.code for d in check(Book(root)) if d.code != "E005"] == ["R002"]


def test_the_lean_box(handbook):
    root = handbook({PAIRS: page("Pairs", "::: lean thm:three\n:::\n\n::: lean pit:zero\n:::")})
    os.makedirs(os.path.join(root, "lean"))
    decls = [{"label": "thm:three", "name": "Physics3.Y1.three", "statement": "theorem three : 1 + 1 + 1 = 3",
              "axioms": ["propext"]}]
    with open(os.path.join(root, "lean", "book.json"), "w") as f:
        json.dump({"decls": decls}, f)
    book = Book(root)
    md = book.markdown(book.volume("Y1"))[0]
    assert "Lean name: `Physics3.Y1.three`" in md and "theorem three : 1 + 1 + 1 = 3" in md
    assert "The proof in Lean is complete." in md
    assert [(d.code, "names a statement" in d.msg) for d in check(Book(root))] == [("R001", True)]
    decls[0]["axioms"].append("sorryAx")
    with open(os.path.join(root, "lean", "book.json"), "w") as f:
        json.dump({"decls": decls}, f)
    book = Book(root)
    assert "The proof in Lean is not complete yet." in book.markdown(book.volume("Y1"))[0]


def test_faults_give_the_line_of_the_file(handbook):
    root = handbook({PAIRS: page("Pairs", "Line five.\n\nLine seven, by @thm:none.")})
    d = next(d for d in check(Book(root)) if d.code == "R002")
    assert (d.path, d.line) == (PAIRS, 7)
    assert str(d).startswith(f"{PAIRS}:7:1: R002 fault: @thm:none names no label")


def test_front_and_back_matter(handbook):
    root = handbook({
        "content/Y1-counting/00-front/01-preface.md": page("Preface", "This volume counts."),
        "content/Y1-counting/99-back/01-tables.md": page("Tables", "A table of sums, see @sec:preface."),
    })
    md = md_of(root)
    assert "# Preface {#sec-preface}" in md
    assert '# Appendix A: Tables {#sec-tables}' in md
    assert md.index("# Preface") < md.index("# Small numbers") < md.index("# Appendix A") < md.index("# Solutions")
    assert "see [Preface](#sec-preface)." in md


# ------------------------------------------------------------------ Go listings (X001)
GO = """package count

// Count returns the number of things.
func Count(xs []int) int {
\t// region count
\tn := 0
\tfor range xs {
\t\tn++
\t}
\treturn n
\t// endregion
}
"""
LISTING = ("Text.\n\n```go file=examples/Y1/count/count.go region=count\n"
           "n := 0\nfor range xs {\n    n++\n}\nreturn n\n```")


def test_a_go_listing_is_a_code_block_with_its_file(handbook):
    root = handbook({PAIRS: page("Pairs", LISTING), "examples/Y1/count/count.go": GO})
    md = md_of(root)
    assert '```{.go data-file="examples/Y1/count/count.go" data-region="count"}\nn := 0\n' in md
    assert '::: codesrc\n[`examples/Y1/count/count.go`]{latex-cmd="phbcodesrc"}\n:::' in md
    assert md.index("::: codesrc") < md.index("```{.go")
    assert codes(root) == []


@pytest.mark.skipif(not shutil.which("pandoc"), reason="needs pandoc")
def test_pandoc_reads_the_go_listing_as_code():
    # the form of the content format is no code block for pandoc; the form phb writes is
    from phb.latex import pandoc_latex
    assert "\\begin{Highlighting}" not in pandoc_latex("```go file=x.go region=a\nfunc f() {}\n```\n")
    tex = pandoc_latex('```{.go data-file="x.go" data-region="a"}\nfunc f() {}\n```\n')
    assert "\\begin{Highlighting}" in tex and "\\KeywordTok{func}" in tex


@pytest.mark.parametrize("files, body, line, words", [
    ({}, LISTING, 7, "does not exist"),
    ({"examples/Y1/count/count.go": GO.replace("region count", "region other")}, LISTING, 7, "has no region count"),
    ({"examples/Y1/count/count.go": GO}, LISTING.replace("n++", "n += 1"), 10, "the file has 'n++'"),
    ({"examples/Y1/count/count.go": GO}, LISTING.replace("\nreturn n", ""), 11, "stops before the end"),
    ({"examples/Y1/count/count.go": GO}, LISTING.replace("return n", "return n\n// more"), 13, "more lines"),
    ({}, LISTING.replace(" region=count", ""), 7, "needs file= and region="),
    ({}, "Text.\n\n```go\nfunc f() {}\n```", 7, "needs file= and region="),
    ({}, LISTING.replace("examples/Y1", "../Y1"), 7, "not under examples/"),
])
def test_a_go_listing_that_is_not_its_region(handbook, files, body, line, words):
    root = handbook({PAIRS: page("Pairs", body), **files})
    got = [d for d in check(Book(root)) if d.code == "X001"]
    assert [(d.path, d.line) for d in got] == [(PAIRS, line)]
    assert words in got[0].msg and got[0].hint


# ------------------------------------------------------------------ inline math that pandoc does not read (S006)
@pytest.mark.parametrize("text, col", [
    ("the lines $c_1 = $ constant and $c_2 = $ constant", 11),
    ("a $ x$ here", 3),
    ("it costs $5 and $x$", 10),
    ("$x$5 is wrong", 1),
    ("$x$, $y$ and $$z$$ are right", None),
    ("a dollar \\$5 and `$ x` in code are right", None),
    ("$\\{x \\mid x > 0\\}$ is right", None),
])
def test_dollars_that_pandoc_does_not_read(text, col):
    from phb.md import dollars
    assert dollars(text) == (None if col is None else col - 1)


# ------------------------------------------------------------------ a bar in the math of a table row (S011)
@pytest.mark.parametrize("tex, fix", [
    ("A|z|^2 + C = 0", "A\\lvert z\\rvert^2 + C = 0"),
    ("\\{x | x > 0\\}", "\\{x \\mid x > 0\\}"),
    ("|a| + |b|", "\\lvert a\\rvert + \\lvert b\\rvert"),
])
def test_the_fix_of_a_bar_in_math(tex, fix):
    from phb.md import table_bars, unbar
    assert unbar(tex) == fix
    assert table_bars(f"| ${tex}$ | m |") == [(2, tex)]


def test_a_bar_in_the_math_of_a_table_row_is_a_fault(handbook):
    """S011 shows the fix; \\|, \\lvert, \\mid, a bar in code and a bar in the math of a paragraph are right."""
    body = ("| Symbol | Meaning |\n| :--- | :--- |\n| $(A, B)$ | the circle $A|z|^2 = B$ |\n"
            "| $\\|v\\|$ | the norm, $\\lvert z\\rvert$, $\\{x \\mid x > 0\\}$, `a|b` |\n\n"
            "In a paragraph $|x|$ is right.")
    root = handbook({PAIRS: page("Pairs", body)})
    got = [d for d in check(Book(root)) if d.code == "S011"]
    assert [(d.level, d.line, d.col) for d in got] == [("fault", 7, 25)]
    assert "write $A\\lvert z\\rvert^2 = B$" in got[0].hint



# ------------------------------------------------------------------ a character that KaTeX does not take (S012)
MICRO_F = "$1/(1/3.0 + 1/6.0)\\ \\mathrm{µF}$"


@pytest.mark.parametrize("text, where", [
    (f"so {MICRO_F} in all", (0, 3 + MICRO_F.index("µ") + 1, "µ")),
    ("$$\nC = 2\\,\\mathrm{µF},\\ R = 5\\,\\mathrm{k\u2126}\n$$", (1, 16, "µ\u2126")),   # the ohm sign
    ("a prime $f′(x)$ here", (0, 11, "′")),
    ("$\\cos^2 60° = 1/4$ and $\\theta = 30°$", None),
    ("$C = \\qty{2.0}{µF}$ and $\\qty{3}{\\Omega}$", None),
    ("$x = 2\\ \\text{µm, hay là micrô mét}$ and $\\mbox{µ}$", None),
    ("$\\mu = \\omega \\cdot \\Omega \\times \\hbar \\to \\infty$ in Greek letters: $α + β ≤ π$", None),
    ("code `$µ$` and\n```text\n$µ$\n```\nand <!-- $µ$ --> are left alone", None),
])
def test_a_character_that_katex_does_not_take(text, where):
    from phb.md import unkatex
    assert unkatex(text) == ([] if where is None else [where])


def test_a_character_that_katex_does_not_take_is_a_fault(handbook):
    """S012 in a page and in a solution, the case of E1 ch5 that stopped the build of the site."""
    sol = ("---\ntitle: Solutions\n---\n\n::: answer exr:to-three\nOne, two, three.\n:::\n\n"
           f"::: solution exr:to-three\nOne, two, three: {MICRO_F}.\n:::\n")
    root = handbook({PAIRS: page("Pairs", f"In series {MICRO_F}, and $\\qty{{2.0}}{{µF}}$ at $60°$."),
                     "content/Y1-counting/01-small-numbers/solutions.md": sol})
    got = [d for d in check(Book(root)) if d.code == "S012"]
    assert [(d.level, d.path.rsplit("/", 1)[-1], d.line, d.col) for d in got] == [
        ("fault", "02-pairs.md", 5, 10 + MICRO_F.index("µ") + 1),
        ("fault", "solutions.md", 10, 17 + MICRO_F.index("µ") + 1)]
    assert "µ as \\mu" in got[0].hint and "\\qty{2.0}{µF}" in got[0].hint


def test_the_katex_list_is_the_katex_of_the_site():
    """The list of the characters that KaTeX takes is for the KaTeX of site/package-lock.json."""
    from phb.md import KATEX_VERSION
    root = os.path.join(os.path.dirname(__file__), "..")
    with open(os.path.join(root, "site", "package-lock.json"), encoding="utf-8") as f:
        lock = json.load(f)
    assert lock["packages"]["node_modules/katex"]["version"] == KATEX_VERSION


def test_the_katex_list_is_what_katex_takes(tmp_path):
    """With node and the KaTeX of the site (PHB_NODE_DIR, as build.sh makes it), make the list again: each character
    past ASCII in "x" + c + "x", with the strict settings of site/tex.mjs."""
    import re
    import subprocess

    from phb.md import KATEX_MATH, KATEX_VERSION
    node_dir = os.environ.get("PHB_NODE_DIR", "")
    if not shutil.which("node") or not os.path.isdir(os.path.join(node_dir, "node_modules", "katex")):
        pytest.skip("no node, or no KaTeX in $PHB_NODE_DIR")
    with open(os.path.join(os.path.dirname(__file__), "..", "site", "tex.mjs"), encoding="utf-8") as f:
        tex = f.read()
    settings = [re.search(rf"^const {name} = .*?;$", tex, re.M | re.S) for name in ("VI", "strict")]
    assert all(settings), "site/tex.mjs has no VI and strict: update this test"
    script = tmp_path / "list.mjs"
    script.write_text("\n".join([
        'import { createRequire } from "node:module";',
        "const katex = createRequire(process.argv[2] + '/package.json')('katex');",
        *[m.group(0) for m in settings],
        "const ok = [];",
        "for (const [a, b] of [[0x80, 0x3000], [0xfb00, 0xfb07], [0x1d400, 0x1d800]]) for (let c = a; c < b; c++) {",
        "  const ch = String.fromCodePoint(c);",
        "  if (/\\p{Cc}|\\p{Cs}|\\p{Mn}/u.test(ch)) continue;",
        "  try { katex.renderToString('x' + ch + 'x', { throwOnError: true, strict, trust: false }); ok.push(c); }",
        "  catch (e) {}",
        "}",
        "console.log(JSON.stringify({ version: katex.version, ok }));",
    ]))
    out = json.loads(subprocess.run(["node", str(script), os.path.abspath(node_dir)], capture_output=True, text=True,
                                    check=True, timeout=300).stdout)
    assert out["version"] == KATEX_VERSION
    assert set(out["ok"]) == KATEX_MATH

# ------------------------------------------------------------------ a command that KaTeX or LaTeX does not know (S013)
UNITS = ["$\\unit{1/s}$", "$\\unit{N}/(\\unit{m/s})$", "$\\sqrt{2}\\,\\unit{rad/s}$"]   # the forms of M2 ch2


@pytest.mark.parametrize("text, where", [
    (" and ".join(UNITS), []),
    ("so $\\foo{x} + \\cancel{y}$", [(0, 5, "foo"), (0, 15, "cancel")]),
    ("$$\n\\begin{aligned} a &= b \\\\c &= \\dfrac{1}{2} \\\\[2pt] \\end{aligned}\n$$", []),
    ("$\\qty{3}{\\ohm}$, $\\qty{30}{\\degree}$, $\\const[4]{G}$, $\\unit{\\micro T}$ and $\\text{\\foo}$", []),
    ("$\\mathbb{R} \\to \\Set{x} \\lt \\bm{v} \\llbracket \\argmin \\boldsymbol{F} \\hbar \\operatorname{rank}$", []),
    ("code `$\\foo$` and\n```text\n$\\foo$\n```\nand <!-- $\\foo$ --> and \\$\\foo are left alone", []),
    ("one\n\n$$\nx = \\label{eq} y\n$$", [(3, 5, "label")]),
])
def test_a_command_that_a_build_does_not_know(text, where):
    from phb.md import unknown_words
    assert unknown_words(text) == where


def test_a_macro_of_the_registry_is_known():
    from phb.md import unknown_words
    assert unknown_words("$\\abs{x}$") == [(0, 2, "abs")]
    assert unknown_words("$\\abs{x}$", {"abs"}) == []


def test_a_command_that_a_build_does_not_know_is_a_fault(handbook):
    """S013 for an unknown command; \\unit, \\qty and the commands of KaTeX and LaTeX pass, and phb writes \\unit."""
    body = f"Rates {' and '.join(UNITS)}, and $\\qty{{2}}{{N}}$.\n\nA bad $x + \\foo{{y}}$ here."
    root = handbook({PAIRS: page("Pairs", body)})
    got = [d for d in check(Book(root)) if d.code in ("S013", "U005")]
    assert [(d.code, d.level, d.path, d.line, d.col) for d in got] == [("S013", "fault", PAIRS, 7, 12)]
    assert "\\foo" in got[0].msg
    md = md_of(root)
    assert "\\unit" not in md and "$1/\\mathrm{s}$" in md and "$\\sqrt{2}\\,\\mathrm{rad}/\\mathrm{s}$" in md


def _unit_formulas() -> list[str]:
    from phb import constants
    return [constants.expand(u, {}, "high")[1:-1] for u in UNITS]


@pytest.mark.skipif(not shutil.which("tectonic"), reason="tectonic is not installed")
def test_the_pdf_takes_a_unit(tmp_path):
    """A small book with the LaTeX of the PDF (the book class and tex/physics3.sty) and the forms of M2 ch2 as phb
    writes them, through Tectonic. Before, \\unit came to body.tex as it was, and XeTeX stopped."""
    import subprocess
    tex = os.path.join(os.path.dirname(__file__), "..", "tex")
    for name in os.listdir(tex):
        shutil.copy(os.path.join(tex, name), tmp_path / name)
    (tmp_path / "phbcode.tex").write_text("")
    math = _unit_formulas()
    assert all("\\unit" not in m for m in math)
    (tmp_path / "small.tex").write_text("\\documentclass[10pt,twoside,openany]{book}\n\\usepackage{physics3}\n"
                                        "\\begin{document}\n" + "\n\n".join(f"Rate \\({m}\\)." for m in math)
                                        + "\n\\end{document}\n")
    run = subprocess.run(["tectonic", "small.tex"], cwd=tmp_path, capture_output=True, text=True, timeout=900)
    assert run.returncode == 0, run.stderr[-2000:]
    assert (tmp_path / "small.pdf").exists()


def _katex(tmp_path, script: list[str], *args: str) -> dict:
    import subprocess
    node_dir = os.environ.get("PHB_NODE_DIR", "")
    if not shutil.which("node") or not os.path.isdir(os.path.join(node_dir, "node_modules", "katex")):
        pytest.skip("no node, or no KaTeX in $PHB_NODE_DIR")
    path = tmp_path / "run.mjs"
    path.write_text("\n".join(['import { createRequire } from "node:module";',
                               "const katex = createRequire(process.argv[2] + '/package.json')('katex');", *script]))
    out = subprocess.run(["node", str(path), os.path.abspath(node_dir), *args], capture_output=True, text=True,
                         check=True, timeout=300).stdout
    return json.loads(out.strip().split("\n")[-1])   # \show of KaTeX prints to stdout first


def test_the_site_takes_a_unit(tmp_path):
    """The forms of M2 ch2 as phb writes them, through the KaTeX of the site with throwOnError, as site/tex.mjs."""
    out = _katex(tmp_path, [
        "const bad = [];",
        "for (const t of JSON.parse(process.argv[3])) {",
        "  try { katex.renderToString(t, { throwOnError: true, strict: 'error', trust: false }); }",
        "  catch (e) { bad.push(t + ': ' + e.message); }",
        "}",
        "console.log(JSON.stringify({ bad }));"], json.dumps(_unit_formulas() + ["\\unit{1/s}"]))
    assert len(out["bad"]) == 1 and "Undefined control sequence: \\unit" in out["bad"][0]   # \unit as it is stops


def test_the_math_words_are_known_to_katex(tmp_path):
    """Each word of MATH_WORDS is a command of the KaTeX of the site: none gives "Undefined control sequence"."""
    from phb.md import KATEX_VERSION, MATH_WORDS
    out = _katex(tmp_path, [
        "const bad = [];",
        "for (const w of JSON.parse(process.argv[3])) {",
        "  try { katex.renderToString('\\\\' + w, { throwOnError: true, strict: 'ignore', trust: false }); }",
        "  catch (e) { if (/Undefined control sequence/.test(e.message)) bad.push(w); }",
        "}",
        "console.log(JSON.stringify({ version: katex.version, bad }));"], json.dumps(sorted(MATH_WORDS)))
    assert out["version"] == KATEX_VERSION and out["bad"] == []


@pytest.mark.skipif(not shutil.which("tectonic"), reason="tectonic is not installed")
def test_the_math_words_are_known_to_latex(tmp_path):
    """Each word of MATH_WORDS is defined in the LaTeX of the PDF (the book class and tex/physics3.sty)."""
    import re
    import subprocess

    from phb.md import MATH_WORDS
    tex = os.path.join(os.path.dirname(__file__), "..", "tex")
    for name in os.listdir(tex):
        shutil.copy(os.path.join(tex, name), tmp_path / name)
    (tmp_path / "phbcode.tex").write_text("")
    probe = "\n".join(f"\\ifcsname {w}\\endcsname\\else\\typeout{{PHBUNDEF:{w}}}\\fi" for w in sorted(MATH_WORDS))
    (tmp_path / "words.tex").write_text("\\documentclass[10pt,twoside,openany]{book}\n\\usepackage{physics3}\n"
                                        "\\begin{document}\n" + probe + "\nx\n\\end{document}\n")
    run = subprocess.run(["tectonic", "--keep-logs", "words.tex"], cwd=tmp_path, capture_output=True, text=True,
                         timeout=900)
    assert run.returncode == 0, run.stderr[-2000:]
    log = (tmp_path / "words.log").read_text(errors="replace")
    assert re.findall(r"PHBUNDEF:([A-Za-z]+)", log) == []
    assert "unit" not in MATH_WORDS and "foo" not in MATH_WORDS


# ------------------------------------------------------------------ curly quotes in pandoc attributes (S007)
@pytest.mark.parametrize("text, col", [
    ("Ta gọi [độ dài]{.idx sub=“của vectơ”} của nó", 26),
    ("the [length]{.idx sub=‘of a vector’} of it", 23),
    ("## Lines {#sec:lines title=“Lines”}", 28),
    ('the [length]{.idx sub="of a vector"} of it', None),
    ('::: theorem thm:three {title="Euclid’s lemma"}', None),
    ("“Quoted” text and a set $\\{“a”\\}$ and `{.x a=“b”}` are right", None),
])
def test_curly_quotes_in_attributes(text, col):
    from phb.md import curly
    assert curly(text) == (None if col is None else col - 1)


def test_curly_quotes_in_attributes_are_a_fault(handbook):
    """S007 is a fault in the text, in a heading, and once in a block of solutions.md, whose body is read again."""
    sol = "content/Y1-counting/01-small-numbers/solutions.md"
    body = "## Pairs {#sec:pairs-of-things title=“Pairs”}\n\nA [pair]{.idx sub=“of things”} is two."
    answer = "::: answer chk:count\nThree [pairs]{.idx sub=“of things”}.\n:::"
    root = handbook({PAIRS: page("Pairs", body), sol: page("Solutions", answer)})
    got = [(d.code, d.level, d.path, d.line) for d in check(Book(root)) if d.code == "S007"]
    assert got == [("S007", "fault", PAIRS, 5), ("S007", "fault", PAIRS, 7), ("S007", "fault", sol, 6)]


def test_inline_math_with_a_space_is_a_fault(handbook):
    body = "Line five.\n\nThe lines $c_1 = $ constant and $c_2 = $ constant.\n\n$$\nx = $ y\n$$\n\n```text\n$ x\n```"
    root = handbook({PAIRS: page("Pairs", body)})
    got = [(d.code, d.path, d.line, d.col) for d in check(Book(root))]
    assert got == [("S006", PAIRS, 7, 11)]
