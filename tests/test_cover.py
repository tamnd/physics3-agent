"""Tests of the covers: the picture of each shelf, the colours, the type on the web and the catalogue of the plan."""

from __future__ import annotations

import pytest

from phb import catalogue
from phb import cover as covers


@pytest.mark.parametrize("shelf", list(covers.CLOTH))
def test_each_shelf_has_a_picture(shelf):
    svg = covers.art_svg(shelf + "3", "A title", "volumes/x/volume.yaml")
    assert svg.startswith("<svg") and svg.rstrip().endswith("</svg>")
    assert f'fill="#{covers.cloth(shelf + "3")}"' in svg
    assert "<circle" in svg or "<path" in svg or "<line" in svg or "<polyline" in svg or "<polygon" in svg


def test_the_picture_is_the_same_each_time():
    assert covers.art_svg("M1", "Mechanics") == covers.art_svg("M1", "Mechanics")
    assert covers.art_svg("M1", "Mechanics") != covers.art_svg("M2", "Mechanics")


@pytest.mark.parametrize("shelf", list(covers.CLOTH))
def test_the_type_is_easy_to_read_on_each_cloth(shelf):
    for n in range(1, 60):
        pal = covers.palette(f"{shelf}{n}")
        assert covers.contrast(pal["ink"], pal["bg"]) >= 4.5
        assert covers.contrast(pal["gold"], pal["bg"]) >= 3


def test_each_volume_of_a_shelf_has_its_own_tint():
    tints = {covers.cloth(f"S{n}") for n in range(1, 25)}
    assert len(tints) == 24


def test_each_school_volume_has_its_own_picture():
    codes = ("S1", "S2", "S4", "S5", "S3")
    assert len({str(covers.motif(code)) for code in codes}) == len(codes)
    # a volume with no picture of its own has the pendulum
    assert covers.motif("S3") == covers.school_pendulum(3) and covers.motif("S7") == covers.school_pendulum(7)


def test_the_shelves_are_those_of_physics():
    assert list(covers.CLOTH) == ["S", "F", "M", "E", "T", "Q", "R", "C", "H", "A", "B", "X"]
    assert list(covers.SHELF_NAMES) == list(covers.CLOTH)
    assert covers.SHELF_NAMES["H"] == "Nuclear, particle and field theory"
    assert len(set(covers.CLOTH.values())) == len(covers.CLOTH)
    assert set(covers.MOTIFS) == set(covers.CLOTH)
    assert len({covers.MOTIFS[k] for k in covers.MOTIFS}) == len(covers.MOTIFS)


@pytest.mark.parametrize("shelf", list(covers.CLOTH))
def test_each_picture_stays_on_the_cover(shelf):
    """The shapes of each motif stay near the box of the motif, above the type of the cover."""
    for n in range(1, 30):
        for s in covers.motif(f"{shelf}{n}"):
            pts = [(s[1], s[2])] if s[0] == "circle" else s[1]
            for x, y in pts:
                assert -1 <= x <= covers.W + 1 and covers.BOX[1] - 130 <= y <= covers.BOX[3] + 80, (shelf, n, s[0])


def test_each_shelf_has_a_gold_mark():
    for shelf in covers.CLOTH:
        shapes = covers.motif(f"{shelf}1")
        assert any("gold" in s for s in shapes), shelf


def test_the_oscillator_of_q_has_a_wave_on_each_level():
    for n in (1, 2, 3):
        waves = [s for s in covers.motif(f"Q{n}") if s[0] == "line" and s[2] in ("line", "gold") and len(s[1]) == 161]
        assert len(waves) == 4 + n % 3


def test_the_shelf_css_has_each_shelf():
    css = covers.shelf_css()
    for shelf, cloth in covers.CLOTH.items():
        assert f".shelf-{shelf} {{ --cloth: #{cloth};" in css


def test_the_shelf_css_gives_each_volume_the_tint_of_its_cover():
    """The tint of a cover is a class of covers-<hash>.css, not a style attribute, which the check of the site
    refuses: v0.1.9 stopped in the check of the site on 132 of them."""
    css = covers.shelf_css(["S1", "Q1", "S1", "bad code"])
    assert f".cloth-S1 {{ --cloth: #{covers.cloth('S1')}; }}" in css
    assert f".cloth-Q1 {{ --cloth: #{covers.cloth('Q1')}; }}" in css
    assert css.count(".cloth-S1 ") == 1 and "bad" not in css
    assert css.index(".shelf-S ") < css.index(".cloth-S1 ")    # the tint of the volume wins over the shelf


def test_the_cover_on_the_web_escapes_the_type():
    out = covers.cover_html("A1", "Rings & <fields>", "Undergraduate", "/read/a1/cover.svg", author="A. Author")
    assert 'class="cover shelf-A cloth-A1" aria-hidden="true"' in out and "style=" not in out
    assert 'loading="lazy"' not in out                  # a cover shows at once, also at the end of a long shelf
    assert "Rings &amp; &lt;fields&gt;" in out and 'alt=""' in out and "A. Author" in out


class _Vol:
    def __init__(self, level):
        self.level = level


@pytest.mark.parametrize("title, size, lines", [
    ("Điện học và từ học", 54, ["Điện học", "và từ học"]),          # not "Điện học và từ" and "học"
    ("Oscillations and Waves", 54, ["Oscillations", "and Waves"]),
    ("Electricity and Magnetism", 54, ["Electricity", "and Magnetism"]),
    ("Mathematical Methods for Physics I", 44, ["Mathematical Methods", "for Physics I"]),   # 3 lines touch the author
    ("Phương pháp toán cho vật lí I", 54, ["Phương pháp toán", "cho vật lí I"]),
    ("Dao động và sóng", 54, ["Dao động và sóng"]),
    ("Mechanics", 54, ["Mechanics"]),
])
def test_the_title_on_the_cover_has_balanced_lines(title, size, lines):
    assert covers.title_lines(title) == (size, lines)


def test_no_line_of_a_title_is_one_short_word_alone():
    for title in ("Điện học và từ học", "Oscillations and Waves", "Quang học và sóng", "Heat and the Gas Laws",
                  "Cơ học lượng tử và ứng dụng", "Thiên văn học"):
        size, lines = covers.title_lines(title)
        width = {s: w for s, w, _ in covers.TITLE_SIZES}[size]
        assert all(len(x) <= width for x in lines), lines
        assert len(lines) == 1 or len(lines[-1].split()) > 1, lines


def test_a_long_title_gets_smaller_type_and_stays_above_the_author():
    size, lines = covers.title_lines("Astronomy and Astrophysics of Stars, Galaxies and the Universe")
    assert size < 54 and 780 + (len(lines) - 1) * size * 1.12 <= 880
    assert " ".join(lines) == "Astronomy and Astrophysics of Stars, Galaxies and the Universe"
    size, lines = covers.title_lines("Electromagnetohydrodynamics")     # a word is never cut
    assert lines == ["Electromagnetohydrodynamics"] and size == 36
    assert covers.title_lines("") == (54, [""])


def test_a_no_break_space_keeps_two_words_on_one_line():
    assert covers.title_lines("Cơ học lượng tử và ứng dụng")[1] == ["Cơ học lượng", "tử và ứng dụng"]
    assert covers.title_lines("Cơ học lượng\u00a0tử và ứng dụng")[1] == ["Cơ học lượng\u00a0tử", "và ứng dụng"]


def test_the_name_of_a_level():
    def s(key):
        if key == "level.undergraduate":
            return "Đại học"
        raise KeyError(key)
    assert covers.level_name(s, _Vol("undergraduate")) == "Đại học"
    assert covers.level_name(s, _Vol("unknown")) == "unknown"
    assert covers.level_name(s, _Vol("")) == ""


def test_the_catalogue_of_the_plan(tmp_path):
    (tmp_path / "roadmap.yaml").write_text(
        "shelves:\n  A: Algebra\nvolumes:\n  - code: A1\n    title: Linear Algebra\n    level: undergraduate\n",
        encoding="utf-8")
    plan = tmp_path / "docs" / "plan" / "roadmap"
    plan.mkdir(parents=True)
    (plan / "A-algebra.md").write_text(
        "# Algebra\n\n### A1 Linear Algebra\n\n**Why read it.** It is the base of the rest. You compute with it.\n\n"
        "### A2 Advanced Linear Algebra\n\nNo text here.\n", encoding="utf-8")
    assert catalogue.roadmap(str(tmp_path))["A1"]["title"] == "Linear Algebra"
    assert catalogue.shelves(str(tmp_path)) == {"A": "Algebra"}
    assert catalogue.blurbs(str(tmp_path)) == {"A1": "It is the base of the rest. You compute with it."}
    assert catalogue.first_sentence("It is the base of the rest. You compute with it.") == "It is the base of the rest."


def test_an_empty_catalogue(tmp_path):
    assert catalogue.roadmap(str(tmp_path)) == {} and catalogue.shelves(str(tmp_path)) == {}
    assert catalogue.blurbs(str(tmp_path)) == {}


PHASES = """# Phases

## The phases

| Phase | Releases | Volumes | Count | Pages |
| --- | --- | --- | --- | --- |
| 1. Pilot | v0.4.0 | A1, A2 | 2 | 950 |
| 2. First year | v0.6.0 | F1, N1 | 2 | 900 |
| 4. Year two | v1.x | the 3 year 2 volumes | 3 | 700 |

With the D14 check a volume can pass its budget.

## Phase 4: year two

| Order | Volume | Track | Dependents | Why first |
| --- | --- | --- | --- | --- |
| 1 | A3 Groups | 1 | 135 | Needs A2 |
| 2 | N3 Real Analysis | 2 | 238 | Needed by N6 |

## Phase 5: year three

1. **Wave 1 (2 volumes):** N6 Measure, A4 Rings. N6 by itself is needed by most.
2. **Wave 2:** the others. By shelf: D1 to D3 (3).

## The school track

| Order | Volumes | Count | Pages | Why |
| --- | --- | --- | --- | --- |
| 1 | High school: S3 to S4 | 2 | 300 | First |
| 2 | Elementary: S1 to S2 | 2 | 200 | Last |
"""


def test_the_order_of_writing(tmp_path):
    codes = ["A1", "A2", "A3", "A4", "F1", "N1", "N3", "N6", "D1", "D2", "D3", "D14", "S1", "S2", "S3", "S4", "S5"]
    (tmp_path / "roadmap.yaml").write_text(
        "volumes:\n" + "".join(f"  - code: {c}\n    title: T{c}\n" for c in codes), encoding="utf-8")
    plan = tmp_path / "docs" / "plan" / "roadmap"
    plan.mkdir(parents=True)
    (plan / "phases.md").write_text(PHASES, encoding="utf-8")
    uni, school = catalogue.writing_order(str(tmp_path))
    assert uni == ["A1", "A2", "F1", "N1", "A3", "N3", "N6", "A4", "D1", "D2", "D3"]
    assert school == ["S3", "S4", "S1", "S2"]
    started = {"A1", "F1", "S1"}
    assert catalogue.next_volumes(str(tmp_path), ["S1", "S5", "A1", "A2"], started, 6) == \
        ["S5", "A2", "S3", "N1", "S4", "A3"]
    # with no order of writing, the roadmap in shelf order
    (plan / "phases.md").unlink()
    assert catalogue.writing_order(str(tmp_path)) == ([], [])
    assert catalogue.next_volumes(str(tmp_path), ["A2"], started, 3) == ["A2", "A3", "A4"]
