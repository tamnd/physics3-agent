"""The covers of the volumes: one design for the whole series, drawn from the data of volume.yaml.

Each cover has the cloth colour of its shelf, a physical motif of the shelf drawn in thin cream lines with one mark
in gold, and the type: the series and the level at the top, the code in gold, the title and the author at the
bottom. The number of the volume changes the motif (the power law of a fit, the lattice of a crystal, the tilt of a
dipole, ...), so each volume of a shelf has its own picture. A school volume has a picture of its subject (SCHOOL: a
push for S1, a lamp and a mirror for S2, a magnet for S4, the phases of the Moon for S5), or a pendulum. The number
also makes the cloth a little darker (cloth), so two volumes of a shelf side by side differ.

The motif is a list of shapes (lines, circles, polygons) in a box of 700 by 1000 units, the page of the PDF at 7 by
10 inches. Two writers draw the same list:

    art_svg(code, title, level)       the picture without type, for the web: the type of the web cover is HTML
                                      over the picture, in the font of the site (cover_html, and shelf_css for the
                                      colours of a shelf)
    cover_png(vol, ...)               the whole cover with its type, with Pillow, for the PDF and the EPUB

A new volume gets its cover from its code, title and level, with no other input.
"""

from __future__ import annotations

import html
import math
import re
import textwrap

W, H = 700, 1000
BOX = (60, 130, 640, 610)          # the box of the motif: left, top, right, bottom

CREAM = "F6F1E4"
GOLD = "E9C46A"

# The cloth of each shelf: dark enough that cream type has a contrast of 4.5 or more.
CLOTH = {
    "S": "A63D2A",   # School physics: brick red
    "F": "1F3654",   # Foundations and methods: navy
    "M": "2C5638",   # Mechanics and dynamics: forest green
    "E": "2A468A",   # Electromagnetism, optics and plasma: cobalt
    "T": "7D5310",   # Thermal and statistical physics: ochre
    "Q": "4B2A5A",   # Quantum physics and quantum information: plum
    "R": "6B1F2D",   # Relativity and gravitation: burgundy
    "C": "2E383E",   # Condensed matter and materials: graphite
    "H": "0D5652",   # Nuclear, particle and field theory: deep teal
    "A": "1E1C34",   # Astrophysics and cosmology: midnight
    "B": "46521C",   # Physics of life, Earth and technology: olive
    "X": "5C3A1E",   # Frontiers: umber
}
SHELF_NAMES = {"S": "School physics", "F": "Foundations and methods", "M": "Mechanics and dynamics",
               "E": "Electromagnetism, optics and plasma", "T": "Thermal and statistical physics",
               "Q": "Quantum physics and quantum information", "R": "Relativity and gravitation",
               "C": "Condensed matter and materials", "H": "Nuclear, particle and field theory",
               "A": "Astrophysics and cosmology", "B": "Physics of life, Earth and technology", "X": "Frontiers"}
SOURCE = "phb/cover.py of tamnd/physics3-agent"


def _rgb(hexs: str) -> tuple[int, int, int]:
    return tuple(int(hexs[i:i + 2], 16) for i in (0, 2, 4))


def _hex(rgb) -> str:
    return "".join(f"{round(c):02X}" for c in rgb)


def mix(a: str, b: str, t: float) -> str:
    """The colour t of the way from a to b."""
    return _hex(x + (y - x) * t for x, y in zip(_rgb(a), _rgb(b), strict=True))


def shelf_of(code: str) -> str:
    return (code[:1] or "A").upper()


def number_of(code: str) -> int:
    m = re.search(r"\d+", code)
    return int(m.group()) if m else 1


def cloth(code: str) -> str:
    """The cloth of a volume: the colour of its shelf, made a little darker by an amount that the number of the
    volume sets, so that two volumes of a shelf side by side are not the same colour. Darker only: the cream type
    keeps its contrast."""
    base = CLOTH.get(shelf_of(code), CLOTH["X"])
    t = (number_of(code) * 0.6180339887) % 1      # the golden ratio spreads the numbers over [0, 1)
    return mix(base, "000000", 0.3 * t)


def palette(code: str) -> dict[str, str]:
    """The colours of a cover: the cloth, the cream of the type, two strengths of line, and the gold."""
    bg = cloth(code)
    return {"bg": bg, "ink": CREAM, "line": mix(bg, CREAM, 0.62), "faint": mix(bg, CREAM, 0.26),
            "fill": mix(bg, CREAM, 0.12), "gold": GOLD}


def luminance(hexs: str) -> float:
    def ch(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(c) for c in _rgb(hexs))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


# ------------------------------------------------------------------ the shapes

# A shape is a tuple: ("line", points, colour, width), ("circle", cx, cy, r, fill, stroke, width) or
# ("poly", points, fill, stroke, width). A colour is a role of palette() or None.

class Rng:
    """A small linear congruential generator, so that a motif is the same on every machine and in every run."""

    def __init__(self, seed: int):
        self.s = (seed * 2654435761 + 12345) % 2**32

    def __call__(self) -> float:
        self.s = (1664525 * self.s + 1013904223) % 2**32
        return self.s / 2**32


def _clip(p, q, box):
    """The part of the segment pq in the box (Liang and Barsky), or None."""
    (x0, y0), (x1, y1) = p, q
    dx, dy = x1 - x0, y1 - y0
    t0, t1 = 0.0, 1.0
    for pp, qq in ((-dx, x0 - box[0]), (dx, box[2] - x0), (-dy, y0 - box[1]), (dy, box[3] - y0)):
        if pp == 0:
            if qq < 0:
                return None
            continue
        t = qq / pp
        if pp < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 > t1:
            return None
    return (x0 + t0 * dx, y0 + t0 * dy), (x0 + t1 * dx, y0 + t1 * dy)


def _centre():
    return (BOX[0] + BOX[2]) / 2, (BOX[1] + BOX[3]) / 2


def _arc(x0, x1, y, h, up=True, k=24):
    """Half of an ellipse from (x0, y) to (x1, y), h high, above the line or below it."""
    cx, rx = (x0 + x1) / 2, (x1 - x0) / 2
    s = -1 if up else 1
    return [(cx - rx * math.cos(math.pi * i / k), y + s * h * math.sin(math.pi * i / k)) for i in range(k + 1)]


def _arrow(p, q, role, width, head=26) -> list:
    """A line from p to q with a filled head at q."""
    (x0, y0), (x1, y1) = p, q
    a = math.atan2(y1 - y0, x1 - x0)
    left = (x1 - head * math.cos(a - 0.42), y1 - head * math.sin(a - 0.42))
    right = (x1 - head * math.cos(a + 0.42), y1 - head * math.sin(a + 0.42))
    back = (x1 - 0.8 * head * math.cos(a), y1 - 0.8 * head * math.sin(a))
    return [("line", [p, back], role, width), ("poly", [q, left, right], role, None, 0)]


def _inside(pts, box=BOX, pad=0) -> list:
    """The runs of a polyline that stay in the box, each of two points or more."""
    runs, cur = [], []
    for x, y in pts:
        if box[0] - pad <= x <= box[2] + pad and box[1] - pad <= y <= box[3] + pad:
            cur.append((x, y))
        else:
            if len(cur) > 1:
                runs.append(cur)
            cur = []
    if len(cur) > 1:
        runs.append(cur)
    return runs


def school_pendulum(n: int) -> list:
    """A pendulum at the moments of one swing: faint strings and bobs, the path of the bob, and the bob in gold at
    one end of the swing. The number sets the size of the swing."""
    cx, top = (BOX[0] + BOX[2]) / 2, BOX[1] + 10
    length = BOX[3] - BOX[1] - 70
    amp = 0.45 + 0.08 * (n % 4)
    k = 7
    out = [("line", [(cx - 120, top), (cx + 120, top)], "line", 4)]
    path = [(cx + length * math.sin(amp * t / 40), top + length * math.cos(amp * t / 40)) for t in range(-40, 41)]
    out.append(("line", path, "faint", 2))
    for i in range(k):
        a = amp * math.cos(math.pi * i / (k - 1))
        x, y = cx + length * math.sin(a), top + length * math.cos(a)
        gold = i == 0
        out.append(("line", [(cx, top), (x, y)], "gold" if gold else "faint", 2.6 if gold else 1.6))
        out.append(("circle", x, y, 26, "gold" if gold else "fill", None if gold else "line", 0 if gold else 2.4))
    out.append(("circle", cx, top, 8, "ink", None, 0))
    return out


def school_push(n: int) -> list:
    """A box on the floor: the push in gold, the friction against it, the weight down and the floor up."""
    x0, x1 = BOX[0] + 10, BOX[2] - 10
    floor = BOX[3] - 70
    bx0, bx1, by0 = 230, 470, floor - 200
    out = [("line", [(x0, floor), (x1, floor)], "line", 3)]
    for i in range(14):
        x = x0 + 20 + i * 41
        out.append(("line", [(x, floor), (x - 24, floor + 30)], "faint", 1.8))
    out.append(("poly", [(bx0, floor), (bx1, floor), (bx1, by0), (bx0, by0)], "fill", "line", 3))
    mid = (floor + by0) / 2
    out += _arrow((BOX[0] + 10, mid), (bx0 - 6, mid), "gold", 6)
    out += _arrow(((bx0 + bx1) / 2 + 60, floor - 16), ((bx0 + bx1) / 2 - 70, floor - 16), "faint", 3.4)
    out += _arrow(((bx0 + bx1) / 2, mid), ((bx0 + bx1) / 2, floor + 150), "line", 3.4)
    out += _arrow(((bx0 + bx1) / 2, by0 - 4), ((bx0 + bx1) / 2, by0 - 150), "line", 3.4)
    return out


def school_light(n: int) -> list:
    """A lamp that sends rays out in a fan: one ray in gold meets a mirror and comes back at the same angle."""
    sx, sy = BOX[0] + 90, BOX[1] + 110
    out = [("circle", sx, sy, 46, "gold", None, 0), ("circle", sx, sy, 70, None, "faint", 2)]
    for i in range(9):
        a = -0.15 + i * (math.pi / 2 + 0.3) / 8
        out.append(("line", [(sx + 86 * math.cos(a), sy + 86 * math.sin(a)),
                             (sx + 230 * math.cos(a), sy + 230 * math.sin(a))], "line", 2.4))
    mx, my = BOX[2] - 40, BOX[3] - 30
    out.append(("line", [(BOX[0] + 280, my), (mx, my)], "ink", 5))
    hit = (BOX[0] + 380, my)
    out.append(("line", [(sx + 60, sy + 60), hit, (hit[0] + (hit[0] - sx - 60), sy + 60)], "gold", 3.4))
    out.append(("line", [(hit[0], my), (hit[0], my - 160)], "faint", 1.6))
    return out


def school_magnet(n: int) -> list:
    """A bar magnet, its two poles, and the loops of its field from pole to pole."""
    cx, cy = _centre()
    out = []
    for k in (70, 120, 185, 270, 380):
        for side in (1, -1):
            pts = []
            for i in range(1, 120):
                t = math.pi * i / 120
                r = k * math.sin(t) ** 2
                pts.append((cx + r * math.cos(t) * 1.25, cy + side * r * math.sin(t) * 1.0))
            for run in _inside(pts):
                out.append(("line", run, "gold" if k == 120 and side == 1 else "line", 2.8 if k == 120 else 1.8))
    out.append(("poly", [(cx - 120, cy - 30), (cx, cy - 30), (cx, cy + 30), (cx - 120, cy + 30)], "fill", "line", 3))
    out.append(("poly", [(cx, cy - 30), (cx + 120, cy - 30), (cx + 120, cy + 30), (cx, cy + 30)], "faint", "line", 3))
    return out


def school_moon(n: int) -> list:
    """The Earth, and the Moon at eight places on its orbit: the half that the Sun (on the left) lights is gold."""
    cx, cy = _centre()
    rad = 205
    out = [("circle", cx, cy, rad, None, "faint", 2), ("circle", cx, cy, 52, "line", None, 0)]
    for i in range(8):
        a = 2 * math.pi * i / 8
        x, y = cx + rad * math.cos(a), cy + rad * math.sin(a)
        out.append(("circle", x, y, 30, "fill", "line", 2))
        half = [(x + 30 * math.cos(t), y + 30 * math.sin(t)) for t in
                (math.pi / 2 + math.pi * j / 24 for j in range(25))]
        out.append(("poly", half, "gold", None, 0))
    for j in range(5):
        y = BOX[1] + 60 + j * 90
        out += _arrow((BOX[0] - 30, y), (BOX[0] + 20, y), "faint", 2, head=14)
    return out


# The picture of each school volume, by its number; a volume with no picture of its own gets the pendulum.
SCHOOL = {1: school_push, 2: school_light, 4: school_magnet, 5: school_moon}


def motif_school(n: int) -> list:
    """The school shelf: a picture for each volume (SCHOOL), or the pendulum."""
    return SCHOOL.get(n, school_pendulum)(n)


def motif_foundations(n: int) -> list:
    """Measured points with error bars on log-log axes, and the gold line of a power law through them. The number
    sets the power."""
    x0, x1, y0, y1 = BOX[0] + 30, BOX[2] - 10, BOX[3] - 20, BOX[1] + 10
    power = (0.5, 1.0, 1.5, 2.0)[n % 4]
    rng = Rng(n * 5 + 2)
    out = [("line", [(x0, y1), (x0, y0), (x1, y0)], "line", 2.6)]
    for d in range(4):                                         # decades
        x = x0 + (x1 - x0) * d / 3
        y = y0 - (y0 - y1) * d / 3
        out.append(("line", [(x, y0), (x, y1)], "faint", 1.2))
        out.append(("line", [(x0, y), (x1, y)], "faint", 1.2))

    def at(u, v):                                              # u and v in decades, 0 to 3
        return x0 + (x1 - x0) * u / 3, y0 - (y0 - y1) * v / 3
    lo, hi = 0.2, 2.8 if power <= 1 else 2.8 / power
    out.append(("line", [at(lo - 0.15, power * (lo - 0.15) + 0.1), at(hi + 0.15, power * (hi + 0.15) + 0.1)],
                "gold", 3.4))
    for i in range(9):
        u = lo + (hi - lo) * i / 8
        v = power * u + 0.1 + (rng() - 0.5) * 0.18
        e = 0.06 + 0.1 * rng()
        x, y = at(u, v)
        out.append(("line", [at(u, v - e), at(u, v + e)], "line", 2))
        out.append(("circle", x, y, 8, "ink", None, 0))
    return out


def motif_mechanics(n: int) -> list:
    """The phase portrait of a pendulum: closed orbits round the rest point, the turning orbits above and below,
    and the separatrix between them in gold."""
    cx, cy = _centre()
    sx, sy = 270 / math.pi, 82.0
    shift = 0.08 * (n % 4)

    def at(q, p):
        return cx + sx * q, cy - sy * p
    out = [("line", [at(-math.pi - 0.1, 0), at(math.pi + 0.1, 0)], "faint", 1.4)]
    for e in (-0.7 + shift, -0.2 + shift, 0.35 + shift):       # closed orbits, energy below the top
        qm = math.acos(-e)
        pts = []
        for i in range(97):
            t = 2 * math.pi * i / 96
            q = qm * math.cos(t)
            p = math.sqrt(max(0.0, 2 * (e + math.cos(q))))
            pts.append(at(q, p if math.sin(t) >= 0 else -p))
        out.append(("line", pts, "line", 2))
    for e in (1.5 + shift, 2.3 + shift):                        # turning orbits
        for s in (1, -1):
            out.append(("line", [at(q, s * math.sqrt(2 * (e + math.cos(q))))
                                 for q in (-math.pi + 2 * math.pi * i / 96 for i in range(97))], "line", 2))
    for s in (1, -1):                                          # the separatrix, energy 1
        out.append(("line", [at(q, s * 2 * math.cos(q / 2)) for q in (-math.pi + 2 * math.pi * i / 96
                                                                       for i in range(97))], "gold", 3.4))
    out.append(("circle", *at(0, 0), 9, "ink", None, 0))
    for q in (-math.pi, math.pi):
        out.append(("circle", *at(q, 0), 9, "gold", None, 0))
    return out


def motif_electromagnetism(n: int) -> list:
    """The field lines of a dipole, r = L sin^2 of the angle, and the dipole in gold at the centre. The number
    turns the dipole a little."""
    cx, cy = _centre()
    tilt = 0.12 * (n % 5) - 0.24
    ct, st = math.cos(tilt), math.sin(tilt)
    out = []
    for k, size in enumerate((80, 135, 205, 300, 430, 620)):
        for side in (1, -1):
            pts = []
            for i in range(1, 180):
                t = math.pi * i / 180
                r = size * math.sin(t) ** 2
                u, v = side * r * math.sin(t), -r * math.cos(t)
                pts.append((cx + u * ct - v * st, cy + u * st + v * ct))
            for run in _inside(pts):
                out.append(("line", run, "line" if k % 2 == 0 else "faint", 2))
    out += _arrow((cx - 34 * st, cy + 34 * ct), (cx + 34 * st, cy - 34 * ct), "gold", 6, head=24)
    return out


def motif_thermal(n: int) -> list:
    """The Maxwell distributions of the speeds of a gas at four temperatures; the gold one is filled, with its
    most probable speed."""
    x0, x1, yb, top = BOX[0] + 10, BOX[2] - 10, BOX[3] - 20, BOX[1] + 20
    vmax = 5.0
    temps = [0.8, 1.15, 1.6, 2.2]
    gold = n % 4

    def f(v, a):
        return 4 / math.sqrt(math.pi) * v * v / a ** 3 * math.exp(-(v / a) ** 2)

    def at(v, y):
        return x0 + (x1 - x0) * v / vmax, yb - (yb - top) * y / 1.1
    out = [("line", [(x0 - 10, yb), (x1 + 10, yb)], "line", 2.6), ("line", [(x0, yb + 10), (x0, top)], "line", 2.6)]
    for i, a in enumerate(temps):
        pts = [at(vmax * j / 120, f(vmax * j / 120, a)) for j in range(121)]
        if i == gold:
            out.append(("poly", [at(0, 0), *pts, at(vmax, 0)], "fill", None, 0))
            out.append(("line", [at(a, 0), at(a, f(a, a))], "gold", 2.4))
            out.append(("line", pts, "gold", 3.4))
        else:
            out.append(("line", pts, "line", 2.2))
    return out


def motif_quantum(n: int) -> list:
    """The harmonic oscillator: its parabola, its levels, and the wave function on each level; the ground state is
    gold."""
    cx, yb = (BOX[0] + BOX[2]) / 2, BOX[3] - 10
    levels = 4 + n % 3
    ux = (BOX[2] - BOX[0]) / 2 / 4.2
    uy = (BOX[3] - BOX[1] - 20) / (levels + 0.3)

    def at(x, e):
        return cx + ux * x, yb - uy * e
    xs = [-4.2 + 8.4 * i / 160 for i in range(161)]
    out = [("line", [at(x, x * x / 2) for x in xs if x * x / 2 <= levels + 0.3], "line", 2.6)]
    for k in range(levels):
        e = k + 0.5
        h = [[1.0] * len(xs), [2 * x for x in xs]]
        for j in range(1, k):
            h.append([2 * x * a - 2 * j * b for x, a, b in zip(xs, h[j], h[j - 1], strict=True)])
        psi = [hk * math.exp(-x * x / 2) for x, hk in zip(xs, h[k], strict=True)]
        top = max(abs(p) for p in psi)
        turn = math.sqrt(2 * e)
        out.append(("line", [at(-turn, e), at(turn, e)], "faint", 1.4))
        out.append(("line", [at(x, e + 0.36 * p / top) for x, p in zip(xs, psi, strict=True)],
                    "gold" if k == 0 else "line", 3 if k == 0 else 2))
    return out


def motif_relativity(n: int) -> list:
    """A spacetime diagram: the light cone, the hyperbolas of the same proper time, and the gold world line of an
    observer with a constant acceleration."""
    cx, cy = _centre()
    u = 48.0

    def at(x, t):
        return cx + u * x, cy - u * t
    out = []
    for tau in (1, 2, 3, 4):
        for s in (1, -1):
            pts = [at(tau * math.sinh(w), s * tau * math.cosh(w)) for w in (-3 + 6 * i / 120 for i in range(121))]
            out += [("line", run, "faint", 1.6) for run in _inside(pts)]
    for p, q in ((at(-6, -6), at(6, 6)), (at(-6, 6), at(6, -6))):
        s = _clip(p, q, BOX)
        if s:
            out.append(("line", list(s), "line", 2.6))
    out.append(("line", list(_clip(at(0, -6), at(0, 6), BOX)), "faint", 1.4))
    rho = 1.6 + 0.3 * (n % 4)
    pts = [at(rho * math.cosh(w), rho * math.sinh(w)) for w in (-2.5 + 5 * i / 120 for i in range(121))]
    out += [("line", run, "gold", 3.4) for run in _inside(pts)]
    out.append(("circle", cx, cy, 8, "ink", None, 0))
    return out


def motif_condensed(n: int) -> list:
    """A crystal: atoms and their bonds in a square, a triangular or a honeycomb lattice, with one cell in gold."""
    kind = n % 3
    cx, cy = _centre()
    d = 74.0
    if kind == 0:
        a1, a2, basis = (d, 0.0), (0.0, d), [(0.0, 0.0)]
    elif kind == 1:
        a1, a2, basis = (d, 0.0), (d / 2, d * math.sqrt(3) / 2), [(0.0, 0.0)]
    else:
        s = d / math.sqrt(3)
        a1, a2, basis = (d, 0.0), (d / 2, d * math.sqrt(3) / 2), [(0.0, 0.0), (d / 2, s / 2)]
    pts = []
    for i in range(-9, 10):
        for j in range(-9, 10):
            for bx, by in basis:
                x = cx + i * a1[0] + j * a2[0] + bx
                y = cy + i * a1[1] + j * a2[1] + by
                if BOX[0] - 20 <= x <= BOX[2] + 20 and BOX[1] - 20 <= y <= BOX[3] + 20:
                    pts.append((x, y))
    near = min(math.dist(p, q) for p in pts[:40] for q in pts if p != q)
    out = []
    for i, p in enumerate(pts):
        for q in pts[i + 1:]:
            if math.dist(p, q) < near * 1.05:
                s = _clip(p, q, BOX)
                if s:
                    out.append(("line", list(s), "faint", 2))
    cell = [(cx, cy), (cx + a1[0], cy + a1[1]), (cx + a1[0] + a2[0], cy + a1[1] + a2[1]), (cx + a2[0], cy + a2[1])]
    out.append(("poly", cell, "fill", "gold", 3.4))
    for x, y in pts:
        if BOX[0] <= x <= BOX[2] and BOX[1] <= y <= BOX[3]:
            out.append(("circle", x, y, 11, "line", None, 0))
    out.append(("circle", cx, cy, 13, "gold", None, 0))
    return out


def motif_particles(n: int) -> list:
    """Tracks in a bubble chamber: charged particles leave a vertex and curl in the magnetic field as they lose
    energy. One track is gold."""
    rng = Rng(n * 17 + 9)
    vx, vy = BOX[0] + 200, (BOX[1] + BOX[3]) / 2 + 20
    out = []
    for k in range(9):
        x, y = vx, vy
        a = -1.2 + 2.4 * rng()
        r = 90 + 420 * rng() if k else 160
        side = 1 if rng() < 0.5 else -1
        pts = [(x, y)]
        for _ in range(420):
            x, y = x + 4 * math.cos(a), y + 4 * math.sin(a)
            a += side * 4 / r
            r *= 0.993
            pts.append((x, y))
            if r < 12:
                break
        runs = _inside(pts)
        if runs:
            out.append(("line", runs[0], "gold" if k == 0 else "line", 3 if k == 0 else 1.8))
    out.append(("line", [(BOX[0] - 20, vy), (vx, vy)], "faint", 2))
    out.append(("circle", vx, vy, 10, "gold", None, 0))
    return out


def motif_astrophysics(n: int) -> list:
    """Orbits round a star at their common focus, a planet on each orbit, and faint stars behind them."""
    rng = Rng(n * 19 + 4)
    fx, fy = (BOX[0] + BOX[2]) / 2 + 40, (BOX[1] + BOX[3]) / 2
    out = []
    for _ in range(40):
        out.append(("circle", BOX[0] + (BOX[2] - BOX[0]) * rng(), BOX[1] + (BOX[3] - BOX[1]) * rng(),
                    1.5 + 2 * rng(), "faint", None, 0))
    turn = 0.4 * (n % 5)
    for k, (a, e) in enumerate(((80, 0.1), (140, 0.3), (190, 0.55), (225, 0.75))):
        w = turn + 1.1 * k
        pts = []
        for i in range(181):
            t = 2 * math.pi * i / 180
            r = a * (1 - e * e) / (1 + e * math.cos(t))
            pts.append((fx + r * math.cos(t + w), fy + r * math.sin(t + w)))
        out += [("line", run, "line", 2) for run in _inside(pts)]
        px, py = pts[30 + 37 * k]
        if BOX[0] <= px <= BOX[2] and BOX[1] <= py <= BOX[3]:
            out.append(("circle", px, py, 9, "ink", None, 0))
    out.append(("circle", fx, fy, 22, "gold", None, 0))
    return out


def motif_life(n: int) -> list:
    """A double helix: two strands and the rungs between them, with one rung in gold. The number sets the turn."""
    x0, x1 = BOX[0] + 10, BOX[2] - 10
    cy = (BOX[1] + BOX[3]) / 2
    amp, k = 170.0, 2 * math.pi * (2.0 + 0.25 * (n % 3)) / (x1 - x0)
    phase = 0.5 * (n % 4)

    def y(x, off):
        return cy + amp * math.sin(k * (x - x0) + phase + off)
    out = []
    rungs = 22
    for i in range(rungs + 1):
        x = x0 + (x1 - x0) * i / rungs
        gold = i == rungs // 2
        out.append(("line", [(x, y(x, 0)), (x, y(x, 2.4))], "gold" if gold else "faint", 3.4 if gold else 2))
    for off in (0, 2.4):
        out.append(("line", [(x, y(x, off)) for x in (x0 + (x1 - x0) * i / 200 for i in range(201))], "line", 4))
    return out


def motif_frontiers(n: int) -> list:
    """A Lissajous figure, x = sin(a t), y = sin(b t + phase)."""
    cx, cy = _centre()
    a, b = 3 + n % 3, 4 + n % 4
    if a == b:
        b += 1
    pts = [(cx + 230 * math.sin(a * t / 600 * 2 * math.pi), cy + 232 * math.sin(b * t / 600 * 2 * math.pi + 0.6))
           for t in range(601)]
    return [("line", pts, "line", 1.8), ("circle", cx, cy, 230 * 0 + 9, "gold", None, 0)]


MOTIFS = {"S": motif_school, "F": motif_foundations, "M": motif_mechanics, "E": motif_electromagnetism,
          "T": motif_thermal, "Q": motif_quantum, "R": motif_relativity, "C": motif_condensed, "H": motif_particles,
          "A": motif_astrophysics, "B": motif_life, "X": motif_frontiers}


def motif(code: str) -> list:
    return MOTIFS.get(shelf_of(code), motif_frontiers)(number_of(code))


# ------------------------------------------------------------------ SVG

def _f(x: float) -> str:
    return f"{x:.1f}".rstrip("0").rstrip(".")


def _svg_shape(s, pal) -> str:
    kind = s[0]

    def col(role):
        return f"#{pal[role]}" if role else "none"
    if kind == "line":
        _, pts, c, w = s
        d = " ".join(f"{_f(x)},{_f(y)}" for x, y in pts)
        return f'<polyline points="{d}" fill="none" stroke="{col(c)}" stroke-width="{_f(w)}"/>'
    if kind == "circle":
        _, x, y, r, fill, stroke, w = s
        st = f' stroke="{col(stroke)}" stroke-width="{_f(w)}"' if stroke else ""
        return f'<circle cx="{_f(x)}" cy="{_f(y)}" r="{_f(r)}" fill="{col(fill)}"{st}/>'
    _, pts, fill, stroke, w = s
    d = " ".join(f"{_f(x)},{_f(y)}" for x, y in pts)
    st = f' stroke="{col(stroke)}" stroke-width="{_f(w)}"' if stroke else ""
    return f'<polygon points="{d}" fill="{col(fill)}"{st}/>'


def art_svg(code: str, title: str = "", source: str = "") -> str:
    """The picture of the cover without type: the cloth and the motif, 700 by 1000. The site sets the type over it in
    HTML. `source` names the file of the volume, for the comment that says where the picture comes from."""
    pal = palette(code)
    body = "\n".join(_svg_shape(s, pal) for s in motif(code))
    where = f" from {source}" if source else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">\n'
            f"<!-- The cover of {html.escape(code)} {html.escape(title)}, drawn by {SOURCE}{html.escape(where)}. -->\n"
            f'<rect width="{W}" height="{H}" fill="#{pal["bg"]}"/>\n'
            f'<g stroke-linecap="round" stroke-linejoin="round">\n{body}\n</g>\n</svg>\n')


def cloth_class(code: str) -> str:
    """The class of the cloth of one volume on the site (cloth-S1): shelf_css gives it the colour of the cover."""
    return f"cloth-{code}"


def shelf_css(codes=()) -> str:
    """The colours for the site: .shelf-A { --cloth; --cloth-line } for each shelf, then .cloth-A1 { --cloth } for
    each volume of `codes`, the tint of its cover. A class and not a style attribute: the check of the site allows
    no style attribute outside KaTeX."""
    rows = [f".shelf-{k} {{ --cloth: #{v}; --cloth-line: #{mix(v, CREAM, 0.62)}; }}" for k, v in CLOTH.items()]
    rows += [f".{cloth_class(c)} {{ --cloth: #{cloth(c)}; }}" for c in dict.fromkeys(codes)
             if re.fullmatch(r"[A-Z][A-Z0-9]*", c)]
    return ("/* The cloth of each shelf, from phb/cover.py of tamnd/physics3-agent. Do not edit: phb site pages writes "
            "it. */\n:root { --cloth-ink: #" + CREAM + "; --cloth-gold: #" + GOLD + "; }\n" + "\n".join(rows) + "\n")


def cover_html(code: str, title: str, level: str, art: str, series: str = "Physics 3.0", author: str = "",
               lang: str = "") -> str:
    """The cover on the web: the picture, and the type in HTML over it. It is decoration next to the title of the
    volume, so the reader of a screen skips it."""
    la = f' lang="{lang}"' if lang else ""
    by = f'<span class="cover-author">{html.escape(author)}</span>' if author else ""
    return (f'<span class="cover shelf-{shelf_of(code)} {cloth_class(code)}" aria-hidden="true"{la}>'
            f'<img src="{art}" alt="" width="{W}" height="{H}" decoding="async">'
            f'<span class="cover-top"><span>{html.escape(series)}</span><span>{html.escape(level)}</span></span>'
            f'<span class="cover-code">{html.escape(code)}</span>'
            f'<span class="cover-title">{html.escape(title)}</span>{by}</span>')


# ------------------------------------------------------------------ PNG

def _draw_shapes(d, shapes, pal, k: float):
    def col(role):
        return "#" + pal[role] if role else None
    for s in shapes:
        kind = s[0]
        if kind == "line":
            _, pts, c, w = s
            d.line([(x * k, y * k) for x, y in pts], fill=col(c), width=max(1, round(w * k)), joint="curve")
            for x, y in (pts[0], pts[-1]):     # round caps
                r = w * k / 2
                d.ellipse([x * k - r, y * k - r, x * k + r, y * k + r], fill=col(c))
        elif kind == "circle":
            _, x, y, r, fill, stroke, w = s
            d.ellipse([(x - r) * k, (y - r) * k, (x + r) * k, (y + r) * k], fill=col(fill), outline=col(stroke),
                      width=max(1, round(w * k)) if stroke else 0)
        else:
            _, pts, fill, stroke, w = s
            d.polygon([(x * k, y * k) for x, y in pts], fill=col(fill))
            if stroke:
                d.line([(x * k, y * k) for x, y in pts + pts[:1]], fill=col(stroke), width=max(1, round(w * k)),
                       joint="curve")


# The sizes of the title on the cover: the size of the type, the most characters of a line, and the most lines, so
# that the last line keeps a clear gap above the author (the baselines from y 780 to y 880; the author is at 932).
TITLE_SIZES = ((54, 17, 2), (44, 21, 3), (36, 26, 3))


def balance(words: list[str], n: int) -> list[str]:
    """The words in n lines, in order, so that the longest line is as short as possible, and of those the lines are
    the most even. A greedy wrap fills the first lines and can leave one word alone on the last line ("Điện học và
    từ" and "học"); this gives "Điện học" and "và từ học"."""
    if n >= len(words):
        return list(words)
    best: tuple | None = None

    def go(i: int, left: int, acc: list[str]):
        nonlocal best
        if left == 1:
            lines = acc + [" ".join(words[i:])]
            key = (max(map(len, lines)), sum(len(x) ** 2 for x in lines))
            if best is None or key < best[0]:
                best = (key, lines)
            return
        for j in range(i + 1, len(words) - left + 2):
            go(j, left - 1, acc + [" ".join(words[i:j])])

    go(0, n, [])
    return best[1] if best else [" ".join(words)]


def title_lines(title: str) -> tuple[int, list[str]]:
    """The size of the title on the cover and its lines: the largest size of TITLE_SIZES at which the title fits,
    in the fewest lines, balanced. A word is never cut. A title that fits at no size gets the smallest size and all
    its lines, as a greedy wrap gives them."""
    words = title.split(" ")        # a no-break space (U+00A0) keeps two words on one line, as "lượng tử"
    words = [w for w in words if w]
    if not words:
        return TITLE_SIZES[0][0], [""]
    for size, width, most in TITLE_SIZES:
        lines = textwrap.wrap(title, width, break_long_words=False)
        if len(lines) <= most and max(map(len, words)) <= width:
            return size, balance(words, len(lines))
    return size, lines          # too long for a cover: the greedy lines at the smallest size


def level_name(s, vol) -> str:
    """The level of a volume in the language of the book (strings.yaml level.<level>), else as volume.yaml has it."""
    try:
        return s(f"level.{vol.level}") if vol.level else ""
    except KeyError:
        return vol.level


def cover_png(vol, series: str, author: str, volume_line: str, version_line: str, path: str, w: int = 1400,
              h: int = 2000, level: str = "") -> str:
    """Draw the whole cover at 7 by 10 (the page of the PDF) into path: the picture of art_svg and the type."""
    from PIL import Image, ImageDraw, ImageFont

    from .fonts import _find, ensure_fonts
    ensure_fonts()
    pal = palette(vol.code)
    ss = 2                                     # draw at twice the size, then scale down, for smooth lines
    k = w / W * ss
    img = Image.new("RGB", (w * ss, h * ss), "#" + pal["bg"])
    d = ImageDraw.Draw(img)
    _draw_shapes(d, motif(vol.code), pal, k)

    def font(name: str, size: float):
        p = _find(name)
        return ImageFont.truetype(p, round(size * k)) if p else ImageFont.load_default(round(size * k))

    ink, line, gold = "#" + pal["ink"], "#" + pal["line"], "#" + pal["gold"]
    small = font("LibertinusSerif-Regular.otf", 22)
    top = " ".join(series.upper())
    d.text((70 * k, 78 * k), top, font=small, fill=line, anchor="ls")
    lv = (level or getattr(vol, "level", "")).upper()
    if lv:
        if d.textlength(top + "    " + " ".join(lv), font=small) < 560 * k:   # letter spaced when it fits
            lv = " ".join(lv)
        d.text((630 * k, 78 * k), lv, font=small, fill=line, anchor="rs")
    d.text((70 * k, 708 * k), vol.code, font=font("LibertinusSerif-Regular.otf", 88), fill=gold, anchor="ls")
    size, lines = title_lines(vol.title)
    y = 780
    for ln in lines:
        d.text((70 * k, y * k), ln, font=font("LibertinusSerif-Regular.otf", size), fill=ink, anchor="ls")
        y += size * 1.12
    d.text((70 * k, 932 * k), author, font=font("LibertinusSerif-Regular.otf", 26), fill=ink, anchor="ls")
    d.text((630 * k, 932 * k), version_line, font=font("LibertinusSerif-Italic.otf", 20), fill=line, anchor="rs")
    img = img.resize((w, h), Image.LANCZOS)
    img.save(path, dpi=(200, 200))
    return path
