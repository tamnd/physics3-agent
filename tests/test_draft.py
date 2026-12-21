"""Tests of phb build --draft: a quick PDF of a volume, or of one chapter alone with --chapter N.

    uv run pytest tests/test_draft.py
"""

from __future__ import annotations

import os

import pytest

from phb import bookstore, latex
from phb.__main__ import main
from phb.book import Book


@pytest.fixture
def drafts(monkeypatch):
    """Fake pandoc and tectonic: what prepare() and compile_pdf() get, by the name of the output folder."""
    from phb import fonts, tools
    got: dict = {}

    def prepare(book, v, md, outdir, version, date, log=None, draft=False):
        os.makedirs(outdir, exist_ok=True)
        got[os.path.basename(outdir)] = {"md": md, "draft": draft, "outdir": outdir}
        return {"pandoc_s": 0}, {}

    def compile_pdf(book, v, outdir, seed="", record=True):
        got[os.path.basename(outdir)].update(seed=seed, record=record)
        open(os.path.join(outdir, "main.pdf"), "w").write("pdf")
        return {"ok": True, "pages": 2}

    monkeypatch.setattr(latex, "prepare", prepare)
    monkeypatch.setattr(latex, "compile_pdf", compile_pdf)
    monkeypatch.setattr(tools, "need", lambda names, what="": None)       # no pandoc or tectonic runs
    monkeypatch.setattr(fonts, "ensure_fonts", lambda: None)
    return got


def test_a_draft_builds_one_chapter_with_no_front_matter(handbook, drafts, capsys):
    root = handbook()
    out = os.path.join(root, "out")
    assert main(["build", "--root", root, "--volume", "Y1", "--out", out, "--draft", "--chapter", "1"]) == 0
    got = drafts["Y1-draft-1"]
    assert got["md"].startswith("# Small numbers {") and 'num="1"' in got["md"].split("\n", 1)[0]
    assert "\n# " not in got["md"]                       # the chapter only: no solutions, no index
    assert got["draft"] is True and got["record"] is False
    assert got["outdir"] == os.path.join(out, "Y1-draft-1")
    assert got["seed"] == os.path.join(bookstore.root(), "aux", "Y1-draft-1")
    assert open(os.path.join(out, "Y1-draft-1.pdf")).read() == "pdf"
    assert not [d for d in os.listdir(bookstore.root()) if d != "aux"]      # nothing in the store of books
    assert "chapter 1 (draft)" in capsys.readouterr().err


def test_a_draft_of_all_the_volumes(handbook, drafts):
    """phb build --all --draft, as scripts/ci.sh of the handbook runs it: each volume whole, with no front matter."""
    root = handbook()
    out = os.path.join(root, "out")
    assert main(["build", "--root", root, "--out", out, "--all", "--draft"]) == 0
    assert sorted(drafts) == ["Y1-draft", "Y2-draft"]
    assert all(g["draft"] and not g["record"] for g in drafts.values())
    assert drafts["Y1-draft"]["seed"] == os.path.join(bookstore.root(), "aux", "Y1-draft")
    assert "\n# " in drafts["Y1-draft"]["md"]          # the whole volume: the chapter and the appendices
    assert sorted(f for f in os.listdir(out) if f.endswith(".pdf")) == ["Y1-draft.pdf", "Y2-draft.pdf"]


def test_a_draft_of_a_chapter_needs_one_volume_and_one_of_its_chapters(handbook, capsys):
    root = handbook()
    assert main(["build", "--root", root, "--draft", "--chapter", "1"]) == 2
    assert "give one volume" in capsys.readouterr().err
    assert main(["build", "--root", root, "--volume", "Y1", "--draft", "--chapter", "9"]) == 2
    assert "Y1 has no chapter 9; its chapters are 1" in capsys.readouterr().err


def test_the_main_file_of_a_draft_has_the_preamble_and_no_front_matter(handbook):
    book = Book(handbook())
    book.collect()
    v = book.volumes[0]
    full = latex.main_tex(book, v, "0.1.0", "2026-12-19")
    draft = latex.main_tex(book, v, "0.1.0", "2026-12-19", draft=True)
    for cmd in (r"\phbcover", r"\phbtitlepage", r"\phbcopyright", r"\tableofcontents"):
        assert cmd in full and cmd not in draft
    assert draft.split(r"\begin{document}")[0] == full.split(r"\begin{document}")[0]
    assert r"\input{body.tex}" in draft
