"""Tests of a translated book: the Vietnamese files of Z0 in testdata/handbook/i18n/vi, the fallback to English for a
file with no translation, the checks of `phb check --lang vi` (I001, I002, I004, I005), the copyright notes and the
Vietnamese order of the index.

    uv run pytest tests/test_translation.py
"""

from __future__ import annotations

import os
import shutil
import unicodedata
import zipfile

import pytest

from phb import index, languages, latex
from phb.__main__ import main
from phb.book import Book, out_name
from phb.check import check
from phb.content import source_hash

ROOT = os.path.join(os.path.dirname(__file__), "..", "testdata", "handbook")
VI = "i18n/vi/Z0-even-and-odd"
HOME = f"{VI}/01-parity/01-even-and-odd.md"


@pytest.fixture
def copy(tmp_path):
    """A copy of the test handbook that a test may change."""
    root = str(tmp_path / "handbook")
    shutil.copytree(ROOT, root)
    return root


def edit(root: str, rel: str, old: str, new: str) -> None:
    p = os.path.join(root, rel)
    text = open(p, encoding="utf-8").read()
    assert old in text, old
    with open(p, "w", encoding="utf-8") as f:
        f.write(text.replace(old, new, 1))


def faults(root: str) -> list[tuple[str, str]]:
    d = check(Book(root, "vi"))
    return [(x.code, x.path) for x in d if x.level == "fault"]


def warnings(root: str) -> list[tuple[str, str]]:
    d = check(Book(root, "vi"))
    return [(x.code, x.path) for x in d if x.level == "warning"]


def test_the_translation_of_z0_checks_clean():
    d = check(Book(ROOT, "vi"))
    assert [x for x in d if x.level in ("fault", "warning")] == []


def test_a_translated_book_falls_back_to_english():
    book = Book(ROOT, "vi")
    v = book.volume("Z0")
    assert v.lang == "vi" and v.title == "Chẵn và lẻ"
    assert v.chapters[0].title == "Tính chẵn lẻ"
    assert v.chapters[1].title == "Sums of odd numbers"                      # no chapter.yaml in Vietnamese
    home = v.chapters[0].sections[0]
    assert home.rel == HOME and home.source == "content/Z0-even-and-odd/01-parity/01-even-and-odd.md"
    assert not home.fallback
    sums = v.chapters[0].sections[1]
    assert sums.fallback and sums.rel.startswith("content/")
    assert v.translation["draft"] == 8 and v.translation["missing"] == 13 and v.translation["total"] == 21
    assert out_name(v, "1.0.0") == "Z0-even-and-odd-1.0.0-vi"
    assert out_name(Book(ROOT).volume("Z0"), "1.0.0") == "Z0-even-and-odd-1.0.0"
    md = book.markdown(v)[0]
    assert md.count("Chưa dịch") == 10      # 12 English Markdown files, but the solutions go to the appendix
    assert "số chẵn" in md and "an số chẵn" not in md
    assert "an even number" in md                                 # a concept in an English file keeps its English term


def test_the_copyright_page_of_a_draft_translation():
    book = Book(ROOT, "vi")
    lines = latex.copyright_text(book, book.volume("Z0"), "1.0.0", "2026-12-15")
    assert "Bản dịch này là bản nháp. Người duyệt chưa đọc lại bản dịch." in lines
    assert any("13 trong 21 tệp" in ln for ln in lines)
    english = Book(ROOT)
    assert not any("dịch" in ln or "translat" in ln for ln in latex.copyright_text(
        english, english.volume("Z0"), "1.0.0", "2026-12-15"))


def test_i001_a_changed_structure(copy):
    edit(copy, HOME, "::: pitfall pit:zero-even", "::: pitfall pit:zero")
    assert ("I001", HOME) in faults(copy)


def test_i001_says_when_english_changed(copy):
    en = "content/Z0-even-and-odd/01-parity/01-even-and-odd.md"
    edit(copy, en, "::: pitfall pit:zero-even", "::: pitfall pit:zero")
    d = [x for x in check(Book(copy, "vi")) if x.code == "I001" and x.path == HOME]
    assert d and "the English file changed since the translation (source_hash 2fbb6f33, now " in d[0].hint
    assert f"git log -p {en}" in d[0].hint


def test_i001_is_a_warning_when_english_changed(copy, capsys):
    en = "content/Z0-even-and-odd/01-parity/01-even-and-odd.md"
    edit(copy, en, "::: pitfall pit:zero-even", "::: pitfall pit:zero")
    # an English fix does not break the check of the language: the file is behind, and a release leaves it out
    assert ("I001", HOME) in warnings(copy) and ("I001", HOME) not in faults(copy)
    assert main(["check", "--root", copy, "--lang", "vi", "--no-web"]) == 0
    err = capsys.readouterr().err
    assert "0 faults" in err and "; 1 file behind English (Z0 1)" in err
    # a wrong source stays a fault
    edit(copy, HOME, "source: content/Z0-even-and-odd/01-parity/01-even-and-odd.md",
         "source: content/Z0-even-and-odd/01-parity/02-sums.md")
    assert ("I001", HOME) in faults(copy)


def test_i001_a_kept_key_of_a_chapter_yaml_behind_english(copy):
    en, rel = "content/Z0-even-and-odd/01-parity/chapter.yaml", f"{VI}/01-parity/chapter.yaml"
    edit(copy, en, "budget: 10", "budget: 12")
    assert ("I001", rel) in warnings(copy) and ("I001", rel) not in faults(copy)


def test_i001_a_dropped_block(copy):
    edit(copy, HOME, "::: note {for=parents}\nHãy đưa cho con một nắm cúc áo và bảo con xếp thành cặp. Hãy nói về "
         "chiếc cúc còn thừa, hoặc về lý do không có chiếc nào thừa.\n:::\n", "")
    assert ("I001", HOME) in faults(copy)


def test_i001_a_changed_attribute(copy):
    edit(copy, HOME, "::: note {for=parents}", "::: note {for=teachers}")
    assert ("I001", HOME) in faults(copy)


def test_the_alt_text_of_a_figure_is_translated(copy):
    rel = f"{VI}/01-parity/index.md"
    edit(copy, rel, 'alt="Bảy chấm:', 'alt="Có bảy chấm:')
    assert ("I001", rel) not in faults(copy)
    alt = "Có bảy chấm: ba cặp trong ba khung, và một chấm đứng riêng bên phải, với chữ còn thừa."
    edit(copy, rel, f' alt="{alt}"', "")
    assert ("I001", rel) not in faults(copy)


def test_i001_a_lost_reference(copy):
    edit(copy, HOME, "theo @thm:even-or-odd[(b)]", "theo định lý trên")
    assert ("I001", HOME) in faults(copy)


def test_i001_the_front_matter(copy):
    edit(copy, HOME, "source: content/Z0-even-and-odd/01-parity/01-even-and-odd.md",
         "source: content/Z0-even-and-odd/01-parity/02-sums.md")
    assert ("I001", HOME) in faults(copy)


def test_a_translated_volume_may_have_a_description(copy):
    rel = f"{VI}/volume.yaml"
    edit(copy, rel, 'reviewed_by: ""\n', 'reviewed_by: ""\ndescription: >\n  Cuốn sách nói về số chẵn\n  và số lẻ.\n')
    assert ("I001", rel) not in faults(copy)
    assert Book(copy, "vi").volume("Z0").description == "Cuốn sách nói về số chẵn và số lẻ."
    assert Book(copy).volume("Z0").description == ""


def test_i001_a_description_in_a_chapter_yaml(copy):
    rel = f"{VI}/01-parity/chapter.yaml"
    with open(os.path.join(copy, rel), "a", encoding="utf-8") as f:
        f.write("description: Chương này.\n")
    assert ("I001", rel) in faults(copy)


def test_an_english_description_is_not_on_a_translated_page(copy):
    edit(copy, "content/Z0-even-and-odd/volume.yaml", "budget: 30\n", "budget: 30\ndescription: About parity.\n")
    assert Book(copy).volume("Z0").description == "About parity."
    assert Book(copy, "vi").volume("Z0").description == ""


def test_i001_a_file_with_no_english_file(copy):
    rel = f"{VI}/01-parity/03-more.md"
    with open(os.path.join(copy, rel), "w", encoding="utf-8") as f:
        f.write("---\ntitle: Thêm\n---\n\nThêm.\n")
    assert ("I001", rel) in faults(copy)


def test_i001_changed_display_math(copy):
    rel = f"{VI}/01-parity/02-sums.md"
    en = open(os.path.join(copy, "content/Z0-even-and-odd/01-parity/02-sums.md"), encoding="utf-8").read()
    body = en.split("---\n", 2)[2]
    assert "$$" in body
    head = (f"---\ntitle: Tổng\nsource: content/Z0-even-and-odd/01-parity/02-sums.md\n"
            f"source_hash: {source_hash(en)}\ntranslator: t\nreviewed_by: \"\"\n---\n")
    with open(os.path.join(copy, rel), "w", encoding="utf-8") as f:
        f.write(head + body)
    assert ("I001", rel) not in faults(copy)
    i = body.index("$$")
    j = body.index("$$", i + 2)
    with open(os.path.join(copy, rel), "w", encoding="utf-8") as f:
        f.write(head + body[:j] + " + 0" + body[j:])
    assert ("I001", rel) in faults(copy)


def test_i005_a_text_not_in_nfc(copy):
    edit(copy, HOME, "Chia $n$", unicodedata.normalize("NFD", "Chia đều $n$"))
    assert ("I005", HOME) in faults(copy)


def test_i004_a_banned_word(copy):
    with open(os.path.join(copy, "i18n/vi/banned.yaml"), "w", encoding="utf-8") as f:
        f.write("- đồng xu\n")
    assert ("I004", HOME) in faults(copy)


def test_i002_a_bold_term_that_is_not_the_term_of_the_registry(copy):
    edit(copy, HOME, "**số lẻ**", "**số không chẵn**")
    assert ("I002", HOME) in warnings(copy)


def test_s007_curly_quotes_in_the_attributes_of_a_translation(copy):
    edit(copy, HOME, "**số lẻ**", "**số lẻ** [lẻ]{.idx sub=“của một số”}")
    assert [(x.code, x.path, x.line) for x in check(Book(copy, "vi")) if x.code == "S007"] == [("S007", HOME, 9)]


def test_i002_a_home_with_no_bold_term(copy):
    edit(copy, HOME, "**số lẻ**", "số lẻ")
    d = check(Book(copy, "vi"))
    assert [x.msg for x in d if x.code == "I002" and x.path == HOME] == [
        "the home of the concept odd-number has no bold term **số lẻ**"]


def test_i002_a_long_term_or_a_form_of_the_registry_at_its_home(copy):
    """A bold term of more than 6 words is not a term of the index, and a form of the language is a name of the
    concept: neither gives I002."""
    long = "số tự nhiên không chia hết cho hai"
    edit(copy, "concepts/Z.yaml", "vi: số lẻ}", f"vi: {long}}}")
    edit(copy, HOME, "**số lẻ**", f"**{long}**")
    assert ("I002", HOME) not in warnings(copy)
    edit(copy, "concepts/Z.yaml", "forms: {en: [odd numbers]}", f"forms: {{en: [odd numbers], vi: [{long}, số lẻ]}}")
    edit(copy, "concepts/Z.yaml", f"vi: {long}}}", "vi: số không chẵn}")
    assert ("I002", HOME) not in warnings(copy)


def test_whole_and_behind(copy):
    vi = languages.language("vi", copy)
    rel = "content/Z0-even-and-odd/00-front/preface.md"
    assert languages.state(copy, vi, rel).state == "draft"
    with open(os.path.join(copy, rel), "a", encoding="utf-8") as f:
        f.write("\nOne more line.\n")
    s = languages.state(copy, vi, rel)
    assert s.state == "draft" and s.behind
    states = [languages.state(copy, vi, r) for r in languages.sources(Book(copy).volume("Z0"))]
    assert not languages.whole(states)
    assert languages.counts(states)["behind"] == 1


def test_s004_an_allow_of_a_code_that_only_english_checks(copy):
    """`phb check --lang` does not run the checks of the units (U), the computed examples (N) and Lean (L), because a
    translation keeps the mathematics of its English file. A translated file can keep the phb:allow comment of its
    English file for such a code. The comment is a warning when the English file does not allow the code."""
    en = "content/Z0-even-and-odd/01-parity/01-even-and-odd.md"

    def s004() -> list[str]:
        return [x.msg for x in check(Book(copy, "vi")) if x.code == "S004" and x.path == HOME]

    edit(copy, HOME, "Các số nguyên là", "<!-- phb:allow U008 the value is the definition -->\nCác số nguyên là")
    got = s004()
    assert len(got) == 1 and f"phb check --lang does not give U008, and {en} has no phb:allow comment" in got[0]
    edit(copy, en, "The integers are", "<!-- phb:allow U008 the value is the definition -->\nThe integers are")
    assert s004() == []
    assert not [x for x in check(Book(copy, "vi")) if x.level == "fault"]
    # the English check still says that the comment of the English file allows nothing
    assert [x.code for x in check(Book(copy)) if x.path == en and x.code == "S004"] == ["S004"]
    # each code of the comment needs a comment in the English file
    edit(copy, HOME, "phb:allow U008 the", "phb:allow U008, N002 the")
    assert len(got := s004()) == 1 and "does not give N002, and" in got[0] and "U008" not in got[0]
    # a code that the language check gives, alone or with an English-only code, allows nothing as before
    for codes in ("I004", "U008, I004"):
        edit(copy, HOME, "phb:allow U008, N002" if codes == "I004" else "phb:allow I004", f"phb:allow {codes}")
        assert len(got := s004()) == 1 and f"allows nothing: the next line has no {codes}" in got[0]


def test_the_vietnamese_order_of_the_index():
    words = ["tính", "đồng", "ơ", "o", "ô", "a", "ă", "â", "dê", "tỉnh", "tinh", "tĩnh", "tình", "tịnh"]
    got = sorted(words, key=lambda w: index.sort_key(w, "vi"))
    assert got == ["a", "ă", "â", "dê", "đồng", "o", "ô", "ơ", "tinh", "tình", "tỉnh", "tĩnh", "tính", "tịnh"]
    assert [index.letter(w, "vi") for w in ("ăn", "đi", "ước", "ơn")] == ["Ă", "Đ", "Ư", "Ơ"]


def test_the_check_command(capsys):
    assert main(["check", "--root", ROOT, "--lang", "vi"]) == 0
    assert "0 faults" in capsys.readouterr().err
    with pytest.raises(SystemExit):
        main(["check", "--root", ROOT, "--lang", "ko"])


@pytest.mark.skipif(shutil.which("pandoc") is None or shutil.which("tectonic") is None,
                    reason="needs pandoc and tectonic")
def test_the_vietnamese_build(tmp_path):
    out = str(tmp_path / "out")
    assert main(["build", "--root", ROOT, "--volume", "Z0", "--lang", "vi", "--out", out]) == 0
    names = sorted(os.listdir(out))
    pdf = [n for n in names if n.endswith("-vi.pdf")]
    book = [n for n in names if n.endswith("-vi.epub")]
    assert pdf and book and pdf[0].startswith("Z0-even-and-odd-")
    with zipfile.ZipFile(os.path.join(out, book[0])) as z:
        opf = z.read("EPUB/content.opf").decode()
        assert "<dc:language>vi</dc:language>" in opf


@pytest.mark.parametrize("word", ["Định lý", "định lý"])
def test_r011_a_vietnamese_kind_word_before_a_reference(copy, word):
    """The Vietnamese reference prints "Định lý 1.2" itself, so "Định lý @thm:..." prints the word twice."""
    edit(copy, HOME, "theo @thm:even-or-odd[(b)]", f"theo {word} @thm:even-or-odd[(b)]")
    d = [x for x in check(Book(copy, "vi")) if x.code == "R011"]
    assert [(x.level, x.path) for x in d] == [("warning", HOME)]
    assert d[0].msg.startswith(f"the word {word} before @thm:even-or-odd prints twice: \"{word} Định lý")


# ---------------------------------------------------------------------------------------------- I007, the unit names
def _units(text: str, kind: str = "md") -> list[tuple[int, int, str]]:
    from phb.diag import Diags
    from phb.translation import unit_checks, unit_names
    d = Diags()
    unit_checks(unit_names("vi"), "f.md" if kind == "md" else "f.yaml", text, d, kind)
    assert all(x.code == "I007" and x.level == "fault" for x in d)
    return [(x.line, x.col, x.hint) for x in d]


def test_i007_one_written_form_for_each_unit_name():
    """The rule of docs/languages.md of the handbook, section 6 item 2 (tamnd/physics3-handbook#596): the written
    names, the prefixes before a unit, and the hint with the form to write."""
    text = "Lực 5 newton, điện tích 3 coulomb và 2 kilo niutơn."
    assert _units(text) == [(1, text.index("newton") + 1, "write “niutơn”"),
                            (1, text.index("coulomb") + 1, "write “culông”")]
    text = "một kilocoulomb, 4 milliampe, 2 mêgahertz, 7 têraoát, 1 micro giây, 1 nano giây"
    assert _units(text) == [(1, text.index(w) + 1, f"write “{fix}”") for w, fix in (
        ("kilocoulomb", "kilôculông"), ("milliampe", "miliampe"), ("mêgahertz", "megahéc"), ("têraoát", "teraoát"),
        ("micro giây", "micrô giây"), ("nano giây", "nanô giây"))]
    assert [h for _, _, h in _units("1 kilogam, 2 kilomet, 3 centimet, 4 ôát, 5 kenvin, 6 ampère")] == [
        "write “kilôgam”", "write “kilômét”", "write “xentimét”", "write “oát”", "write “kelvin”", "write “ampe”"]
    good = ("5 niutơn, 3 culông, 2 kilôniutơn, 4 miliniutơn, 1 micrôculông, 1 nanôculông, 2 kilôhéc, 9 xentimét, "
            "1 micrô giây, kính hiển vi micro, micrô, 6 vôn, 2 ôm, 1 tesla, 3 gam, 1 megajun")
    assert _units(good) == []


def test_i007_skips_math_code_attributes_commands_urls_and_names():
    assert _units("Định luật của Ohm và Hertz; $5\\,\\text{newton}$ và `newton` {alt=\"newton\"}") == []
    assert _units("\\qty{3}{newton}, https://example.org/newton, /newton, newton-mét, newtonian, a.newton") == []
    assert _units("::: example {title=\"5 newton\"} newton\nmột newton") == [(2, 5, "write “niutơn”")]


def test_i007_reads_the_values_of_a_sidecar_and_the_vi_lines_of_a_moving_figure():
    side = "# the labels: newton\nForce (newton): Lực (newton)\n? |-\n  Two coulomb\n: Hai coulomb\n"
    lines = side.split("\n")
    assert _units(side, "figs") == [(2, lines[1].rindex("newton") + 1, "write “niutơn”"),
                                    (5, lines[4].index("coulomb") + 1, "write “culông”")]
    moving = "say:\n  f:\n    en: \"{F} newton\"\n    vi: \"{F} newton\"\n"
    assert _units(moving, "interactive") == [(4, moving.split("\n")[3].index("newton") + 1, "write “niutơn”")]


def test_i007_in_the_check_of_a_translation(copy):
    edit(copy, HOME, "Chia $n$ cho $2$.", "Chia $n$ cho $2$ newton.")
    edit(copy, "interactive/gnomons/figure.yaml", "vi: \"{n} mảnh", "vi: \"{n} coulomb mảnh")
    got = [x for x in check(Book(copy, "vi")) if x.code == "I007"]
    assert [(x.path, x.line, x.level, x.hint) for x in got] == [
        ("i18n/vi/Z0-even-and-odd/01-parity/01-even-and-odd.md", 22, "fault", "write “niutơn”"),
        ("interactive/gnomons/figure.yaml", 21, "fault", "write “culông”")]


# ------------------------------------------------------------------------------------------ I008, the decimal mark
def _points(text: str) -> list[tuple[int, int, str]]:
    from phb.diag import Diags
    from phb.translation import decimal_checks, decimal_parts
    d = Diags()
    decimal_checks(decimal_parts("vi"), "f.md", text, d)
    assert all(x.code == "I008" and x.level == "warning" for x in d)
    return [(x.line, x.col, x.hint.split(",")[0] + "," + x.hint.split(",")[1]) for x in d]


def test_i008_a_decimal_point_in_the_vietnamese_prose():
    """Section 6, item 3 of docs/languages.md of the handbook: a comma in Vietnamese. M2/05 solutions had
    "$\\omega_n/\\omega_0 = 0.618$, 1.176, 1.618 và 1.902" with the English point after the math."""
    text = "$\\omega_n/\\omega_0 = 0.618$, 1.176, 1.618 và 1.902. Một số 0,5 và 12."
    assert [(c, h) for _, c, h in _points(text)] == [
        (text.index("1.176") + 1, "write “1,176”"), (text.index("1.618") + 1, "write “1,618”"),
        (text.index("1.902") + 1, "write “1,902”")]


def test_i008_skips_math_commands_citations_parts_and_names():
    good = ("Mục 12.3 và 12.4, các mục 12.5 đến 12.7, Ví dụ 12.4, Định luật 11.1, Toán 3.0, Math 3.0, "
            "[@griffiths2017, Table 7.1], \\qty{9.81}{m/s^2}, $g = 9.81$, `x = 1.5`, phb v0.1.6, 1.2.3, "
            "https://example.org/1.5, {width=0.8}")
    assert _points(good) == []
    assert _points("---\ntitle: Mục 1.5\n---\n\n::: example ex:a (Một 2.5)\nmột 2.5 lần") == [
        (6, 5, "write “2,5”")]
    # code and display math over lines (E1 01, M2 09 of the handbook), and the map of Physics 3.0
    code = "```go\nsw := 0.0\n```\n\n$$\nQ = 8.4 \\times 10^{25}\n$$\n\\[\nx = 1.5\n\\]\n"
    assert _points(code + "Physics 3.0, Vật lý 3.0") == []
    assert _points("$$\nx = 1.5\n$$\nmột 2.5") == [(4, 5, "write “2,5”")]


def test_i008_in_the_check_of_a_translation(copy):
    edit(copy, HOME, "Chia $n$ cho $2$.", "Chia $n$ cho $2$, 0.5 lần.")
    got = [x for x in check(Book(copy, "vi")) if x.code == "I008"]
    assert [(x.path, x.line, x.level) for x in got] == [("i18n/vi/Z0-even-and-odd/01-parity/01-even-and-odd.md",
                                                         22, "warning")]
    assert not [x for x in check(Book(copy)) if x.code == "I008"]


def test_s014_double_encoded_utf8_in_each_kind_of_file(copy):
    # tamnd/physics3-handbook#597 had "micrÃ´tesla": the check of the language reads its prose and its sidecars, and
    # the English check the other Markdown and YAML files (the registries, interactive/, docs/)
    def mangle(text):
        return text.encode("utf-8").decode("cp1252")
    side = "i18n/vi/figs/Z0/z0-pairs.yaml"
    edit(copy, side, '"còn thừa"', f'"{mangle("còn thừa")}"')
    edit(copy, HOME, "Chia $n$ cho $2$.", f"Chia $n$ cho $2$ {mangle('đủ')}.")
    os.makedirs(os.path.join(copy, "docs"))
    with open(os.path.join(copy, "docs", "notes.md"), "w", encoding="utf-8") as f:
        f.write(f"# Notes\n\nA field of 5 {mangle('µT')}, in Vietnamese 5 {mangle('micrôtesla')}.\n")
    edit(copy, "interactive/gnomons/figure.yaml", 'vi: "{n} mảnh', f'vi: "{{n}} {mangle("mảnh")}')
    vi = [(d.code, d.path, d.hint) for d in check(Book(copy, "vi")) if d.code == "S014"]
    assert vi == [("S014", HOME, "write “đủ”"), ("S014", side, "write “ò”"), ("S014", side, "write “ừ”")]
    en = [(d.code, d.path, d.hint) for d in check(Book(copy)) if d.code == "S014"]
    assert en == [("S014", "docs/notes.md", "write “µ”"), ("S014", "docs/notes.md", "write “ô”"),
                  ("S014", "interactive/gnomons/figure.yaml", "write “ả”")]
