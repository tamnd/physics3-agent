"""Tests of the outputs: the solutions appendix, the cover, the preamble of the PDF and the fixed words.

    uv run pytest
"""

from __future__ import annotations

import os
import subprocess

from PIL import Image

from phb import epub, latex, solutions
from phb.book import Book
from phb.cover import cover_png
from phb.md import Block
from phb.strings import Strings

S = Strings("en")


def block(kind, number, chapter="1", stars=""):
    return Block(kind, number, f"exr-{number}", f"{kind}-{number}", stars, chapter, "Text.")


def test_solutions_go_by_chapter_and_number():
    bs = [block("solution", "2.1", "2"), block("solution", "1.10"), block("hint", "1.10"),
          block("solution", "1.2", stars="★")]
    md = solutions.appendix(bs, {"1": "1 One", "2": "2 Two"}, S)
    assert md.startswith("# Solutions {#solutions}")
    heads = [ln for ln in md.split("\n") if ln.startswith("[]{#")]
    assert [h.split("}")[0][4:] for h in heads] == ["solution-1.2", "hint-1.10", "solution-1.10", "solution-2.1"]
    assert "[[Solution to Problem 1.2](#exr-1.2){.pageref} ★.]" in md
    assert md.index("## 1 One {#solutions-1") < md.index("## 2 Two {#solutions-2")
    assert solutions.appendix([], {}, S) == ""


def test_answers_of_one_chapter():
    bs = [Block("answer", "1.2", "chk-b", "ans-chk-b", "", "1", "B."),
          Block("answer", "1.1", "chk-a", "ans-chk-a", "", "1", "A."),
          Block("answer", "2.1", "chk-c", "ans-chk-c", "", "2", "C.")]
    md = solutions.answers(bs, "1", S)
    assert md.startswith("## Answers {#answers-1 .unnumbered}")
    assert md.index("[Section 1.1](#chk-a)") < md.index("[Section 1.2](#chk-b)") and "chk-c" not in md


def test_stars_and_plurals():
    assert [S("exercise.stars", level=n) for n in (1, 2, 3, 4)] == ["★", "★★", "★★★", "★★★★"]
    assert S("ref.other_volume", volume="A1", ref="Theorem 4.2") == "A1, Theorem 4.2"


def test_the_cover(handbook, tmp_path):
    book = Book(handbook())
    path = str(tmp_path / "cover.png")
    cover_png(book.volume("Y1"), "Physics 3.0", "Duc-Tam Nguyen", "Volume Y1", "Version 0.1.0", path)
    with Image.open(path) as im:
        assert im.size == (1400, 2000)


def test_the_preamble_names_the_series_and_the_author(handbook):
    book = Book(handbook())
    tex = latex.main_tex(book, book.volume("Y1"), "0.1.0", "2026-12-14")
    assert "\\usepackage{physics3}" in tex
    assert "pdftitle={Physics 3.0, Volume Y1: Counting}" in tex
    assert "pdfauthor={Duc-Tam Nguyen}" in tex
    assert "\\phbtitlepage{Physics 3.0}" in tex and "\\phbcover{cover.png}" in tex


def test_the_books_have_the_rust_accent(handbook, tmp_path):
    book = Book(handbook())
    tex = latex.main_tex(book, book.volume("Y1"), "0.1.0", "2026-12-14")
    assert "\\definecolor{phbaccent}{HTML}{A1381B}" in tex
    css = open(epub.volume_css(book.volume("Y1"), str(tmp_path)), encoding="utf-8").read()
    assert "#A1381B" in css
    for blue in ("#2B59C3", "#20448f", "#1A3FAF", "#F1F4FB"):
        assert blue not in css


def test_no_fixed_word_in_the_style():
    with open(os.path.join(os.path.dirname(__file__), "..", "tex", "physics3.sty"), encoding="utf-8") as f:
        sty = f.read()
    for word in ("Contents", "Figure", "Volume", "Proof", "Exercise"):
        assert f"{{{word}}}" not in sty


def test_the_decimal_comma_of_the_epub_has_no_space_after_it():
    """texmath writes the comma of 4{,}7 as the separator of f(1, 2), <mo>, and readers put a space after that."""
    md = epub.mathml_safe("$x = 4{,}7$ and $f(1, 2)$")
    assert md == r"$x = 4\mathord{,}7$ and $f(1, 2)$"
    r = subprocess.run(["pandoc", "--math-method=mathml", "-t", "html"], input=md, capture_output=True, text=True)
    assert "<mn>4</mn><mi>,</mi><mn>7</mn>" in r.stdout and "<mn>1</mn><mo>,</mo>" in r.stdout


def test_fix_epub_makes_the_mathml_valid(tmp_path):
    """epubcheck refuses minsize, maxsize and stretchy on <mi> (RSC-005) and MathML in nav.xhtml that content.opf
    does not declare (OPF-014)."""
    import zipfile
    path = str(tmp_path / "b.epub")
    slash = '<mi minsize="120%" maxsize="120%" stretchy="true">/</mi>'
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("mimetype", "application/epub+zip")
        z.writestr("EPUB/content.opf", '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" '
                                       'properties="nav" />')
        z.writestr("EPUB/nav.xhtml", '<a href="x" epub:type="toc">Table</a><li><math><mi>v</mi></math></li>')
        z.writestr("EPUB/text/ch001.xhtml", f'<math><mi>L</mi>{slash}<mo stretchy="false">(</mo></math>')
    epub.fix_epub(path, {"toc": "Contents", "cover": "Cover"})
    with zipfile.ZipFile(path) as z:
        assert z.namelist()[0] == "mimetype"
        ch = z.read("EPUB/text/ch001.xhtml").decode()
        assert '<mo minsize="120%" maxsize="120%" stretchy="true">/</mo>' in ch and "<mi minsize" not in ch
        assert '<mo stretchy="false">(</mo>' in ch
        assert 'properties="nav mathml"' in z.read("EPUB/content.opf").decode()
        assert ">Contents</a>" in z.read("EPUB/nav.xhtml").decode()
    epub.fix_epub(path, {"toc": "Contents", "cover": "Cover"})                  # a second pass changes nothing
    with zipfile.ZipFile(path) as z:
        assert 'properties="nav mathml"' in z.read("EPUB/content.opf").decode()
