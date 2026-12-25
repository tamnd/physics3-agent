"""The moving figures (phb/interactive.py and site/figures/): the registry, the checks of the models in Node, the
attribute interactive= of a figure, the controls in a page of the reader, and the rules of check_site and pack.py.

    uv run pytest tests/test_interactive.py
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess

import pytest

from phb import interactive, website
from phb.__main__ import main

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "testdata", "handbook")
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="needs node")
LAYOUT = """<!doctype html><html lang="{{lang}}"><head><title>{{title}}</title>
<link rel="canonical" href="{{canonical}}"></head><body><nav>{{breadcrumbs}}</nav>
<nav class="toc" aria-label="{{toc_label}}">{{toc}}</nav><main>{{body}}</main>{{pager}}<footer>{{footer}}</footer>
</body></html>
"""


def module(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def figure(folder, name: str, yaml_text: str, js: str | None = None):
    d = folder / name
    d.mkdir(parents=True)
    (d / "figure.yaml").write_text(yaml_text, encoding="utf-8")
    js = js if js is not None else (f'phbFigure("{name}", {{view: "0 0 10 10", model: function (v) {{ return '
                                    '{x: v.a * 2}; }, draw: function () { return ""; }});\n')
    (d / "figure.js").write_text(js, encoding="utf-8")
    return d


GOOD = """
inputs:
  - {key: a, label: {en: "<var>a</var>", vi: "<var>a</var>"}, min: 0, max: 10, step: 1, start: 2}
readout:
  - {key: x, label: "<var>x</var>", digits: 1}
checks:
  - in: {a: 3}
    out: {x: 6}
"""


def test_the_registry_has_the_figures_of_phb_and_of_the_handbook():
    figs, faults = interactive.registry(ROOT)
    assert faults == []
    assert {"orbit", "projectile", "gnomons"} <= set(figs)
    assert figs["orbit"].inputs[0]["key"] == "k100" and figs["orbit"].inputs[0]["start"] == 120
    assert figs["gnomons"].folder.endswith(os.path.join("interactive", "gnomons"))
    assert interactive.names(ROOT) >= {"orbit", "projectile", "gnomons"}
    # the wheel ships the registry with the other tools of the site
    assert os.path.isfile(website.tool(os.path.join("figures", "figures.js")))


def test_a_bad_folder_is_a_fault(tmp_path):
    top = tmp_path / "interactive"
    figure(top, "good", GOOD)
    figure(top, "no-js", GOOD).joinpath("figure.js").unlink()
    figure(top, "bad-range", GOOD.replace("start: 2", "start: 20"))
    figure(top, "bad-label", GOOD.replace('"<var>x</var>"', '"<script>x</script>"'))
    figure(top, "wrong-name", GOOD, 'phbFigure("other", {});\n')
    figure(top, "no-check", GOOD.split("checks:")[0])
    figure(top, "orbit", GOOD.replace("a: 3", "a: 4"))
    figs, faults = interactive.registry(str(tmp_path))
    assert "good" in figs and not {"no-js", "bad-range", "bad-label", "wrong-name", "no-check"} & set(figs)
    text = "\n".join(faults)
    for want in ("no-js: figure.js is missing", "bad-range/figure.yaml: input 1 needs min < max",
                 "bad-label/figure.yaml: readout 1 label (en) may hold only", 'wrong-name/figure.js: it must call',
                 "no-check/figure.yaml: a moving figure needs at least one check",
                 "interactive/orbit: phb ships a moving figure of this name"):
        assert want in text, want
    assert figs["orbit"].folder.startswith(interactive.shipped())


@needs_node
def test_the_models_pass_their_checks():
    figs, _ = interactive.registry(ROOT)
    assert interactive.check_models(figs) == []


@needs_node
def test_a_model_that_misses_a_check_is_a_fault(tmp_path):
    figure(tmp_path / "interactive", "good", GOOD)
    figure(tmp_path / "interactive", "wrong", GOOD.replace("x: 6", "x: 7"))
    figure(tmp_path / "interactive", "throws", GOOD, 'phbFigure("throws", {view: "0 0 1 1", model: function () '
                                                     '{ throw new Error("no model"); }, draw: function () {}});\n')
    figure(tmp_path / "interactive", "no-readout", GOOD.replace("key: x", "key: y").replace("x: 6", "y: 6"))
    figs, faults = interactive.registry(str(tmp_path))
    assert faults == []
    local = {n: f for n, f in figs.items() if n in ("good", "wrong", "throws", "no-readout")}
    out = interactive.check_models(local)
    assert "wrong: check 1: x is 6, not 7" in out
    assert any(x.startswith("throws: the start values: no model") for x in out)
    assert "no-readout: the model gives no y for the readout" in out
    assert not any(x.startswith("good:") for x in out)


@needs_node
def test_the_figures_draw_what_gen_py_draws():
    """orbit and projectile of site/figures/ give the readout and the curves of site/gen.py, which draws the
    pictures of the about page for the reader with JavaScript off."""
    gen = module("gen_of_the_site", website.tool("gen.py"))
    figs, _ = interactive.registry(None)
    script = """
const rt = require(process.argv[1]); require(process.argv[2]); require(process.argv[3]);
const t = {num: (x, d) => rt.num(x, d, false), f2: rt.f2, lang: "en"};
const out = {orbit: {}, projectile: {}};
for (let k = 50; k <= 150; k += 5) {
  const m = rt.figures.orbit.model({k100: k});
  out.orbit[k] = [m.k, m.e, m.a, m.T, m.say, rt.figures.orbit.draw({k100: k}, m, t)];
}
for (let d = 5; d <= 85; d += 5) {
  const m = rt.figures.projectile.model({deg: d});
  out.projectile[d] = [m.R, m.H, m.t, m.alt, m.say, rt.figures.projectile.draw({deg: d}, m, t)];
}
process.stdout.write(JSON.stringify(out));
"""
    r = subprocess.run([NODE, "-e", script, os.path.join(interactive.shipped(), "figures.js"),
                        figs["orbit"].script, figs["projectile"].script], capture_output=True, text=True, check=True)
    js = json.loads(r.stdout)
    for k100 in range(50, 155, 5):
        k, e, a, T, say, svg = js["orbit"][str(k100)]
        want = gen.orbit_state(k100)
        if want[2] is None:
            assert a is None and T is None and [k, e] == pytest.approx(list(want[:2]), abs=1e-12)
        else:
            assert [k, e, a, T] == pytest.approx(list(want), abs=1e-12)
        assert f'd="{gen.orbit_path(k100 / 100)}"' in svg and gen.orbit_arrow(k100 / 100) in svg
        assert gen.orbit_readout("en", k100).count(gen.ORBIT_SAY["en"][say]) == 2      # the text and data-say-
    for deg in range(5, 90, 5):
        r_, h, t, alt, say, svg = js["projectile"][str(deg)]
        assert [r_, h, t] == pytest.approx(list(gen.projectile_state(deg)), abs=1e-12) and alt == 90 - deg
        for line in gen.projectile_body(deg).split("\n"):
            assert line in svg
        assert say == ("best" if deg == 45 else "same")
    # the controls of the registry are those of the about page
    assert figs["orbit"].inputs[0]["start"] == gen.OK and figs["projectile"].inputs[0]["start"] == gen.PA


@needs_node
def test_a_negative_readout_has_the_true_minus():
    """num() of figures.js writes a negative number with U+2212 and the decimal mark of the page, in a cell of the
    readout and in a text of figure.yaml; a number that rounds to zero has no sign."""
    script = """
const rt = require(process.argv[1]);
const out = [rt.num(-1.734, 2, false), rt.num(-1.734, 2, true), rt.num(-12, 0, false), rt.num(2.5, 1, true),
             rt.num(-0.001, 2, false), rt.num(-0.4, 0, true), rt.num(null, 2, false),
             rt.fill("E = {E} J", {E: -1.734}, {E: 2}, true), rt.fill("E = {E} J", {E: -1.734}, {E: 2}, false)];
process.stdout.write(JSON.stringify(out));
"""
    r = subprocess.run([NODE, "-e", script, os.path.join(interactive.shipped(), "figures.js")],
                       capture_output=True, text=True, check=True)
    assert json.loads(r.stdout) == ["\u22121.73", "\u22121,73", "\u221212", "2,5", "0.00", "0", "∞",
                                    "E = \u22121,73 J", "E = \u22121.73 J"]


def test_the_controls_of_a_figure():
    figs, _ = interactive.registry(None)
    page = ('<figure id="fig-a" class="fig" data-figure="projectile"><svg class="fig-img"></svg>\n'
            '<figcaption>A ball.</figcaption></figure><figure data-figure="nothing"><figcaption>x</figcaption>'
            "</figure>")
    faults: list[str] = []
    out, used = interactive.apply(page, figs, "vi", "Kéo thanh trượt.", "Đặt lại", faults)
    assert used == ["projectile"] and faults == ["the moving figure nothing is not in the registry"]
    assert '<label for="fig-a-1-deg">Góc ném, <var>θ</var></label>' in out
    assert '<input id="fig-a-1-deg" type="range" data-key="deg" min="5" max="85" step="5" value="30">' in out
    assert '<span class="ro-v" data-key="R" data-digits="1"></span> m</span>' in out
    assert '<span class="ro-v" data-key="deg" data-digits="0"></span>°</span>' in out
    assert 'data-say-same="Góc {alt}° cho cùng tầm xa."' in out
    assert out.index('class="fig-help" hidden>Kéo thanh trượt. <button') < out.index("<figcaption>A ball.")
    head = interactive.head("/vi/read/", used)
    assert head.split("\n")[:3] == ['<link rel="stylesheet" href="/vi/read/figures/figures.css">',
                                    '<script src="/vi/read/figures/figures.js" defer></script>',
                                    '<script src="/vi/read/figures/projectile.js" defer></script>']
    assert interactive.head("/read/", []) == ""


def test_an_unknown_interactive_name_is_k006(tmp_path):
    from phb.book import Book
    from phb.check import check
    root = str(tmp_path / "handbook")
    shutil.copytree(ROOT, root, ignore=shutil.ignore_patterns("build", ".cache"))
    index = os.path.join(root, "content", "Z0-even-and-odd", "02-odd-sums", "index.md")
    text = open(index, encoding="utf-8").read()
    assert "interactive=gnomons " in text
    open(index, "w", encoding="utf-8").write(text.replace("interactive=gnomons ", "interactive=gnomon "))
    os.makedirs(os.path.join(root, "interactive", "broken"))
    diags = [d for d in check(Book(root), None, web_pages=False) if d.code == "K006"]
    msgs = "\n".join(f"{d.path}: {d.msg}" for d in diags)
    assert "02-odd-sums/index.md: the moving figure gnomon is planned: there is no interactive/gnomon/ yet" in msgs
    assert "interactive/broken/figure.yaml: interactive/broken: figure.yaml is missing" in msgs
    # the planned name is a warning; the broken folder is a fault
    assert {d.level for d in diags if "gnomon is planned" in d.msg} == {"warning"}
    assert {d.level for d in diags if d.path.startswith("interactive/broken")} == {"fault"}


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    """The reader of Z0, whose figure fig:gnomons moves (interactive=gnomons)."""
    if not shutil.which("pandoc"):
        pytest.skip("needs pandoc")
    tmp = tmp_path_factory.mktemp("moving")
    root = str(tmp / "handbook")
    shutil.copytree(ROOT, root, ignore=shutil.ignore_patterns("build", ".cache"))
    s = tmp / "site"
    (s / "shell" / "layout").mkdir(parents=True)
    (s / "shell" / "layout" / "page.html").write_text(LAYOUT)
    assert main(["site", "pages", "--site", str(s), "--root", root, "--downloads", "no"]) in (0, 1)
    return s / "site" / "read"


def test_the_reader_page_of_a_moving_figure(site):
    page = (site / "z0" / "odd-sums" / "index.html").read_text(encoding="utf-8")
    assert page.count('<script src="/read/figures/gnomons.js" defer></script>') == 1
    assert page.index("/read/figures/figures.js") < page.index("/read/figures/gnomons.js") < page.index("</head>")
    fig = page[page.index('<figure id="fig-gnomons"'):]
    fig = fig[:fig.index("</figure>")]
    assert 'data-figure="gnomons"' in fig and 'data-fig="z0-gnomons"' in fig     # the still picture stays
    assert fig.index('class="fig-controls" hidden') < fig.index('class="readout"') < fig.index("<figcaption>")
    assert 'data-say-square="The {n} pieces fill a square of {n} by {n} dots."' in fig
    for f in ("figures.js", "figures.css", "gnomons.js"):
        assert (site / "figures" / f).is_file()
    assert not (site / "figures" / "orbit.js").exists()         # only the figures of the pages
    # a page with no moving figure loads none of these files
    assert "figures.js" not in (site / "z0" / "parity" / "index.html").read_text(encoding="utf-8")
    check_site = module("check_site", website.tool("check_site.py"))
    from pathlib import Path
    faults = check_site.read_page(Path("read/z0/odd-sums/index.html"), page, [])["faults"]
    assert not [f for f in faults if "moving figure" in f]



def test_a_simulation_shows_its_moving_figure(site):
    """sim:fall of Z0 names interactive=gnomons: an empty figure at the end of the box, with the controls."""
    pages = [p for p in site.rglob("index.html") if 'class="fig fig-sim"' in p.read_text(encoding="utf-8")]
    assert len(pages) == 1
    page = pages[0].read_text(encoding="utf-8")
    assert page.count('figures/gnomons.js" defer></script>') == 1 and "figures/figures.js" in page
    assert "data-interactive" not in page
    box = page[page.index('<div id="sim-fall" class="box simulation"'):]
    fig = box[box.index('<figure id="sim-fall-live" class="fig fig-sim" data-figure="gnomons"'):]
    fig = fig[:fig.index("</figure>")]
    assert 'data-alt="Simulation' in fig and "Steps of a fall" in fig
    assert "<img" not in fig and "<figcaption" not in fig
    assert fig.index('class="fig-controls" hidden') < fig.index('class="readout"') < fig.index('class="fig-help"')
    assert 'id="sim-fall-live-1-n"' in fig or 'id="sim-fall-live-2-n"' in fig

def test_check_site_wants_the_scripts_of_a_moving_figure():
    from pathlib import Path
    check_site = module("check_site", website.tool("check_site.py"))
    body = ('<!doctype html><html lang="en"><head><title>t</title>{head}</head><body><main>'
            '<figure data-figure="orbit"><figcaption>c</figcaption></figure></main></body></html>')
    bare = check_site.read_page(Path("a/index.html"), body.format(head=""), [])["faults"]
    assert "the moving figure 'orbit' has no script figures/orbit.js" in bare
    assert "a page with a moving figure does not load figures/figures.js" in bare
    good = body.format(head='<script src="/figures/figures.js?v=1" defer></script>'
                            '<script src="/figures/orbit.js?v=2" defer></script>')
    assert not [f for f in check_site.read_page(Path("a/index.html"), good, [])["faults"] if "moving" in f]


def test_a_page_with_a_moving_figure_loads_whole_from_its_pack():
    pack = website.pack_module()
    assert pack.MOVING.search(b'<figure id="fig-a" class="fig" data-figure="orbit">')
    assert not pack.MOVING.search(b'<figure id="fig-a" class="fig">')


def test_heads_of_arrows_have_a_fill():
    """A class of lines has no fill and `head` has no stroke: together they need a rule of their own to be seen."""
    with open(os.path.join(HERE, "..", "site", "figures", "figures.css"), encoding="utf-8") as f:
        css = f.read()
    fills = css.index(".fig-live-svg .fill-a {")
    for c in ("path", "line", "axis", "tick", "ref", "alt", "muted"):
        rule = css.index(f".fig-live-svg .{c}:where(.head)")
        assert css.index(f".fig-live-svg .{c}") < rule < fills
