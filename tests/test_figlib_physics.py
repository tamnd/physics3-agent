"""Tests of the physics kit of the figure library (phb.figlib.physics) and of the decimal comma of the labels.

    uv run pytest tests/test_figlib_physics.py
"""

from __future__ import annotations

import math
import os
import shutil

import numpy as np
import pytest

from phb import figlib, figs
from phb.figlib import i18n, make
from phb.figlib import physics as ph
from phb.figlib.tikz import Canvas

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLES = os.path.join(ROOT, "docs", "figures", "examples", "physics.py")


def paths(c: Canvas) -> list[np.ndarray]:
    return [it["pts"] for it in c.items if it["kind"] == "path"]


def label_texts(c: Canvas) -> list[str]:
    return [it["text"] for it in c.items if it["kind"] == "label"]


# ---------------------------------------------------------------------------------------------- vectors and bodies
def test_components_and_sums():
    c = Canvas()
    a, b = ph.components(c, (0, 0), (3, 4))
    assert math.isclose(a, 3) and math.isclose(b, 4)
    a, b = ph.components(c, (0, 0), (0, -2), axis=30)        # the weight on a slope of 30 degrees
    assert math.isclose(a, -1.0) and math.isclose(b, -math.sqrt(3))
    s = ph.tip_to_tail(c, (1, 1), [(1, 0), (0, 2), (-3, 1)], total="R")
    assert np.allclose(s, (-2, 3))


def test_free_body_gives_the_net_force():
    c = Canvas()
    net = ph.free_body(c, [((0, -9.8), "m g"), ((0, 9.8), "N")], body="block", scale=0.1)
    assert np.allclose(net, 0)
    net = ph.free_body(Canvas(), [((3, 0), "F"), ((-1, 0), "f"), ((0, 2), "N"), ((0, -2), "m g")], net="F_{net}")
    assert np.allclose(net, (2, 0))
    with pytest.raises(ValueError):
        ph.free_body(Canvas(), [], body="cube")


def test_block_frame():
    b = ph.block(Canvas(), (1, 1), 2, 1, angle=90)
    assert np.allclose(b.side("bottom"), (1.5, 1))       # turned a quarter: the bottom faces +x
    assert np.allclose(b.corner("top right"), (0.5, 2))


# ---------------------------------------------------------------------------------------------- set-ups
def test_spring_spans_its_ends():
    c = Canvas()
    L = ph.spring(c, (0, 0), (3, 4), coils=5, label="k")
    pts = paths(c)[0]
    assert math.isclose(L, 5)
    assert np.allclose(pts[0], (0, 0)) and np.allclose(pts[-1], (3, 4))
    assert len(pts) == 2 * 5 + 4
    assert label_texts(c) == ["$k$"]


def test_rope_over_a_pulley():
    r = 0.5
    # an Atwood machine: both ends hang straight down from the sides of the wheel
    c = Canvas()
    p = ph.pulley(c, (0, 0), r)
    L = ph.rope_over(c, p, (-r, -2), (r, -3))
    assert math.isclose(L, 2 + 3 + math.pi * r, rel_tol=1e-9)
    rope = paths(c)[-1]
    assert rope[1:-1, 1].max() == pytest.approx(r, abs=1e-3)   # over the top of the wheel
    # a block on a table pulled over a pulley at the edge: a quarter turn
    c = Canvas()
    p = ph.pulley(c, (0, 0), r)
    L = ph.rope_over(c, p, (-3, r), (r, -2))
    assert math.isclose(L, 3 + 2 + math.pi * r / 2, rel_tol=1e-9)
    # a rope from a point off the axis meets the wheel at a right angle to the radius
    c = Canvas()
    p = ph.pulley(c, (0, 0), r)
    ph.rope_over(c, p, (-2, -1), (1.5, -2))
    rope = paths(c)[-1]
    t, a = rope[1], rope[0]
    assert abs(np.dot(t - p.center, a - t)) < 1e-9
    with pytest.raises(ValueError):
        ph.rope_over(Canvas(), p, (0.1, 0), (2, 0))


def test_incline_and_block_on_it():
    c = Canvas()
    s = ph.incline(c, (0, 0), base=4, angle=30)
    assert math.isclose(np.dot(s.u, s.n), 0, abs_tol=1e-12)
    assert np.allclose(s.u, (math.cos(math.pi / 6), 0.5))
    assert math.isclose(s.length, 4 / math.cos(math.pi / 6))
    b = ph.block_on(c, s, 2.0, 0.8, 0.4)
    assert np.allclose(b.side("bottom"), s.at(2.0))
    assert math.isclose(b.angle, 30)
    left = ph.incline(Canvas(), (0, 0), base=4, angle=30, rising="left")
    assert left.u[0] < 0 and left.n[1] > 0 and math.isclose(left.tilt, -30)


# ---------------------------------------------------------------------------------------------- fields
def test_field_and_potential_of_point_charges():
    one = [(2.0, (0, 0))]
    assert np.allclose(ph.field_at(one, (2, 0)), (0.5, 0))           # q / r^2 along r
    assert math.isclose(ph.potential_at(one, (0, 4)), 0.5)
    dip = [(1, (-1, 0)), (-1, (1, 0))]
    assert ph.field_at(dip, (0, 0))[0] > 0                           # from + to -
    assert math.isclose(ph.potential_at(dip, (0, 3)), 0, abs_tol=1e-12)


def test_field_lines_of_one_charge_are_radial():
    c = Canvas()
    lines = ph.field_lines(c, [(1, (0, 0))], n=8, box=(-2, 2, -2, 2))
    assert len(lines) == 8
    for pts in lines:
        d = pts[-1] / np.linalg.norm(pts[-1])
        assert np.allclose(pts[0] / np.linalg.norm(pts[0]), d, atol=1e-6)
    lines = ph.field_lines(Canvas(), [(-2, (0, 0))], n=6, box=(-2, 2, -2, 2))
    assert len(lines) == 6
    assert np.linalg.norm(lines[0][-1]) < np.linalg.norm(lines[0][0])  # toward the negative charge


def test_dipole_lines_end_on_the_negative_charge():
    lines = ph.field_lines(Canvas(), [(1, (-1, 0)), (-1, (1, 0))], n=12, box=(-3, 3, -3, 3))
    ends = [np.linalg.norm(pts[-1] - (1, 0)) for pts in lines]
    assert sum(e < 0.2 for e in ends) >= 6


def test_contour_and_equipotentials():
    curves = ph.contour(lambda x, y: x * x + y * y, (-2, 2, -2, 2), 1.0, n=80)
    assert len(curves) == 1
    r = np.hypot(curves[0][:, 0], curves[0][:, 1])
    assert np.allclose(r, 1, atol=2e-3)
    out = ph.equipotentials(Canvas(), [(1, (0, 0))], [2.0], box=(-1, 1, -1, 1), n=101)
    r = np.hypot(*np.vstack(out[2.0]).T)
    assert np.allclose(r, 0.5, atol=5e-3)                          # V = q / r = 2 at r = 0.5


# ---------------------------------------------------------------------------------------------- circuits
def test_circuit_parts_draw_and_keep_their_leads():
    c = Canvas()
    ph.resistor(c, (0, 0), (2, 0), "R")
    ph.resistor(c, (0, 1), (2, 1), "R", iec=True)
    ph.capacitor(c, (2, 0), (2, -2), "C")
    ph.inductor(c, (2, -2), (0, -2), "L")
    ph.battery(c, (0, -2), (0, 0), r"\mathcal{E}", cells=2)
    ph.switch(c, (3, 0), (4, 0), "S")
    ph.meter(c, (4, 0), (5, 0), "A")
    ph.lamp(c, (5, 0), (6, 0))
    ph.current(c, (0, -2), (0, 0))
    ph.junction(c, (2, 0), "A")
    first = paths(c)[0]
    assert np.allclose(first[0], (0, 0))                              # the lead starts at p
    texts = label_texts(c)
    for t in ("$R$", "$C$", "$L$", r"$\mathcal{E}$", "$S$", r"$\mathrm{A}$", "$I$"):
        assert t in texts
    assert r"\begin{tikzpicture}" in figlib.picture(c, 4, 2)


# ---------------------------------------------------------------------------------------------- data
def test_linear_fit_matches_numpy():
    x = np.array([0.1, 0.2, 0.3, 0.4, 0.5, 0.6])
    y = np.array([1.05, 1.92, 3.01, 3.88, 4.95, 5.93])
    dy = np.array([0.2, 0.2, 0.25, 0.25, 0.3, 0.3])
    f = ph.linear_fit(x, y, dy)
    coef, cov = np.polyfit(x, y, 1, w=1 / dy, cov="unscaled")
    assert np.allclose([f.slope, f.intercept], coef)
    assert np.allclose([f.slope_err, f.intercept_err], np.sqrt(np.diag(cov)))
    assert f.dof == 4 and f.chi2 > 0
    g = ph.linear_fit(x, y)
    coef, cov = np.polyfit(x, y, 1, cov=True)
    assert np.allclose([g.slope, g.intercept], coef)
    assert np.allclose([g.slope_err, g.intercept_err], np.sqrt(np.diag(cov)))
    exact = ph.linear_fit([0, 1, 2, 3], [1, 3, 5, 7])
    assert math.isclose(exact.slope, 2) and math.isclose(exact.intercept, 1) and exact.slope_err < 1e-9
    with pytest.raises(ValueError):
        ph.linear_fit([0, 1], [0, 1])


def test_errorbars_frame_and_table(tmp_path):
    c = Canvas(aspect="auto")
    ph.plot_frame(c, 0, 1, 0, 10, x="t", xunit="s", y="v", yunit="m/s")
    ph.errorbars(c, [0.2, 0.5], [3, 6], yerr=0.5, xerr=[0.05, 0])
    texts = label_texts(c)
    assert r"$t\;(\mathrm{s})$" in texts and r"$v\;(\mathrm{m/s})$" in texts
    bars = [p for p in paths(c) if len(p) == 2 and np.isclose(p[0][0], 0.2) and np.isclose(p[1][0], 0.2)]
    assert any(np.allclose(p, [(0.2, 2.5), (0.2, 3.5)]) for p in bars)
    f = tmp_path / "orbit.csv"
    f.write_text("# t in s\nt,x,y\n0,1,0\n1,0,1\n")
    t = ph.read_table(str(f))
    assert list(t) == ["t", "x", "y"] and np.allclose(t["y"], [0, 1])
    assert ph.quantity("E") == "E"


def test_frame_maps_data_into_its_box():
    c = Canvas()
    f = ph.Frame(c, (0, 4), (0, 20), box=(5, 0, 9, 3))
    assert np.allclose(f(0, 0), (5, 0)) and np.allclose(f(4, 20), (9, 3)) and np.allclose(f(2, 10), (7, 1.5))
    assert np.allclose(f.pts([0, 4], [20, 0]), [(5, 3), (9, 0)])
    f.axes("t", "v", "s", "m/s", xticks=range(5), yticks=(0, 10, 20))
    texts = label_texts(c)
    assert r"$v\;(\mathrm{m/s})$" in texts and "$4$" in texts and "$20$" in texts
    ticks = [it for it in c.items if it["kind"] == "label" and it["text"] in ("$1$", "$10$")]
    assert all(it["size"] == "footnotesize" for it in ticks)
    pts = f.curve(lambda t: 9.81 * t, 0, 2, label="v = g t")
    assert np.allclose(pts[-1], f(2, 19.62))
    f.errorbars([1, 3], [10, 15], yerr=2.0)
    assert any(len(p) == 2 and np.allclose(p, [f(1, 8), f(1, 12)]) for p in paths(c))  # scaled into the box
    fit = ph.linear_fit([0, 1, 2, 3], [1, 3, 5, 7])
    f.fit_line(fit, 0, 3)
    assert any(len(p) == 2 and np.allclose(p, [f(0, 1), f(3, 7)]) for p in paths(c))


def test_force_colours_by_kind():
    c = Canvas()
    ph.force(c, (0, 0), (0, -1), "m g", kind="weight")
    ph.force(c, (0, 0), (0, 1), "N", kind="normal")
    colours = [it["color"] for it in c.items if it["kind"] == "path"]
    assert colours == ["series1", "series3"]
    with pytest.raises(ValueError):
        ph.force(c, (0, 0), (1, 0), kind="magic")


def test_cart_person_mark_and_bars():
    c = Canvas()
    b = ph.cart(c, (2, 0), w=1.0, h=0.4, label="m")
    assert np.allclose(b.center, (2, 0.15 + 0.2))                 # the wheels (r = 0.1) under the body
    wheels = [it for it in c.items if it["kind"] == "path" and it["fill"] == "white"]
    assert len(wheels) == 2 and all(math.isclose(min(p[1] for p in it["pts"]), 0, abs_tol=1e-3) for it in wheels)
    b = ph.cart(Canvas(), (0, 0), angle=90)
    assert np.allclose(b.center, (-(0.15 + 0.175), 0))
    hand = ph.person(c, (0, 0), h=2.0, arm=0)
    assert np.allclose(hand, (0.64, 1.46))
    ph.cm_mark(c, (1, 1), label="CM")
    assert "CM" in " ".join(label_texts(c))
    right = ph.energy_bars(c, (0, 0), [3, 0, -1], labels=["K", "U", "W"], total=2, total_label="E")
    assert math.isclose(right, 3 * 0.4)
    bars = [it["pts"] for it in c.items
            if it["kind"] == "path" and it["closed"] and it["color"] == "accent" and it["fill"]]
    assert len(bars) == 2                                            # no bar for the zero
    assert math.isclose(max(p[1] for p in bars[0]), 3) and math.isclose(min(p[1] for p in bars[1]), -1)


def test_conic_and_projectile():
    for e in (0.0, 0.5, 1.0, 1.8):
        pts = ph.conic(2.0, e, focus=(1, 0), angle=30)
        r = np.linalg.norm(pts - (1, 0), axis=1)
        nu = np.arctan2(pts[:, 1], pts[:, 0] - 1) - math.radians(30)
        assert np.allclose(r * (1 + e * np.cos(nu)), 2.0)        # r = p / (1 + e cos nu)
        assert r.max() <= 20 + 1e-9
    assert np.allclose(ph.conic(1.0, 0.0)[0], ph.conic(1.0, 0.0)[-1])
    with pytest.raises(ValueError):
        ph.conic(1.0, 2.0, nu=(-170, 170))
    path = ph.projectile(20.0, 45.0, g=10.0)
    assert np.allclose(path[0], (0, 0)) and math.isclose(path[-1][0], 40.0) and abs(path[-1][1]) < 1e-9
    assert math.isclose(path[:, 1].max(), 10.0, rel_tol=1e-3)       # v0^2 sin^2 / 2 g
    path = ph.projectile(10.0, 0.0, h0=5.0, g=10.0)
    assert math.isclose(path[-1][0], 10.0)                          # t = 1 s from 5 m


# ---------------------------------------------------------------------------------------------- orbits
def test_kepler_and_the_ellipse():
    for e in (0.0, 0.3, 0.9, 0.99):
        for M in (0.1, 1.0, 3.0, 5.5):
            E = ph.kepler(M, e)
            assert math.isclose(E - e * math.sin(E), M, abs_tol=1e-12)
    o = ph.orbit(Canvas(), a=2.0, e=0.5, focus=(1, 1), angle=90, labels={"peri": "P"})
    assert np.allclose(o.peri, (1, 2.0))                     # a (1 - e) up from the focus
    assert np.allclose(o.apo, (1, -2.0))                     # a (1 + e) down
    assert math.isclose(np.linalg.norm(o.point(90) - o.focus), o.p)
    d = np.linalg.norm(o.point(57) - o.focus) + np.linalg.norm(o.point(57) - o.other_focus)
    assert math.isclose(d, 2 * o.a)                          # the sum of the distances to the foci
    with pytest.raises(ValueError):
        ph.orbit(Canvas(), e=1.0)


def test_equal_areas_in_equal_times():
    c = Canvas()
    o = ph.orbit(c, a=1.0, e=0.6)
    areas = []
    for f0 in (0.0, 0.3, 0.55):
        p0, p1 = o.at_time(f0), o.at_time(f0 + 0.1)
        nu0 = math.degrees(math.atan2(*(p0 - o.focus)[::-1])) % 360
        nu1 = math.degrees(math.atan2(*(p1 - o.focus)[::-1])) % 360
        areas.append(ph.swept_area(c, o, nu0, nu1))
    whole = math.pi * o.a * o.b
    assert np.allclose(areas, whole / 10, rtol=2e-3)


# ---------------------------------------------------------------------------------------------- the gallery and labels
def test_the_gallery_of_the_kit_draws():
    _, registered = figs._load(EXAMPLES, "M1")
    assert len(registered) >= 10
    for f in registered.values():
        assert make(f).startswith(r"\begin{tikzpicture}")


@pytest.mark.skipif(not (shutil.which("tectonic") and shutil.which("pdftocairo")), reason="needs Tectonic")
def test_the_gallery_of_the_kit_compiles(tmp_path):
    _, registered = figs._load(EXAMPLES, "M1")
    items = [(n, make(f)) for n, f in registered.items()]
    assert figs.compile_tikz("M1", items, str(tmp_path)) == []


def test_decimal_comma_in_labels_only():
    t = (r"\draw (0.5,1.25) -- (2.5,3);" "\n"
         r"\node[anchor=north,font=\small] at (0.5,0) {$0.5$};" "\n"
         r"\node at (1.5,2.5) {\small 9.81 m/s, $g = 9.81\,\mathrm{m/s^2}$, step 3};")
    out = i18n.decimal_comma(t)
    assert r"\draw (0.5,1.25) -- (2.5,3);" in out
    assert r"at (0.5,0) {$0{,}5$}" in out
    assert r"{\small 9,81 m/s, $g = 9{,}81\,\mathrm{m/s^2}$, step 3}" in out
    assert "vi" in i18n.DECIMAL_COMMA
