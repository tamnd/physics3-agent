"""Tests of the tables with a label, `: caption {#tbl:x}`: their numbers, the head of the caption, and the references
`@tbl:x` in the Markdown of phb, the PDF, the EPUB and the web reader.

    uv run pytest tests/test_table_refs.py
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import unicodedata
import zipfile

import pytest

from phb import languages, latex
from phb.__main__ import main
from phb.book import Book
from phb.check import check
from phb.strings import Strings

Y1 = "content/Y1-counting/"
CH1, CH2 = Y1 + "01-small-numbers/", Y1 + "02-later/"
SETS, PAIRS = CH1 + "01-sets.md", CH1 + "02-pairs.md"
TWO = "content/Y2-adding/01-sums/01-two-sets.md"
VOLUME = """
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
HEAD = '[{1}]{{#tbl-{0} latex-cmd="phbtblhead"}}'
needs_pandoc = pytest.mark.skipif(not shutil.which("pandoc"), reason="needs pandoc")


def page(title: str, body: str) -> str:
    return f"---\ntitle: {title}\n---\n\n{body}\n"


def table(caption: str) -> str:
    return f"| dots | name |\n|---|---|\n| 2 | pair |\n\n: {caption}"


def lines(book: Book, code: str) -> list[str]:
    return book.markdown(book.volume(code))[0].split("\n")


def found(root: str, *want: str) -> list[tuple[str, str, int]]:
    return [(d.code, d.path, d.line) for d in check(Book(root)) if d.code in want]


# ---------------------------------------------------------------------------------------------- numbers
def test_the_tables_of_a_chapter_have_numbers(handbook):
    """The tables with a label count in each chapter with a counter of their own, a table with no label has no number,
    and the caption starts with the anchor and the number. The front matter counts as the figures there do."""
    front = page("How to use this book", table("The front. {#tbl:front}") + "\n\nSee @tbl:front.")
    root = handbook({
        "content/Y1-counting/volume.yaml": VOLUME,
        Y1 + "00-front/01-how-to-use.md": front,
        PAIRS: page("Pairs", "\n\n".join([table("The names. {#tbl:names}"), table("No label."),
                                          table("The *second*, by @tbl:names and $n = 2$. {#tbl:second}")])),
        CH2 + "chapter.yaml": "title: Later\nbudget: 10\n",
        CH2 + "index.md": page("Later", "By @tbl:names, @tbl:third and @tbl:front."),
        CH2 + "01-more.md": page("More", table("The third. {#tbl:third}")),
    })
    book = Book(root)
    got = lines(book, "Y1")
    assert ": " + HEAD.format("front", "Table 1.") + " The front." in got
    assert "See [Table 1](#tbl-front)." in got
    assert ": " + HEAD.format("names", "Table 1.1.") + " The names." in got
    assert ": No label." in got
    assert ": " + HEAD.format("second", "Table 1.2.") + " The *second*, by [Table 1.1](#tbl-names) and $n = 2$." in got
    assert ": " + HEAD.format("third", "Table 2.1.") + " The third." in got
    assert "By [Table 1.1](#tbl-names), [Table 2.1](#tbl-third) and [Table 1](#tbl-front)." in got
    assert book.state.labels["tbl:third"].kind == "table"
    assert not re.search(r"[@#]tbl:", "\n".join(got))


@pytest.mark.parametrize("caption, want", [
    (": The names. {#tbl:x}", ": {} The names."),
    (":  The names.{#tbl:x}", ": {} The names."),
    ("Table: The names. {#tbl:x}", "Table: {} The names."),
    (": The names of the sets\nof two dots. {#tbl:x}", ": {} The names of the sets\nof two dots."),
])
def test_the_forms_of_a_caption(handbook, caption, want):
    """The forms of a caption that pandoc reads, also one that goes on in the next line."""
    root = handbook({PAIRS: page("Pairs", f"| a |\n|---|\n| 1 |\n\n{caption}\n\nBy @tbl:x.")})
    md = "\n".join(lines(Book(root), "Y1"))
    assert "\n" + want.format(HEAD.format("x", "Table 1.1.")) + "\n" in md
    assert "By [Table 1.1](#tbl-x)." in md


def test_a_label_in_other_text_is_no_table(handbook):
    """A label at the end of a paragraph after the caption, or in code, gives no table and no number."""
    root = handbook({PAIRS: page("Pairs", table("No label.") + "\n\nText. {#tbl:x}\n\n```text\n: Code. {#tbl:y}\n```")})
    book = Book(root)
    assert ": Code. {#tbl:y}" in lines(book, "Y1")
    assert not [k for k in book.state.labels if k.startswith("tbl:")]


def test_every_language_has_the_word():
    assert Strings("en")("kind.table") == "Table" and Strings("vi")("kind.table") == "Bảng"
    i18n = os.path.join(os.path.dirname(__file__), "..", "phb", "i18n")
    for folder in sorted(os.listdir(i18n)):
        path = os.path.join(i18n, folder, "strings.yaml")
        if os.path.exists(path):
            assert "\nkind.table: " in open(path, encoding="utf-8").read(), folder


# ---------------------------------------------------------------------------------------------- references
def test_a_reference_works_where_a_figure_reference_does(handbook):
    """In round brackets, in the captions of figures and tables, in problems, solutions and the summary, with a part,
    and from another volume, where the reference has the code of the volume and no link."""
    root = handbook({
        SETS: page("Sets", "A **set** is a collection.\n\n" + table("The names. {#tbl:names}")
                   + "\n\n::: figure fig:more {fig=y1-dots width=0.5 alt=\"Dots.\"}\nThe dots of @tbl:names.\n:::"),
        PAIRS: page("Pairs", "As it says (@tbl:names), (see @tbl:names) and @tbl:names[(b)]."),
        CH1 + "summary.md": page("Summary", "You can read @tbl:names."),
        CH1 + "exercises.md": page("Exercises", "::: exercise exr:to-three {level=1 kind=computation}\nRead "
                                   "@tbl:names and @tbl:own.\n\n" + table("Its own. {#tbl:own}") + "\n:::"),
        CH1 + "solutions.md": page("Solutions", "::: answer exr:to-three\nThree (@tbl:own).\n:::\n\n"
                                   "::: solution exr:to-three\nBy @tbl:names.\n:::"),
        TWO: page("Two sets", "By @tbl:names (@tbl:names)."),
    })
    book = Book(root)
    got = lines(book, "Y1")
    ref, own = "[Table 1.1](#tbl-names)", "[Table 1.2](#tbl-own)"
    assert f"The dots of {ref}." in got
    assert f"As it says ({ref}), (see {ref}) and [Table 1.1(b)](#tbl-names)." in got
    assert f"You can read {ref}." in got
    assert any(ln.endswith(f"Read {ref} and {own}.") for ln in got)
    assert any(ln.endswith(f"Three ({own}).") for ln in got) and any(ln.endswith(f"By {ref}.") for ln in got)
    assert "By Y1, Table 1.1 (Y1, Table 1.1)." in lines(book, "Y2")
    assert found(root, "R001", "R002", "R010", "R011") == []


def test_a_reference_to_no_table(handbook):
    """R002 in a complete volume, R010 in a draft; the text is that of an open reference, never the label."""
    body = {PAIRS: page("Pairs", "By @tbl:some-names.")}
    root = handbook(body)
    assert found(root, "R002", "R010") == [("R002", PAIRS, 5)]
    assert "By Table (some names)." in lines(Book(root), "Y1")
    root = handbook(body | {"content/Y1-counting/volume.yaml": VOLUME})
    assert found(root, "R002", "R010") == [("R010", PAIRS, 5)]


def test_a_table_label_is_defined_once_and_starts_with_tbl(handbook):
    root = handbook({SETS: page("Sets", "A **set** is a collection.\n\n" + table("One. {#tbl:x}")),
                     PAIRS: page("Pairs", table("Two. {#tbl:x}") + "\n\n" + table("Three. {#tab:y}"))})
    got = [(d.path, d.line, d.msg) for d in check(Book(root)) if d.code == "R001"]
    assert got == [(PAIRS, 9, "the label tbl:x is defined twice"),
                   (PAIRS, 15, "the label tab:y of a table must start with tbl:")]


def test_the_word_before_a_reference_and_the_order(handbook):
    """R011 for "Table @tbl:x", as for each kind. The order of a table and its first reference is free: no R004."""
    root = handbook({PAIRS: page("Pairs", table("The names. {#tbl:x}") + "\n\nIn table @tbl:x.")})
    assert found(root, "R004", "R011") == [("R011", PAIRS, 11)]


# ---------------------------------------------------------------------------------------------- the outputs
ROOT = os.path.join(os.path.dirname(__file__), "..", "testdata", "handbook")
WORDS = {"en": ("Table", "The parity of some numbers.", "content"),
         "vi": ("Bảng", "Tính chẵn lẻ của vài số.", "i18n/vi")}


@pytest.fixture
def z0(tmp_path):
    """A copy of the test handbook with a table in chapter 1, and a reference to it from the summary and from chapter 2,
    in English and in Vietnamese."""
    root = str(tmp_path / "handbook")
    shutil.copytree(ROOT, root, ignore=shutil.ignore_patterns("build", ".cache"))
    with open(languages.path(), encoding="utf-8") as f:
        own = f.read()
    with open(os.path.join(root, "i18n", "languages.yaml"), "w", encoding="utf-8") as f:
        f.write(own.replace("state: planned", "state: active", 1))
    for _, caption, base in WORDS.values():
        folder = os.path.join(root, *base.split("/"), "Z0-even-and-odd")
        for name, text in (("01-parity/01-even-and-odd.md", table(caption + " {#tbl:parity}")),
                           ("01-parity/summary.md", "(@tbl:parity)"),
                           ("02-odd-sums/03-falling-bodies.md", "(@tbl:parity)")):
            with open(os.path.join(folder, name), "a", encoding="utf-8") as f:
                f.write(f"\n{text}\n")
    return root


@needs_pandoc
def test_the_latex_and_the_html_of_a_caption():
    md = f"See [Table 6.1](#tbl-x).\n\n| a |\n|---|\n| 1 |\n\n: {HEAD.format('x', 'Table 6.1.')} The names.\n"
    tex = latex.pandoc_latex(md)
    assert "\\hyperref[tbl-x]{Table 6.1}" in tex
    assert re.search(r"\\phbtblhead\{tbl-x\}\{Table 6\.1\.\}\s+The\s+names\.\}\\tabularnewline", tex)
    here = os.path.join(os.path.dirname(__file__), "..", "filters")
    for name, want in (("phb.lua", '<span id="tbl-x"><strong>Table 6.1.</strong></span> The names.'),
                       ("site.lua", '<span id="tbl-x" class="fig-n">Table 6.1.</span> The names.')):
        r = subprocess.run(["pandoc", "-f", "markdown-auto_identifiers-raw_tex", "-t", "html5", "--wrap=none",
                            "--lua-filter", os.path.join(here, name)], input=md, capture_output=True, text=True,
                           check=True)
        assert f"<caption>{want}</caption>" in r.stdout


def around(text: str) -> list[str]:
    """The places of a table in a text, each with a few characters around it: a short text for the message of a
    failed test."""
    return re.findall(r".{0,60}(?:@tbl|tbl-parity|(?:Table|Bảng) 1\.1).{0,60}", " ".join(text.split()))


@needs_pandoc
def test_a_table_reference_is_a_link_in_the_web_reader(z0, tmp_path):
    """In the chapter of the table the link is #tbl-parity, and in another chapter it has the page of the table."""
    site = tmp_path / "site"
    (site / "shell" / "layout").mkdir(parents=True)
    (site / "shell" / "layout" / "page.html").write_text("<html><body>{{body}}</body></html>\n")
    if shutil.which("tectonic"):
        assert main(["figs", "--root", z0, "--lang", "vi"]) == 0
    assert main(["site", "pages", "--site", str(site), "--root", z0, "--downloads", "no"]) in (0, 1)
    for lang, pre in (("en", ""), ("vi", "vi/")):
        word, caption, _ = WORDS[lang]
        read = f"{pre}read/z0/"
        home, other = [(site / "site" / read / p / "index.html").read_text(encoding="utf-8")
                       for p in ("parity", "odd-sums")]
        want = [f'<span id="tbl-parity" class="fig-n">{word} 1.1.</span> {caption}</caption>' in home,
                f'<p>(<a href="#tbl-parity">{word} 1.1</a>)</p>' in home,
                f'<p>(<a href="/{read}parity/#tbl-parity">{word} 1.1</a>)</p>' in other, "@tbl" in home + other]
        assert want == [True, True, True, False], around(home + other)


@pytest.mark.skipif(not all(shutil.which(t) for t in ("pandoc", "tectonic", "pdfseparate", "pdftotext")),
                    reason="needs pandoc, tectonic and poppler")
@pytest.mark.parametrize("lang", ["en", "vi"])
def test_a_table_in_the_pdf_and_the_epub(z0, lang):
    word, caption, _ = WORDS[lang]
    args = ["build", "--root", z0, "--volume", "Z0", "--formats", "pdf,epub", "--version", "0.1.0", "--date",
            "2026-12-24"]
    assert main(args + ([] if lang == "en" else ["--lang", lang])) == 0
    out = os.path.join(z0, "build", "Z0-even-and-odd-0.1.0" + ("" if lang == "en" else "-vi"))
    text = subprocess.run(["pdftotext", out + ".pdf", "-"], capture_output=True, text=True, check=True).stdout
    text = unicodedata.normalize("NFC", " ".join(text.split()))
    want = ["@tbl" in text, f"{word} 1.1. {caption}" in text, text.count(f"({word} 1.1)")]
    assert want == [False, True, 2], around(text)
    with zipfile.ZipFile(out + ".epub") as z:
        files = {n.rsplit("/", 1)[-1]: " ".join(z.read(n).decode("utf-8").split())
                 for n in z.namelist() if n.endswith(".xhtml")}
    html = "".join(files.values())
    head = f'<span id="tbl-parity"><strong>{word} 1.1.</strong></span> {caption}</caption>'
    home = [n for n, x in files.items() if head in x]
    links = re.findall(rf'\(<a href="([^"]*)">{word} 1\.1</a>\)', html)
    assert len(home) == 1 and "@tbl" not in html, around(html)
    assert links == [f"{home[0]}#tbl-parity"] * 2
