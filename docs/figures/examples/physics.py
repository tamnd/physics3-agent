"""Gallery: the physics kit (forces, set-ups, fields, circuits, data and orbits)."""

import math

from phb.figlib import FULL, HALF, WIDE, figure
from phb.figlib import physics as ph

CODE = "M1"


@figure("gallery-vectors-physics", size=(FULL, 1.7), panels=3)
def vectors(a, b, c):
    """A force with its components, forces tip to tail, and a length marked as in a drawing."""
    ph.coord_axes(a, (0, 0), 2.4, labels=("x", "y"), color="muted")
    fx, fy = ph.components(a, (0, 0), (2, 1.3), labels=("F_x", "F_y"))
    ph.force(a, (0, 0), (2, 1.3), r"\mathbf{F}")
    a.angle((0, 0), (1, 0), (2, 1.3), r"\alpha", r=14)
    assert math.isclose(fx, 2) and math.isclose(fy, 1.3)
    a.caption = "components"
    s = ph.tip_to_tail(b, (0, 0), [(1.6, 0.3), (0.4, 1.2), (-0.8, 0.5)],
                       [r"\mathbf{F}_1", r"\mathbf{F}_2", r"\mathbf{F}_3"], total=r"\mathbf{F}")
    assert math.isclose(s[0], 1.2) and math.isclose(s[1], 2.0)
    b.caption = "a sum"
    body = ph.block(c, (0, 0.35), 1.4, 0.7, label="m")
    ph.ground(c, -1.2, 1.2)
    ph.dimension(c, body.corner("top left"), body.corner("top right"), r"\ell", offset=0.3)
    c.caption = "a length"


@figure("gallery-free-body", size=(FULL, 1.9), panels=3)
def free_body(a, b, c):
    """Free-body diagrams: a point, a block pulled at an angle, and a ball on a string. The net force comes back."""
    net = ph.free_body(a, [((0, -1.0), "m g"), ((0, 1.0), "N")], body="point")
    assert abs(net).max() < 1e-12
    a.caption = "at rest"
    t = math.radians(30)
    T, mg, f = 1.5, 1.3, 0.4
    N = mg - T * math.sin(t)
    ph.free_body(b, [((T * math.cos(t), T * math.sin(t)), "T"), ((0, -mg), "m g"), ((0, N), "N"), ((-f, 0), "f")],
                 body="block", size=(0.9, 0.6), net=r"\mathbf{F}_{\mathrm{net}}")
    b.caption = "pulled"
    ph.ceiling(c, -0.6, 0.6, 1.6)
    ph.rope(c, [(0, 1.6), (0, 0.18)])
    ph.free_body(c, [((0, 0.9), "T", (0, 0.18)), ((0, -0.9), "m g", (0, -0.18))], body="ball", size=(0.36, 0.36))
    c.caption = "hanging"


@figure("gallery-mechanisms", size=(FULL, 2.0), panels=3, ratios=(1.2, 1, 1.1))
def mechanisms(a, b, c):
    """A block on an incline, a spring to a wall, and an Atwood machine on a pulley."""
    s = ph.incline(a, base=3.0, angle=30)
    blk = ph.block_on(a, s, 1.6, 0.7, 0.45, label="m")
    ph.coord_axes(a, blk.side("top") + 0.15 * s.n, 0.6, labels=("x", "y"), angle=s.tilt, color="muted")
    a.caption = "an incline"
    ph.wall(b, 0, 0, 1.0, side="left")
    ph.ground(b, 0, 2.8)
    ph.spring(b, (0, 0.3), (1.6, 0.3), label="k")
    ph.block(b, (1.95, 0.3), 0.7, 0.6, label="m")
    b.caption = "a spring"
    ph.ceiling(c, -0.5, 0.5, 2.4)
    p = ph.pulley(c, (0, 1.9), 0.3, support=(0, 2.4))
    m1, m2 = ph.block(c, (-0.3, 0.6), 0.4, 0.4, label="m_1"), ph.block(c, (0.3, 1.0), 0.4, 0.4, label="m_2")
    L = ph.rope_over(c, p, m1.side("top"), m2.side("top"))
    assert L > 0
    c.caption = "a pulley"


@figure("gallery-fields", size=(FULL, 2.2), panels=2)
def fields(a, b):
    """The field lines and the equipotentials of a dipole, and of two equal charges."""
    dip = [(1, (-1, 0)), (-1, (1, 0))]
    box = (-2.6, 2.6, -1.8, 1.8)
    ph.equipotentials(a, dip, [-1.2, -0.6, -0.25, 0.25, 0.6, 1.2], box=box)
    ph.field_lines(a, dip, n=12, box=box)
    a.caption = "a dipole"
    two = [(1, (-1, 0)), (1, (1, 0))]
    ph.equipotentials(b, two, [1.6, 2.2, 3.0], box=box)
    ph.field_lines(b, two, n=12, box=box)
    b.caption = "two equal charges"


@figure("gallery-circuit", size=(WIDE, 2.2))
def circuit(c):
    """A circuit: battery, switch, resistor, lamp, capacitor, inductor, two meters and the current."""
    ph.battery(c, (0, 0), (0, 2), r"\mathcal{E}", side=1)
    ph.switch(c, (0, 2), (1.5, 2), "S", side=1)
    ph.resistor(c, (1.5, 2), (3, 2), "R")
    ph.meter(c, (3, 2), (4.5, 2), "A")
    ph.inductor(c, (4.5, 2), (4.5, 0), "L", side=-1)
    ph.capacitor(c, (4.5, 0), (3, 0), "C")
    ph.lamp(c, (3, 0), (1.5, 0))
    ph.resistor(c, (1.5, 0), (0, 0), "R_2", iec=True)
    ph.junction(c, (1.5, 2))
    ph.junction(c, (3, 2))
    ph.wire(c, [(1.5, 2), (1.5, 2.8), (2.25, 2.8)])
    ph.meter(c, (2.25, 2.8), (3, 2.8), "V", r=0.18, label=None)
    ph.wire(c, [(3, 2.8), (3, 2)])
    ph.current(c, (4.5, 2), (4.5, 0), "I", t=0.2)


@figure("gallery-data", size=(FULL, 2.2), panels=2, aspect="auto", share=False)
def data(a, b):
    """A plot of data with error bars and a weighted fit, and a plot of computed values in a frame with units."""
    t = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6]
    v = [1.05, 1.92, 3.01, 3.88, 4.95, 5.93]
    dv = [0.2, 0.2, 0.25, 0.25, 0.3, 0.3]
    fit = ph.linear_fit(t, v, dv)
    assert abs(fit.slope - 9.8) < 0.3 and fit.dof == 4
    ph.plot_frame(a, 0, 0.7, 0, 7, x="t", xunit="s", y="v", yunit="m/s", xticks=[0, 0.2, 0.4, 0.6],
                  yticks=[0, 2, 4, 6])
    ph.fit_line(a, fit, 0, 0.68)
    ph.errorbars(a, t, v, dv)
    a.caption = "data and a fit"
    ts = [i * 0.02 for i in range(51)]
    ph.plot_frame(b, 0, 1, -1.2, 1.2, x="t", xunit="s", y="x", yunit="m", yticks=[-1, 0, 1])
    b.curve([(s, math.exp(-1.5 * s) * math.cos(2 * math.pi * 2 * s)) for s in ts])
    b.caption = "a damped oscillator"


@figure("gallery-orbits", size=(FULL, 2.0), panels=2, ratios=(1.25, 1))
def orbits(a, b):
    """A Kepler orbit with its foci, apsides and semi-axes, and equal areas swept in equal times."""
    o = ph.orbit(a, a=1.5, e=0.6, sun="S", labels={"peri": "P", "apo": "A", "focus": "F'"})
    ph.semi_axes(a, o)
    a.caption = "an ellipse"
    o2 = ph.orbit(b, a=1.5, e=0.6, sun=None, foci=False)
    b.circle(o2.focus, 0.07, color="accent", fill="accent!40")
    areas = []
    for f0 in (0.0, 0.45):
        p0, p1 = o2.at_time(f0), o2.at_time(f0 + 0.1)
        nu0 = math.degrees(math.atan2(*(p0 - o2.focus)[::-1]))
        nu1 = math.degrees(math.atan2(*(p1 - o2.focus)[::-1]))
        areas.append(ph.swept_area(b, o2, nu0 - 0.0, nu1))
    assert abs(areas[0] - areas[1]) < 0.01 * areas[0]
    b.caption = "equal times"


@figure("gallery-incline-forces", size=(HALF, 1.9))
def incline_forces(c):
    """A free-body diagram on an incline, with the weight split along and across the slope."""
    s = ph.incline(c, base=3.6, angle=25)
    blk = ph.block_on(c, s, 2.2, 0.7, 0.45)
    th = math.radians(25)
    g = 1.6
    ph.components(c, blk.center, (0, -g), labels=(r"m g \sin\theta", r"m g \cos\theta"), axis=s.tilt,
                  pos=("auto", "auto"))
    ph.force(c, blk.center, (0, -g), "m g")
    ph.force(c, blk.side("bottom"), g * math.cos(th) * s.n, "N")
    ph.force(c, blk.side("bottom") + 0.2 * s.u, g * math.sin(th) * s.u, "f")


@figure("gallery-cart-graph", size=(FULL, 2.0))
def cart_graph(c):
    """A push on a cart, a graph of its speed in a frame beside it, and energy bars, all on one canvas."""
    ph.ground(c, -0.5, 2.4)
    hand = ph.person(c, (0, 0), h=1.4, arm=-40, lean=0.1)
    cart = ph.cart(c, (hand[0] + 0.6, 0), w=1.2, h=0.7, r=0.12, label="m")
    ph.force(c, cart.corner("top left") + (0, 0.2), (0.8, 0), "F", kind="push")
    ph.cm_mark(c, cart.center + (0.35, -0.12), r=0.08)
    f = ph.Frame(c, (0, 4), (0, 2), box=(3.2, 0.1, 5.8, 1.6))
    f.axes("t", "v", "s", "m/s", xticks=range(5), yticks=(0, 1, 2))
    f.curve(lambda t: 0.45 * t, 0, 4, label="v = a t", at=0.9)
    f.errorbars([0.5, 1.5, 2.5, 3.5], [0.25, 0.66, 1.15, 1.55], yerr=0.1)
    ph.energy_bars(c, (7.0, 0.1), [0.5, 1.0], labels=["K", "U"], colors=["accent", "muted"], total=1.5,
                   total_label="E")


@figure("gallery-conics", size=(FULL, 2.0), panels=2, ratios=(1, 1.3))
def conics(a, b):
    """Orbits r = p / (1 + e cos nu) for four eccentricities, and the paths of a ball thrown at three angles."""
    a.circle((0, 0), 0.07, color="accent", fill="accent!40")
    # Each label goes where its curve is alone: the periapsis of the circle, the apoapsis of the ellipse and the far
    # ends of the open orbits. All four meet at (0, 1) and (0, -1), where r = p.
    for e, dash, at, pos in ((0.0, "solid", 180, "right"), (0.5, "solid", 0, "left"), (1.0, "dashed", -1, "above"),
                             (1.6, "dotted", 0, "below")):
        pts = ph.conic(1.0, e, rmax=2.6)
        col = "accent" if e == 0.5 else "ink"
        a.path(pts, color=col, width=1.0, dash=dash)
        a.label(pts[at], f"e = {e:g}", pos=pos, color=col)
    a.caption = "conics"
    ph.ground(b, -0.4, 10.8)
    for deg in (30, 45, 60):
        path = ph.projectile(10.0, deg)
        b.path(path, color="accent" if deg == 45 else "ink", width=1.0)
        b.label(path[len(path) // 2], f"{deg}^\\circ", pos="above")
    b.caption = "projectiles"
