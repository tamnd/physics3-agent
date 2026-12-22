"""Tests of a table near the foot of a page: the head of the table never comes above the heading in front of it, and
a table right after a heading keeps its first row on the page of the heading (issue #108).

    uv run pytest tests/test_table_heads.py
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess

import pytest

from phb import latex

HEADS = [("## Rows {#sec:a}", True), ("### Rows {#sec:a}", True), ("#### Rows {#sec:a}", True),
         ("### Rows {#sec:a}\n\nA line of text.", False), ("### Rows {#sec:a}\n\n- an item of a list", False)]
TABLE = """| Symbol | Meaning | Section |
|---|---|---|
| $q_k$ | the first row has a cell so long that it needs all of three lines in the narrow column of the page | one |
""" + "\n".join(f"| row{n} | a cell | {n} |" for n in range(2, 12))
FILL = range(24, 45)          # the lines of a page in front of the heading; a page has about 46


@pytest.mark.skipif(not shutil.which("pandoc"), reason="needs pandoc")
def test_the_filter_marks_a_table_right_after_a_heading():
    for head, marked in HEADS:
        body = latex.pandoc_latex(f"{head}\n\n{TABLE}\n\nText.\n\n{TABLE}\n")
        assert body.count("\\begin{longtable}") == 2 and body.count("\\phbheadtable") == int(marked), head
        if marked:
            assert re.search(r"section\{.*\n\n\\phbheadtable|paragraph\{.*\n\n\\phbheadtable", body), head
    assert "phbheadtable" not in latex.pandoc_latex(f"{TABLE}\n\n### Rows\n")


@pytest.fixture(scope="module")
def pages(tmp_path_factory) -> dict[tuple[int, int], list[list[str]]]:
    """The lines of the pages of each case (a kind of heading, the lines in front of it), from one small book with the
    LaTeX of the PDF. Each case starts on a new page."""
    out = tmp_path_factory.mktemp("tables")
    tex = os.path.join(os.path.dirname(__file__), "..", "tex")
    for name in os.listdir(tex):
        shutil.copy(os.path.join(tex, name), out / name)
    (out / "phbcode.tex").write_text("")
    parts = []
    for i, (head, _) in enumerate(HEADS):
        body = latex.pandoc_latex(f"{head}\n\n{TABLE}\n\nThe end.\n")
        for n in FILL:
            parts.append(f"\\clearpage CASE {i} {n}\\par\\vspace*{{{n - 1}\\baselineskip}}\nBEFORE\n\n"
                         + body.replace("{sec:a}", f"{{sec:a{i}-{n}}}"))
    (out / "main.tex").write_text(
        "\\documentclass[10pt,twoside,openany]{book}\n\\usepackage{physics3}\n\\begin{document}\\pagestyle{empty}\n"
        + "\n\n".join(parts) + "\n\\end{document}\n", encoding="utf-8")
    run = subprocess.run(["tectonic", "main.tex"], cwd=out, capture_output=True, text=True, timeout=900)
    assert run.returncode == 0, run.stderr[-2000:]
    text = subprocess.run(["pdftotext", "-layout", "main.pdf", "-"], cwd=out, capture_output=True, text=True,
                          check=True).stdout
    cases: dict[tuple[int, int], list[list[str]]] = {}
    for page in text.split("\f")[:-1]:
        lines = [" ".join(x.split()) for x in page.split("\n") if x.strip()]
        if m := next((m for x in lines if (m := re.fullmatch(r"CASE (\d+) (\d+)", x))), None):
            now = cases.setdefault((int(m[1]), int(m[2])), [])
        now.append(lines)
    assert len(cases) == len(HEADS) * len(FILL)
    return cases


needs_pdf = pytest.mark.skipif(not all(shutil.which(t) for t in ("pandoc", "tectonic", "pdftotext")),
                               reason="needs pandoc, tectonic and pdftotext")


@needs_pdf
def test_the_head_of_a_table_comes_after_the_heading(pages):
    """The heading comes before the head of the table, each page has the head at most once, and no row is lost."""
    moved = 0
    for case, got in pages.items():
        lines = [x for p in got for x in p]
        assert lines.index("Rows") < lines.index("Symbol Meaning Section"), (case, got)
        assert all(p.count("Symbol Meaning Section") <= 1 for p in got), (case, got)
        assert [int(m[1]) for x in lines if (m := re.match(r"row(\d+) a cell", x))] == list(range(2, 12)), (case, got)
        moved += "Rows" not in got[0]
    assert moved > len(HEADS)            # the heading moved to a new page in many of the cases


@needs_pdf
def test_a_table_right_after_a_heading_starts_on_its_page(pages):
    for case, got in pages.items():
        if HEADS[case[0]][1]:
            page = next(p for p in got if "Rows" in p)
            assert any("the first row" in x for x in page), (case, got)
