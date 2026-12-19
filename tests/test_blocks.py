"""Tests of the physics blocks: law, model, derivation, estimate, experiment, lab, safety, simulation, misconception
and state. Their numbers and heads in English and Vietnamese, their LaTeX, EPUB and web forms, the faults of their
attributes (S004) and the checks of blocks.py (K001 to K005).

    uv run pytest tests/test_blocks.py
"""

from __future__ import annotations

import os
import re
import shutil
import textwrap

import pytest
from conftest import BASE

from phb import interactive, languages, reader
from phb.__main__ import main
from phb.book import Book
from phb.check import check
from phb.content import source_hash

FALL = "content/Y1-counting/01-small-numbers/03-falling.md"
FALL_TEXT = """
    ---
    title: Falling
    ---

    A stone falls, and @law:fall says how far. The evidence is @xp:inclined-plane and @lab:ramp.

    ::: law law:fall (The law of fall) {evidence=xp:inclined-plane}
    The distance grows as the square of the time.
    :::

    ::: model mod:no-air (No air)
    The air does not slow the stone.
    :::

    ::: derivation der:odd-steps (Odd steps)
    The steps grow as the odd numbers.
    :::

    ::: estimate est:one-second (One second)
    A stone falls about 5 m in one second.
    :::

    ::: experiment xp:inclined-plane (The inclined plane)
    Balls roll down a slope [@euclid300].
    :::

    ::: lab lab:ramp (A ball on a ramp) {kind=home kit=phone adult=true}
    Film a ball on a ramp with the phone.

    ::: safety
    Keep the ramp low.
    :::
    :::

    ::: simulation sim:fall (A falling stone) {sim=fall}
    The program steps the fall.
    :::

    ::: misconception mis:heavy (Heavy things fall faster)
    They do not, as @lab:ramp shows.
    :::
"""
SIM = {
    "sims/Y1/fall/main.go": "package main\n\nfunc main() {}\n",
    "sims/Y1/fall/fall_test.go": "package main\n\nimport \"testing\"\n\nfunc TestFall(t *testing.T) {}\n",
    "sims/Y1/fall/README.md": "# fall\n\nThe distance of a falling stone, step by step.\n",
}
PHYS = {FALL: FALL_TEXT, **SIM}
STATE = """
    ---
    title: Open
    ---

    ::: state state:dark-matter (What dark matter is) {date=2026-12}
    Nobody knows yet [@euclid300].
    :::
"""
OPEN = "content/Y1-counting/01-small-numbers/04-open.md"
RESEARCH = """
    code: Y1
    slug: counting
    title: Counting
    level: research
    budget: 20
    prerequisites: []
    chapters:
      - 01-small-numbers
"""


def found(root: str, code: str = "") -> list[tuple[str, str, int, str]]:
    """The diagnostics as (code, path, line, level), only those of `code` when it is given."""
    return [(d.code, d.path, d.line, d.level) for d in check(Book(root)) if not code or d.code == code]


def md_of(root: str, lang: str = "en") -> str:
    """The Markdown of Y1, in Vietnamese with `lang="vi"` (made active in the languages of the handbook)."""
    if lang != "en":
        own = open(languages.path(), encoding="utf-8").read()
        os.makedirs(os.path.join(root, "i18n"), exist_ok=True)
        with open(os.path.join(root, "i18n", "languages.yaml"), "w", encoding="utf-8") as f:
            f.write(own.replace("state: planned", "state: active", 1))
    book = Book(root, lang)
    return book.markdown(book.volume("Y1"))[0]


def test_the_physics_blocks_check_clean(handbook):
    assert found(handbook(PHYS)) == []


def test_numbers_and_heads(handbook):
    md = md_of(handbook(PHYS))
    assert '::: {#law-fall .stmt .law latex-env="phblaw"}' in md
    assert '[Law 1.5 (The law of fall).]{latex-cmd="phbsthead"} The distance grows' in md
    assert '::: {#mod-no-air .stmt .model latex-env="phbdefn"}' in md and "[Model 1.6 (No air).]" in md
    assert "[Derivation 1.7 (Odd steps).]" in md and "[Estimate 1.8 (One second).]" in md
    assert "[Experiment 1.9 (The inclined plane).]" in md
    assert '::: {#lab-ramp .box .lab latex-env="phblab" title="Lab 1.10 (A ball on a ramp)"}' in md
    assert '[Home lab · Phone kit · With an adult]{.boxmeta latex-cmd="phbboxmeta"}' in md
    assert '::: {.box .safety latex-env="phbsafety" title="Safety"}' in md
    assert '::: {#sim-fall .box .simulation latex-env="phbsim" title="Simulation 1.11 (A falling stone)"}' in md
    assert "[Program: `sims/Y1/fall`]{.boxmeta" in md
    assert ('::: {#mis-heavy .box .misconception latex-env="phbmisconception" '
            'title="Misconception (Heavy things fall faster)"}') in md
    # references print the kind word and the number, and the misconception has none
    assert "[Law 1.5](#law-fall) says how far" in md
    assert "[Experiment 1.9](#xp-inclined-plane) and [Lab 1.10](#lab-ramp)" in md


def test_the_vietnamese_words(handbook):
    md = md_of(handbook(PHYS), "vi")
    assert "[Định luật 1.5 (The law of fall).]" in md and "[Mô hình 1.6 (No air).]" in md
    assert "[Suy dẫn 1.7 (Odd steps).]" in md and "[Ước lượng 1.8 (One second).]" in md
    assert "[Thí nghiệm 1.9 (The inclined plane).]" in md
    assert 'title="Thực hành 1.10 (A ball on a ramp)"' in md and 'title="An toàn"' in md
    assert "[Thực hành ở nhà · Bộ điện thoại · Làm cùng người lớn]" in md
    assert 'title="Mô phỏng 1.11 (A falling stone)"' in md and "[Chương trình: `sims/Y1/fall`]" in md
    assert 'title="Quan niệm sai (Heavy things fall faster)"' in md


def test_the_other_kinds_and_kits_of_a_lab(handbook):
    text = FALL_TEXT.replace("{kind=home kit=phone adult=true}", "{kind=data data=horizons-mars}")
    md = md_of(handbook({**PHYS, FALL: text}))
    assert "[Data lab · Data: `horizons-mars`]{.boxmeta" in md
    for kind, word in (("activity", "Activity"), ("reproduction", "Reproduction")):
        for kit, name in (("kitchen", "Kitchen kit"), ("maker", "Maker kit"), ("optics", "Optics kit"),
                          ("extras", "Undergraduate extras")):
            text = FALL_TEXT.replace("{kind=home kit=phone adult=true}", f"{{kind={kind} kit={kit}}}")
            assert f"[{word} · {name}]{{.boxmeta" in md_of(handbook({**PHYS, FALL: text}))


@pytest.mark.parametrize("attrs, msg", [
    ("", "a lab needs kind=activity, home, data or reproduction"),
    ("{kind=garden}", "a lab needs kind=activity, home, data or reproduction, not garden"),
    ("{kind=home kit=garage}", "the kit of a lab is one of kitchen, phone, maker, optics, extras, not garage"),
    ("{kind=data}", "a data lab names its data set"),
    ("{kind=home adult=maybe}", "adult= of a lab is true or false, not maybe"),
])
def test_s004_the_attributes_of_a_lab(handbook, attrs, msg):
    root = handbook({**PHYS, FALL: FALL_TEXT.replace("{kind=home kit=phone adult=true}", attrs)})
    d = [x for x in check(Book(root)) if x.code == "S004"]
    assert [(x.path, x.line) for x in d] == [(FALL, 27)] and msg in d[0].msg


def test_s004_a_safety_block_outside_a_lab(handbook):
    inner = "\n\n    ::: safety\n    Keep the ramp low.\n    :::\n"
    outer = "\n    ::: safety\n    Keep away.\n    :::\n"
    text = FALL_TEXT.replace("with the phone." + inner, "with the phone.\n") + outer
    root = handbook({**PHYS, FALL: text})
    d = [x for x in check(Book(root)) if x.code == "S004"]
    assert [(x.line, x.msg) for x in d] == [(39, "a safety block belongs inside a lab")]


def test_s004_a_block_inside_a_lab(handbook):
    text = FALL_TEXT.replace("    ::: safety\n    Keep the ramp low.", "    ::: example\n    Keep the ramp low.")
    d = [x for x in check(Book(handbook({**PHYS, FALL: text}))) if x.code == "S004"]
    assert [x.msg for x in d] == ["a example block cannot be inside a lab block"]


def test_s004_a_simulation_names_its_program(handbook):
    root = handbook({**PHYS, FALL: FALL_TEXT.replace(" {sim=fall}", "")})
    assert [(c, line) for c, _, line, _ in found(root, "S004")] == [("S004", 35)]


def test_k001_the_evidence_of_a_law(handbook):
    root = handbook({**PHYS, FALL: FALL_TEXT.replace(" {evidence=xp:inclined-plane}", "")})
    assert found(root) == [("K001", FALL, 7, "warning")]
    root = handbook({**PHYS, FALL: FALL_TEXT.replace("evidence=xp:inclined-plane", "evidence=lab:ramp,est:one-second")})
    d = [x for x in check(Book(root)) if x.code == "K001"]
    assert [(x.level, x.msg) for x in d] == [("fault", "the evidence est:one-second of the law law:fall is not an "
                                             "experiment or a lab")]
    root = handbook({**PHYS, FALL: FALL_TEXT.replace("evidence=xp:inclined-plane", "evidence=xp:cavendish")})
    d = [x for x in check(Book(root)) if x.code == "K001"]
    assert [x.msg for x in d] == ["the evidence xp:cavendish of the law law:fall names no label"]


def test_k002_an_experiment_cites_its_source(handbook):
    root = handbook({**PHYS, FALL: FALL_TEXT.replace(" [@euclid300]", "")})
    assert found(root) == [("K002", FALL, 23, "fault")]


def test_k003_the_program_of_a_simulation(handbook):
    root = handbook({**PHYS, "sims/Y1/fall/fall_test.go": None})
    d = [x for x in check(Book(root)) if x.code == "K003"]
    assert [(x.line, x.msg) for x in d] == [(35, "the program sims/Y1/fall/ of the simulation sim:fall has no test")]
    root = handbook({**PHYS, "sims/Y1/fall/README.md": None})
    assert [x.msg for x in check(Book(root)) if x.code == "K003"] == [
        "the program sims/Y1/fall/ of the simulation sim:fall has no README.md"]
    root = handbook({**PHYS, FALL: FALL_TEXT.replace("sim=fall", "sim=orbit")})
    d = [x for x in check(Book(root)) if x.code == "K003"]
    assert [x.msg for x in d] == ["the program sims/Y1/orbit/main.go of the simulation sim:fall does not exist"]


def test_k004_a_misconception_refers_to_a_section_or_a_lab(handbook):
    root = handbook({**PHYS, FALL: FALL_TEXT.replace("They do not, as @lab:ramp shows.", "They do not.")})
    assert found(root) == [("K004", FALL, 39, "fault")]
    text = FALL_TEXT.replace("as @lab:ramp shows", "as @sec:falling shows")
    assert found(handbook({**PHYS, FALL: text})) == []
    text = FALL_TEXT.replace("as @lab:ramp shows", "as @law:fall shows")
    assert found(handbook({**PHYS, FALL: text})) == [("K004", FALL, 39, "fault")]


def test_k005_a_state_of_a_question(handbook):
    root = handbook({**PHYS, OPEN: STATE, "content/Y1-counting/volume.yaml": RESEARCH})
    assert found(root) == []
    md = md_of(root)
    assert ('::: {#state-dark-matter .box .state latex-env="phbstate" '
            'title="State of the question, 2026-12 (What dark matter is)"}') in md
    assert 'title="Tình hình nghiên cứu, 2026-12 (What dark matter is)"' in md_of(root, "vi")
    root = handbook({**PHYS, OPEN: STATE})
    d = [x for x in check(Book(root)) if x.code == "K005"]
    assert [(x.path, x.line, x.msg) for x in d] == [(OPEN, 5, "the state state:dark-matter is in a elementary volume; "
                                                    "a state is only for research volumes")]
    bad = STATE.replace("{date=2026-12}", "{date=2026-13}").replace(" [@euclid300]", "")
    root = handbook({**PHYS, OPEN: bad, "content/Y1-counting/volume.yaml": RESEARCH})
    d = [x for x in check(Book(root)) if x.code == "K005"]
    assert [x.msg for x in d] == ["the date 2026-13 of the state state:dark-matter is not YYYY-MM or YYYY-MM-DD",
                                  "the state state:dark-matter cites no source"]
    root = handbook({**PHYS, OPEN: STATE.replace(" {date=2026-12}", ""), "content/Y1-counting/volume.yaml": RESEARCH})
    assert [x.msg for x in check(Book(root)) if x.code == "K005"] == ["the state state:dark-matter has no date"]
    assert 'title="State of the question (What dark matter is)"' in md_of(root)


INDEX = "content/Y1-counting/01-small-numbers/index.md"


def moving(handbook, monkeypatch, tmp_path_factory, fig: str, sim: str, registry: list[str], local=()):
    """The diagnostics and the Markdown of Y1 with interactive=`fig` on a figure and `sim` on the simulation, with
    the registry site/figures/ of phb holding `registry`, and the folders `local` in interactive/ of the handbook."""
    reg = tmp_path_factory.mktemp("registry") / "figures"
    reg.mkdir()
    for name in registry:
        (reg / name).mkdir()
    monkeypatch.setattr(interactive, "shipped", lambda: str(reg))
    index = BASE[INDEX].replace("{fig=y1-dots width=0.5", f"{{fig=y1-dots width=0.5 interactive={fig}")
    files = {**PHYS, INDEX: index, FALL: FALL_TEXT.replace("{sim=fall}", f"{{sim=fall interactive={sim}}}")}
    files.update({f"interactive/{name}/figure.yaml": "inputs: []\n" for name in local})
    root = handbook(files)
    diags = [x for x in check(Book(root)) if x.code in ("S004", "K006")]
    moving.levels = {(x.code, x.path, x.line): x.level for x in diags}
    return [(x.code, x.path, x.line, x.msg) for x in diags], md_of(root)


def test_k006_a_moving_figure_of_the_registry(handbook, monkeypatch, tmp_path_factory):
    d, md = moving(handbook, monkeypatch, tmp_path_factory, "orbit", "falling-stone", ["orbit", "falling-stone"])
    assert d == []
    assert 'name="y1-dots" width="0.5" alt="Three dots in a row." interactive="orbit"}' in md
    assert 'title="Simulation 1.11 (A falling stone)" interactive="falling-stone"}' in md
    # a name that is not in the registry is a planned moving figure: a warning, and the page shows the still picture
    d, md = moving(handbook, monkeypatch, tmp_path_factory, "orbit", "spring", ["orbit", "falling-stone"])
    assert d == [("K006", FALL, 35, "the moving figure spring is planned: there is no interactive/spring/ yet, so the "
                  "site shows the still picture")]
    assert moving.levels == {("K006", FALL, 35): "warning"}
    assert 'interactive="spring"' not in md and 'title="Simulation 1.11 (A falling stone)"}' in md
    d, md = moving(handbook, monkeypatch, tmp_path_factory, "wave", "spring", ["orbit"])
    assert sorted((c, p, line) for c, p, line, _ in d) == [("K006", FALL, 35), ("K006", INDEX, 5)]
    assert set(moving.levels.values()) == {"warning"} and "interactive=" not in md


def test_k006_a_moving_figure_of_the_handbook(handbook, monkeypatch, tmp_path_factory):
    """A folder of interactive/ in the handbook adds a name to the registry; K006 also reports the faults of the
    folder (here, no figure.js), at its figure.yaml. A name in the wrong form is S004."""
    d, md = moving(handbook, monkeypatch, tmp_path_factory, "orbit", "spring", ["orbit"], local=["spring"])
    assert 'interactive="spring"' in md
    assert d and {(c, p) for c, p, _, _ in d} == {("K006", "interactive/spring/figure.yaml")}
    d, md = moving(handbook, monkeypatch, tmp_path_factory, "Orbit_1", "spring", ["orbit"])   # spring stays
    assert [(c, p, line) for c, p, line, _ in d if not p.startswith("interactive/")] == [("S004", INDEX, 5)]
    assert 'interactive="Orbit_1"' not in md


VI_FALL = "i18n/vi/Y1-counting/01-small-numbers/03-falling.md"


def vietnamese(root: str, body: str) -> str:
    """The handbook with Vietnamese active and a translation of FALL with this body."""
    md_of(root, "vi")
    en = open(os.path.join(root, FALL), encoding="utf-8").read()
    os.makedirs(os.path.dirname(os.path.join(root, VI_FALL)), exist_ok=True)
    with open(os.path.join(root, VI_FALL), "w", encoding="utf-8") as f:
        f.write(f"---\ntitle: Rơi\nsource: {FALL}\nsource_hash: {source_hash(en)}\ntranslator: t\n"
                f"reviewed_by: \"\"\n---\n" + body)
    return root


def test_the_checks_of_a_translation(handbook):
    """phb check --lang vi runs K001 to K006 on the translated files."""
    body = textwrap.dedent(FALL_TEXT).split("---\n", 2)[2]
    root = vietnamese(handbook(PHYS), body.replace("Balls roll down a slope", "Bi lăn xuống dốc"))
    d = [x for x in check(Book(root, "vi")) if x.level in ("fault", "warning")]
    assert d == []
    root = vietnamese(root, body.replace(" [@euclid300]", "").replace("They do not, as @lab:ramp shows.", "Không."))
    d = [(x.code, x.path, x.line) for x in check(Book(root, "vi")) if x.code.startswith("K")]
    assert d == [("K002", VI_FALL, 27), ("K004", VI_FALL, 43)]


def test_r001_the_prefix_of_each_kind(handbook):
    root = handbook({**PHYS, FALL: FALL_TEXT.replace("::: model mod:no-air", "::: model model:no-air")})
    d = [x for x in check(Book(root)) if x.code == "R001"]
    assert d and all("mod:" in x.msg for x in d)


def test_laws_models_and_derivations_take_a_lean_tie(handbook):
    """In a volume with Lean, a law, a model and a derivation are formal statements (L001), and a Lean box can name
    them."""
    vol = "code: Y1\nslug: counting\ntitle: Counting\nlevel: elementary\nbudget: 20\nprerequisites: []\n" \
          "lean_lib: Y1\nchapters:\n  - 01-small-numbers\n"
    root = handbook({**PHYS, "content/Y1-counting/volume.yaml": vol})
    d = [x for x in check(Book(root)) if x.code == "L001" and x.path == FALL]
    assert sorted(x.line for x in d) == [7, 11, 15]
    from phb.lean import MATCH
    from phb.md import TIED
    assert {"law", "mod", "der"} <= set(TIED) and MATCH["law"] >= {"theorem", "definition"}


@pytest.mark.skipif(not shutil.which("pandoc"), reason="pandoc is not installed")
def test_the_latex_of_the_blocks(handbook):
    root = handbook(PHYS)
    assert main(["build", "--root", root, "--volume", "Y1", "--formats", "tex", "--version", "0.1.0",
                 "--date", "2026-12-14"]) == 0
    with open(os.path.join(root, "build", "Y1", "body.tex"), encoding="utf-8") as f:
        body = f.read()
    for env in ("phblaw", "phblab", "phbsafety", "phbsim", "phbmisconception"):
        begins = [m.start() for m in re.finditer(r"\\begin\{" + env + r"\}", body)]
        ends = [m.start() for m in re.finditer(r"\\end\{" + env + r"\}", body)]
        assert len(begins) == 1 and len(ends) == 1 and begins[0] < ends[0], env
    assert body.index("\\begin{phblab}") < body.index("\\begin{phbsafety}") < body.index("\\end{phbsafety}") \
        < body.index("\\end{phblab}")
    assert "\\begin{phblab}{Lab 1.10 (A ball on a ramp)}" in body
    assert "\\phbboxmeta{Home lab · Phone kit · With an adult}" in body
    assert "\\phbsthead{Law 1.5 (The law of fall).}" in body
    sty = open(os.path.join(os.path.dirname(__file__), "..", "tex", "physics3.sty"), encoding="utf-8").read()
    for env in ("phblaw", "phblab", "phbsafety", "phbsim", "phbmisconception", "phbstate"):
        assert re.search(r"\\(newenvironment|phbnewbox)\{" + env + r"\}", sty), env
    assert "\\newcommand\\phbboxmeta" in sty


@pytest.mark.skipif(not all(shutil.which(t) for t in ("pandoc", "tectonic", "pdfseparate", "pdftocairo")),
                    reason="needs pandoc, tectonic and poppler")
@pytest.mark.parametrize("lang", ["en", "vi"])
def test_the_pdf_and_the_epub(handbook, lang):
    root = handbook(PHYS)
    args = ["build", "--root", root, "--volume", "Y1", "--formats", "pdf,epub", "--version", "0.1.0",
            "--date", "2026-12-14"]
    assert main(args + ([] if lang == "en" else ["--lang", lang])) == 0
    tail = "" if lang == "en" else "-vi"
    pdf = os.path.join(root, "build", f"Y1-counting-0.1.0{tail}.pdf")
    epub = os.path.join(root, "build", f"Y1-counting-0.1.0{tail}.epub")
    assert os.path.getsize(pdf) > 20_000 and os.path.getsize(epub) > 5_000
    if shutil.which("pdftotext"):
        import subprocess
        text = subprocess.run(["pdftotext", pdf, "-"], capture_output=True, text=True).stdout
        words = ("LAB 1.10", "SAFETY", "SIMULATION 1.11", "MISCONCEPTION", "Law 1.5") if lang == "en" else \
            ("THỰC HÀNH 1.10", "AN TOÀN", "MÔ PHỎNG 1.11", "QUAN NIỆM SAI", "Định luật 1.5")
        for w in words:
            assert w in text, w
    import zipfile
    with zipfile.ZipFile(epub) as z:
        html = "".join(z.read(n).decode("utf-8") for n in z.namelist() if n.endswith(".xhtml"))
        css = "".join(z.read(n).decode("utf-8") for n in z.namelist() if n.endswith(".css"))
    assert 'class="box lab"' in html and 'class="box safety"' in html and 'class="stmt law"' in html
    assert "div.box.safety" in css and "div.stmt.law" in css


@pytest.mark.skipif(not shutil.which("pandoc"), reason="pandoc is not installed")
def test_the_web_page_of_the_blocks(handbook):
    html = reader.pandoc(md_of(handbook(PHYS)))
    assert '<div id="law-fall" class="stmt law">' in html
    assert '<span class="head">Law 1.5 (The law of fall).</span>' in html
    assert re.search(r'<div id="lab-ramp" class="box lab">\s*<p><span class="box-title">Lab 1.10 \(A ball on a '
                     r'ramp\)</span></p>\s*<p><span class="boxmeta">Home lab · Phone kit · With an adult</span></p>',
                     html)
    assert re.search(r'<div class="box safety">\s*<p><span class="box-title">Safety</span></p>', html)
    assert '<div id="mis-heavy" class="box misconception">' in html
    assert "latex-" not in html
