"""The LaTeX and the PDF of a volume.

The Markdown of the volume goes through pandoc with filters/phb.lua to body.tex. Then the fixes for XeTeX: fallback
fonts for the characters that the main fonts lack, braces round bare scripts, break points in long names, and an empty
group at the start of each script. main.tex sets the words, the rust accent and the metadata of the volume and inputs
body.tex, and Tectonic makes the PDF.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import threading
import time
import unicodedata

from . import budget, codestyle
from .book import Book
from .content import Volume
from .cover import cover_png, level_name
from .fonts import Fallback
from .paths import asset
from .util import book_accent, tex

PANDOC_LATEX = ["-f", "markdown-auto_identifiers-raw_tex", "-t", "latex", "--columns=50",
                "--top-level-division=chapter", "--wrap=preserve"]


def pandoc_latex(md: str, log: list[str] | None = None) -> str:
    """The LaTeX of the Markdown of a volume. The warnings of pandoc go to `log`, else to the standard output.

    Pandoc runs on each part of the volume (chapter_parts) at the same time, pandoc_jobs() at a time, and the parts
    join to the same bytes as one run on the whole volume gives. Each part goes to a store (pandoc_part), so a
    build after a change of one chapter runs pandoc on that chapter only."""
    parts = chapter_parts(md)
    if len(parts) > 1:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(min(len(parts), pandoc_jobs())) as pool:
            got = list(pool.map(pandoc_part, parts))
    else:
        got = [pandoc_part(p) for p in parts]
    warnings = "\n".join(w for _, w in got if w)
    if warnings:
        if log is None:
            print(warnings[:2000])
        else:
            log.append(warnings[:2000])
    tex_ = "\n\n".join(t for t, _ in got if t)     # pandoc puts a blank line between two blocks
    return tex_ + "\n"


def pandoc_jobs() -> int:
    """The runs of pandoc at once for the parts of a volume: $PHB_PANDOC_JOBS, else $PHB_JOBS, else the cores."""
    for name in ("PHB_PANDOC_JOBS", "PHB_JOBS"):
        v = os.environ.get(name, "").strip()
        if v.isdigit() and int(v) > 0:
            return int(v)
    return max(1, os.cpu_count() or 1)


# A part starts at a heading of level 1 outside code and outside a div. What pandoc reads across the whole document
# makes the volume one part: a reference link or a note defined apart from its use, an example list (@), and a
# heading that a link names by its text (implicit_header_references).
_FENCE_LINE = re.compile(r"^(`{3,}|~{3,})")
_DIV_LINE = re.compile(r"^(:{3,})\s*(\S?)")
_WHOLE = re.compile(r"^ {0,3}\[[^\]\n]+\]:|\(@[\w-]*\)", re.M)
_HEADING_TEXT = re.compile(r"^#{1,6} +(.*?)(?: +\{[^{}]*\})? *$", re.M)


# a text in brackets that is not a link with a target or a span: `[text]`, `[text][]`, and the label of `[words][text]`
_BRACKETS = re.compile(r"\[([^\[\]\n]+)\](?:\[\])?(?![(\[{])")


def _label(text: str) -> str:
    """A text as pandoc matches a label: without emphasis and code marks, its spaces as one, in any case."""
    return " ".join(re.sub(r"[*_`]", "", text).split()).casefold()


def names_a_heading(md: str) -> bool:
    """True if a link in `md` names a heading by its text only (implicit_header_references of pandoc): `[text]`,
    `[text][]` or `[words][text]`. A link with a target, `[text](#id)`, and a span, `[text]{.c}`, do not."""
    heads = {_label(t) for t in _HEADING_TEXT.findall(md) if t}
    return any(_label(t) in heads for t in _BRACKETS.findall(md))


def chapter_parts(md: str) -> list[str]:
    """The Markdown of a volume cut before each heading of level 1 (a chapter, a file of the front or back matter or
    an appendix) that is outside fenced code and outside a fenced div. The parts join to `md`. A volume with a
    construct that pandoc reads across the document stays one part (_WHOLE)."""
    if _WHOLE.search(md) or names_a_heading(md):
        return [md]
    return cut_parts(md)


def cut_parts(md: str) -> list[str]:
    """The Markdown of a volume cut before each heading of level 1 outside fenced code and outside a fenced div,
    with no check of what pandoc reads across the document. The parts join to `md`."""
    lines = md.splitlines(keepends=True)
    cuts, fence, depth, blank = [], "", 0, True
    for i, ln in enumerate(lines):
        if fence:
            if ln.startswith(fence[0] * len(fence)) and not ln.strip().strip(fence[0]):
                fence = ""
        elif m := _FENCE_LINE.match(ln):
            fence = m.group(1)
        elif m := _DIV_LINE.match(ln):
            depth = depth + 1 if m.group(2) else max(0, depth - 1)
        elif depth == 0 and blank and i and ln.startswith("# "):
            cuts.append(i)
        blank = not ln.strip()
    bounds = [0, *cuts, len(lines)]
    return ["".join(lines[a:b]) for a, b in zip(bounds, bounds[1:], strict=False) if a < b]


def pandoc_store() -> str:
    """The LaTeX of each part, in the store of the HTML of pandoc (reader.pandoc_store()), which all the clones on
    the computer share."""
    from .reader import pandoc_store as html_store
    return os.path.join(html_store(), "latex")


def pandoc_part(md: str) -> tuple[str, str]:
    """The LaTeX of one part, without its last newline, and the warnings of pandoc. The key of the store is the
    Markdown, the command, the filter, the theme of the code and the version of pandoc."""
    from .reader import pandoc_version
    lua = asset("filters", "phb.lua")
    cmd = [*PANDOC_LATEX, "--lua-filter", lua, "--syntax-highlighting=" + codestyle.theme()]
    h = hashlib.sha256(pandoc_version().encode() + b"\0" + "\0".join(PANDOC_LATEX).encode() + b"\0")
    for f in (lua, codestyle.theme()):
        h.update(open(f, "rb").read() + b"\0")
    h.update(md.encode())
    key = h.hexdigest()
    path = os.path.join(pandoc_store(), key[:2], key[2:40])
    try:
        tex_ = open(path + ".tex", encoding="utf-8").read()
        warn = open(path + ".log", encoding="utf-8").read() if os.path.exists(path + ".log") else ""
        os.utime(path + ".tex")          # in use: the prune keeps it
        return tex_, warn
    except OSError:
        pass
    if not md.strip():
        return "", ""
    r = subprocess.run([*nice(), "pandoc", *cmd], input=md, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("pandoc failed:\n" + r.stderr[-4000:])
    tex_, warn = r.stdout.removesuffix("\n"), r.stderr.strip()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        for ext, text in ((".log", warn), (".tex", tex_)):      # the .tex last: it marks the entry as whole
            if text or ext == ".tex":
                tmp = f"{path}{ext}.{os.getpid()}.{threading.get_ident()}"
                with open(tmp, "w", encoding="utf-8") as f:
                    f.write(text)
                os.replace(tmp, path + ext)
    except OSError:
        pass                    # a full disk: the next build runs pandoc again
    return tex_, warn


def nice() -> list[str]:
    """The prefix that runs a tool of the build at a low priority: the books build in parallel beside other work."""
    return ["nice", "-n", "10"] if shutil.which("nice") else []


def copyright_text(book: Book, vol: Volume, version: str, date: str) -> list[str]:
    """The paragraphs of the back of the title page, as plain text. The EPUB uses the same ones."""
    s, se = book.s, book.series
    pre = ", ".join(f"{c} {t}" for c, t in ((c, (book.volume(c).title if book.volume(c) else "")) for c in
                                            vol.prerequisites))
    return [s("book.line", series=se.title, volume=s("book.volume", code=vol.code), title=vol.title,
              edition=s("book.edition", version=version)),
            s("book.copyright", year=date[:4], author=se.author, license=se.license),
            s("book.prerequisites", list=pre) if pre else s("book.no_prerequisites"),
            s("book.built", date=date, version=version)] + translation_notes(book, vol)


def translation_notes(book: Book, vol: Volume) -> list[str]:
    """In a translated volume: a note when a reviewer has not read the translation yet, and in a draft build a note
    on the files that stay English or follow an older English text."""
    t, s = vol.translation, book.s
    if book.lang is None or not t:
        return []
    out = []
    if t.get("draft") or t.get("stale"):
        out.append(s("i18n.unreviewed"))
    if t.get("missing"):
        out.append(s("i18n.incomplete", missing=t["missing"], total=t["total"]))
    if t.get("behind") or t.get("stale"):
        out.append(s("i18n.behind", count=t.get("behind", 0) + t.get("stale", 0)))
    return out


# The settings of main.tex for each language other than English. Vietnamese writes words of one syllable, and a
# syllable is never split at the end of a line: no hyphenation, and more stretch between words instead. Libertinus
# Serif Bold Italic lacks Ơ, ơ, Ư and ư, so the bold italic (bold terms in the italic body of a theorem) is the
# Semibold Italic of Libertinus 7.051, which phb ships in tex/ under the SIL Open Font License.
LANG_TEX = {
    "vi": r"""\setmainfont{LibertinusSerif}[Extension=.otf,UprightFont=*-Regular,ItalicFont=*-Italic,
  BoldFont=*-Bold,BoldItalicFont=*-SemiboldItalic,Scale=1.0,Numbers=Proportional]
\lefthyphenmin=62 \righthyphenmin=62 \emergencystretch=3em
\AtBeginDocument{\lefthyphenmin=62 \righthyphenmin=62 }
""",
}
LANG_FILES = {"vi": ["LibertinusSerif-SemiboldItalic.otf"]}
# the letters of each language that the text fonts have, though the mono font lacks some: not sent to a fallback font,
# so that they keep the bold and the italic of the text around them
VIETNAMESE = "".join(chr(o) for o in [*range(0xC0, 0x1B1), *range(0x1EA0, 0x1EFA)]
                     if unicodedata.category(chr(o)).startswith("L"))
LANG_LETTERS = {"vi": VIETNAMESE}


def main_tex(book: Book, vol: Volume, version: str, date: str, draft: bool = False) -> str:
    """The main file of the book. A draft (phb build --draft) has the same preamble and no cover, title page,
    copyright page or contents."""
    s, se = book.s, book.series
    title, series, author = tex(vol.title), tex(se.title), tex(se.author)
    volume = tex(s("book.volume", code=vol.code))
    edition = tex(s("book.edition", version=version))
    copy = r"\par ".join(tex(p) for p in copyright_text(book, vol, version, date))
    meta = (f"pdftitle={{{series}, {volume}: {title}}},pdfauthor={{{author}}},pdfsubject={{{title}}},"
            f"pdfkeywords={{{series}, {vol.code}, {tex(vol.level)}}},pdflang={{{s.lang}}}")
    front = "" if draft else (
        rf"""\phbcover{{cover.png}}
\phbtitlepage{{{series}}}{{{volume}}}{{{title}}}{{{author}}}{{{edition}\enspace·\enspace {tex(date)}}}
\phbcopyright{{{copy}}}
\tableofcontents
""")
    return rf"""\documentclass[10pt,twoside,openany]{{book}}
\RequirePackage{{xcolor}}
\definecolor{{phbaccent}}{{HTML}}{{{book_accent(vol.code)}}}
\usepackage{{physics3}}
{LANG_TEX.get(vol.lang, "")}\renewcommand\phbcontentsname{{{tex(s("book.contents"))}}}
\renewcommand\phbfigurename{{{tex(s("kind.figure"))}}}
\renewcommand\phbfigmissing{{{tex(s("figure.missing"))}}}
\renewcommand\phbvolumeline{{{volume}\enspace·\enspace {title}}}
\hypersetup{{{meta}}}
\begin{{document}}
\frontmatter
{front}\mainmatter
\input{{body.tex}}
\end{{document}}
"""


_TT = re.compile(r"\\texttt\{((?:[^{}]|\{\})*)\}")


def _breaks(t: str) -> str:
    t = re.sub(r"(\\_|\.|/)(?=.)", r"\1\\allowbreak{}", t)
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", r"\\allowbreak{}", t)   # CamelCase file names


_HREF = re.compile(r"(\\href\{(?:[^{}]|\\[{}])*\})\{((?:[^{}\\]|\\[#_&%])*)\}")


def break_names(tex: str) -> str:
    """Let a long name or path break across lines: after each `_`, `.` and `/`, and inside CamelCase, in inline code
    and in the text of a link. Without this, a Lean name such as Matrix.rank_mul_le_left_of_isUnit runs into the
    margin."""
    tex = _TT.sub(lambda m: r"\texttt{" + _breaks(m[1]) + "}", tex)
    tex = _HREF.sub(lambda m: m[1] + "{" + _breaks(m[2]) + "}", tex)
    # \url and the target of \href print their argument as it is, so a break there would print as text
    return _URL_OR_PATH.sub(lambda m: m[0] if m[1] else _breaks(m[0]), tex)


_PATH = r"(?<![\\{\w/])[A-Z][A-Za-z0-9]*(?:/[A-Z][A-Za-z0-9]*)+(?![\w}])"
_URL_OR_PATH = re.compile(r"(\\(?:url|href)\{(?:[^{}\\]|\\.)*\})|" + _PATH)


_BARE_SCRIPT = re.compile(r"(?<!\\)([_^])(\\(?:math[a-z]+|operatorname\*?|text[a-z]*|boldsymbol)\{[^{}]*\})")


def brace_scripts(tex: str) -> str:
    """Repair math that KaTeX accepts and XeTeX with unicode-math does not: `x_\\mathcal{R}` becomes
    `x_{\\mathcal{R}}`, and `\\not\\leadsto` becomes `\\centernot\\leadsto`."""
    tex = _BARE_SCRIPT.sub(r"\1{\2}", tex)
    # amssymb's \triangle is a macro, not a math character: `Q_\triangle` gives "Missing { inserted"
    tex = re.sub(r"(?<!\\)([_^])(\\triangle)(?![a-zA-Z])", r"\1{\2}", tex)
    # a prime, then a subscript, then a superscript: KaTeX allows it, TeX sees a double superscript
    tex = _PRIME_SUB_SUP.sub(_prime_sub_sup, tex)
    # unicode-math sets \mathrm in the text font, which has no math Greek: `\mathrm{k\Omega}` (a unit) loses its Ω.
    # The Greek letter goes outside, upright from the math font (\symup; \mathup is the text font too).
    tex = _MATHRM_GREEK.sub(lambda m: (r"\mathrm{" + m[1] + "}" if m[1] else "") + r"\symup{" + "\\" + m[2] + "}", tex)
    # unicode-math's \not looks for a negated character; ↝ has none and XeTeX dies ("bad native font flag"),
    # and before a group, as in the negated "|~" \not\mathrel{|\!\sim}, it gives "Missing { inserted"
    tex = re.sub(r"\\not\s*\\mathrel\{([^{}]*)\}", lambda m: r"\centernot{\mathrel{" + m[1] + "}}", tex)
    # the same crash with amssymb's \rhd, \lhd, \unrhd and \unlhd, which are not unicode-math characters
    return re.sub(r"\\not\s*\\(leadsto|rhd|lhd|unrhd|unlhd)(?![a-zA-Z])", r"\\centernot\\\1", tex)


_GREEK = ("alpha beta gamma delta epsilon varepsilon zeta eta theta vartheta iota kappa lambda mu nu xi pi rho sigma "
          "tau upsilon phi varphi chi psi omega Gamma Delta Theta Lambda Xi Pi Sigma Upsilon Phi Psi Omega").split()
_MATHRM_GREEK = re.compile(r"\\mathrm\{([^{}\\]*)\\(" + "|".join(_GREEK) + r")\s*\}")


_PRIME_SUB_SUP = re.compile(r"(\\[a-zA-Z]+|[A-Za-z0-9)\]}])('+)(_(?:\{[^{}]*\}|\\?[A-Za-z0-9]+))(?=\^)")
_BIG_OPS = {r"\sum", r"\prod", r"\coprod", r"\bigcup", r"\bigcap", r"\bigoplus", r"\int", r"\oint"}


def _prime_sub_sup(m: re.Match) -> str:
    base, primes, sub = m.groups()
    if base in _BIG_OPS:   # Σ'' with limits: amsmath's \sideset
        return r"\sideset{}{" + primes + "}" + base + sub
    return base + primes + sub + "{}"


# Control sequences that stand alone after _ or ^, with no argument: the Greek letters and other symbols.
_SCRIPT_SYMBOLS = set(_GREEK) | set(("varpi varsigma varrho varkappa digamma ell hbar imath jmath infty emptyset "
                                     "varnothing times circ cdot bullet star ast natural sharp flat vee wedge perp "
                                     "exists forall pm mp le ge leq geq partial nabla prime dagger ddagger top bot")
                                    .split())
_SCRIPT = re.compile(r"(?<!\\)([_^])\s*(?:\{(?!\{\})|\\([A-Za-z]+)|([^\s{}\\&$%#^_']))")
_MATH_OR_CODE = re.compile(r"(\\begin\{Verbatim\}.*?\\end\{Verbatim\})|(?<!\\)\\\((.*?)\\\)|(?<!\\)\\\[(.*?)\\\]", re.S)


def _guard_script(m: re.Match) -> str:
    op, cmd, ch = m.groups()
    if cmd is not None:
        return op + "{{}\\" + cmd + "}" if cmd in _SCRIPT_SYMBOLS else m[0]
    return op + "{{}" + (ch + "}" if ch is not None else "")


def guard_scripts(tex: str) -> str:
    """Start each subscript and superscript in mathematics with an empty group: `x_i` becomes `x_{{}i}`.

    When a script starts with a character, XeTeX with an OpenType math font makes a glyph node to find the math
    kerning of the script, and does not release it (make_scripts in xetex-math.c). Each script then keeps about seven
    words of main memory to the end of the run. A long volume can have 400000 scripts, and Tectonic, with a fixed main
    memory of 5000000 words, then stops. After an empty group XeTeX makes no glyph node.
    The empty group adds no space in a script, and only the small OpenType kerning of the script is lost."""
    return _MATH_OR_CODE.sub(lambda m: m[0] if m[1] else _SCRIPT.sub(_guard_script, m[0]), tex)


def _math_hats(m: re.Match) -> str:
    s = m.group(0)
    return re.sub(r"([A-Za-z])\u0302", r"\\hat{\1}", s) if "\u0302" in s else s


_AUX = ("main.aux", "main.toc", "main.out")


def _aux_state(outdir: str) -> tuple:
    state = []
    for f in _AUX:
        p = os.path.join(outdir, f)
        state.append(open(p, "rb").read() if os.path.exists(p) else None)
    return tuple(state)


def run_tex(outdir: str, max_passes: int = 5, seed: str = ""):
    """Run XeTeX one pass per tectonic process until the aux, toc and bookmark files are stable.

    Within one process tectonic keeps XeTeX's cache of glyph boxes from pass to pass, keyed by font number.
    Once the contents fill in, later passes load the fonts in another order, and a small font can get the
    boxes of a large one: a line with a 7 pt cross-reference got the height of a 54 pt chapter number.
    A fresh process for every pass has no such cache.

    With `seed` (a folder), the run starts from the aux, toc and bookmark files that the last good build of the
    volume left there, and leaves its own there. A volume with a small change then needs one pass, or two, in place
    of three: the passes still go on until the files are stable, so the result is the same."""
    for f in _AUX:
        p = os.path.join(outdir, f)
        if seed and os.path.exists(os.path.join(seed, f)):
            shutil.copyfile(os.path.join(seed, f), p)
        elif os.path.exists(p):
            os.remove(p)
    passes = 0
    while True:
        before = _aux_state(outdir)
        r = subprocess.run([*nice(), "tectonic", "-X", "compile", "--keep-logs", "--keep-intermediates", "-r", "0",
                            "main.tex"], cwd=outdir, capture_output=True, text=True)
        passes += 1
        if r.returncode or _aux_state(outdir) == before or passes >= max_passes:
            break
    if seed and r.returncode == 0:
        try:            # each file whole: another run may read the seed at the same time
            os.makedirs(seed, exist_ok=True)
            for f in _AUX:
                if os.path.exists(os.path.join(outdir, f)):
                    tmp = os.path.join(seed, f".{f}.{os.getpid()}.{threading.get_ident()}")
                    shutil.copyfile(os.path.join(outdir, f), tmp)
                    os.replace(tmp, os.path.join(seed, f))
        except OSError:
            pass        # the seed is a help: the next build makes all its passes
    toc = os.path.join(outdir, "main.toc")
    toc = open(toc, encoding="utf-8", errors="replace").read() if os.path.exists(toc) else ""
    for f in os.listdir(outdir):   # the intermediates are not part of the build
        if f.startswith("main.") and f not in ("main.tex", "main.pdf", "main.log", "main.epub"):
            os.remove(os.path.join(outdir, f))
    return r, passes, toc


def cover(book: Book, vol: Volume, outdir: str, version: str) -> bytes:
    """Draw cover.png into outdir, and give back the bytes of the same cover with @VERSION@ in place of the version,
    for the key of the book (bookstore.output_key): the edition is the only text of the cover that a release
    changes."""
    import tempfile
    s = book.s
    args = (vol, book.series.title, book.series.author, s("book.volume", code=vol.code))
    cover_png(*args, s("book.edition", version=version), os.path.join(outdir, "cover.png"), level=level_name(s, vol))
    with tempfile.TemporaryDirectory() as tmp:
        p = cover_png(*args, s("book.edition", version="@VERSION@"), os.path.join(tmp, "c.png"),
                      level=level_name(s, vol))
        return open(p, "rb").read()


def prepare(book: Book, vol: Volume, md: str, outdir: str, version: str, date: str,
            log: list[str] | None = None, draft: bool = False) -> tuple[dict, dict]:
    """Write the LaTeX source of a volume into outdir: body.tex (pandoc and the fixes for XeTeX), main.tex, the
    style files and the cover. Give back the info for the report, and the sources for the key of the book
    (bookstore.output_key), with the version and the date left out of main.tex and of the cover. A draft (one
    chapter, phb build --draft) has no cover."""
    os.makedirs(outdir, exist_ok=True)
    t0 = time.time()
    open(os.path.join(outdir, "body.md"), "w").write(md)
    body = pandoc_latex(md, log)
    # a long Lean term in a code block: let fvextra break it at any character
    body = body.replace("\\begin{verbatim}", "\\begin{Verbatim}[breaklines=true,breakanywhere=true,fontsize=\\small]")
    body = body.replace("\\end{verbatim}", "\\end{Verbatim}")
    t1 = time.time()
    fb = Fallback(keep=LANG_LETTERS.get(vol.lang, ""))
    body = fb.apply(body)
    body = brace_scripts(body)
    body = break_names(body)
    # ⧺ (concatenation) is absent from Libertinus Math; in mathematics it is drawn as two overlapping plus signs
    body = re.sub(r"(?<!\}\{)⧺", lambda m: r"\mathbin{+\mkern-10mu+}", body)
    # the outer joins ⟕ ⟖ ⟗ are absent from Libertinus Math; in mathematics they come from STIX Two Math
    body = re.sub(r"(?<!\}\{)([⟕⟖⟗])", lambda m: r"\mathbin{\text{\phbfbC " + m.group(1) + "}}", body)
    # so is the diamond operator ⋄ (\diamond, U+22C4); as a bare subscript (the diamond norm, `\|X\|_\diamond`)
    # the replacement needs braces, or TeX stops with "Missing { inserted"
    body = re.sub(r"(?<!\\)([_^])\s*\\diamond(?![a-zA-Z])", lambda m: m.group(1) + r"{\text{\phbfbC ⋄}}", body)
    body = re.sub(r"\\diamond(?![a-zA-Z])", lambda m: r"\mathbin{\text{\phbfbC ⋄}}", body)
    # a combining circumflex (U+0302) after a letter in mathematics, as in N̂, has no glyph there: it is \hat
    body = re.sub(r"\\\((.*?)\\\)|\\\[(.*?)\\\]", _math_hats, body, flags=re.S)
    body = guard_scripts(body)
    code = codestyle.latex()
    open(os.path.join(outdir, "body.tex"), "w").write(body)
    open(os.path.join(outdir, "main.tex"), "w").write(main_tex(book, vol, version, date, draft))
    shutil.copy(asset("tex", "physics3.sty"), outdir)
    open(os.path.join(outdir, "phbcode.tex"), "w").write(code)
    for f in LANG_FILES.get(vol.lang, []):
        shutil.copy(asset("tex", f), outdir)
    parts = {"tex/body.tex": body, "tex/main.tex": main_tex(book, vol, "@VERSION@", "@DATE@", draft),
             "tex/phbcode.tex": code, "tex/files": ",".join(LANG_FILES.get(vol.lang, [])),
             "cover": b"" if draft else cover(book, vol, outdir, version)}
    info = {"pandoc_s": round(t1 - t0, 1), "missing_glyphs": dict(sorted(fb.missing.items(), key=lambda x: -x[1]))}
    return info, parts


def compile_pdf(book: Book, vol: Volume, outdir: str, seed: str = "", record: bool = True) -> dict:
    """Run tectonic on the source that prepare() wrote: main.pdf, its pages, and the page counts for the budget
    check (not with `record=False`: a draft has one chapter)."""
    info: dict = {}
    t2 = time.time()
    r, passes, toc = run_tex(outdir, seed=seed)
    info["tectonic_s"] = round(time.time() - t2, 1)
    info["passes"] = passes
    info["ok"] = r.returncode == 0
    if r.returncode:
        info["error"] = (r.stdout + r.stderr)[-6000:]
    pdfp = os.path.join(outdir, "main.pdf")
    if os.path.exists(pdfp):
        info["pdf"] = pdfp
        if n := pdf_pages(pdfp):
            info["pages"] = n
        if record and r.returncode == 0 and info.get("pages") and vol.lang == "en":
            budget.record(book.root, vol, toc, info["pages"])   # for the budget check (B001, B002)
    return info


def build(book: Book, vol: Volume, md: str, outdir: str, version: str, date: str, pdf: bool = True,
          seed: str = "") -> dict:
    """prepare() and, with `pdf`, compile(): the LaTeX source and the PDF of a volume in outdir."""
    info, _ = prepare(book, vol, md, outdir, version, date)
    if pdf:
        info.update(compile_pdf(book, vol, outdir, seed))
    return info


def pdf_pages(path: str) -> int:
    """The number of pages of a PDF: from `pdfinfo` of poppler, else from the page objects in the file, else 0."""
    try:
        out = subprocess.run(["pdfinfo", path], capture_output=True, text=True, timeout=60).stdout
        for line in out.splitlines():
            if line.startswith("Pages:"):
                return int(line.split()[-1])
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    try:
        data = open(path, "rb").read()
    except OSError:
        return 0
    return len(re.findall(rb"/Type\s*/Page(?![a-zA-Z])", data))
