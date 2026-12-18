# Gallery of the figure library

Each picture is drawn by the program under it. The programs are in docs/figures/examples/, and `uv run python scripts/gallery.py` draws them again. The rules and the API are in [figures.md](../figures.md).

## basics.py

Gallery: the canvas. Points, segments, marks, axes, number lines, panels and a figure in space.

### gallery-triangle

Points with labels placed by the canvas, marks of angles and equal sides, and a brace.

![gallery-triangle](gallery-triangle.png)

```python
@figure("gallery-triangle", size=(HALF, 1.9))
def triangle(c):
    A, B, C = (0, 0), (4, 0), (1.2, 2.4)
    c.polygon([A, B, C])
    c.region([A, B, C], k=0.9)
    c.points([A, B, C], ["A", "B", "C"])
    c.angle(A, B, C, r"\alpha")
    H = (1.2, 0)
    c.helper(C, H)
    c.right_angle(H, B, C)
    c.brace((4, -0.12), (0, -0.12), "c")
```

### gallery-graph

Axes with nice ticks, the graph of a function, the region under it, and a marked point.

![gallery-graph](gallery-graph.png)

```python
@figure("gallery-graph", size=(HALF, 1.9))
def graph(c):
    f = lambda x: 0.5 * x * x - 1    # noqa: E731
    c.axes(-2.2, 2.2, -1.4, 1.8, grid=True)
    xs = [i / 20 for i in range(-28, 29)]
    c.region([(-1.4142, 0)] + [(x, f(x)) for x in xs] + [(1.4142, 0)], k=0.85)
    c.function(f, -2.2, 2.2, ymax=1.8)
    c.point((2, f(2)), r"(2,\,1)")
```

### gallery-number-line

A number line with a hollow and a full point.

![gallery-number-line](gallery-number-line.png)

```python
@figure("gallery-number-line", size=(WIDE, 0.8))
def line(c):
    c.number_line(-3, 5)
    c.point((-1.5, 0), "-1.5", pos="above", color="accent", hollow=True, r=2.2)
    c.point((math.pi, 0), r"\pi", pos="above", color="accent", r=2.2)
```

### gallery-panels

Three panels at one scale. Each canvas sets its caption; the panel letters come by themselves.

![gallery-panels](gallery-panels.png)

```python
@figure("gallery-panels", size=(FULL, 1.6), panels=3)
def panels(a, b, c):
    for k, p in enumerate((a, b, c), 1):
        p.grid(0, 3, 0, 2)
        p.vector((0, 0), (k, 2 - k / 2), label=rf"\mathbf{{v}}_{k}", color="accent", width=1.2)
        p.caption = f"$k = {k}$"
```

### gallery-space

Two planes in space in depth order, the line where they meet, and the axes.

![gallery-space](gallery-space.png)

```python
@figure("gallery-space", size=(HALF, 2.0), view=(-50, 22))
def space(c):
    from phb.figlib.geom import plane_patch
    c.polygon3(plane_patch((0, 0, 1), 0, (0, 0, 0), 1.2), fill="accent", k=0.86)
    c.polygon3(plane_patch((1, 0, 0), 0, (0, 0, 0), 1.2), fill="muted", k=0.7)
    c.segment3((0, -1.2, 0), (0, 1.2, 0), color="accent", width=1.4)
    c.axes3(1.6)
    c.point((0, 0, 0), "O")
```

## linalg.py

Gallery: the linear algebra kit.

### gallery-vectors

The parallelogram rule, and the combination 2u + v on the grid of u and v.

![gallery-vectors](gallery-vectors.png)

```python
@figure("gallery-vectors", size=(FULL, 1.9), panels=2)
def vectors(a, b):
    la.parallelogram(a, (2.2, 0.4), (0.8, 1.5))
    a.caption = "the sum"
    la.combination(b, (1.0, 0.3), (0.3, 0.8), 2, 1, grid=(-1, 3, -1, 2))
    b.caption = "a combination"
```

### gallery-unit-square

The unit square, and its image under a matrix A with its area det A.

![gallery-unit-square](gallery-unit-square.png)

```python
@figure("gallery-unit-square", size=(FULL, 1.8), panels=2)
def unit_square(a, b):
    a.grid(-0.5, 3.5, -0.5, 2.5)
    la.unit_square(a)
    a.caption = "the unit square"
    b.grid(-0.5, 3.5, -0.5, 2.5)
    la.unit_square(b, [[2, 1], [0.5, 1.5]])
    b.caption = r"its image under $A$"
```

### gallery-planes

Three planes, in depth order, that meet in one point. The kind comes from the ranks, in fractions.

![gallery-planes](gallery-planes.png)

```python
@figure("gallery-planes", size=(HALF, 2.0), view=best_view([r[:3] for r in ROWS]))
def planes(c):
    assert la.planes_meet(c, ROWS, half=1.5, center=(1, 2, 3), point_label="(1,2,3)") == "one"
```

### gallery-row-reduction

The steps of Gauss-Jordan elimination, in exact fractions. TeX sets the table.

![gallery-row-reduction](gallery-row-reduction.png)

```python
@figure("gallery-row-reduction", size=(FULL, 2.6))
def row_reduction(c):
    la.row_reduction(c, [[1, 1, 1, 6], [2, 1, -1, 1], [1, -1, 2, 5]], per_row=3)
```

### gallery-complex

The complex plane with z = 2 + i, its modulus and its argument.

![gallery-complex](gallery-complex.png)

```python
@figure("gallery-complex", size=(HALF, 2.0))
def complex_plane(c):
    la.complex_plane(c, 2 + 1j)
```

## physics.py

Gallery: the physics kit (forces, set-ups, fields, circuits, data and orbits).

### gallery-vectors-physics

A force with its components, forces tip to tail, and a length marked as in a drawing.

![gallery-vectors-physics](gallery-vectors-physics.png)

```python
@figure("gallery-vectors-physics", size=(FULL, 1.7), panels=3)
def vectors(a, b, c):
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
```

### gallery-free-body

Free-body diagrams: a point, a block pulled at an angle, and a ball on a string. The net force comes back.

![gallery-free-body](gallery-free-body.png)

```python
@figure("gallery-free-body", size=(FULL, 1.9), panels=3)
def free_body(a, b, c):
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
```

### gallery-mechanisms

A block on an incline, a spring to a wall, and an Atwood machine on a pulley.

![gallery-mechanisms](gallery-mechanisms.png)

```python
@figure("gallery-mechanisms", size=(FULL, 2.0), panels=3, ratios=(1.2, 1, 1.1))
def mechanisms(a, b, c):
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
```

### gallery-fields

The field lines and the equipotentials of a dipole, and of two equal charges.

![gallery-fields](gallery-fields.png)

```python
@figure("gallery-fields", size=(FULL, 2.2), panels=2)
def fields(a, b):
    dip = [(1, (-1, 0)), (-1, (1, 0))]
    box = (-2.6, 2.6, -1.8, 1.8)
    ph.equipotentials(a, dip, [-1.2, -0.6, -0.25, 0.25, 0.6, 1.2], box=box)
    ph.field_lines(a, dip, n=12, box=box)
    a.caption = "a dipole"
    two = [(1, (-1, 0)), (1, (1, 0))]
    ph.equipotentials(b, two, [1.6, 2.2, 3.0], box=box)
    ph.field_lines(b, two, n=12, box=box)
    b.caption = "two equal charges"
```

### gallery-circuit

A circuit: battery, switch, resistor, lamp, capacitor, inductor, two meters and the current.

![gallery-circuit](gallery-circuit.png)

```python
@figure("gallery-circuit", size=(WIDE, 2.2))
def circuit(c):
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
```

### gallery-data

A plot of data with error bars and a weighted fit, and a plot of computed values in a frame with units.

![gallery-data](gallery-data.png)

```python
@figure("gallery-data", size=(FULL, 2.2), panels=2, aspect="auto", share=False)
def data(a, b):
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
```

### gallery-orbits

A Kepler orbit with its foci, apsides and semi-axes, and equal areas swept in equal times.

![gallery-orbits](gallery-orbits.png)

```python
@figure("gallery-orbits", size=(FULL, 2.0), panels=2, ratios=(1.25, 1))
def orbits(a, b):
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
```

### gallery-incline-forces

A free-body diagram on an incline, with the weight split along and across the slope.

![gallery-incline-forces](gallery-incline-forces.png)

```python
@figure("gallery-incline-forces", size=(HALF, 1.9))
def incline_forces(c):
    s = ph.incline(c, base=3.6, angle=25)
    blk = ph.block_on(c, s, 2.2, 0.7, 0.45)
    th = math.radians(25)
    g = 1.6
    ph.components(c, blk.center, (0, -g), labels=(r"m g \sin\theta", r"m g \cos\theta"), axis=s.tilt,
                  pos=("auto", "auto"))
    ph.force(c, blk.center, (0, -g), "m g")
    ph.force(c, blk.side("bottom"), g * math.cos(th) * s.n, "N")
    ph.force(c, blk.side("bottom") + 0.2 * s.u, g * math.sin(th) * s.u, "f")
```

### gallery-cart-graph

A push on a cart, a graph of its speed in a frame beside it, and energy bars, all on one canvas.

![gallery-cart-graph](gallery-cart-graph.png)

```python
@figure("gallery-cart-graph", size=(FULL, 2.0))
def cart_graph(c):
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
```

### gallery-conics

Orbits r = p / (1 + e cos nu) for four eccentricities, and the paths of a ball thrown at three angles.

![gallery-conics](gallery-conics.png)

```python
@figure("gallery-conics", size=(FULL, 2.0), panels=2, ratios=(1, 1.3))
def conics(a, b):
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
```

## school.py

Gallery: the school kit. Every drawing comes from numbers, so a change of a number changes the picture.

### gallery-counting

Counters in a dice pattern, a die, a ten frame for 7, and tally marks for 7.

![gallery-counting](gallery-counting.png)

```python
@figure("gallery-counting", size=(FULL, 1.3), panels=4, ratios=(1.2, 1, 1.5, 0.8))
def counting(a, b, c, d):
    for p in (a, b, c, d):
        s.kid(p)
    s.dots(a, 6, how="dice")
    a.caption = "counters"
    s.die(b, 5)
    b.caption = "a die"
    s.ten_frame(c, 7)
    c.caption = "a ten frame"
    s.tally(d, 7)
    d.caption = "tally marks"
```

### gallery-base-ten

Base ten blocks for 134: one hundred, three tens and four ones.

![gallery-base-ten](gallery-base-ten.png)

```python
@figure("gallery-base-ten", size=(WIDE, 1.2))
def base_ten(c):
    s.kid(c)
    s.base_ten(c, 1, 3, 4)
```

### gallery-tracks

A number track with jumps of 3, and a part of the hundred square.

![gallery-tracks](gallery-tracks.png)

```python
@figure("gallery-tracks", size=(FULL, 1.9), panels=2, ratios=(1.4, 1), share=False)
def tracks(a, b):
    s.kid(a)
    pos = s.number_track(a, 0, 10, marked=(3, 6, 9))
    s.jumps(a, [pos[k][0] for k in (0, 3, 6, 9)], y=pos[0][1] + 0.35, labels=["+3"] * 3)
    a.caption = "jumps of 3"
    s.kid(b)
    s.hundred_square(b, marked=range(5, 51, 5))
    b.caption = "multiples of 5"
```

### gallery-bars

A bar model of 3 + 5 = 8, and two bars compared.

![gallery-bars](gallery-bars.png)

```python
@figure("gallery-bars", size=(FULL, 1.5), panels=2)
def bars(a, b):
    s.kid(a)
    s.bar(a, [3, 5], ["3", "5"], unit=0.6, total="8")
    a.caption = "parts and whole"
    s.kid(b)
    s.compare_bars(b, 7, 4, "7", "4", names=("Ana", "Ben"), unit=0.6)
    b.caption = "compare"
```

### gallery-balance-machine

A balance scale for 2x + 1 = 7, and a function machine for 3n + 2.

![gallery-balance-machine](gallery-balance-machine.png)

```python
@figure("gallery-balance-machine", size=(FULL, 1.6), panels=2)
def balance_machine(a, b):
    s.kid(a)
    s.balance(a, ["x", "x", "1"], ["7"])
    a.caption = "a balance"
    s.kid(b, "normalsize")
    s.machine(b, [r"\times 3", r"+\,2"], ["n", "3n", "3n + 2"], under=["5", "15", "17"])
    b.caption = "a machine"
```

### gallery-arrays-fractions

An array of 3 rows of 4, a fraction strip for 3/5, and a fraction circle for 3/8.

![gallery-arrays-fractions](gallery-arrays-fractions.png)

```python
@figure("gallery-arrays-fractions", size=(FULL, 1.5), panels=3, ratios=(1, 1.6, 0.8))
def arrays_fractions(a, b, c):
    for p in (a, b, c):
        s.kid(p)
    s.array(a, 3, 4)
    a.caption = r"$3 \times 4$"
    s.fraction_strip(b, 5, 3)
    b.caption = "a strip"
    s.fraction_circle(c, 8, 3)
    c.caption = "a circle"
```

### gallery-grid-icons

A coordinate grid with a point, and the icons: car, apple and coin.

![gallery-grid-icons](gallery-grid-icons.png)

```python
@figure("gallery-grid-icons", size=(FULL, 1.6), panels=2, ratios=(1, 1.4), share=False)
def grid_icons(a, b):
    s.kid(a, "normalsize")
    s.coordinate_grid(a, 0, 5, 0, 3)
    a.point((3, 2), r"(3,\,2)", color="accent", r=2.2)
    a.caption = "a grid"
    s.kid(b)
    s.road(b, -0.2, 3.2, -0.05, width=1.0)
    s.car(b, (1.4, 0), s=1.2)
    s.apple(b, (4.2, 0.2), s=1.0)
    s.coin(b, (5.6, 0.2), s=1.0, value="5")
    b.caption = "icons"
```
