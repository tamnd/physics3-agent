"""The physics kit: forces and free-body diagrams, surfaces, springs, pulleys, ropes and inclines, the field lines and
the equipotentials of point charges, circuits, frames for plots with units, data with error bars and a weighted
straight-line fit, and orbits.

Each helper draws on a Canvas in the units of the drawing (metres of the set-up, or any units you like) and computes
what it draws from the numbers it gets: the tangent points of a rope on a pulley, the field lines by integration of
the field, the fit by weighted least squares, the orbit from a and e. So the picture cannot disagree with the text.

    from phb.figlib import physics as ph

    ph.free_body(c, [((0, -2), "m g"), ((0, 2), "N")], body="block")
    s = ph.incline(c, base=4, angle=30)
    ph.block_on(c, s, 2.0)
    ph.field_lines(c, [(1, (-1, 0)), (-1, (1, 0))])
    ph.resistor(c, (0, 0), (2, 0), "R")
    ph.errorbars(c, xs, ys, dy)
    ph.orbit(c, a=1.0, e=0.5)

Labels are math by default, as in the rest of the library: write "m g", not "$m g$". A label with words goes
through the sidecar of the figure like any other label (phb/figlib/i18n.py), so no helper draws a word by itself.
Colours: the main object in the accent, the rest in ink and grey. The helpers take color= for the exceptions.
"""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass, field

import numpy as np

from . import style
from .geom import A, fmt, ticks, unit
from .tikz import BACK, FILL, Canvas, tint

FORCE = 1.1       # the width (pt) of a force arrow
PART = 0.9        # the width (pt) of the parts of a set-up and of the wires of a circuit


def _dir(p, q) -> tuple[np.ndarray, np.ndarray, float]:
    """The unit vector from p to q, the unit normal on its left, and the distance."""
    d = A(q) - A(p)
    n = float(np.hypot(*d))
    if n < 1e-12:
        raise ValueError("the two points are the same")
    u = d / n
    return u, np.array([-u[1], u[0]]), n


def _deg(v) -> float:
    return math.degrees(math.atan2(v[1], v[0]))


# ---------------------------------------------------------------------------------------------- vectors
# The colour of each kind of force. A volume that keeps these colours lets a reader follow a force from one diagram
# to the next (M1 does): force(c, p, v, "m g", kind="weight"). They are series colours, so a figure that uses them
# draws nothing in the accent (the library allows one or the other).
FORCES = {"weight": "series1", "friction": "series2", "normal": "series3", "tension": "series4", "spring": "series4",
          "drag": "series5", "push": "ink"}


def force(c: Canvas, p, v, label: str | None = None, color: str = "accent", width: float = FORCE, at: float = 1.0,
          pos="auto", dash: str = "solid", kind: str | None = None):
    """The force (or any vector) v drawn from the point p, with its label near the tip. kind (a key of FORCES, as
    "weight" or "normal") gives the colour of that kind of force in place of color. Gives back the tip."""
    if kind is not None:
        if kind not in FORCES:
            raise ValueError(f"a kind of force is one of {', '.join(FORCES)}, not {kind}")
        color = FORCES[kind]
    p, v = A(p), A(v)
    c.arrow(p, p + v, color=color, width=width, label=label, at=at, pos=pos, dash=dash)
    return p + v


def components(c: Canvas, p, v, labels=(None, None), axis: float = 0.0, color: str = "ink", helpers: bool = True,
               pos=("auto", "auto")):
    """The two components of v from p along axes turned by `axis` degrees (0: along x and y; the angle of a slope for
    axes along and across it): two thin arrows, and dashed lines from the tip of v to them. pos places the two
    labels. Gives back the two components as numbers (along the first axis, along the second)."""
    p, v = A(p), A(v)
    e1 = np.array([math.cos(math.radians(axis)), math.sin(math.radians(axis))])
    e2 = np.array([-e1[1], e1[0]])
    a, b = float(v @ e1), float(v @ e2)
    for k, (s, e) in enumerate(((a, e1), (b, e2))):
        if abs(s) > 1e-12:
            c.arrow(p, p + s * e, color=color, width=style.VECTOR, label=labels[k], pos=pos[k])
    if helpers:
        if abs(a) > 1e-12 and abs(b) > 1e-12:
            c.helper(p + a * e1, p + v)
            c.helper(p + b * e2, p + v)
    return a, b


def tip_to_tail(c: Canvas, p, vs, labels=None, total: str | None = None, color: str = "accent"):
    """The vectors vs placed tip to tail from p, in ink, and their sum from p in the accent. Gives back the sum."""
    p = A(p)
    at = p.copy()
    for k, v in enumerate(vs):
        q = at + A(v)
        c.arrow(at, q, label=labels[k] if labels else None, at=0.55)
        at = q
    c.arrow(p, at, color=color, width=FORCE, label=total, at=0.55)
    return at - p


def dimension(c: Canvas, p, q, label: str | None = None, offset: float = 0.0, color: str = "muted", ext: bool = True):
    """A length marked as in a drawing: a double arrow from p to q, moved `offset` units to the left of the
    direction p to q (negative: to the right), with thin extension lines and the label beside the middle."""
    u, n, _ = _dir(p, q)
    a, b = A(p) + offset * n, A(q) + offset * n
    if ext and abs(offset) > 1e-12:
        s = math.copysign(1, offset)
        c.path([A(p), a + 0.15 * s * n * min(1, abs(offset))], color=color, width=style.CONSTR)
        c.path([A(q), b + 0.15 * s * n * min(1, abs(offset))], color=color, width=style.CONSTR)
    c.path([a, b], color=color, width=style.CONSTR, arrow="<->")
    if label:
        side = n if offset >= 0 else -n
        c.label((a + b) / 2, label, pos=_deg(side), color="ink")


def coord_axes(c: Canvas, origin=(0, 0), length: float = 0.8, labels=("x", "y"), angle: float = 0.0,
               color: str = "ink"):
    """A small pair of axes for a drawing (not for a plot): two arrows from origin, turned by `angle` degrees, with
    their names at the tips. Use angle = the slope of an incline for axes along and across it."""
    o = A(origin)
    e1 = np.array([math.cos(math.radians(angle)), math.sin(math.radians(angle))])
    e2 = np.array([-e1[1], e1[0]])
    for e, name in zip((e1, e2), labels, strict=True):
        c.path([o, o + length * e], color=color, width=style.AXIS, arrow="->")
        if name:
            c.label(o + length * e, name, pos=_deg(e), color=color, gap=1.5)


# ---------------------------------------------------------------------------------------------- bodies
@dataclass
class Body:
    """A block: its centre, size and angle (degrees). side() and corner() give points on it."""
    center: np.ndarray
    w: float
    h: float
    angle: float = 0.0

    @property
    def u(self) -> np.ndarray:
        return np.array([math.cos(math.radians(self.angle)), math.sin(math.radians(self.angle))])

    @property
    def n(self) -> np.ndarray:
        return np.array([-self.u[1], self.u[0]])

    def at(self, x: float, y: float) -> np.ndarray:
        """The point (x, y) in the frame of the block: x along its bottom, y up from its centre."""
        return self.center + x * self.u + y * self.n

    def side(self, name: str) -> np.ndarray:
        """The middle of the side "bottom", "top", "left" or "right"."""
        x, y = {"bottom": (0, -1), "top": (0, 1), "left": (-1, 0), "right": (1, 0)}[name]
        return self.at(x * self.w / 2, y * self.h / 2)

    def corner(self, name: str) -> np.ndarray:
        """The corner "bottom left", "bottom right", "top left" or "top right"."""
        y, x = name.split()
        return self.at({"left": -1, "right": 1}[x] * self.w / 2, {"bottom": -1, "top": 1}[y] * self.h / 2)

    def outline(self) -> list[np.ndarray]:
        return [self.corner(k) for k in ("bottom left", "bottom right", "top right", "top left")]


def block(c: Canvas, center=(0, 0), w: float = 1.0, h: float = 0.7, angle: float = 0.0, label: str | None = None,
          color: str = "ink", fill: str | None = "muted", k: float = 0.86) -> Body:
    """A block (a box seen from the side) of width w and height h about its centre, turned by `angle` degrees, with
    a light fill and its label (its mass, say) in the middle."""
    b = Body(A(center), w, h, angle)
    if fill:
        c.path(b.outline(), color=None, closed=True, fill=tint(fill, k), layer=FILL)
    c.path(b.outline(), color=color, width=PART, closed=True)
    if label:
        c.label(b.center, label, pos="center", color=color)
    return b


def ball(c: Canvas, center=(0, 0), r: float = 0.25, label: str | None = None, color: str = "ink",
         fill: str | None = "muted", k: float = 0.8, pos="center"):
    """A ball (the bob of a pendulum, a planet, a charge) of radius r in the units of the drawing."""
    if fill:
        c.circle(center, r, color=None, fill=tint(fill, k), layer=FILL)
    c.circle(center, r, color=color, width=PART)
    if label:
        c.label(center, label, pos=pos, color=color, gap=0 if pos == "center" else 2.2)


def particle(c: Canvas, p=(0, 0), label: str | None = None, pos="auto", color: str = "ink", r: float = 2.4):
    """A point mass: a dot (r in points) with its label."""
    c.point(p, label, pos=pos, color=color, r=r)


def cart(c: Canvas, p=(0, 0), w: float = 1.0, h: float = 0.35, r: float | None = None, angle: float = 0.0,
         label: str | None = None, color: str = "accent", k: float = 0.8) -> Body:
    """A cart (the trolley of a track, a toy car) seen from the side: a body of width w and height h on two wheels
    of radius r (0.1 w if not given). The wheels stand on the line through p at `angle` degrees, and p is under the
    middle of the cart. Gives back the Body, so that forces can start at its sides and corners."""
    r = 0.1 * w if r is None else r
    t = math.radians(angle)
    u, n = np.array([math.cos(t), math.sin(t)]), np.array([-math.sin(t), math.cos(t)])
    b = block(c, A(p) + (1.5 * r + h / 2) * n, w, h, angle=angle, label=label, fill=color, k=k)
    for s in (-0.3, 0.3):
        c.circle(A(p) + s * w * u + r * n, r, color="ink", width=PART, fill="white")
    return b


def cm_mark(c: Canvas, p, r: float = 0.1, label: str | None = None, pos="above right"):
    """The sign of a centre of mass: a circle in four quarters, with two opposite quarters in ink."""
    p = A(p)
    c.circle(p, r, color="ink", width=style.CTRL, fill="white")
    for a0 in (0, 180):
        t = np.radians(a0 + np.linspace(0, 90, 9))
        c.path([p, *(p + r * np.stack([np.cos(t), np.sin(t)], axis=1))], color=None, closed=True, fill="ink")
    if label:
        c.label(p, label, pos=pos, gap=3)


def person(c: Canvas, p=(0, 0), h: float = 1.8, arm: float = -60.0, lean: float = 0.0, color: str = "ink"):
    """A stick person of height h with the feet at p: a head, a body, two legs and two arms. arm is the angle in
    degrees of the front arm (0 points forward, to the right; -60 hangs down), and lean moves the head forward.
    Gives back the hand of the front arm, where a push or a pull starts."""
    x, y = A(p)
    hr = 0.11 * h
    hip, neck = np.array([x, y + 0.48 * h]), np.array([x + lean, y + 0.78 * h])
    c.circle(neck + (0, hr + 0.02 * h), hr, color=color, width=style.VECTOR, fill="white")
    for q in (neck, (x - 0.13 * h, y), (x + 0.13 * h, y)):
        c.path([hip, q], color=color, width=style.CURVE)
    sh = neck - (0, 0.05 * h)
    hand = sh + 0.32 * h * np.array([math.cos(math.radians(arm)), math.sin(math.radians(arm))])
    c.path([sh, hand], color=color, width=style.CURVE)
    c.path([sh, sh + (-0.12 * h, -0.26 * h)], color=color, width=style.CURVE)
    return hand


def free_body(c: Canvas, forces, at=(0, 0), body: str = "point", size=(1.0, 0.7), angle: float = 0.0,
              scale: float = 1.0, label: str | None = None, color: str = "accent", net: str | None = None):
    """A free-body diagram: the body ("point", "block" or "ball") at `at`, and one arrow for each force.

    forces is a list of (vector, label) or (vector, label, start), with the vector in newtons (or any unit) and
    `scale` units of the drawing for each unit of force. An arrow starts at `start` (a point of the drawing) when it
    is given, and else at the centre of the body. net gives the label of the net force, drawn dashed in grey from
    the centre. Gives back the net force (in the units of the forces); a test can check that it is what the text
    says, zero for a body at rest."""
    at = A(at)
    if body == "block":
        block(c, at, *size, angle=angle, label=label)
    elif body == "ball":
        ball(c, at, size[0] / 2, label=label)
    elif body == "point":
        particle(c, at, label, pos="below left")
    else:
        raise ValueError(f"a body is point, block or ball, not {body}")
    total = np.zeros(2)
    for f in forces:
        v, name = A(f[0]), f[1]
        start = A(f[2]) if len(f) > 2 and f[2] is not None else at
        total += v
        if np.hypot(*v) > 1e-12:
            force(c, start, scale * v, name, color=color)
    if net is not None and np.hypot(*total) > 1e-12:
        c.arrow(at, at + scale * total, color="muted", width=style.VECTOR, dash="dashed", label=net)
    return total


# ---------------------------------------------------------------------------------------------- surfaces
def surface(c: Canvas, p, q, depth: float = 0.12, gap: float = 0.14, color: str = "ink"):
    """A fixed surface from p to q (the ground, a wall, a ceiling): a line, with short slanted hatches on the right
    side of the direction p to q. So p left of q gives the ground, p right of q a ceiling, p below q a wall on the
    right of the line."""
    u, n, L = _dir(p, q)
    p = A(p)
    c.path([p, A(q)], color=color, width=PART)
    k = max(1, int(L / gap))
    slant = -depth * n - 0.7 * depth * u          # down and back, as hatches are drawn
    for i in range(k + 1):
        s = p + u * (i * L / k)
        c.path([s, s + slant], color="muted", width=style.CONSTR)


def ground(c: Canvas, x0: float, x1: float, y: float = 0.0, **kw):
    """The ground from x0 to x1 at height y, hatched below."""
    surface(c, (x0, y), (x1, y), **kw)


def ceiling(c: Canvas, x0: float, x1: float, y: float, **kw):
    """A ceiling from x0 to x1 at height y, hatched above."""
    surface(c, (x1, y), (x0, y), **kw)


def wall(c: Canvas, x: float, y0: float, y1: float, side: str = "left", **kw):
    """A wall at x from y0 to y1, hatched on its `side` (the side where the solid is)."""
    if side == "left":
        surface(c, (x, y1), (x, y0), **kw)
    else:
        surface(c, (x, y0), (x, y1), **kw)


# ---------------------------------------------------------------------------------------------- springs
def spring(c: Canvas, p, q, coils: int = 7, width: float = 0.22, lead: float = 0.15, label: str | None = None,
           color: str = "ink", pos=None):
    """A spring from p to q: straight ends of length `lead` (at most a fifth of the spring) and a zigzag of `coils`
    turns, `width` across, between them. Its length is |pq|, so a spring drawn from the numbers of the text stretches
    as the text says. The label goes on the left of the direction p to q, or at `pos`."""
    u, n, L = _dir(p, q)
    p = A(p)
    lead = min(lead, L / 5)
    body = L - 2 * lead
    pts = [p, p + lead * u]
    m = 2 * coils
    for i in range(m):
        s = lead + (i + 0.5) * body / m
        pts.append(p + s * u + (width / 2) * (1 if i % 2 == 0 else -1) * n)
    pts += [p + (L - lead) * u, A(q)]
    c.path(pts, color=color, width=PART)
    if label:
        c.label(p + (L / 2) * u + (width / 2) * n, label, pos=_deg(n) if pos is None else pos, color=color)
    return L


# ---------------------------------------------------------------------------------------------- pulleys and ropes
@dataclass
class Pulley:
    center: np.ndarray
    r: float


def pulley(c: Canvas, center=(0, 0), r: float = 0.3, support=None, color: str = "ink", label: str | None = None):
    """A pulley of radius r: a wheel with a light fill and its axle. support is a point (on a ceiling, say) joined
    to the axle by a short bar."""
    center = A(center)
    if support is not None:
        c.path([A(support), center], color=color, width=PART)
    c.circle(center, r, color=None, fill=tint("muted", 0.85), layer=FILL)
    c.circle(center, r, color=color, width=PART)
    c.point(center, color=color, r=1.6)
    if label:
        c.label(center + (r, r) / np.sqrt(2), label, pos="above right", color=color)
    return Pulley(center, r)


def rope(c: Canvas, pts, color: str = "ink", width: float = PART):
    """A rope (a string, a cable) through the points: a straight line in each part, as a taut rope is."""
    c.path([A(p) for p in pts], color=color, width=width)


def _tangent(center, r: float, p, cw: bool, leaving: bool) -> np.ndarray:
    """The point where a rope from p meets the circle (center, r) and goes on round it clockwise (cw) or
    anticlockwise; leaving=True for a rope that leaves the circle toward p."""
    d = A(p) - center
    dist = float(np.hypot(*d))
    if dist <= r * (1 + 1e-9):
        raise ValueError("the end of a rope is inside the pulley")
    base, half = math.atan2(d[1], d[0]), math.acos(r / dist)
    best = None
    for t in (base + half, base - half):
        x = center + r * np.array([math.cos(t), math.sin(t)])
        tang = np.array([math.sin(t), -math.cos(t)]) if cw else np.array([-math.sin(t), math.cos(t)])
        go = (A(p) - x) if leaving else (x - A(p))
        score = float(unit(go) @ tang)
        if best is None or score > best[0]:
            best = (score, x, t)
    return best[1]


def rope_over(c: Canvas, pul: Pulley, p, q, cw: bool | None = None, color: str = "ink", width: float = PART):
    """A rope from p over the pulley to q: straight to the point where it meets the wheel, round the wheel, and
    straight to q. The rope goes round clockwise when p is left of q (over the top), unless cw says otherwise.
    Gives back the length of the rope from p to q."""
    o, r = pul.center, pul.r
    if cw is None:
        cw = A(p)[0] <= A(q)[0]
    t1 = _tangent(o, r, p, cw, leaving=False)
    t2 = _tangent(o, r, q, cw, leaving=True)
    a1, a2 = math.atan2(*(t1 - o)[::-1]), math.atan2(*(t2 - o)[::-1])
    if cw:
        while a2 > a1 + 1e-9:
            a2 -= 2 * math.pi
    else:
        while a2 < a1 - 1e-9:
            a2 += 2 * math.pi
    ts = np.linspace(a1, a2, max(2, int(abs(a2 - a1) / 0.08) + 2))
    arc = [o + r * np.array([math.cos(t), math.sin(t)]) for t in ts]
    c.path([A(p), *arc, A(q)], color=color, width=width)
    return float(np.hypot(*(t1 - A(p))) + r * abs(a2 - a1) + np.hypot(*(A(q) - t2)))


# ---------------------------------------------------------------------------------------------- inclines
@dataclass
class Slope:
    """An incline: its foot, its angle (degrees) and its length. at(s, h) is the point s along the slope from the
    foot and h above it; u is the unit vector up the slope and n the unit normal out of it."""
    foot: np.ndarray
    angle: float
    length: float
    sign: int = 1

    @property
    def u(self) -> np.ndarray:
        t = math.radians(self.angle)
        return np.array([self.sign * math.cos(t), math.sin(t)])

    @property
    def n(self) -> np.ndarray:
        return np.array([-self.u[1], self.u[0]]) * self.sign

    def at(self, s: float, h: float = 0.0) -> np.ndarray:
        return self.foot + s * self.u + h * self.n

    @property
    def tilt(self) -> float:
        """The angle of the slope as drawn (degrees), for a block on it."""
        return self.angle if self.sign > 0 else -self.angle


def incline(c: Canvas, foot=(0, 0), base: float = 4.0, angle: float = 30.0, label: str | None = r"\theta",
            rising: str = "right", hatch: bool = True, color: str = "ink") -> Slope:
    """An incline: a wedge with its foot at `foot`, a base of length `base` and the angle `angle` (degrees), rising
    to the right (or to the left), with the mark and the label of the angle at the foot and the ground under it."""
    foot = A(foot)
    sign = 1 if rising == "right" else -1
    t = math.radians(angle)
    far = foot + (sign * base, 0)
    top = far + (0, base * math.tan(t))
    pts = [foot, far, top]
    c.path(pts, color=None, closed=True, fill=tint("muted", 0.88), layer=FILL)
    c.path(pts, color=color, width=PART, closed=True)
    if hatch:
        lo, hi = sorted((foot[0] - sign * 0.3 * base * 0.1, far[0] + sign * 0.15))
        ground(c, lo, hi, foot[1])
    if label:
        if sign > 0:
            c.angle(foot, far, top, label, r=16)
        else:
            c.angle(foot, top, far, label, r=16)
    return Slope(foot, angle, base / math.cos(t), sign)


def block_on(c: Canvas, s: Slope, at: float, w: float = 0.8, h: float = 0.5, label: str | None = None,
             **kw) -> Body:
    """A block resting on the incline s, with the middle of its bottom `at` units up the slope from the foot."""
    return block(c, s.at(at, h / 2), w, h, angle=s.tilt, label=label, **kw)


# ---------------------------------------------------------------------------------------------- charges and fields
def field_at(charges, p) -> np.ndarray:
    """The electric field at p of point charges [(q, (x, y)), ...], in units where k = 1/(4 pi eps0) = 1."""
    p = A(p)
    e = np.zeros(2)
    for q, x in charges:
        d = p - A(x)
        r = float(np.hypot(*d))
        e += q * d / r ** 3
    return e


def potential_at(charges, p) -> float:
    """The potential at p of point charges, in the units of field_at."""
    p = A(p)
    return float(sum(q / np.hypot(*(p - A(x))) for q, x in charges))


def charge(c: Canvas, p, q: float, r: float = 0.16, label: str | None = None):
    """A point charge: a small disc with + (in the accent) or - (in ink), and its label (q_1, say) beside it."""
    col = "accent" if q > 0 else "ink"
    c.circle(p, r, color=None, fill=tint(col, 0.8), layer=FILL)
    c.circle(p, r, color=col, width=PART)
    c.label(p, "+" if q > 0 else "-", pos="center", color=col, gap=0, size="footnotesize", tick=True)
    if label:
        c.label(A(p) + (r * 0.8, r * 0.8), label, pos="above right", color=col)


def _stream(charges, p, sign: float, h: float, box, stop: float, nmax: int) -> np.ndarray:
    """One field line from p, along the field (sign 1) or against it (sign -1), by RK4 in arc length, until it
    leaves the box or comes within `stop` of a charge."""
    def f(x):
        e = field_at(charges, x)
        return sign * e / max(np.hypot(*e), 1e-12)
    pts = [A(p)]
    x = A(p)
    x0, x1, y0, y1 = box
    for _ in range(nmax):
        k1 = f(x)
        k2 = f(x + h / 2 * k1)
        k3 = f(x + h / 2 * k2)
        k4 = f(x + h * k3)
        x = x + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        pts.append(x)
        if not (x0 <= x[0] <= x1 and y0 <= x[1] <= y1):
            break
        if any(np.hypot(*(x - A(cx))) < stop for _, cx in charges):
            break
    return np.array(pts)


def field_lines(c: Canvas, charges, n: int = 12, box=None, step: float = 0.02, start: float = 0.18,
                phase: float = 0.5, color: str = "ink", width: float = style.VECTOR, arrows: bool = True,
                draw_charges: bool = True):
    """The field lines of point charges [(q, (x, y)), ...]. Lines start at the charges of the larger total sign
    (the positive ones when the totals are equal), n lines for the largest charge and fewer in proportion for the
    others, evenly round each charge (`phase` turns the first line by that part of the gap between lines). Each line
    follows the field until it leaves the box (by default the box of the charges with a margin of 1.5) or ends on a
    charge. An arrow in the middle of each line shows the direction of the field. Gives back the lines."""
    qs = [(float(q), A(x)) for q, x in charges]
    if box is None:
        xs, ys = [x[0] for _, x in qs], [x[1] for _, x in qs]
        box = (min(xs) - 1.5, max(xs) + 1.5, min(ys) - 1.5, max(ys) + 1.5)
    pos = sum(q for q, _ in qs if q > 0)
    neg = -sum(q for q, _ in qs if q < 0)
    sign = 1.0 if pos >= neg else -1.0
    qmax = max(abs(q) for q, _ in qs)
    reach = 4 * (box[1] - box[0] + box[3] - box[2])
    lines = []
    for q, x in qs:
        if q * sign <= 0:
            continue
        m = max(1, round(n * abs(q) / qmax))
        for i in range(m):
            t = 2 * math.pi * (i + phase) / m
            p0 = x + start * np.array([math.cos(t), math.sin(t)])
            pts = _stream(qs, p0, sign, step, box, start * 0.9, int(reach / step))
            if sign < 0:
                pts = pts[::-1]
            lines.append(pts)
    for pts in lines:
        c.path(_clip_to_box(pts, box), color=color, width=width)
        if arrows and len(pts) > 4:
            seg = np.cumsum(np.r_[0, np.hypot(*np.diff(pts, axis=0).T)])
            half = seg[-1] / 2
            i = min(max(int(np.searchsorted(seg, half)), 1), len(pts) - 2)
            d = unit(pts[i + 1] - pts[i - 1]) * 1e-3
            c.path([pts[i] - d, pts[i] + d], color=color, width=width, arrow="->")
    if draw_charges:
        for q, x in qs:
            charge(c, x, q, r=start * 0.9)
    return lines


def _clip_to_box(pts: np.ndarray, box) -> np.ndarray:
    """The line without the points outside the box (a line leaves the box only at its last step)."""
    x0, x1, y0, y1 = box
    inside = (pts[:, 0] >= x0) & (pts[:, 0] <= x1) & (pts[:, 1] >= y0) & (pts[:, 1] <= y1)
    return pts if len(pts) < 3 else pts[inside] if inside.sum() >= 2 else pts[:2]


def contour(f, box, level: float, n: int = 160) -> list[np.ndarray]:
    """The curves f(x, y) = level in the box (x0, x1, y0, y1), by marching squares on an n by n grid, joined into
    polylines. A cell where f is not finite is left out."""
    x0, x1, y0, y1 = box
    xs = np.linspace(x0, x1, n + 1)
    ys = np.linspace(y0, y1, n + 1)
    F = np.array([[f(x, y) for x in xs] for y in ys]) - level      # F[j, i] at (xs[i], ys[j])
    segs = []

    def cross(pa, pb, fa, fb):
        t = fa / (fa - fb)
        return (pa[0] + t * (pb[0] - pa[0]), pa[1] + t * (pb[1] - pa[1]))

    for j in range(n):
        for i in range(n):
            v = [F[j, i], F[j, i + 1], F[j + 1, i + 1], F[j + 1, i]]
            if not all(np.isfinite(v)):
                continue
            ps = [(xs[i], ys[j]), (xs[i + 1], ys[j]), (xs[i + 1], ys[j + 1]), (xs[i], ys[j + 1])]
            hits = []
            for k in range(4):
                a, b = v[k], v[(k + 1) % 4]
                if (a < 0) != (b < 0):
                    hits.append((k, cross(ps[k], ps[(k + 1) % 4], a, b)))
            if len(hits) == 2:
                if math.dist(hits[0][1], hits[1][1]) > 1e-12:      # not a curve that only touches a corner
                    segs.append((hits[0][1], hits[1][1]))
            elif len(hits) == 4:          # a saddle: join by the sign of the centre
                centre = sum(v) / 4
                e = [h[1] for h in hits]
                if (centre < 0) == (v[0] < 0):
                    segs += [(e[0], e[1]), (e[2], e[3])]
                else:
                    segs += [(e[0], e[3]), (e[1], e[2])]
    return _join(segs)


def _join(segs) -> list[np.ndarray]:
    """Join segments that share end points into polylines."""
    def key(p):
        return (round(p[0], 9), round(p[1], 9))
    ends: dict[tuple, list[int]] = {}
    for k, (a, b) in enumerate(segs):
        ends.setdefault(key(a), []).append(k)
        ends.setdefault(key(b), []).append(k)
    used = [False] * len(segs)
    out = []
    for k in range(len(segs)):
        if used[k]:
            continue
        used[k] = True
        line = [segs[k][0], segs[k][1]]
        for front in (False, True):
            while True:
                p = line[0] if front else line[-1]
                nxt = next((j for j in ends.get(key(p), []) if not used[j]), None)
                if nxt is None:
                    break
                used[nxt] = True
                a, b = segs[nxt]
                q = b if key(a) == key(p) else a
                if front:
                    line.insert(0, q)
                else:
                    line.append(q)
        out.append(np.array(line))
    return out


def equipotentials(c: Canvas, charges, levels, box=None, n: int = 160, color: str = "muted",
                   dash: str = "dashed", width: float = style.CTRL) -> dict[float, list[np.ndarray]]:
    """The equipotentials V = level of point charges for each level (in the units of potential_at), dashed in grey,
    in the box (by default the box of the charges with a margin of 1.5). Gives back the curves of each level."""
    qs = [(float(q), A(x)) for q, x in charges]
    if box is None:
        xs, ys = [x[0] for _, x in qs], [x[1] for _, x in qs]
        box = (min(xs) - 1.5, max(xs) + 1.5, min(ys) - 1.5, max(ys) + 1.5)

    def v(x, y):
        with np.errstate(divide="ignore"):
            return sum(q / np.hypot(x - p[0], y - p[1]) for q, p in qs)
    out = {}
    for lev in levels:
        out[lev] = contour(v, box, lev, n)
        for pts in out[lev]:
            if len(pts) > 1:
                c.path(pts, color=color, width=width, dash=dash, layer=BACK)
    return out


# ---------------------------------------------------------------------------------------------- circuits
def wire(c: Canvas, pts, color: str = "ink"):
    """A wire through the points."""
    c.path([A(p) for p in pts], color=color, width=PART)


def junction(c: Canvas, p, label: str | None = None, pos="auto"):
    """A junction of wires: a dot, with its name."""
    c.point(p, label, pos=pos, r=1.8)


def _part(c: Canvas, p, q, size: float, label: str | None, across: float, color: str, side: int = 1):
    """The leads of a part from p and q to its two ends, and its label on the left side (side=1) or the right
    (side=-1). Gives back (start, end, u, n) of the part."""
    u, n, L = _dir(p, q)
    size = min(size, 0.9 * L)
    m = (A(p) + A(q)) / 2
    a, b = m - size / 2 * u, m + size / 2 * u
    c.path([A(p), a], color=color, width=PART)
    c.path([b, A(q)], color=color, width=PART)
    if label:
        c.label(m + side * across * n, label, pos=_deg(side * n), color=color)
    return a, b, u, n


def resistor(c: Canvas, p, q, label: str | None = None, size: float = 0.7, iec: bool = False, color: str = "ink",
             side: int = 1):
    """A resistor from p to q: a zigzag of six peaks, or with iec=True the box of IEC 60617, as in the books of
    Vietnam and Europe."""
    h = 0.24 * size
    a, b, u, n = _part(c, p, q, size, label, h, color, side)
    if iec:
        w = 0.6 * h
        c.path([a + w * n, b + w * n, b - w * n, a - w * n], color=color, width=PART, closed=True)
        return
    pts = [a]
    for i in range(6):
        pts.append(a + (i + 0.5) / 6 * (b - a) + (h if i % 2 == 0 else -h) * n)
    pts.append(b)
    c.path(pts, color=color, width=PART)


def capacitor(c: Canvas, p, q, label: str | None = None, size: float = 0.16, plate: float = 0.22,
              color: str = "ink", side: int = 1):
    """A capacitor from p to q: two plates of half-length `plate`, `size` apart."""
    a, b, u, n = _part(c, p, q, size, label, plate, color, side)
    for e in (a, b):
        c.path([e - plate * n, e + plate * n], color=color, width=1.4)


def inductor(c: Canvas, p, q, label: str | None = None, size: float = 0.8, loops: int = 4, color: str = "ink",
             side: int = 1):
    """An inductor from p to q: `loops` half circles on the left side of the direction p to q."""
    w = size / loops
    a, b, u, n = _part(c, p, q, size, label, w / 2 + 0.06, color, side)
    pts = []
    for i in range(loops):
        o = a + (i + 0.5) * w * u
        for t in np.linspace(math.pi, 0, 16):
            pts.append(o + (w / 2) * (math.cos(t) * u + math.sin(t) * n))
    c.path(pts, color=color, width=PART)


def battery(c: Canvas, p, q, label: str | None = None, cells: int = 1, size: float = 0.14, plate: float = 0.26,
            signs: bool = True, color: str = "ink", side: int = 1):
    """A battery (cells in a row) from p to q. In each cell the long thin plate is the + terminal, on the side of q,
    and the short thick plate the - terminal: so the battery drives a current out of its q end round the circuit.
    signs=True writes + beside the + terminal."""
    gap = size
    total = gap * (2 * cells - 1)
    a, b, u, n = _part(c, p, q, total, label, plate, color, side)
    for i in range(cells):
        neg = a + (2 * i) * gap * u
        posp = neg + gap * u
        c.path([neg - plate * 0.5 * n, neg + plate * 0.5 * n], color=color, width=2.2)
        c.path([posp - plate * n, posp + plate * n], color=color, width=PART)
    if signs:
        c.label(b - plate * 1.15 * side * n + 0.08 * u, "+", pos="center", color=color, size="footnotesize", gap=0,
                tick=True)


def switch(c: Canvas, p, q, label: str | None = None, closed: bool = False, size: float = 0.6, color: str = "ink",
           side: int = 1):
    """A switch from p to q: two contacts and a blade, open at 30 degrees or closed."""
    a, b, u, n = _part(c, p, q, size, label, 0.22, color, side)
    end = b if closed else a + size * (math.cos(math.radians(30)) * u + math.sin(math.radians(30)) * n)
    c.path([a, end], color=color, width=PART)
    c.point(a, color=color, r=1.6)
    c.point(b, color=color, r=1.6, hollow=not closed)


def meter(c: Canvas, p, q, kind: str = "V", label: str | None = None, r: float = 0.22, color: str = "ink",
          side: int = 1):
    """A meter from p to q: a circle with its letter (V for a voltmeter, A for an ammeter, G for a galvanometer)."""
    a, b, u, n = _part(c, p, q, 2 * r, label, r + 0.04, color, side)
    m = (a + b) / 2
    c.circle(m, r, color=None, fill="white", layer=FILL)
    c.circle(m, r, color=color, width=PART)
    c.label(m, rf"\mathrm{{{kind}}}", pos="center", color=color, gap=0)


def lamp(c: Canvas, p, q, label: str | None = None, r: float = 0.2, color: str = "ink", side: int = 1):
    """A lamp from p to q: a circle with a cross."""
    a, b, u, n = _part(c, p, q, 2 * r, label, r + 0.04, color, side)
    m = (a + b) / 2
    c.circle(m, r, color=color, width=PART)
    d = r / math.sqrt(2)
    c.path([m - d * (u + n), m + d * (u + n)], color=color, width=PART)
    c.path([m - d * (u - n), m + d * (u - n)], color=color, width=PART)


def current(c: Canvas, p, q, label: str | None = "I", color: str = "accent", t: float = 0.5, side: int = 1,
            length: float = 0.35, off: float = 0.14):
    """The arrow of a current beside the wire from p to q, at the fraction t of the way, pointing from p to q, on
    the left (side=1) or the right (side=-1) of the wire."""
    u, n, _ = _dir(p, q)
    m = A(p) + t * (A(q) - A(p)) + side * off * n
    c.path([m - length / 2 * u, m + length / 2 * u], color=color, width=style.VECTOR, arrow="->")
    if label:
        c.label(m, label, pos=_deg(side * n), color=color)


# ---------------------------------------------------------------------------------------------- plots
def quantity(name: str, unit: str = "") -> str:
    """The label of an axis: the quantity in italic and its unit upright in brackets, as t (s) or v (m/s)."""
    return f"{name}\\;(\\mathrm{{{unit}}})" if unit else name


def plot_frame(c: Canvas, x0: float, x1: float, y0: float, y1: float, x: str = "x", y: str = "y", xunit: str = "",
               yunit: str = "", xticks=None, yticks=None, xticklabels=None, yticklabels=None, grid: bool = True,
               over: float = 0.06):
    """The frame of a plot of data: an x axis along the bottom (y = y0) and a y axis along the left (x = x0), with
    arrows, ticks with their numbers, and the names of the quantities with their units at the ends of the axes.
    xticks and yticks are lists, or None for nice steps. grid=True draws a light grid at the ticks. Use it in a
    figure with aspect="auto", so that each axis has its own scale; use a Frame for a plot in a part of a drawing."""
    Frame(c, (x0, x1), (y0, y1)).axes(x, y, xunit, yunit, xticks, yticks, xticklabels, yticklabels, grid=grid,
                                      over=(over * (x1 - x0), over * (y1 - y0)))


class Frame:
    """A plot in a box of the drawing: the data range xr by yr fills the box (bx0, by0, bx1, by1), so that one figure
    can hold a set-up and a plot, or several plots with their own scales, in the units of the drawing. With no box
    the data are the units of the drawing. Call the frame to map data to the drawing: f(2.0, 9.8).

        f = ph.Frame(c, (0, 4), (0, 20), box=(5, 0, 9, 3))
        f.axes("t", "v", "s", "m/s", xticks=range(5), yticks=(0, 10, 20))
        f.curve(lambda t: 9.81 * t, 0, 2, label="v = g t")
        f.errorbars(ts, vs, yerr=0.5)
    """

    def __init__(self, c: Canvas, xr, yr, box=None):
        self.c, self.xr, self.yr = c, tuple(xr), tuple(yr)
        self.box = (xr[0], yr[0], xr[1], yr[1]) if box is None else tuple(box)
        self.kx = (self.box[2] - self.box[0]) / (xr[1] - xr[0])
        self.ky = (self.box[3] - self.box[1]) / (yr[1] - yr[0])

    def __call__(self, x, y) -> np.ndarray:
        return np.array([self.box[0] + (x - self.xr[0]) * self.kx, self.box[1] + (y - self.yr[0]) * self.ky])

    def pts(self, xs, ys) -> np.ndarray:
        """The points (x, y) of the data in the drawing, as an array n x 2."""
        return np.stack([self.box[0] + (np.asarray(xs, float) - self.xr[0]) * self.kx,
                         self.box[1] + (np.asarray(ys, float) - self.yr[0]) * self.ky], axis=1)

    def fn(self, f, x0=None, x1=None, n: int = 200) -> np.ndarray:
        """The graph of y = f(x) from x0 to x1 (default the range of the frame) in the drawing."""
        xs = np.linspace(self.xr[0] if x0 is None else x0, self.xr[1] if x1 is None else x1, n + 1)
        return self.pts(xs, [f(x) for x in xs])

    def axes(self, x: str = "x", y: str = "y", xunit: str = "", yunit: str = "", xticks=None, yticks=None,
             xticklabels=None, yticklabels=None, grid: bool = True, over=0.25, xat=None, yat=None):
        """The two axes with arrows, ticks and their numbers, and the names of the quantities with their units.
        The x axis is at y = xat (default the bottom of the range) and the y axis at x = yat (default the left).
        xticks and yticks are lists of data values, or None for nice steps; a label "" leaves a tick bare. over is
        how far (units of the drawing, or a pair for x and y) the arrows go past the box."""
        c = self.c
        (x0, x1), (y0, y1) = self.xr, self.yr
        xat = y0 if xat is None else xat
        yat = x0 if yat is None else yat
        ox, oy = over if isinstance(over, tuple | list) else (over, over)
        xt = ticks(x0, x1) if xticks is None else list(xticks)
        yt = ticks(y0, y1) if yticks is None else list(yticks)
        if grid:
            for t in xt:
                c.path([self(t, y0), self(t, y1)], color="light", width=style.GRID, layer=BACK)
            for t in yt:
                c.path([self(x0, t), self(x1, t)], color="light", width=style.GRID, layer=BACK)
        c.path([self(x0, xat), self(x1, xat) + (ox, 0)], color="ink", width=style.AXIS, arrow="->", layer=BACK)
        c.path([self(yat, y0), self(yat, y1) + (0, oy)], color="ink", width=style.AXIS, arrow="->", layer=BACK)
        for i, t in enumerate(xt):
            c.tick(self(t, xat), (0, 1))
            lab = xticklabels[i] if xticklabels else fmt(t)
            if lab != "":
                c.label(self(t, xat), lab, pos="below", size="footnotesize", gap=2.6, tick=True)
        for i, t in enumerate(yt):
            c.tick(self(yat, t), (1, 0))
            lab = yticklabels[i] if yticklabels else fmt(t)
            if lab != "":
                c.label(self(yat, t), lab, pos="left", size="footnotesize", gap=2.6, tick=True)
        if x:
            c.label(self(x1, xat) + (ox, 0), quantity(x, xunit), pos="right", gap=3)
        if y:
            c.label(self(yat, y1) + (0, oy), quantity(y, yunit), pos="right", gap=4)

    def curve(self, f, x0=None, x1=None, color: str = "accent", width: float = style.CURVE, dash: str = "solid",
              label: str | None = None, at: float = 0.85, pos="auto", n: int = 200) -> np.ndarray:
        """The graph of y = f(x), or of the data when f is a pair (xs, ys), with its label at the fraction `at` of
        the points. Gives back the points in the drawing."""
        pts = self.pts(*f) if isinstance(f, tuple | list) else self.fn(f, x0, x1, n)
        self.c.path(pts, color=color, width=width, dash=dash)
        if label:
            self.c.label(pts[min(len(pts) - 1, int(at * (len(pts) - 1)))], label, pos=pos, color=color)
        return pts

    def point(self, x, y, label: str | None = None, **kw):
        """A dot at the data point (x, y); the keywords go to Canvas.point."""
        self.c.point(self(x, y), label, **kw)

    def errorbars(self, xs, ys, yerr=None, xerr=None, **kw):
        """Data with error bars (see errorbars), in the data units of the frame."""
        p = self.pts(xs, ys)
        errorbars(self.c, p[:, 0], p[:, 1], None if yerr is None else np.asarray(yerr, float) * abs(self.ky),
                  None if xerr is None else np.asarray(xerr, float) * abs(self.kx), **kw)

    def fit_line(self, fit, x0: float, x1: float, **kw):
        """The line of a fit (see fit_line) from x0 to x1, in the data units of the frame."""
        p, q = self(x0, fit(x0)), self(x1, fit(x1))
        slope = (q[1] - p[1]) / (q[0] - p[0])
        fit_line(self.c, Fit(slope, p[1] - slope * p[0], 0.0, 0.0, 0.0, 0), p[0], q[0], **kw)


def energy_bars(c: Canvas, p, values, labels=None, colors=None, scale: float = 1.0, w: float = 0.3, gap: float = 0.1,
                total: float | None = None, total_label: str | None = None) -> float:
    """A bar chart of energies (or of momenta) with its base line at p: one bar of height scale * value for each
    value, a negative value going down, with its name below (labels, math or words through the sidecar). colors are
    palette names (default the accent for each bar; series colours in a figure with no accent). total draws a dashed
    line at that value across the bars, the total that stays the same. Gives back the x of the right end."""
    x, y0 = A(p)
    x_start = x
    for i, v in enumerate(values):
        col = colors[i] if colors else "accent"
        if abs(v) > 1e-12:
            c.path([(x, y0), (x + w, y0), (x + w, y0 + scale * v), (x, y0 + scale * v)], color=col, width=style.CTRL,
                   closed=True, fill=tint(col, 0.65))
        if labels and labels[i]:
            c.label((x + w / 2, y0 + min(0.0, scale * v)), labels[i], pos="below", gap=2)
        x += w + gap
    c.path([(x_start - gap, y0), (x, y0)], color="ink", width=style.AXIS)
    if total is not None:
        c.path([(x_start - gap, y0 + scale * total), (x, y0 + scale * total)], color="muted", width=style.CONSTR,
               dash="dashed")
        if total_label:
            c.label((x, y0 + scale * total), total_label, pos="right", color="muted")
    return x


def errorbars(c: Canvas, xs, ys, yerr=None, xerr=None, color: str = "ink", r: float = 1.8, cap: float = 3.0,
              hollow: bool = False):
    """Data points with error bars: a dot at each (x, y), a bar from y - dy to y + dy (and from x - dx to x + dx)
    with caps `cap` points wide. yerr and xerr are numbers or lists."""
    xs, ys = np.asarray(xs, float), np.asarray(ys, float)
    for k, (x, y) in enumerate(zip(xs, ys, strict=True)):
        for err, e in ((yerr, (0, 1)), (xerr, (1, 0))):
            if err is None:
                continue
            d = float(np.broadcast_to(err, xs.shape)[k])
            if d <= 0:
                continue
            a, b = (x - d * e[0], y - d * e[1]), (x + d * e[0], y + d * e[1])
            c.path([a, b], color=color, width=style.CTRL)
            for t in (a, b):
                c.tick(t, (e[1], e[0]), length=cap, color=color, width=style.CTRL)
        c.point((x, y), color=color, r=r, hollow=hollow)


@dataclass
class Fit:
    """A straight line y = slope x + intercept fitted to data, with the standard uncertainties of the slope and of
    the intercept, the chi-square and the degrees of freedom."""
    slope: float
    intercept: float
    slope_err: float
    intercept_err: float
    chi2: float
    dof: int
    weighted: bool = field(default=True)

    def __call__(self, x):
        return self.slope * np.asarray(x, float) + self.intercept


def linear_fit(xs, ys, yerr=None) -> Fit:
    """The least squares line through the data, weighted by 1/dy^2 when yerr is given. With weights the
    uncertainties come from the error bars; without, from the scatter of the points about the line (the residual
    variance with n - 2 degrees of freedom). See Taylor, An Introduction to Error Analysis, chapter 8."""
    x, y = np.asarray(xs, float), np.asarray(ys, float)
    if len(x) < 3:
        raise ValueError("a fit of a line needs at least three points")
    weighted = yerr is not None
    w = 1 / np.broadcast_to(np.asarray(yerr, float), x.shape) ** 2 if weighted else np.ones_like(x)
    S, Sx, Sy = w.sum(), (w * x).sum(), (w * y).sum()
    Sxx, Sxy = (w * x * x).sum(), (w * x * y).sum()
    D = S * Sxx - Sx ** 2
    b = (S * Sxy - Sx * Sy) / D
    a = (Sxx * Sy - Sx * Sxy) / D
    res = y - (a + b * x)
    chi2 = float((w * res ** 2).sum())
    dof = len(x) - 2
    var_b, var_a = S / D, Sxx / D
    if not weighted:
        s2 = chi2 / dof
        var_b, var_a = var_b * s2, var_a * s2
    return Fit(float(b), float(a), math.sqrt(var_b), math.sqrt(var_a), chi2, dof, weighted)


def fit_line(c: Canvas, fit: Fit, x0: float, x1: float, color: str = "accent", label: str | None = None,
             at: float = 0.85, pos="auto", width: float = style.CURVE, dash: str = "solid"):
    """The line of a fit from x0 to x1, with its label at the fraction `at` of the way."""
    c.path([(x0, fit(x0)), (x1, fit(x1))], color=color, width=width, dash=dash)
    if label:
        xm = x0 + at * (x1 - x0)
        c.label((xm, fit(xm)), label, pos=pos, color=color)


def read_table(path: str) -> dict[str, np.ndarray]:
    """A CSV file with a header row (the output of a simulation in sims/, or a data file in data/), as a map from
    the name of each column to its numbers. Lines that start with # are comments."""
    with open(path, newline="", encoding="utf-8") as fh:
        rows = [r for r in csv.reader(line for line in fh if not line.lstrip().startswith("#")) if r]
    head, body = rows[0], rows[1:]
    return {h.strip(): np.array([float(r[i]) for r in body]) for i, h in enumerate(head)}


# ---------------------------------------------------------------------------------------------- orbits
def ellipse(c: Canvas, center, a: float, b: float, angle: float = 0.0, n: int = 180, **kw):
    """The ellipse of semi-axes a (along the direction `angle`, in degrees) and b about its centre."""
    t = np.linspace(0, 2 * math.pi, n, endpoint=False)
    ca, sa = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    x, y = a * np.cos(t), b * np.sin(t)
    pts = np.stack([center[0] + ca * x - sa * y, center[1] + sa * x + ca * y], axis=1)
    kw.setdefault("closed", True)
    return c.path(pts, **kw)


def kepler(M: float, e: float, tol: float = 1e-14) -> float:
    """The eccentric anomaly E of Kepler's equation M = E - e sin E (radians), by Newton's method."""
    E = M if e < 0.8 else math.pi
    for _ in range(60):
        d = (E - e * math.sin(E) - M) / (1 - e * math.cos(E))
        E -= d
        if abs(d) < tol:
            break
    return E


def true_anomaly(M: float, e: float) -> float:
    """The true anomaly (radians) at the mean anomaly M."""
    E = kepler(M, e)
    return 2 * math.atan2(math.sqrt(1 + e) * math.sin(E / 2), math.sqrt(1 - e) * math.cos(E / 2))


@dataclass
class Orbit:
    """A Kepler ellipse: the semi-major axis a, the eccentricity e, the focus where the central body is, and the
    direction of the periapsis (degrees)."""
    a: float
    e: float
    focus: np.ndarray
    angle: float = 0.0

    @property
    def b(self) -> float:
        return self.a * math.sqrt(1 - self.e ** 2)

    @property
    def p(self) -> float:
        """The semi-latus rectum a (1 - e^2)."""
        return self.a * (1 - self.e ** 2)

    @property
    def axis(self) -> np.ndarray:
        return np.array([math.cos(math.radians(self.angle)), math.sin(math.radians(self.angle))])

    @property
    def center(self) -> np.ndarray:
        return self.focus - self.a * self.e * self.axis

    @property
    def other_focus(self) -> np.ndarray:
        return self.focus - 2 * self.a * self.e * self.axis

    def point(self, nu: float) -> np.ndarray:
        """The point at the true anomaly nu (degrees from the periapsis): r = p / (1 + e cos nu)."""
        t = math.radians(nu)
        r = self.p / (1 + self.e * math.cos(t))
        t += math.radians(self.angle)
        return self.focus + r * np.array([math.cos(t), math.sin(t)])

    def at_time(self, frac: float) -> np.ndarray:
        """The point a fraction `frac` of the period after the periapsis (Kepler's equation)."""
        return self.point(math.degrees(true_anomaly(2 * math.pi * frac, self.e)))

    @property
    def peri(self) -> np.ndarray:
        return self.point(0.0)

    @property
    def apo(self) -> np.ndarray:
        return self.point(180.0)


def orbit(c: Canvas, a: float = 1.0, e: float = 0.5, focus=(0, 0), angle: float = 0.0, color: str = "accent",
          sun: str | None = "", foci: bool = True, apsides: bool = True, labels: dict | None = None,
          width: float = style.CURVE) -> Orbit:
    """A Kepler orbit: the ellipse of semi-major axis a and eccentricity e with the central body at `focus`, the
    periapsis along `angle` degrees. sun is the label of the central body ("" for none, None for no body). foci=True
    marks the empty focus and the centre; apsides=True marks the periapsis and the apoapsis. labels may name
    "peri", "apo", "focus" and "center" (math, as P, A, F', C). Gives back the Orbit."""
    if not 0 <= e < 1:
        raise ValueError("an ellipse has 0 <= e < 1")
    o = Orbit(a, e, A(focus), angle)
    labels = labels or {}
    ellipse(c, o.center, a, o.b, angle, color=color, width=width)
    if sun is not None:
        c.circle(o.focus, 0.045 * a, color="accent", width=PART, fill=tint("accent", 0.6))
        if sun:
            c.label(o.focus + (0, 0.045 * a), sun, pos="above", color="ink")
    if foci and e > 0:
        c.point(o.other_focus, labels.get("focus"), pos="below", hollow=True, r=1.8)
        c.point(o.center, labels.get("center"), pos="below", color="muted", r=1.3)
    if apsides:
        c.point(o.peri, labels.get("peri"), pos=_deg(o.axis), r=1.8)
        c.point(o.apo, labels.get("apo"), pos=_deg(-o.axis), r=1.8)
    return o


def semi_axes(c: Canvas, o: Orbit, labels=("a", "b"), color: str = "ink"):
    """The semi-major axis from the centre to the periapsis and the semi-minor axis from the centre, as thin lines
    with their labels."""
    m = o.center
    nrm = np.array([-o.axis[1], o.axis[0]])
    c.path([m, o.peri], color=color, width=style.CTRL)
    c.path([m, m + o.b * nrm], color=color, width=style.CTRL)
    if labels[0]:
        c.label((m + o.peri) / 2, labels[0], pos=_deg(-nrm), color=color)
    if labels[1]:
        c.label(m + o.b * nrm / 2, labels[1], pos=_deg(-o.axis), color=color)


def swept_area(c: Canvas, o: Orbit, nu0: float, nu1: float, color: str = "accent", k: float = 0.8) -> float:
    """The region swept by the radius from the focus between the true anomalies nu0 and nu1 (degrees), as a light
    tint. Gives back its area (by the shoelace formula on the drawn polygon)."""
    if nu1 < nu0:
        nu1 += 360
    arc = [o.point(t) for t in np.linspace(nu0, nu1, 80)]
    pts = np.array([o.focus, *arc])
    c.region(pts, color=color, k=k, edge=color, width=style.CTRL)
    x, y = pts[:, 0], pts[:, 1]
    return float(abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) / 2)


def conic(p: float, e: float, focus=(0, 0), angle: float = 0.0, nu=None, rmax: float | None = None,
          n: int = 361) -> np.ndarray:
    """The points of the orbit r = p / (1 + e cos nu) about the focus, for any e: a circle (e = 0), an ellipse, a
    parabola (e = 1) or a hyperbola (e > 1), with the periapsis along `angle` degrees. nu is the range of the true
    anomaly in degrees; by default all of an ellipse, and the part of an open orbit with r <= rmax (10 p)."""
    rmax = 10 * p if rmax is None else rmax
    if nu is None:
        cmin = (p / rmax - 1) / e if e > 0 else -2.0
        lim = 180.0 if cmin <= -1 else math.degrees(math.acos(cmin))
        nu = (-lim, lim)
    t = np.radians(np.linspace(nu[0], nu[1], n))
    r = p / (1 + e * np.cos(t))
    if np.any(r <= 0):
        raise ValueError("the range of nu goes past the asymptote of the open orbit")
    t = t + math.radians(angle)
    return A(focus) + np.stack([r * np.cos(t), r * np.sin(t)], axis=1)


def projectile(v0: float, angle: float, h0: float = 0.0, g: float = 9.81, x0: float = 0.0,
               n: int = 161) -> np.ndarray:
    """The path of a projectile with no air, from (x0, h0) at the speed v0 and `angle` degrees above the horizontal,
    to where it comes down to the height 0: x = x0 + v0 cos(angle) t, y = h0 + v0 sin(angle) t - g t^2 / 2. In metres
    with v0 in m/s, or in any units that agree with g."""
    vx, vy = v0 * math.cos(math.radians(angle)), v0 * math.sin(math.radians(angle))
    if vy * vy + 2 * g * h0 < 0:
        raise ValueError("the projectile starts below the ground")
    t = np.linspace(0, (vy + math.sqrt(vy * vy + 2 * g * h0)) / g, n)
    return np.stack([x0 + vx * t, h0 + vy * t - g * t * t / 2], axis=1)
