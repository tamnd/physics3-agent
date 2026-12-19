#!/usr/bin/env python3
"""Write the computed parts of the pages of the shell (shell/**/*.html).

Each part sits between two markers, <!-- gen:NAME --> and <!-- /gen:NAME -->,
in any page of the shell (Figures 1 and 2 are on /about/ and /vi/about/,
Table 1 on /map/ and /vi/map/), and this script replaces the text between
them. Each part must be in some page. Run it after a change to the data
below; it is safe to run again (the output is the same).

    phb site gen [--site DIR]            write the parts into the pages of DIR/shell/
    phb site gen --check [--site DIR]    fail when a page of DIR/shell/ is not current
    python3 gen.py [--check] [DIR]       the same without phb (DIR defaults to $PHYSICS3_SITE, else .)

Parts (each NAME also has the Vietnamese part NAME-vi):
  orbit, orbit-readout             Figure 1: the orbit of a planet for a launch speed
  projectile, projectile-readout   Figure 2: the path of a ball for a launch angle
  shelf-map                        Table 1: the volumes planned at each level, by shelf

The figures are the states that the page shows when JavaScript is off. The
moving figures orbit and projectile of site/figures/ (figures.js, phb/interactive.py)
draw them with the same rules when the reader moves them; the readouts carry
the keys, the decimals and the sentences that figures.js fills in.
"""

from __future__ import annotations

import math
import os
import re
import sys
from pathlib import Path

# The checkout of the site: the first argument that is not an option, else $PHYSICS3_SITE, else the current folder.
_ARG = next((a for a in sys.argv[1:] if not a.startswith("-")), "")
ROOT = Path(_ARG or os.environ.get("PHYSICS3_SITE") or ".").resolve()
SHELL = ROOT / "shell"

LANGS = ("en", "vi")


def num(x: float, digits: int, lang: str) -> str:
    """A number with a fixed count of decimals and the decimal mark of the language."""
    s = f"{x:.{digits}f}"
    return s.replace(".", ",") if lang == "vi" else s


# ---------------------------------------------------------------- orbit

# Figure 1. A planet starts at the distance r0 from the Sun with a speed v at a
# right angle to the line to the Sun. In units with GM = 1 and r0 = 1, the
# speed of the circular orbit is 1, and with k = v / v_c the orbit is the conic
#     r(theta) = k^2 / (1 + (k^2 - 1) cos theta),
# with eccentricity e = |k^2 - 1|. For k < sqrt(2) it is an ellipse with the
# semi-major axis a = 1 / (2 - k^2) and the period T = a^(3/2) in units of the
# period of the circular orbit. For k > sqrt(2) the planet escapes.
OK = 120  # the launch speed in hundredths of v_c that the page shows without JavaScript
OSX, OSY = 210, 120  # the Sun in the viewBox
OU = 40  # pixels of the viewBox for r0
OW, OH = 300, 240  # the viewBox
OSTEPS = 360  # samples of the orbit
OMAX = 12.0  # the orbit is not drawn past this distance


def ox(x: float) -> str:
    return f"{OSX + x * OU:.2f}"


def oy(y: float) -> str:
    return f"{OSY - y * OU:.2f}"


def orbit_path(k: float) -> str:
    """The orbit as an SVG path, broken where the conic leaves the view or goes to infinity."""
    k2 = k * k
    out, pen = [], False
    for i in range(OSTEPS + 1):
        t = 2 * math.pi * i / OSTEPS
        d = 1 + (k2 - 1) * math.cos(t)
        r = k2 / d if d > 1e-9 else math.inf
        if r > OMAX:
            pen = False
            continue
        out.append(("L" if pen else "M") + f"{ox(r * math.cos(t))},{oy(r * math.sin(t))}")
        pen = True
    return " ".join(out)


def orbit_arrow(k: float) -> str:
    """The velocity arrow at the planet, of length proportional to k."""
    x, y0, y1 = OSX + OU, OSY, OSY - 34 * k
    head = 6
    return (
        f'<line class="vel" x1="{x:.2f}" y1="{y0:.2f}" x2="{x:.2f}" y2="{y1 + head:.2f}"/>'
        f'<polygon class="vel head" points="{x:.2f},{y1:.2f} '
        f'{x - 3.5:.2f},{y1 + head + 1:.2f} {x + 3.5:.2f},{y1 + head + 1:.2f}"/>'
    )


ORBIT_TEXT = {
    "en": {
        "title": "Figure 1: the orbit of a planet for one launch speed",
        "desc": (
            "The Sun is a disc near the right side. The planet starts at a distance r0 from the Sun and moves "
            "up, at a right angle to the line to the Sun, with a speed 1.2 times the speed of the circular "
            "orbit. The dashed circle is the circular orbit. The solid curve is the orbit of the planet: an "
            "ellipse with the Sun at one focus, that reaches to the left, far past the circle."
        ),
        "sun": "Sun",
    },
    "vi": {
        "title": "Hình 1: quỹ đạo của một hành tinh với một vận tốc ban đầu",
        "desc": (
            "Mặt Trời là một hình tròn gần bên phải. Hành tinh bắt đầu ở khoảng cách r0 tới Mặt Trời và "
            "chuyển động lên trên, vuông góc với đường nối tới Mặt Trời, với tốc độ bằng 1,2 lần tốc độ của "
            "quỹ đạo tròn. Đường tròn nét đứt là quỹ đạo tròn. Đường cong nét liền là quỹ đạo của hành tinh: "
            "một elip có Mặt Trời ở một tiêu điểm, kéo dài sang trái, xa hơn đường tròn."
        ),
        "sun": "Mặt Trời",
    },
}


def orbit_svg(lang: str = "en", k100: int = OK) -> str:
    k = k100 / 100
    t = ORBIT_TEXT[lang]
    fid = "fig1" if lang == "en" else "fig1vi"
    out = [
        f'<svg class="fig-svg fig-orbit" viewBox="0 0 {OW} {OH}" role="img" aria-labelledby="{fid}-title {fid}-desc">',
        f'<title id="{fid}-title">{t["title"]}</title>',
        f'<desc id="{fid}-desc">{t["desc"]}</desc>',
        f'<defs><clipPath id="{fid}-clip"><rect x="0" y="0" width="{OW}" height="{OH}"/></clipPath></defs>',
        f'<g clip-path="url(#{fid}-clip)">',
        f'<rect class="bg" x="0" y="0" width="{OW}" height="{OH}"/>',
        f'<line class="axis" x1="0" y1="{OSY}" x2="{OW}" y2="{OSY}"/>',
        f'<circle class="ref" cx="{OSX}" cy="{OSY}" r="{OU}"/>',
        '<g class="draw">',
        f'<path class="path" d="{orbit_path(k)}"/>',
        orbit_arrow(k),
        "</g>",
        f'<circle class="sun" cx="{OSX}" cy="{OSY}" r="7"/>',
        f'<circle class="planet" cx="{OSX + OU}" cy="{OSY}" r="3.6"/>',
        "</g>",
        '<g class="labels">',
        f'<text class="lab" x="{OSX}" y="{OSY + 22}" text-anchor="middle">{t["sun"]}</text>',
        f'<text class="lab vel" x="{OSX + OU + 8}" y="{OSY - 14}" text-anchor="start">'
        '<tspan class="it">v</tspan></text>',
        f'<text class="lab" x="{OSX + OU / 2:.0f}" y="{OSY + 14}" text-anchor="middle">'
        '<tspan class="it">r</tspan><tspan class="sub" dy="0.35em">0</tspan></text>',
        "</g>",
        "</svg>",
    ]
    return "\n".join(out)


def orbit_state(k100: int) -> tuple[float, float, float | None, float | None]:
    """k, e, a and T of the orbit; a and T are None when the planet escapes."""
    k = k100 / 100
    k2 = k * k
    e = abs(k2 - 1)
    if k2 < 2:
        a = 1 / (2 - k2)
        return k, e, a, a**1.5
    return k, e, None, None


ORBIT_SAY = {
    "en": {
        "circle": "A circle: the speed is the speed of the circular orbit.",
        "closed": "A closed ellipse: the planet comes back each period.",
        "open": "An open orbit: the planet escapes and does not come back.",
    },
    "vi": {
        "circle": "Một đường tròn: tốc độ bằng tốc độ của quỹ đạo tròn.",
        "closed": "Một elip khép kín: hành tinh quay lại sau mỗi chu kỳ.",
        "open": "Một quỹ đạo hở: hành tinh thoát ra xa và không quay lại.",
    },
}


def says(texts: dict[str, str]) -> str:
    """The sentences of a readout as the attributes data-say-KEY of its .ro-say (site/figures/figures.js)."""
    return "".join(f' data-say-{k}="{v}"' for k, v in texts.items())


def orbit_readout(lang: str = "en", k100: int = OK) -> str:
    k, e, a, T = orbit_state(k100)
    say = ORBIT_SAY[lang]["circle" if e < 1e-9 else "closed" if a is not None else "open"]
    av = num(a, 2, lang) if a is not None else "∞"
    tv = num(T, 2, lang) if T is not None else "∞"
    return (
        '<p class="readout" aria-live="polite">'
        '<span class="ro-eq"><var>v</var>/<var>v</var><sub>c</sub> = '
        f'<span class="ro-v" data-key="k" data-digits="2">{num(k, 2, lang)}</span></span> '
        f'<span class="ro-eq"><var>e</var> = <span class="ro-v" data-key="e" data-digits="2">{num(e, 2, lang)}</span>'
        "</span> "
        f'<span class="ro-eq"><var>a</var> = <span class="ro-v" data-key="a" data-digits="2">{av}</span> '
        "<var>r</var><sub>0</sub></span> "
        f'<span class="ro-eq"><var>T</var> = <span class="ro-v" data-key="T" data-digits="2">{tv}</span> '
        "<var>T</var><sub>c</sub></span> "
        f'<span class="ro-say"{says(ORBIT_SAY[lang])}>{say}</span></p>'
    )


# ---------------------------------------------------------------- projectile

# Figure 2. A ball leaves the ground at the speed PV, at the angle theta above
# the ground, with no air drag. Its path is the parabola
#     x = v t cos theta,  y = v t sin theta - g t^2 / 2,
# with the range R = v^2 sin(2 theta) / g, the height H = v^2 sin^2(theta) / (2 g)
# and the time of flight t = 2 v sin(theta) / g. The angle 90 - theta gives the
# same range, and the figure draws that path dashed.
PA = 30  # the angle in degrees that the page shows without JavaScript
PV, PG = 20.0, 9.81  # m/s and m/s^2
PX0, PY0 = 34, 172  # the launch point in the viewBox
PS = 6  # pixels of the viewBox for one metre
PW, PH = 300, 200
PSTEPS = 60


def projectile_path(deg: float) -> str:
    th = math.radians(deg)
    tf = 2 * PV * math.sin(th) / PG
    pts = []
    for i in range(PSTEPS + 1):
        t = tf * i / PSTEPS
        x = PV * t * math.cos(th)
        y = max(0.0, PV * t * math.sin(th) - PG * t * t / 2)
        pts.append(f"{PX0 + x * PS:.2f},{PY0 - y * PS:.2f}")
    return " ".join(pts)


def projectile_body(deg: int) -> str:
    out = [f'<polyline class="path" points="{projectile_path(deg)}"/>']
    if deg != 45:
        out.insert(0, f'<polyline class="alt" points="{projectile_path(90 - deg)}"/>')
    th = math.radians(deg)
    x, y = PX0 + 30 * math.cos(th), PY0 - 30 * math.sin(th)
    out.append(f'<line class="vel" x1="{PX0}" y1="{PY0}" x2="{x:.2f}" y2="{y:.2f}"/>')
    return "\n".join(out)


PROJ_TEXT = {
    "en": {
        "title": "Figure 2: the path of a ball thrown at 30 degrees",
        "desc": (
            "A ball leaves the ground at the left at 20 metres per second, at 30 degrees above the ground. "
            "The solid curve is its path, a parabola that lands about 35 metres away. The dashed curve is the "
            "path at 60 degrees: it goes higher and lands at the same place."
        ),
    },
    "vi": {
        "title": "Hình 2: đường đi của một quả bóng ném ở góc 30 độ",
        "desc": (
            "Một quả bóng rời mặt đất ở bên trái với tốc độ 20 mét trên giây, ở góc 30 độ so với mặt đất. "
            "Đường cong nét liền là đường đi của nó, một parabol chạm đất cách khoảng 35 mét. Đường cong nét "
            "đứt là đường đi ở góc 60 độ: nó lên cao hơn và chạm đất ở cùng một chỗ."
        ),
    },
}


def projectile_svg(lang: str = "en", deg: int = PA) -> str:
    t = PROJ_TEXT[lang]
    fid = "fig2" if lang == "en" else "fig2vi"
    out = [
        f'<svg class="fig-svg fig-proj" viewBox="0 0 {PW} {PH}" role="img" aria-labelledby="{fid}-title {fid}-desc">',
        f'<title id="{fid}-title">{t["title"]}</title>',
        f'<desc id="{fid}-desc">{t["desc"]}</desc>',
        f'<line class="axis" x1="{PX0 - 6}" y1="{PY0}" x2="{PW - 6}" y2="{PY0}"/>',
        f'<line class="axis" x1="{PX0}" y1="{PY0 + 6}" x2="{PX0}" y2="{PY0 - 25 * PS}"/>',
    ]
    for m in (10, 20, 30, 40):
        x = PX0 + m * PS
        out.append(f'<line class="tick" x1="{x}" y1="{PY0}" x2="{x}" y2="{PY0 + 4}"/>')
        out.append(f'<text class="num" x="{x}" y="{PY0 + 16}" text-anchor="middle">{m}</text>')
    for m in (10, 20):
        y = PY0 - m * PS
        out.append(f'<line class="tick" x1="{PX0 - 4}" y1="{y}" x2="{PX0}" y2="{y}"/>')
        out.append(f'<text class="num" x="{PX0 - 7}" y="{y + 4}" text-anchor="end">{m}</text>')
    out += [
        f'<text class="num" x="{PW - 8}" y="{PY0 - 6}" text-anchor="end"><tspan class="it">x</tspan> (m)</text>',
        f'<text class="num" x="{PX0 + 6}" y="{PY0 - 25 * PS + 8}" text-anchor="start">'
        '<tspan class="it">y</tspan> (m)</text>',
        '<g class="draw">',
        projectile_body(deg),
        "</g>",
        f'<circle class="ball" cx="{PX0}" cy="{PY0}" r="3"/>',
        "</svg>",
    ]
    return "\n".join(out)


def projectile_state(deg: int) -> tuple[float, float, float]:
    th = math.radians(deg)
    return PV * PV * math.sin(2 * th) / PG, (PV * math.sin(th)) ** 2 / (2 * PG), 2 * PV * math.sin(th) / PG


PROJ_SAY = {
    "en": {"same": "The angle {alt}° gives the same range.", "best": "45° gives the longest range."},
    "vi": {"same": "Góc {alt}° cho cùng tầm xa.", "best": "Góc 45° cho tầm xa lớn nhất."},
}


def projectile_readout(lang: str = "en", deg: int = PA) -> str:
    r, h, t = projectile_state(deg)
    say = PROJ_SAY[lang]["best"] if deg == 45 else PROJ_SAY[lang]["same"].format(alt=90 - deg)
    return (
        '<p class="readout" aria-live="polite">'
        f'<span class="ro-eq"><var>θ</var> = <span class="ro-v" data-key="deg" data-digits="0">{deg}</span>°</span> '
        f'<span class="ro-eq"><var>R</var> = <span class="ro-v" data-key="R" data-digits="1">{num(r, 1, lang)}</span>'
        " m</span> "
        f'<span class="ro-eq"><var>H</var> = <span class="ro-v" data-key="H" data-digits="1">{num(h, 1, lang)}</span>'
        " m</span> "
        f'<span class="ro-eq"><var>t</var> = <span class="ro-v" data-key="t" data-digits="2">{num(t, 2, lang)}</span>'
        " s</span> "
        f'<span class="ro-say"{says(PROJ_SAY[lang])}>{say}</span></p>'
    )


# ---------------------------------------------------------------- shelf map

LEVELS = ["elementary", "middle", "high", "undergraduate", "graduate", "research"]
LEVEL_NAMES = {
    "en": ["Elementary", "Middle", "High", "Undergraduate", "Graduate", "Research"],
    "vi": ["Tiểu học", "Trung học cơ sở", "Trung học phổ thông", "Đại học", "Sau đại học", "Nghiên cứu"],
}

# Shelf letter, then the name and the short subject in each language.
SHELVES = [
    (
        "S",
        {
            "en": ("School physics", "From pushes and pulls to relativity and the cosmos"),
            "vi": ("Vật lý phổ thông", "Từ lực đẩy và lực kéo đến thuyết tương đối và vũ trụ"),
        },
    ),
    (
        "F",
        {
            "en": ("Foundations and methods", "Estimation, measurement, mathematical and computational methods"),
            "vi": ("Nền tảng và phương pháp", "Ước lượng, đo lường, phương pháp toán học và tính toán"),
        },
    ),
    (
        "M",
        {
            "en": ("Mechanics and dynamics", "Mechanics, waves, chaos, fluids, continua"),
            "vi": ("Cơ học và động lực học", "Cơ học, sóng, hỗn loạn, chất lưu, môi trường liên tục"),
        },
    ),
    (
        "E",
        {
            "en": ("Electromagnetism, optics and plasma", "Electricity, magnetism, electronics, optics, plasma"),
            "vi": ("Điện từ học, quang học và plasma", "Điện, từ, điện tử, quang học, plasma"),
        },
    ),
    (
        "T",
        {
            "en": ("Thermal and statistical physics", "Thermodynamics, statistical mechanics, complex systems"),
            "vi": ("Vật lý nhiệt và thống kê", "Nhiệt động lực học, cơ học thống kê, hệ phức hợp"),
        },
    ),
    (
        "Q",
        {
            "en": ("Quantum physics and quantum information", "Quantum mechanics, atoms, quantum optics, information"),
            "vi": (
                "Vật lý lượng tử và thông tin lượng tử",
                "Cơ học lượng tử, nguyên tử, quang học lượng tử, thông tin",
            ),
        },
    ),
    (
        "R",
        {
            "en": ("Relativity and gravitation", "Special and general relativity, black holes, waves"),
            "vi": ("Thuyết tương đối và hấp dẫn", "Tương đối hẹp và rộng, lỗ đen, sóng hấp dẫn"),
        },
    ),
    (
        "C",
        {
            "en": ("Condensed matter and materials", "Solids, many-body theory, soft matter, topology"),
            "vi": ("Vật chất ngưng tụ và vật liệu", "Chất rắn, lý thuyết nhiều hạt, vật chất mềm, tô pô"),
        },
    ),
    (
        "H",
        {
            "en": ("Nuclear, particle and field theory", "Nuclei, particles, quantum field theory, strings"),
            "vi": ("Hạt nhân, hạt cơ bản và lý thuyết trường", "Hạt nhân, hạt cơ bản, lý thuyết trường lượng tử, dây"),
        },
    ),
    (
        "A",
        {
            "en": ("Astrophysics and cosmology", "Stars, galaxies, cosmology, planets"),
            "vi": ("Vật lý thiên văn và vũ trụ học", "Sao, thiên hà, vũ trụ học, hành tinh"),
        },
    ),
    (
        "B",
        {
            "en": ("Physics of life, Earth and technology", "Everyday physics, energy, biophysics, climate, medicine"),
            "vi": (
                "Vật lý của sự sống, Trái Đất và công nghệ",
                "Vật lý đời thường, năng lượng, lý sinh, khí hậu, y học",
            ),
        },
    ),
    (
        "X",
        {
            "en": ("Frontiers", "Research programs that join shelves"),
            "vi": ("Biên giới nghiên cứu", "Các hướng nghiên cứu nối nhiều kệ sách"),
        },
    ),
]

# The number of volumes planned for each level and shelf, from the catalogue
# of the roadmap (docs/plan/roadmap/tools/catalogue.py of physics3-handbook, 181 volumes).
COUNTS = {
    "elementary": {"S": 7},
    "middle": {"S": 6},
    "high": {"S": 12},
    "undergraduate": {"F": 8, "M": 6, "E": 4, "T": 2, "Q": 5, "R": 2, "C": 2, "H": 1, "A": 3, "B": 4},
    "graduate": {"F": 8, "M": 5, "E": 5, "T": 4, "Q": 4, "R": 1, "C": 7, "H": 5, "A": 6, "B": 6},
    "research": {"F": 1, "M": 2, "E": 5, "T": 5, "Q": 6, "R": 5, "C": 8, "H": 13, "A": 10, "B": 4, "X": 9},
}

TABLE_TEXT = {
    "en": {
        "caption": "Volumes planned on each shelf at each level: {total} in all.",
        "shelf": "Shelf",
        "volumes": "Volumes",
        "all": "All shelves",
    },
    "vi": {
        "caption": "Số tập theo kế hoạch trên mỗi kệ ở mỗi bậc: tổng cộng {total} tập.",
        "shelf": "Kệ sách",
        "volumes": "Số tập",
        "all": "Tất cả các kệ",
    },
}


def bucket(n: int) -> int:
    for i, top in enumerate((1, 4, 9, 14), start=1):
        if n <= top:
            return i
    return 5


def shelf_map_table(lang: str = "en") -> str:
    t = TABLE_TEXT[lang]
    total = sum(sum(v.values()) for v in COUNTS.values())
    out = [
        '<table class="shelf-map">',
        f'<caption><span class="fig-n">{"Table" if lang == "en" else "Bảng"} 1.</span> '
        f'{t["caption"].format(total=total)}</caption>',
        "<thead><tr>",
        f'<th scope="col" class="corner">{t["shelf"]}</th>',
    ]
    for name in LEVEL_NAMES[lang]:
        out.append(f'<th scope="col" class="lv"><span>{name}</span></th>')
    out.append(f'<th scope="col" class="tot"><span>{t["volumes"]}</span></th>')
    out.append("</tr></thead>")
    out.append("<tbody>")
    for code, names in SHELVES:
        name, subject = names[lang]
        row = sum(COUNTS[lv].get(code, 0) for lv in LEVELS)
        out.append(
            f'<tr><th scope="row"><span class="code">{code}</span> '
            f'<span class="name">{name}</span><span class="subj">{subject}</span></th>'
        )
        for lv in LEVELS:
            n = COUNTS[lv].get(code, 0)
            if n:
                out.append(f'<td><span class="dot d{bucket(n)}">{n}</span></td>')
            else:
                out.append('<td class="nil"><span class="vh">0</span></td>')
        out.append(f'<td class="tot">{row}</td></tr>')
    out.append("</tbody>")
    out.append(f'<tfoot><tr><th scope="row">{t["all"]}</th>')
    for lv in LEVELS:
        out.append(f"<td>{sum(COUNTS[lv].values())}</td>")
    out.append(f'<td class="tot">{total}</td></tr></tfoot>')
    out.append("</table>")
    return "\n".join(out)


# ---------------------------------------------------------------- write


def replace(text: str, name: str, body: str) -> tuple[str, bool]:
    pat = re.compile(rf"(<!-- gen:{name} -->)(.*?)(<!-- /gen:{name} -->)", re.S)
    if not pat.search(text):
        return text, False
    return pat.sub(lambda m: f"{m.group(1)}\n{body}\n{m.group(3)}", text), True


def pages() -> list[Path]:
    """The pages of the shell, without the templates of the builder."""
    return sorted(p for p in SHELL.rglob("*.html") if "layout" not in p.relative_to(SHELL).parts)


def parts() -> dict[str, str]:
    out = {}
    for lang in LANGS:
        sfx = "" if lang == "en" else "-vi"
        out[f"orbit{sfx}"] = orbit_svg(lang)
        out[f"orbit-readout{sfx}"] = orbit_readout(lang)
        out[f"projectile{sfx}"] = projectile_svg(lang)
        out[f"projectile-readout{sfx}"] = projectile_readout(lang)
        out[f"shelf-map{sfx}"] = shelf_map_table(lang)
    return out


def main() -> int:
    found: set[str] = set()
    stale: list[Path] = []
    all_parts = parts()
    for page in pages():
        text = page.read_text()
        new = text
        for name, body in all_parts.items():
            new, hit = replace(new, name, body)
            if hit:
                found.add(name)
        if new != text:
            stale.append(page)
            if "--check" not in sys.argv:
                page.write_text(new)
                print(f"wrote {page.relative_to(ROOT)}")
    lost = [n for n in all_parts if n not in found]
    if lost:
        print(f"no page of {SHELL} has the marker gen:{', gen:'.join(lost)}")
        return 1
    if "--check" in sys.argv:
        if stale:
            print(f"{', '.join(str(p.relative_to(ROOT)) for p in stale)} not current: run phb site gen")
            return 1
        print("the computed parts of shell/ are current")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
