"""The EPUB of a volume: the Markdown of the volume, then pandoc, then EPUB 3 with MathML. Each chapter is a file
of its own. The filter puts the number of a heading in front of its text."""

from __future__ import annotations

import html
import json
import os
import re
import subprocess
import time
import zipfile

from . import codestyle
from .book import Book
from .content import Volume
from .latex import copyright_text, nice
from .paths import ASSETS, asset
from .util import book_accent


def volume_css(vol: Volume, outdir: str) -> str:
    """web/book.css with the blue of the template replaced by the accent of the books (the rust red), and its
    darker, lighter and tinted forms."""
    hue = book_accent(vol.code)
    rgb = [int(hue[i:i + 2], 16) for i in (0, 2, 4)]

    def mix(white: float) -> str:
        return "".join(f"{int(c + (255 - c) * white):02X}" for c in rgb)
    dark = "".join(f"{int(c * 0.75):02X}" for c in rgb)
    css = open(asset("web", "book.css"), encoding="utf-8").read()
    for blue, ours in (("#2B59C3", hue), ("#20448f", dark), ("#F1F4FB", mix(0.94)), ("#A9B9E3", mix(0.6)),
                       ("#BFCBEA", mix(0.7)), ("#F7F9FD", mix(0.97)), ("#6F8FD8", mix(0.3)), ("#A6B8EE", mix(0.6)),
                       ("#F2F5FD", mix(0.96)), ("#1A3FAF", dark)):
        css = css.replace(blue, f"#{ours}")
    css += "\n/* the colours of the code, from phb/codestyle.py */\n" + codestyle.token_css()
    path = os.path.join(outdir, "epub.css")
    open(path, "w", encoding="utf-8").write(css)
    return path


def _q(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"')


def metadata(book: Book, vol: Volume, version: str, date: str) -> str:
    se, s = book.series, book.s
    return f"""---
title:
- type: main
  text: "{_q(vol.title)}"
- type: subtitle
  text: "{_q(se.title)}, {_q(s("book.volume", code=vol.code))}"
creator:
- role: author
  text: "{_q(se.author)}"
publisher: "{_q(se.title)}"
date: "{date}"
lang: {s.lang}
toc-title: "{_q(s("book.contents"))}"
identifier:
- scheme: URI
  text: "urn:physics3:{vol.code}-{vol.slug}:{version}"
rights: "{_q(se.license)}"
subject: "{_q(se.title)}; {vol.code}; {_q(vol.level)}"
...
"""


def copyright_md(book: Book, vol: Volume, version: str, date: str) -> str:
    paras = copyright_text(book, vol, version, date)
    return f"# {book.s('book.about')} {{.unnumbered .unlisted}}\n\n" + "\n\n".join(paras) + "\n"


# TeX that pandoc's MathML writer (texmath) cannot read and prints as source. XeTeX reads all of it; the EPUB
# gets equivalent forms: `{n \atop k}`, `\xRightarrow{a}`, `\textsc{update}` (a procedure name; MathML has no small
# capitals, so capitals), `{\rm best}`, `\cfrac`, `\tbinom` and `\bmod`.
_MATH = re.compile(r"\$\$.*?\$\$|(?<![\\$])\$[^$\n]+\$", re.S)
_MATHML = [
    (re.compile(r"(?<!\\)\{\s*([^{}$]*?)\s*\\atop\s*([^{}$]*?)\s*(?<!\\)\}"),
     lambda m: "{\\begin{matrix}" + m[1] + "\\\\" + m[2] + "\\end{matrix}}"),
    (re.compile(r"(\\left(?:\\[A-Za-z]+|\\.|.))\s*([^{}$]*?)\s*\\atop\s*([^{}$]*?)\s*(\\right(?:\\[A-Za-z]+|\\.|.))"),
     lambda m: m[1] + " \\begin{matrix}" + m[2] + "\\\\" + m[3] + "\\end{matrix} " + m[4]),
    (re.compile(r"\\texttt\{([^{}$]*)\}"), lambda m: "\\texttt{" + m[1].replace("\\dots", "...") + "}"),
    (re.compile(r"\\dbinom(?![A-Za-z])"), lambda m: "\\binom"),
    (re.compile(r"\\xRightarrow\{([^{}$]*)\}"), lambda m: "\\overset{" + m[1] + "}{\\Rightarrow}"),
    (re.compile(r"\\textsc\{([^{}$]*)\}"), lambda m: "\\text{" + m[1].upper() + "}"),
    (re.compile(r"\{\\rm\s+([^{}$]*)\}"), lambda m: "\\mathrm{" + m[1] + "}"),
    (re.compile(r"\\cfrac(?![A-Za-z])"), lambda m: "\\dfrac"),
    # texmath has no \varprojlim and \varinjlim: the limit with an arrow under it
    (re.compile(r"\\varprojlim(?![A-Za-z])"), lambda m: "\\underset{\\longleftarrow}{\\lim}"),
    (re.compile(r"\\varinjlim(?![A-Za-z])"), lambda m: "\\underset{\\longrightarrow}{\\lim}"),
    (re.compile(r"\\tbinom(?![A-Za-z])"), lambda m: "\\binom"),
    (re.compile(r"\\bmod(?![A-Za-z])"), lambda m: "\\mathbin{\\mathrm{mod}}"),
    # texmath cannot read \not before a group, as in a negated "|~"
    (re.compile(r"\\not\s*\\mathrel\{\|\\!\\sim\}"), lambda m: "\\mathrel{|\\!\\nsim}"),
    # texmath has \big but not the relation sizes \bigm, \Bigm, \biggm, \Biggm (as in P(A \bigm| B))
    (re.compile(r"\\(big|Big|bigg|Bigg)m(?![A-Za-z])\s*(\\\||\\[A-Za-z]+|.)"),
     lambda m: "\\mathrel{\\" + m[1] + m[2] + "}"),
    # the comma of 4{,}7 is a separator for texmath, as in f(1, 2), and readers put a space after it: "4, 7"
    (re.compile(r"(?<=\d)\{,\}(?=\d)"), lambda m: "\\mathord{,}"),
]


def mathml_safe(md: str) -> str:
    def span(m: re.Match) -> str:
        t = m.group(0)
        for rx, f in _MATHML:
            t = rx.sub(f, t)
        return t
    return _MATH.sub(span, md)


_HEADING = re.compile(r"^(#{1,6} .*?)(?:\s*(?<!\])\{([^{}]*)\})?\s*$")
_FENCE = re.compile(r"^\s*(`{3,}|~{3,})")


def heading_ids(md: str) -> str:
    """Give every heading without an identifier one of its own (`h-1`, `h-2` and so on). Pandoc's EPUB writer would
    otherwise make one from the text, and a heading "Rank" could take the identifier `rank` of another block, and
    its links."""
    out, fence, n = [], None, 0
    for ln in md.split("\n"):
        f = _FENCE.match(ln)
        if f:
            if fence is None:
                fence = f.group(1)[0]
            elif f.group(1)[0] == fence:
                fence = None
        elif fence is None and ln.startswith("#") and (m := _HEADING.match(ln)):
            attrs = m.group(2) or ""
            if not re.search(r"(^|\s)#", attrs):
                n += 1
                ln = f"{m.group(1)} {{#h-{n}{' ' + attrs if attrs else ''}}}"
        out.append(ln)
    return "\n".join(out)


def source(book: Book, vol: Volume, body: str, version: str, date: str) -> str:
    """The Markdown that pandoc makes the EPUB from: the metadata, the page of the copyright and the volume (`body`,
    the Markdown of the volume through mathml_safe() and heading_ids())."""
    return metadata(book, vol, version, date) + "\n" + copyright_md(book, vol, version, date) + "\n\n" + body


def prepare(book: Book, vol: Volume, md: str, outdir: str, version: str, date: str,
            cover: bytes | None = None) -> dict:
    """Write the source of the EPUB into outdir: epub.md, epub.css and cover.png (drawn here unless `cover`, the
    bytes of the cover with @VERSION@ from latex.cover(), says that the build drew it already). Give back the
    sources for the key of the book (bookstore.output_key), without the version and the date."""
    from .latex import cover as draw_cover
    os.makedirs(outdir, exist_ok=True)
    body = heading_ids(mathml_safe(md))
    open(os.path.join(outdir, "epub.md"), "w", encoding="utf-8").write(source(book, vol, body, version, date))
    if cover is None or not os.path.exists(os.path.join(outdir, "cover.png")):
        cover = draw_cover(book, vol, outdir, version)
    css = volume_css(vol, outdir)
    return {"epub/epub.md": source(book, vol, body, "@VERSION@", "@DATE@"), "epub/epub.css": open(css, "rb").read(),
            "epub/theme": json.dumps(codestyle.theme_dict(), indent=1), "cover": cover,
            "epub/landmarks": book.s("book.contents") + "\0" + book.s("book.cover")}


def compile_epub(book: Book, vol: Volume, outdir: str) -> dict:
    """Run pandoc on the source that prepare() wrote: main.epub, with the fixes of fix_epub(). The build runs it at
    the same time as tectonic in the same folder. Tectonic removes the files main.* that it does not keep
    (latex.run_tex), so pandoc and fix_epub() write to epub.part and its temporary file, and main.epub comes last,
    whole."""
    t = time.time()
    src, cover = os.path.join(outdir, "epub.md"), os.path.join(outdir, "cover.png")
    out, final = os.path.join(outdir, "epub.part"), os.path.join(outdir, "main.epub")
    for f in (out, final):
        if os.path.exists(f):
            os.remove(f)
    cmd = [*nice(), "pandoc", src, "-f", "markdown-auto_identifiers-raw_tex", "-t", "epub3", "-o", out,
           "--lua-filter", asset("filters", "phb.lua"),
           "--math-method=mathml", "--toc", "--toc-depth=3", "--split-level=1",
           "--css", os.path.join(outdir, "epub.css"),
           "--epub-cover-image", cover, "--resource-path", outdir + ":" + ASSETS,
           "--syntax-highlighting=" + codestyle.theme()]
    r = subprocess.run(cmd, capture_output=True, text=True)
    info = {"epub_s": round(time.time() - t, 1), "epub_ok": r.returncode == 0}
    if r.returncode:
        info["error"] = r.stderr[-4000:]
    elif r.stderr.strip():
        info["epub_warnings"] = r.stderr.count("[WARNING]")
        open(os.path.join(outdir, "epub.log"), "w").write(r.stderr)
    if os.path.exists(out):
        fix_epub(out, {"toc": book.s("book.contents"), "cover": book.s("book.cover")})
        os.replace(out, final)
        info["epub"] = final
        info["epub_mb"] = round(os.path.getsize(final) / 1e6, 1)
    return info


def build(book: Book, vol: Volume, md: str, outdir: str, version: str, date: str) -> dict:
    """prepare() and compile_epub(): the EPUB of a volume in outdir."""
    t = time.time()
    prepare(book, vol, md, outdir, version, date)
    info = compile_epub(book, vol, outdir)
    info["epub_s"] = round(time.time() - t, 1)
    return info


# `log n` in MathML is <mi>log</mi><mo>&#8289;</mo>; WebKit and Blink, which most reading systems use, put no
# space around it, so `n log n` prints as `nlogn`. A thin space on both sides, as TeX gives.
_FN = re.compile(r'(<mrow>)?(<mi mathvariant="normal">[A-Za-z]{2,}\*?</mi><mo>&#8289;</mo>)(</mrow>)?')
_SP = '<mspace width="0.1667em"></mspace>'


# The landmarks of nav.xhtml, the list of the cover and the contents for the reading system, take their names from
# pandoc in its own words; the fixed words of the book are in strings.yaml.
_LANDMARK = re.compile(r'(<a href="[^"]*" epub:type="(toc|cover)">)[^<]*(</a>)')


# Pandoc writes a stretchy token that is not an operator, as the slash of `\big/`, as <mi minsize=.. stretchy=..>;
# MathML 3 allows these attributes only on <mo>, and epubcheck refuses them on <mi> (RSC-005).
_STRETCHY = re.compile(r'<(mi|mn|mtext)((?:\s+(?:minsize|maxsize|stretchy)="[^"]*")+)>([^<]*)</\1>')
# The item of nav.xhtml in content.opf, whose properties must name "mathml" when a heading of the contents has
# mathematics (OPF-014).
_NAV_ITEM = re.compile(r'(<item\b[^>]*\bhref="nav\.xhtml"[^>]*\bproperties=")([^"]*)(")')


def fix_epub(path: str, landmarks: dict[str, str]) -> None:
    """Put a thin space around the functions of the MathML, make each stretchy token an <mo>, put the words of the
    book on the landmarks, and declare the MathML of nav.xhtml in content.opf."""
    tmp = path + ".tmp"
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w") as zout:
        nav_math = any(n.endswith("nav.xhtml") and b"<math" in zin.read(n) for n in zin.namelist())
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename.endswith(".xhtml"):
                text = _FN.sub(lambda m: (m.group(1) or "") + _SP + m.group(2) + _SP + (m.group(3) or ""),
                               data.decode())
                text = _STRETCHY.sub(r"<mo\2>\3</mo>", text)
                if item.filename.endswith("nav.xhtml"):
                    text = _LANDMARK.sub(lambda m: m.group(1) + html.escape(landmarks[m.group(2)]) + m.group(3), text)
                data = text.encode()
            elif item.filename.endswith(".opf") and nav_math:
                data = _NAV_ITEM.sub(lambda m: m.group(1) + (m.group(2) if "mathml" in m.group(2).split()
                                                             else m.group(2) + " mathml") + m.group(3),
                                     data.decode()).encode()
            # mimetype first and stored, as EPUB requires
            zout.writestr(item, data, compress_type=zipfile.ZIP_STORED if item.filename == "mimetype"
                          else zipfile.ZIP_DEFLATED)
    os.replace(tmp, path)
