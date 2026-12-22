"""Tests of the translated figures (phb/figlib/i18n.py, `phb figs --lang`, I006), the translated symbol tables, and the
pages of the site in another language (/vi/read/, the hreflang links, the switch of languages, home.py).

    uv run pytest tests/test_i18n_site.py
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

import pytest

from phb import figs, languages, notation, reader
from phb.__main__ import main
from phb.book import Book
from phb.check import check
from phb.figlib import i18n
from phb.refs import Ref
from phb.strings import Strings

ROOT = os.path.join(os.path.dirname(__file__), "..", "testdata", "handbook")
HOME_PY = os.path.join(os.path.dirname(__file__), "..", "site", "home.py")
SIDE = "i18n/vi/figs/Z0/z0-pairs.yaml"
TOOLS = all(shutil.which(t) for t in ("pandoc", "tectonic"))


@pytest.fixture
def copy(tmp_path):
    """A copy of the test handbook that a test may change, with Vietnamese active."""
    root = str(tmp_path / "handbook")
    shutil.copytree(ROOT, root, ignore=shutil.ignore_patterns("build", ".cache"))
    own = open(languages.path(), encoding="utf-8").read()
    open(os.path.join(root, "i18n", "languages.yaml"), "w", encoding="utf-8").write(
        own.replace("state: planned", "state: active", 1))
    return root


def write(root: str, rel: str, text: str) -> None:
    with open(os.path.join(root, rel), "w", encoding="utf-8") as f:
        f.write(text)


# ---------------------------------------------------------------------------------------------- labels
TIKZ = (r"\node[font=\small] at (0,0) {\itshape true}; \node at (1,0) {$x$}; "
        r"\node[anchor=west] at (2,0) {(a) one line}; \draw (0,0) -- (1,1) node[midway,above] {$2x$ more}; "
        r"\node at (3,0) {7}; \node at (4,0) {\{a\} set};")


def test_the_labels_of_a_tikz_figure():
    assert i18n.labels(TIKZ) == ["true", "(a) one line", "$2x$ more", r"\{a\} set"]
    assert not i18n.is_text("(a)") and not i18n.is_text("$x$ and $y$"[:3]) and i18n.is_text("Ben")


def test_a_word_in_the_text_of_a_formula_is_a_label():
    tikz = (r"\node at (0,0) {$\text{saddle}$}; \node at (1,0) {$\log_{10}\,\mathrm{off}$}; "
            r"\node at (2,0) {$\mathbf{v}\ \text{first}$}; \node at (3,0) {$\operatorname{rref} A$}; "
            r"\node at (4,0) {$\mathrm{rank}\,A$}; \node at (5,0) {$\text{tr}\,A$}; \node at (6,0) {$30\text{ km}$}; "
            r"\node at (7,0) {$\mathrm{hn} : \mathrm{Even}\; n$}; \node at (8,0) {$5\,\mathrm{V}$};")
    assert i18n.labels(tikz) == [r"$\text{saddle}$", r"$\log_{10}\,\mathrm{off}$", r"$\mathbf{v}\ \text{first}$"]
    assert i18n.math_words(r"$x\text{ years and } \textbf{span}$") == ["years", "and"]
    out = i18n.translate(tikz, {r"$\text{saddle}$": r"$\text{yên ngựa}$"})
    assert r"{$\text{yên ngựa}$}" in out and r"{$\mathrm{rank}\,A$}" in out


def test_a_translation_keeps_the_font_switches():
    out = i18n.translate(TIKZ, {"true": "đúng", "(a) one line": "(a) một dòng", "$2x$ more": "thêm $2x$"})
    assert r"{\itshape đúng}" in out and "{(a) một dòng}" in out and "{thêm $2x$}" in out
    assert "{$x$}" in out and "{7}" in out and r"{\{a\} set}" in out      # no entry: unchanged


def test_a_sidecar_keeps_words_as_words(tmp_path):
    p = tmp_path / "x.yaml"
    p.write_text('source: figs/Z0/x.py\ntrue: đúng\nno: không\n"one  line": một dòng\nempty: ""\n7: bảy\n',
                 encoding="utf-8")
    assert i18n.load(str(p)) == {"true": "đúng", "no": "không", "one line": "một dòng", "7": "bảy"}
    assert i18n.load(str(tmp_path / "none.yaml")) == {}
    p.write_text("source: mã nguồn\nsource_hash: af2b40ee\ntranslator: agent\ncompiled: đã biên dịch\n",
                 encoding="utf-8")
    assert i18n.load(str(p)) == {"source": "mã nguồn", "compiled": "đã biên dịch"}
    assert i18n.sidecar("/r", "vi", "/r/figs/S11/s11-a.py") == "/r/i18n/vi/figs/S11/s11-a.yaml"


# ---------------------------------------------------------------------------------------------- I006
def i006(root: str) -> list[str]:
    return [d.msg for d in check(Book(root, "vi")) if d.code == "I006"]


def test_the_sidecar_of_z0_checks_clean():
    assert [d for d in check(Book(ROOT, "vi")) if d.level in ("fault", "warning")] == []


def test_i006_a_label_with_no_entry(copy):
    os.remove(os.path.join(copy, SIDE))
    assert i006(copy) == ["figure z0-pairs: 1 label with no vi entry: “left over”"]


def test_i006_an_entry_with_no_label(copy):
    write(copy, SIDE, '"left over": "còn thừa"\n"nothing": "không có gì"\n')
    d = [x for x in check(Book(copy, "vi")) if x.code == "I006"]
    assert len(d) == 1 and "nothing" in d[0].msg and d[0].path == SIDE and d[0].line == 2


def test_i006_an_entry_of_a_single_letter_is_a_label(copy):
    # a column head h (hundreds) is no text for is_text, but the sidecar that translates it matches it exactly
    prog = os.path.join(copy, "figs", "Z0", "z0-pairs.py")
    text = open(prog, encoding="utf-8").read().replace(
        "{left over};\")", "{left over};\")\n    out.append(r\"\\node at (0,2) {h}; \\node at (1,2) {S};\")")
    assert "{h}" in text
    write(copy, "figs/Z0/z0-pairs.py", text)
    write(copy, SIDE, '"left over": "còn thừa"\nh: tr\nS: T\n"q": "x"\n')
    assert i18n.labels(r"\node at (0,0) {h}; \node at (1,0) {o};", {"h": "tr"}) == ["h"]
    report = {p.name: (missing, extra) for p, _, missing, extra in figs.label_report(copy, "vi", "Z0")}
    assert report["z0-pairs"] == ([], ["q"])      # h and S match their labels; q matches none


def f003(root: str) -> list[str]:
    return [f"{d.level} {d.path}:{d.line} {d.msg}" for d in check(Book(root, "vi")) if d.code == "F003"]


def test_f003_a_picture_of_the_language_that_is_missing(copy):
    os.remove(os.path.join(copy, "figs", "Z0", "z0-pairs.vi.svg"))
    assert f003(copy) == [f"fault {SIDE}:0 figure z0-pairs: the picture figs/Z0/z0-pairs.vi.svg beside the program "
                          "is missing"] and i006(copy) == []


def test_f003_a_picture_of_the_language_follows_its_sidecar(copy):
    """The record of a picture of a language has the sha256 of its sidecar: an edit of the sidecar with no new
    drawing is a fault. A record with no hash of the sidecar (phb 0.1.6 and before) is one warning for the
    volume."""
    assert f003(copy) == []
    write(copy, SIDE, '"left over": "dư một"\n')
    assert f003(copy) == [f"fault {SIDE}:0 figure z0-pairs: the picture figs/Z0/z0-pairs.vi.svg was drawn from "
                          "another version of its sidecar: the sidecar hash in its record is not the hash of the "
                          "sidecar"]
    shown = os.path.join(copy, "figs", "Z0", "z0-pairs.vi.svg")
    text = open(shown, encoding="utf-8").read()
    write(copy, "figs/Z0/z0-pairs.vi.svg", re.sub(r', "sidecar": "[0-9a-f]+"', "", text))
    assert f003(copy) == [f"warning {SIDE}:1 1 picture of figs/Z0/ in vi has no hash of the sidecar in the record, "
                          "so phb cannot tell whether the pictures follow their sidecars"]
    # phb figs --rehash writes the hash of the sidecar into the record, and changes nothing else
    assert figs.rehash(copy, "Z0") == ["figs/Z0/z0-pairs.vi.svg"] and figs.rehash(copy, "Z0") == []
    after = open(shown, encoding="utf-8").read()
    assert f003(copy) == [] and figs.METAEL.sub("", after) == figs.METAEL.sub("", text) != after
    p = next(p for p in figs.programs(copy, "Z0") if p.name == "z0-pairs")
    side = hashlib.sha256('"left over": "dư một"\n'.encode()).hexdigest()
    assert figs.record(copy, p, {}, "", ".vi").sidecar == side
    assert figs.record(copy, p, {}).sidecar == "" and '"sidecar"' not in figs.record(copy, p, {}).json()


def test_i006_runs_the_programs_of_a_volume_only_when_its_figures_or_sidecars_changed(copy, monkeypatch):
    """The labels of the figures of a translated volume come from check_store()/figlabels/ while nothing of
    figs/<code>/, of its sidecars or of phb changed: an edit of a chapter runs no figure program."""
    from phb import check as checkmod

    monkeypatch.setenv("PHB_NO_CHECK_CACHE", "1")          # the whole check runs; only the labels come from the store
    runs = []
    real = figs.label_report
    monkeypatch.setattr(figs, "label_report", lambda *a, **k: runs.append(a[2]) or real(*a, **k))
    write(copy, SIDE, '"left over": "còn thừa"\n"nothing": "không có gì"\n')
    first = [x for x in check(Book(copy, "vi")) if x.code == "I006"]
    assert runs == ["Z0"] and len(first) == 1 and first[0].line == 2
    chapter = next(os.path.join(d, n) for d, _, ns in os.walk(os.path.join(copy, "i18n", "vi")) for n in ns
                   if n.endswith(".md") and "figs" not in d)
    with open(chapter, "a", encoding="utf-8") as f:
        f.write("\nMột dòng mới.\n")
    assert [x for x in check(Book(copy, "vi")) if x.code == "I006"] == first and runs == ["Z0"]
    write(copy, SIDE, '"left over": "còn thừa"\n')         # the sidecar changed: the programs run again
    assert i006(copy) == [] and runs == ["Z0", "Z0"]
    prog = os.path.join(copy, "figs", "Z0", "z0-pairs.py")
    write(copy, "figs/Z0/z0-pairs.py", open(prog, encoding="utf-8").read() + "\n")
    assert "z0-pairs" in " ".join(f003(copy)) and runs == ["Z0", "Z0", "Z0"]      # the picture is stale now
    kit = 'import os, sys\nsys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "Y9"))\n'
    write(copy, "figs/Z0/_z0kit.py", kit)         # as d3kit.py of D3, which imports from figs/D1/
    i006(copy)
    assert len(runs) == 4
    os.makedirs(os.path.join(copy, "figs", "Y9"))
    write(copy, "figs/Y9/_y9.py", "X = 1\n")      # a helper of that other volume changed: the programs run again
    i006(copy)
    assert len(runs) == 5
    i006(copy)
    assert len(runs) == 5
    assert os.listdir(os.path.join(checkmod.check_store(), "figlabels"))


def test_i005_in_a_sidecar(copy):
    write(copy, SIDE, '"left over": "côn thừa"\n')               # not in NFC
    assert any(d.code == "I005" and d.path == SIDE for d in check(Book(copy, "vi")))


@pytest.mark.skipif(not TOOLS, reason="needs pandoc and tectonic")
def test_figs_draws_the_vietnamese_pictures(copy, capsys):
    cache = os.path.join(copy, ".cache", "figs", "Z0")
    assert main(["figs", "--root", copy, "--volume", "Z0", "--lang", "vi", "--force"]) == 0
    assert "1 figures drawn with the labels of vi" in capsys.readouterr().err
    vi = os.path.join(cache, "z0-pairs.vi.svg")
    assert os.path.exists(os.path.join(cache, "z0-pairs.vi.pdf")) and os.path.exists(vi)
    assert open(vi).read() != open(os.path.join(cache, "z0-pairs.svg")).read()
    assert not os.path.exists(os.path.join(cache, "z0-gnomons.vi.svg"))      # no sidecar: English only
    shown = os.path.join(copy, "figs", "Z0", "z0-pairs.vi.svg")                # beside the English picture
    english = open(os.path.join(copy, "figs", "Z0", "z0-pairs.svg"), encoding="utf-8").read()
    text = open(shown, encoding="utf-8").read()
    assert 'id="m3-figure"' in text and text != english
    assert figs.stale(copy, next(p for p in figs.programs(copy, "Z0") if p.name == "z0-pairs"), ".vi") == ""
    assert not os.path.exists(os.path.join(copy, "figs", "Z0", "z0-gnomons.vi.svg"))
    assert figs.run(copy, "Z0", lang="vi") == (0, [])                          # current
    write(copy, SIDE, '"left over": "dư một"\n')
    assert figs.run(copy, "Z0", lang="vi") == (1, [])
    os.remove(os.path.join(copy, SIDE))
    assert figs.run(copy, "Z0", lang="vi") == (0, [])
    assert not os.path.exists(vi) and not os.path.exists(shown)               # its sidecar went away


# ---------------------------------------------------------------------------------------------- works cited
def test_the_languages_whose_pictures_figs_draws(copy):
    assert figs.picture_langs(copy) == ["vi"]                                   # active, with i18n/vi/figs/
    assert figs.picture_langs(ROOT) == []                                       # vi is only planned there
    shutil.rmtree(os.path.join(copy, "i18n", "vi", "figs"))
    assert figs.picture_langs(copy) == []


@pytest.mark.skipif(not TOOLS, reason="needs pandoc and tectonic")
def test_figs_with_no_lang_keeps_the_vietnamese_pictures_current(copy, capsys):
    """A change of a program (or of a helper that it imports) made the Vietnamese picture stale until someone ran
    `phb figs --lang vi`. Now `phb figs` with no --lang draws it again too; `--lang en` draws only English."""
    pairs = next(p for p in figs.programs(copy, "Z0") if p.name == "z0-pairs")
    assert main(["figs", "--root", copy, "--volume", "Z0", "--force"]) == 0
    assert "1 figures drawn with the labels of vi" in capsys.readouterr().err
    assert figs.stale(copy, pairs, ".vi") == ""
    prog = os.path.join(copy, "figs", "Z0", "z0-pairs.py")
    write(copy, "figs/Z0/z0-pairs.py", open(prog, encoding="utf-8").read() + "\n# a change\n")
    pairs = next(p for p in figs.programs(copy, "Z0") if p.name == "z0-pairs")
    assert main(["figs", "--root", copy, "--volume", "Z0", "--lang", "en"]) == 0
    assert "labels of vi" not in capsys.readouterr().err
    assert figs.stale(copy, pairs, ".vi") != ""
    assert main(["figs", "--root", copy, "--volume", "Z0"]) == 0
    assert "1 figures drawn with the labels of vi" in capsys.readouterr().err
    assert figs.stale(copy, pairs, ".vi") == ""


@pytest.mark.skipif(not TOOLS, reason="needs pandoc and tectonic")
def test_phb_figs_does_not_draw_a_picture_that_is_current_by_its_record(copy, capsys, monkeypatch):
    """After a new pin the cache has no drawing of this phb, but the records of the pictures are current (`phb figs
    --rehash`). `phb figs` drew each figure of the volume again: 130 in English for F3, and then the Vietnamese ones
    (issue #106). A build still draws them, because it needs the PDF."""
    figdir = os.path.join(copy, "figs", "Z0")

    def pictures() -> dict[str, str]:
        return {n: open(os.path.join(figdir, n), encoding="utf-8").read() for n in sorted(os.listdir(figdir))
                if n.endswith(".svg")}

    def run(*more) -> str:
        assert main(["figs", "--root", copy, "--volume", "Z0", *more]) == 0
        return capsys.readouterr().err

    figs.rehash(copy, "Z0")
    before = pictures()
    assert sorted(before) == ["z0-gnomons.svg", "z0-pairs.svg", "z0-pairs.vi.svg"]
    compiled, real = [], figs.compile_tikz
    monkeypatch.setattr(figs, "compile_tikz", lambda c, items, *a: compiled.extend(n for n, _ in items)
                        or real(c, items, *a))
    err = run()
    assert compiled == [] and pictures() == before
    assert "0 figures drawn, 0 failed, 2 not in the cache but current" in err
    assert "0 figures drawn with the labels of vi (the sidecars of i18n/), 0 failed, 1 not in the cache" in err
    # an old drawing in the cache does not come before the picture beside the program on the web pages
    cache = os.path.join(copy, ".cache", "figs", "Z0")
    os.makedirs(cache, exist_ok=True)
    for name in before:
        write(cache, name, "<svg>an old drawing</svg>")
        write(cache, name[:-4] + ".pdf", "old")
        write(cache, name[:-4] + ".hash", "old")
    run()
    assert compiled == [] and pictures() == before and os.listdir(cache) == []
    # the labels of the text go into a record with other labels, with no new drawing
    for name, labels in (("z0-pairs.svg", '["fig:old"]'), ("z0-pairs.vi.svg", "[]")):
        write(copy, f"figs/Z0/{name}", re.sub(r'"labels": \[[^]]*\]', f'"labels": {labels}', before[name]))
    run()
    assert compiled == []
    assert {n: figs.METAEL.sub("", t) for n, t in pictures().items()} == {
        n: figs.METAEL.sub("", t) for n, t in before.items()}
    pairs = next(p for p in figs.programs(copy, "Z0") if p.name == "z0-pairs")
    assert figs.label_drift(pairs, figs.uses(copy, "Z0")) == []
    # a picture whose sidecar changed, or that has no hash of its sidecar, is drawn, and only that one
    write(copy, "figs/Z0/z0-pairs.vi.svg", re.sub(r', "sidecar": "[0-9a-f]+"', "", before["z0-pairs.vi.svg"]))
    assert "1 figures drawn with the labels of vi" in run() and compiled == ["z0-pairs.vi"]
    write(copy, SIDE, '"left over": "dư một"\n')
    assert "1 figures drawn with the labels of vi" in run() and compiled == ["z0-pairs.vi"] * 2
    # --force draws all, and figs.run, which a build calls, draws what the cache lacks
    compiled.clear()
    run("--force", "--lang", "en")
    assert sorted(compiled) == ["z0-gnomons", "z0-pairs"]
    shutil.rmtree(os.path.join(copy, ".cache"))
    figs.prune_store(days=0)
    assert figs.run(copy, "Z0") == (2, [])


def test_the_words_of_a_reference_follow_the_language():
    three = Ref("g", {"type": "book", "authors": ["R. Graham", "D. Knuth", "O. Patashnik"], "title": "CM",
                      "edition": 2, "publisher": "AW", "year": 1994}, "")
    two = Ref("h", {"type": "thesis", "authors": ["A. B", "C. D"], "title": "T", "school": "MIT", "year": 1990}, "")
    assert three.short == "Graham et al. 1994" and two.short == "B and D 1990"
    assert "2nd edition." in three.cite() and "PhD thesis, MIT." in two.cite()
    vi = Strings("vi")
    assert three.short_in(vi) == "Graham và cs. 1994" and two.short_in(vi) == "B và D 1990"
    assert "R. Graham, D. Knuth và O. Patashnik." in three.cite(vi) and "Ấn bản thứ 2." in three.cite(vi)
    assert "Luận án tiến sĩ, MIT." in two.cite(vi)


@pytest.mark.parametrize("authors, en, vi", [
    (["Gaia Collaboration", "A. Vallenari", "A. G. A. Brown"], "Gaia Collaboration et al.",
     "Gaia Collaboration và cs."),
    (["Event Horizon Telescope Collaboration"], "Event Horizon Telescope Collaboration",
     "Event Horizon Telescope Collaboration"),
    (["W. B. Atwood", "Fermi LAT Collaboration"], "Atwood and Fermi LAT Collaboration",
     "Atwood và Fermi LAT Collaboration"),
    (["Saturn V Flight Evaluation Working Group"], "Saturn V Flight Evaluation Working Group",
     "Saturn V Flight Evaluation Working Group"),
    (["phyphox team"], "phyphox team", "phyphox team"),
    (["J. H. J. de Bruijne", "A. Collaborator", "B. Teamer"], "de Bruijne et al.", "de Bruijne và cs."),
])
def test_a_group_as_author_keeps_its_whole_name(authors, en, vi):
    """The citation of vallenari2023 was "Collaboration et al. 2023" (issue #107)."""
    r = Ref("k", {"type": "article", "authors": authors, "title": "T", "journal": "J", "year": 2023}, "")
    assert r.short == f"{en} 2023" and r.short_in(Strings("vi")) == f"{vi} 2023"
    assert r.cite().startswith(authors[0]) and r.cite(Strings("vi")).startswith(authors[0])


# ---------------------------------------------------------------------------------------------- symbol tables
def test_a_translated_symbol_table():
    md = "| Ký hiệu | Ý nghĩa | Mục |\n|---|---|---|\n| $n$ | một số | @sec:even |\n"
    assert notation.tables(md) == []
    assert notation.tables(md, translated=True) == [(3, "$n$", "một số", ["sec:even"])]
    other = "| A | B | C |\n|---|---|---|\n| 1 | 2 | 3 |\n"
    assert notation.tables(other, translated=True) == []                       # no section refs: not a symbol table


# ---------------------------------------------------------------------------------------------- the reader
EN = reader.Alt("en", "English", "/read/", "/")
VI = reader.Alt("vi", "Tiếng Việt", "/vi/read/", "/vi/", {"Z0"})


def test_the_same_page_in_each_language():
    pairs = reader.alternates([EN, VI], "/read/", "/read/z0/parity/", "Z0")
    assert [(a.lang, u) for a, u in pairs] == [("en", "/read/z0/parity/"), ("vi", "/vi/read/z0/parity/")]
    assert [a.lang for a, _ in reader.alternates([EN, VI], "/read/", "/read/a1/", "A1")] == ["en"]
    head = reader.head_links(pairs, "https://x")
    assert '<link rel="alternate" hreflang="vi" href="https://x/vi/read/z0/parity/">' in head
    assert head.endswith('<link rel="alternate" hreflang="x-default" href="https://x/read/z0/parity/">')
    assert reader.head_links(pairs[:1], "https://x") == ""


def test_the_switch_of_languages():
    def s(key, **kw):
        return {"site.languages": "Languages"}[key]
    pairs = reader.alternates([EN, VI], "/read/", "/read/z0/", "Z0")
    nav = reader.switcher([EN, VI], pairs, "en", s)
    assert nav == ('<nav class="langs" aria-label="Languages"><a href="/vi/read/z0/" hreflang="vi" lang="vi">'
                   'Tiếng Việt</a></nav>')
    # a page that the other language does not have links to its home page
    nav = reader.switcher([EN, VI], reader.alternates([EN, VI], "/read/", "/read/a1/", "A1"), "en", s)
    assert 'href="/vi/"' in nav
    assert reader.switcher([EN], pairs[:1], "en", s) == ""


def test_an_english_part_in_a_translated_page():
    out = reader.in_english('<h1>Title</h1>\n<div class="untranslated">\n<p>Chưa dịch</p>\n</div>', "vi")
    assert out.startswith('<div lang="en">') and '<div class="untranslated" lang="vi">' in out


def _page(root, rel: str, url: str, others: list[tuple[str, str]]) -> str:
    """Write a page of a reader at `rel` (under `root`), with the links of a page `url` and its `others`."""
    links = "".join(f'<link rel="alternate" hreflang="{lang}" href="https://x{u}">\n' for lang, u in others)
    links += f'<link rel="alternate" hreflang="x-default" href="https://x{others[0][1]}">\n'
    nav = "".join(f'<a href="{u}" hreflang="{lang}" lang="{lang}">{lang}</a>' for lang, u in others if u != url)
    text = f"<head>{links}</head><body><nav>{nav}</nav></body>\n"
    path = root / rel / "index.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return text


def test_a_page_that_one_language_does_not_have(tmp_path):
    """The Vietnamese S16 had an appendix Notation and the English S16 had none: the switch of the Vietnamese page
    linked /read/s16/notation/, which the site check found broken. Now it links the English home page."""
    en, vi = tmp_path / "read", tmp_path / "vi" / "read"
    both = [("en", "/read/z0/parity/"), ("vi", "/vi/read/z0/parity/")]
    keep_en = _page(en, "z0/parity", "/read/z0/parity/", both)
    keep_vi = _page(vi, "z0/parity", "/vi/read/z0/parity/", both)
    _page(vi, "z0/notation", "/vi/read/z0/notation/", [("en", "/read/z0/notation/"), ("vi", "/vi/read/z0/notation/")])
    assert reader.fix_alternates([EN, VI], {"en": str(en), "vi": str(vi)}) == 1
    page = (vi / "z0" / "notation" / "index.html").read_text(encoding="utf-8")
    assert '<a href="/" hreflang="en" lang="en">' in page and "/read/z0/notation/" not in page
    assert 'rel="alternate"' not in page                    # one language left: no alternates at all
    assert (en / "z0" / "parity" / "index.html").read_text(encoding="utf-8") == keep_en
    assert (vi / "z0" / "parity" / "index.html").read_text(encoding="utf-8") == keep_vi
    assert reader.fix_alternates([EN, VI], {"en": str(en), "vi": str(vi)}) == 0      # a second pass changes nothing


def _hreflang_targets(site) -> list[tuple[str, str]]:
    """Each link of a page of the readers to a page of a reader in another language, as (page, URL path)."""
    import re
    import urllib.parse
    out = []
    for p in site.rglob("index.html"):
        text = p.read_text(encoding="utf-8")
        for href in re.findall(r'<a href="([^"]*)" hreflang=', text) + re.findall(r'hreflang="[^"]+" href="([^"]*)"',
                                                                                  text):
            path = urllib.parse.urlsplit(href).path
            if "/read/" in path:
                out.append((str(p.relative_to(site)), path))
    return out


@pytest.fixture
def vi_site(copy, tmp_path):
    return _vi_site(copy, tmp_path)


def _vi_site(copy, tmp_path):
    if not shutil.which("pandoc"):
        pytest.skip("needs pandoc")
    s = tmp_path / "site"
    (s / "shell" / "layout").mkdir(parents=True)
    (s / "shell" / "layout" / "page.html").write_text(
        '<!doctype html><html lang="{{lang}}"><head><title>{{title}}</title>{{alternates}}'
        '<link rel="preload" href="/fonts/{{font}}.woff2"></head><body><a href="{{home}}">{{home_label}}</a>'
        "{{languages}}<main>{{body}}</main><footer>{{byline}} {{licence}}</footer></body></html>\n")
    if TOOLS:
        assert main(["figs", "--root", copy, "--lang", "vi"]) == 0
    assert main(["site", "pages", "--site", str(s), "--root", copy, "--downloads", "no"]) in (0, 1)
    return s / "site"


def test_the_vietnamese_pages(vi_site):
    en = sorted(str(p.relative_to(vi_site / "read")) for p in (vi_site / "read").rglob("index.html"))
    vi = sorted(str(p.relative_to(vi_site / "vi" / "read")) for p in (vi_site / "vi" / "read").rglob("index.html"))
    assert vi == en and "z0/parity/index.html" in vi
    page = (vi_site / "vi" / "read" / "z0" / "parity" / "index.html").read_text(encoding="utf-8")
    assert '<html lang="vi">' in page and 'href="/fonts/libertinus-serif-vi-regular.woff2"' in page
    assert 'hreflang="x-default" href="https://physics3.tamnd.com/read/z0/parity/"' in page
    assert '<a href="/read/z0/parity/" hreflang="en" lang="en">English</a>' in page
    assert '<a href="/vi/">Physics 3.0, trang chủ</a>' in page and "Tác giả Duc-Tam Nguyen." in page
    assert 'class="i18n-note"' in page                                       # the translation is a draft
    english = (vi_site / "read" / "z0" / "parity" / "index.html").read_text(encoding="utf-8")
    assert '<a href="/vi/read/z0/parity/" hreflang="vi" lang="vi">Tiếng Việt</a>' in english
    assert "By Duc-Tam Nguyen." in english and 'class="i18n-note"' not in english
    targets = _hreflang_targets(vi_site)
    assert targets and all((vi_site / t.lstrip("/") / "index.html").is_file() for _, t in targets)
    data = json.loads((vi_site / "vi" / "read" / "volumes.json").read_text())
    assert data["lang"] == "vi" and data["volumes"][0]["url"] == "/vi/read/z0/"
    if TOOLS:
        def svg(folder):
            text = "".join(p.read_text(encoding="utf-8") for p in folder.rglob("index.html"))
            return re.search(r'<svg [^>]*data-fig="z0-pairs".*?</svg>', text, flags=re.S).group(0)
        assert svg(vi_site / "vi" / "read" / "z0") != svg(vi_site / "read" / "z0")    # the labels of vi
        assert not (vi_site / "vi" / "read" / "z0" / "figs").exists()


def test_a_figure_without_labels_of_the_language_links_the_english_file(copy, tmp_path, monkeypatch):
    """A picture too large for the page stays a file, and a Vietnamese page links the English file when the bytes
    are the same, so the site has one copy."""
    monkeypatch.setenv("PHB_INLINE_FIG_MAX", "1")
    vi_site = _vi_site(copy, tmp_path)
    en = vi_site / "read" / "z0" / "figs" / "z0-gnomons.svg"
    assert en.is_file() and not (vi_site / "vi" / "read" / "z0" / "figs" / "z0-gnomons.svg").exists()
    pages = "".join(p.read_text(encoding="utf-8") for p in (vi_site / "vi" / "read" / "z0").rglob("index.html"))
    assert '<img src="/read/z0/figs/z0-gnomons.svg"' in pages and "/vi/read/z0/figs/z0-gnomons.svg" not in pages


def test_a_caption_that_starts_with_a_letter_in_parentheses(copy, tmp_path):
    """Pandoc reads a caption that starts with "(a) " as an ordered list. The figure keeps the whole caption, with
    its "(a)", in each language (issue #77: the caption was empty)."""
    caps = {"content/Z0-even-and-odd/01-parity/index.md":
            ("Seven dots in pairs. Three pairs form, and one dot is left over.",
             "(a) Seven dots in pairs. (b) Three pairs form, and one dot is left over."),
            "i18n/vi/Z0-even-and-odd/01-parity/index.md":
            ("Bảy chấm xếp thành cặp. Ta có ba cặp, và còn thừa một chấm.",
             "(a) Bảy chấm xếp thành cặp. (b) Ta có ba cặp, và còn thừa một chấm.")}
    for rel, (old, new) in caps.items():
        text = open(os.path.join(copy, rel), encoding="utf-8").read()
        assert old in text
        write(copy, rel, text.replace(old, new))
    vi_site = _vi_site(copy, tmp_path)
    for lang, (_, new) in zip(("en", "vi"), caps.values(), strict=True):
        page = vi_site / ("read" if lang == "en" else "vi/read") / "z0" / "parity" / "index.html"
        cap = re.search(r'<figure id="fig-pairs".*?<figcaption>(.*?)</figcaption>', page.read_text(encoding="utf-8"),
                        flags=re.S).group(1)
        assert new in cap, (lang, cap)


def test_the_vietnamese_pages_fall_back_to_english(copy, tmp_path):
    if not shutil.which("pandoc"):
        pytest.skip("needs pandoc")
    shutil.rmtree(os.path.join(copy, "i18n", "vi", "Z0-even-and-odd", "01-parity"))
    s = tmp_path / "site"
    (s / "shell").mkdir(parents=True)
    assert main(["site", "pages", "--site", str(s), "--root", copy, "--downloads", "no"]) in (0, 1)
    page = (s / "site" / "vi" / "read" / "z0" / "parity" / "index.html").read_text(encoding="utf-8")
    assert '<div lang="en">' in page and '<div class="untranslated" lang="vi">' in page


def _sign(root: str, rel: str) -> None:
    """Make the symbol table of a summary a table of another kind, with the same third column."""
    text = open(os.path.join(root, rel), encoding="utf-8").read()
    write(root, rel, text.replace("| Symbol | Meaning | Section |", "| Sign | Sense | Where |"))


def _site(root: str, tmp_path):
    s = tmp_path / "site"
    (s / "shell").mkdir(parents=True)
    assert main(["site", "pages", "--site", str(s), "--root", root, "--downloads", "no"]) in (0, 1)
    return s / "site"


def test_a_table_that_is_not_a_symbol_table_in_english(copy, tmp_path):
    """The case of S16: a summary has a table | Fact | Label | Section |, and its translation | Sự kiện | Nhãn | Mục |
    was read as a symbol table, so Vietnamese had an appendix Notation that English did not have."""
    if not shutil.which("pandoc"):
        pytest.skip("needs pandoc")
    for ch in ("01-parity", "02-odd-sums"):
        _sign(copy, f"content/Z0-even-and-odd/{ch}/summary.md")
    assert notation.collect(Book(copy, "vi").volume("Z0")) == []
    site = _site(copy, tmp_path)
    assert not (site / "read" / "z0" / "notation").exists() and not (site / "vi" / "read" / "z0" / "notation").exists()


def test_a_notation_page_only_in_english(copy, tmp_path):
    """When one language has a page that the other has not, the links to the other language go to its home page."""
    if not shutil.which("pandoc"):
        pytest.skip("needs pandoc")
    _sign(copy, "content/Z0-even-and-odd/02-odd-sums/summary.md")
    rel = "i18n/vi/Z0-even-and-odd/01-parity/summary.md"
    text = open(os.path.join(copy, rel), encoding="utf-8").read()
    write(copy, rel, "\n".join(ln for ln in text.split("\n") if not ln.startswith("|")))     # no table
    site = _site(copy, tmp_path)
    assert not (site / "vi" / "read" / "z0" / "notation").exists()
    page = (site / "read" / "z0" / "notation" / "index.html").read_text(encoding="utf-8")
    assert '<a href="/vi/" hreflang="vi" lang="vi">' in page and "/vi/read/z0/notation/" not in page
    targets = _hreflang_targets(site)
    assert targets and all((site / t.lstrip("/") / "index.html").is_file() for _, t in targets)


# ---------------------------------------------------------------------------------------------- home.py
def test_the_vietnamese_home_page(tmp_path):
    """home.py puts a card for each volume on the shelf of its stage. The Vietnamese page also shows the volumes that
    are only in English yet, and each card links the same volume in the other language."""
    page = tmp_path / "index.html"
    shell = ("<head><!-- shelf:css --></head>\n<!-- shelf:books --><p>Đọc các tập</p><!-- /shelf:books -->\n"
             "<!-- shelf:next --><!-- /shelf:next -->\n")
    page.write_text(shell, encoding="utf-8")

    def vol(code, title, url, level, **kw):
        return {"code": code, "title": title, "url": url, "first": url + "preface/", "level": level,
                "level_name": level, "status": "Complete, 2 chapters",
                "cover_html": f'<span class="cover">{code}</span>',
                "files": {}, "written": [], **kw}
    en = {"lang": "en", "css": "/read/covers-1.css",
          "volumes": [vol("S1", "Numbers to 100", "/read/s1/", "elementary"),
                      vol("A1", "Linear Algebra", "/read/a1/", "undergraduate", files={"pdf": "https://x/A1.pdf"})],
          "next": [{"code": "A2", "title": "Advanced Linear Algebra", "shelf": "A", "level": "undergraduate"},
                   {"code": "S3", "title": "Multiplying", "shelf": "S", "level": "elementary", "cloth": "7B2D1F"},
                   {"code": "S4", "title": "Big", "shelf": "S", "level": "elementary", "cloth": "x;}"}]}
    vi = {"lang": "vi", "css": "/vi/read/covers-1.css",
          "volumes": [vol("S1", "Các số đến 100", "/vi/read/s1/", "elementary", status="Đủ 2 chương")], "next": []}
    (tmp_path / "en.json").write_text(json.dumps(en), encoding="utf-8")
    (tmp_path / "vi.json").write_text(json.dumps(vi), encoding="utf-8")
    subprocess.run([sys.executable, HOME_PY, str(page), str(tmp_path / "vi.json"), str(tmp_path / "en.json")],
                   check=True, capture_output=True)
    out = page.read_text(encoding="utf-8")
    assert '<link rel="stylesheet" href="/vi/read/covers-1.css">' in out and "Đọc các tập" not in out
    assert out.index('id="shelf-school"') < out.index("Các số đến 100") < out.index('id="shelf-university"')
    assert '<a href="/vi/read/s1/preface/">Đọc</a>' in out and "Đủ 2 chương" in out
    assert '<a href="/read/s1/" hreflang="en" lang="en">English</a>' in out
    # A1 is only in English: its title says so, it links the English reader, and it is not translated yet
    assert '<a href="/read/a1/" lang="en">Linear Algebra</a>' in out and "Chưa dịch" in out
    assert '<a href="/read/a1/preface/">Đọc bằng tiếng Anh</a>' in out
    assert '<a href="https://x/A1.pdf" lang="en">PDF</a>' in out
    # the volumes that come next, named in English
    assert '<li class="spine shelf-A"><span class="spine-code">A2</span><span class="spine-title" lang="en">' in out
    assert '<li class="spine shelf-S cloth-S3"><span class="spine-code">S3</span>' in out
    assert '<li class="spine shelf-S"><span class="spine-code">S4</span>' in out        # not a colour: no class
    assert "style=" not in out

    page.write_text(shell, encoding="utf-8")
    subprocess.run([sys.executable, HOME_PY, str(page), str(tmp_path / "en.json"), str(tmp_path / "vi.json")],
                   check=True, capture_output=True)
    out = page.read_text(encoding="utf-8")
    assert '<a href="/vi/read/s1/" hreflang="vi" lang="vi">Tiếng Việt</a>' in out
    assert '<span class="spine-title">Advanced Linear Algebra</span>' in out and "Chưa dịch" not in out
