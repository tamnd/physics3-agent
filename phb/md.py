"""The conversion of the Markdown of the content format into the Markdown that pandoc reads.

The writer uses the forms of the content format: fenced divs with a kind, a label, a name and attributes,

    ::: theorem thm:rank-nullity (Rank and nullity)
    ::: exercise exr:rank-of-product {level=2}
    ::: figure fig:planes-meet {fig=a1-planes-meet width=0.8}
    ::: note {for=parents}

display math with a label `$$ ... $$ {#eq:system}`, table captions with a label `: caption {#tbl:stages}`, references
`@thm:rank-nullity` and `@thm:rank-nullity[(b)]`, and citations `[@axler2024, Chapter 3]`. The converter gives each
block its number and its head, each label an anchor, each reference its text and link, and each citation its short
form. It writes pandoc Markdown with the classes and attributes that filters/phb.lua turns into the commands of
tex/physics3.sty, or into HTML for the EPUB.

The book is read twice (book.py). The first pass collects the labels of all volumes, the exercises that have a
solution or a hint, and the checks that have an answer. The second pass writes the text and reports the faults.
"""

from __future__ import annotations

import os
import re
from collections import Counter
from dataclasses import dataclass, field

from . import blocks, index
from .diag import Diags
from .refs import CITE, Refs


@dataclass(frozen=True)
class Kind:
    prefix: str        # the prefix of its label; for answer, solution and hint the prefix of the label it names
    counter: str       # "stmt" (one counter for statements, examples, remarks and algorithms), "exercise",
                       # "figure", or "" for a block without a number
    env: str = ""      # the LaTeX environment
    refers: bool = False   # the label names another block
    formal: bool = False   # a formal statement: a tie to Lean is expected


KINDS = {
    "definition": Kind("def", "stmt", "phbdefn", formal=True),
    "theorem": Kind("thm", "stmt", "phbthm", formal=True),
    "proposition": Kind("prop", "stmt", "phbthm", formal=True),
    "lemma": Kind("lem", "stmt", "phbthm", formal=True),
    "corollary": Kind("cor", "stmt", "phbthm", formal=True),
    "example": Kind("ex", "stmt", "phbrem"),
    "remark": Kind("rem", "stmt", "phbrem"),
    "algorithm": Kind("alg", "stmt", "phbalgo"),
    # the physics blocks (blocks.py): laws, models and derivations may have a tie to Lean
    "law": Kind("law", "stmt", "phblaw", formal=True),
    "model": Kind("mod", "stmt", "phbdefn", formal=True),
    "derivation": Kind("der", "stmt", "phbrem", formal=True),
    "estimate": Kind("est", "stmt", "phbrem"),
    "experiment": Kind("xp", "stmt", "phbrem"),
    "lab": Kind("lab", "stmt", "phblab"),
    "simulation": Kind("sim", "stmt", "phbsim"),
    "misconception": Kind("mis", "", "phbmisconception"),
    "safety": Kind("", "", "phbsafety"),
    "state": Kind("state", "", "phbstate"),
    "exercise": Kind("exr", "exercise", "phbexercise"),
    "figure": Kind("fig", "figure"),
    "pitfall": Kind("pit", "", "phbpitfall"),
    "check": Kind("chk", "", "phbcheck"),
    "proof": Kind("", "", "phbproof"),
    "note": Kind("", "", "phbnote"),
    "informal": Kind("", "", "phbinformal"),
    "answer": Kind("chk", "", refers=True),
    "solution": Kind("exr", "", refers=True),
    "hint": Kind("exr", "", refers=True),
    "lean": Kind("", "", "phbleanbox", refers=True),
    "quantities": Kind("", ""),     # the table of quantities.yaml in a file of 99-back/, which the build fills
}
# the kind of each label prefix, for the text of a reference
PREFIXES = {k.prefix: name for name, k in KINDS.items() if k.prefix and not k.refers}
PREFIXES |= {"sec": "section", "eq": "equation", "tbl": "table"}
# the names of people, for the text of an open reference: a label is lower case ("bolzano-weierstrass"), and its text
# prints "Bolzano-Weierstrass". The converter adds the words with a capital in the terms of the concepts registry.
NAMES = {w.lower(): w for w in """
    Abel Archimedes Archimedean Banach Bayes Bernoulli Bessel Bolzano Boole Borel Cantor Cardano Cartesian Cauchy
    Cayley Chebyshev Cholesky Cramer Darboux Dedekind Descartes Dirichlet Eratosthenes Euclid Euclidean Euler
    Fermat Fibonacci Fourier Frobenius Fubini Galois Gauss Gaussian Gershgorin Givens Gram Hadamard Hamilton Heine
    Hermite Hermitian Heron Hilbert Householder Jacobi Jacobian Jensen Kepler Kronecker Lagrange Laplace Laurent
    Lebesgue Legendre Leibniz Lipschitz Liouville Maclaurin Markov Minkowski Moivre Napier Newton Pascal Peano
    Perron Pythagoras Pythagorean Rayleigh Riemann Rolle Schmidt Schur Schwarz Stieltjes Stirling Stokes Sylvester
    Taylor Thales Thomae Vandermonde Venn Vieta Wallis Weierstrass Wronski Zeno Zermelo Zorn
""".split()} | {"bezout": "Bézout", "cesaro": "Cesàro", "lhopital": "L'Hôpital", "mobius": "Möbius",
                "poincare": "Poincaré", "godel": "Gödel", "holder": "Hölder"}
PARTICLES = frozenset(("de", "van", "von", "der", "la", "le", "da", "di", "du"))
NOTES = ("parents", "teachers", "history")
# the prefixes that a ::: lean box can name
TIED = ("def", "thm", "prop", "lem", "cor", "alg", "exr", "law", "mod", "der")
OUT_OF_TEXT = ("answer", "solution", "hint")                 # blocks of solutions.md, printed elsewhere
# the kinds of a problem (::: exercise ... {level=1 kind=data}), docs/content-format.md of the handbook, section 5
PROBLEM_KINDS = ("estimation", "derivation", "computation", "data", "context")
LEVELS = (1, 2, 3)
# E005 for a problem with no answer: a warning while the writers add the answers, a fault from phb v0.2.0 on
ANSWER_IS_FAULT = False
# K006 for interactive= with a name that is not in the registry yet: a warning while the moving figures of M1 are
# written (the page shows the still picture), a fault when M1 is released (phb v0.5.0)
PLANNED_MOVING_IS_FAULT = False
CAPTURED = OUT_OF_TEXT + ("algorithm", "quantities")         # blocks whose body the converter reads as a whole

LABEL = r"[a-z]+:[a-z0-9]+(?:-[a-z0-9]+)*"
_FENCE = re.compile(r"^(`{3,}|~{3,})")
_OPEN = re.compile(r"^(:{3,})\s*(\S.*?)\s*$")
_CLOSE = re.compile(r"^:{3,}\s*$")
_SPEC = re.compile(r"^([a-z]+)(?:\s+(" + LABEL + r"))?(?:\s+\(((?:[^()]|\([^()]*\))*)\))?"
                   r"(?:\s*\{([^{}]*)\}|\s+([a-z]+=[^\s{}]+(?:\s+[a-z]+=[^\s{}]+)*))?$")
_ATTR = re.compile(r'([a-z_]+)=(?:"([^"]*)"|([^\s"]+))')
_HEAD = re.compile(r"^(#{1,6})\s+(.*?)\s*(?:\{([^{}]*)\})?\s*$")
_EQ = re.compile(r"^(.*?)\$\$\s*\{#(" + LABEL + r")\}\s*$")
_CAPTION = re.compile(r"^(\s*(?:[Tt]able)?:)(?!:)\s*")     # the start of a table caption, as pandoc reads it
_CAPTION_LABEL = re.compile(r"^(.*?)\s*\{#(" + LABEL + r")\}\s*$")
_XREF = re.compile(r"(?<![\w@\\/`])@(" + LABEL + r")(\[[^\]\n]*\])?")
_MATH = re.compile(r"\$\$.*?\$\$|(?<![\\$])\$[^$\n]+\$", re.S)
_CODE = re.compile(r"`[^`\n]*`")
_ALG_LINE = re.compile(r"^\s*(\d+)\.\s+((?:\|\s*)*)(.*?)\s*$")
_RAW_HTML = re.compile(r"</?[A-Za-z][A-Za-z0-9-]*(?:\s[^<>]*)?/?>")
_SECTION_FILE = re.compile(r"^[0-9]{2}-([a-z0-9]+(?:-[a-z0-9]+)*)\.md$")
_CONCEPT = re.compile(r"\[\[([a-z0-9]+(?:-[a-z0-9]+)*)(>)?(?:\|([^\[\]|\n]+))?\]\]")
_COMMENT = re.compile(r"^\s*<!--.*-->\s*$")
_INFO = re.compile(r"^(`{3,}|~{3,})\s*([A-Za-z0-9_+#-]+)\s+(\S.*?)\s*$")   # ```go file=... region=...
_REGION = re.compile(r"^\s*//\s*region\s+(\S+)\s*$")
_ENDREGION = re.compile(r"^\s*//\s*endregion\b")


def label_id(label: str) -> str:
    """The anchor of a label: thm:rank-nullity gives thm-rank-nullity. The prefix has no hyphen and the slug no colon,
    so two labels never give one anchor."""
    return label.replace(":", "-")


def attrs(s: str) -> dict[str, str]:
    return {m[1]: m[2] if m[2] is not None else m[3] for m in _ATTR.finditer(s or "")}


@dataclass
class Label:
    volume: str      # the code of the volume: A1
    kind: str        # theorem, section, equation, ...
    number: str      # 4.2, or "" for a block without a number
    anchor: str
    path: str        # where it is defined
    line: int
    section: str = ""   # the number of the section where it is defined
    title: str = ""     # the title, for a section without a number


@dataclass
class State:
    """What the first pass gives the second: the labels of the whole book, the exercises with a solution or a hint,
    and the checks with an answer."""
    labels: dict[str, Label] = field(default_factory=dict)
    solved: dict[str, set[str]] = field(default_factory=dict)    # exr label: {"solution", "hint"}
    answered: set[str] = field(default_factory=set)              # chk labels
    lean: dict[str, dict] = field(default_factory=dict)          # label: entry of lean/book.json
    link_sections: dict[str, list[str]] = field(default_factory=dict)   # sec label of a Link section: its volumes


@dataclass
class Block:
    """A solution, a hint or an answer, converted, with the block it belongs to."""
    kind: str          # solution, hint or answer
    number: str        # the number of the exercise, or of the section of the check
    target: str        # the anchor of the exercise or of the check
    anchor: str        # the anchor of the block
    stars: str         # the level of the exercise as stars
    chapter: str       # the number of the chapter
    text: str          # the converted Markdown


@dataclass
class Exercise:
    label: str
    number: str
    level: int
    source: str
    lean: bool
    compute: bool
    path: str
    line: int
    text: str = ""     # the body, for the checks
    kind: str = ""     # estimation, derivation, computation, data or context
    sim: str = ""      # the simulation that the problem uses, sims/<code>/<sim>/


@dataclass
class Formal:
    """A definition, theorem, proposition, lemma or corollary, where the text has it."""
    kind: str
    label: str
    lean: str | None   # the attribute lean=, as lean="none: <reason>", or None
    path: str
    line: int


@dataclass
class _Open:
    """A fenced div that is open while the converter reads its body."""
    kind: str
    label: str = ""
    anchor: str = ""
    head: str = ""        # the head that waits for the first paragraph of the body
    close: str = ":::"
    body: list[str] = field(default_factory=list)   # the source lines, for blocks that the converter takes out
    start: int = 0
    out_at: int = 0       # where the output of the block starts
    attrs: dict = field(default_factory=dict)
    depth: int = 0        # the blocks open inside a captured block
    block: blocks.Block | None = None   # the record of a physics block, for the checks of blocks.py


@dataclass
class _Listing:
    """A Go listing that copies a region of a file of examples/, while the converter reads its code."""
    file: str
    region: str
    start: int
    lines: list[str] = field(default_factory=list)


def _code_lines(lines: list[str]) -> list[str]:
    """Code as the text and the file are compared: tabs as four spaces, no trailing space, no blank line at either
    end, and the common indent removed."""
    out = [ln.expandtabs(4).rstrip() for ln in lines]
    while out and not out[0]:
        out.pop(0)
    while out and not out[-1]:
        out.pop()
    ind = min((len(ln) - len(ln.lstrip()) for ln in out if ln), default=0)
    return [ln[ind:] for ln in out]


def region(text: str, name: str) -> tuple[list[str], int] | None:
    """The lines of a file of examples/ between `// region <name>` and the next `// endregion`, with the number of
    the line of the marker; None when the file has no such region."""
    lines = text.split("\n")
    for k, ln in enumerate(lines):
        m = _REGION.match(ln)
        if m and m.group(1) == name:
            body = []
            for x in lines[k + 1:]:
                if _ENDREGION.match(x):
                    return body, k + 1
                body.append(x)
            return None
    return None


_ATTR_BRACES = re.compile(r"\{\s*(?:[.#][^\s{}]|[A-Za-z][\w-]*=)[^{}\n]*\}")   # {.idx sub="..."}, {#sec:x}, {fig=...}
_CURLY = re.compile("[“”‘’]")


def curly(ln: str) -> int | None:
    """The index of the first curly quote (“ ” ‘ ’) of a line that is in the braces of pandoc
    attributes and not inside a value in straight quotes, or None. Pandoc does not read {.idx sub=“x y”}, so
    the page prints the mark as text. Code and inline math are left alone; a curly apostrophe in a value in straight
    quotes, as title="Euclid’s lemma", is right."""
    blank = lambda m: " " * len(m.group(0))  # noqa: E731
    ln = _MATH.sub(blank, _CODE.sub(blank, ln))
    for m in _ATTR_BRACES.finditer(ln):
        k = _CURLY.search(re.sub(r'"[^"]*"', blank, m.group(0)))
        if k:
            return m.start() + k.start()
    return None


_BAR = re.compile(r"(?<!\\)\|")


def table_bars(ln: str) -> list[tuple[int, str]]:
    """(index of the $, TeX) of each piece of inline math of a line with a bare bar | in it (not \\|), outside code."""
    masked = _CODE.sub(lambda m: " " * len(m.group(0)), ln)
    return [(m.start(), m.group(0)[1:-1]) for m in _MATH.finditer(masked)
            if not m.group(0).startswith("$$") and _BAR.search(m.group(0))]


def unbar(tex: str) -> str:
    """The TeX with its bare bars written as commands: in pairs \\lvert ... \\rvert, one bar alone \\mid."""
    bars = list(_BAR.finditer(tex))
    names = ["mid"] * len(bars) if len(bars) % 2 else ["rvert" if n % 2 else "lvert" for n in range(len(bars))]
    out, last = [], 0
    for name, b in zip(names, bars, strict=True):
        letter = tex[b.end():b.end() + 1].isalpha()     # \\lvert z, but \\rvert^2
        out += [tex[last:b.start()], "\\" + name + (" " if letter else "")]
        last = b.end()
    return "".join(out) + tex[last:]


def dollars(ln: str) -> int | None:
    """The index of the first dollar sign of a line that pandoc does not read as the start or the end of inline
    mathematics, or None. Pandoc's rule: an opening $ has no space after it, and math ends at the next $ that has no
    space before it and no digit after it. A $ escaped with a backslash, display math $$ ... $$ and code are left
    alone. Math that runs on to the next line is not checked (the line ends inside it)."""
    ln = _CODE.sub(lambda m: " " * len(m.group(0)), ln)
    i, n = 0, len(ln)
    while i < n:
        c = ln[i]
        if c == "\\":
            i += 2
            continue
        if c != "$":
            i += 1
            continue
        if ln.startswith("$$", i):
            j = ln.find("$$", i + 2)
            if j < 0:
                return None
            i = j + 2
            continue
        if i + 1 >= n or ln[i + 1].isspace():
            return i
        j = i + 1
        while j < n:
            if ln[j] == "\\":
                j += 2
                continue
            if ln[j].isspace():
                k = j
                while k < n and ln[k].isspace():
                    k += 1
                if k < n and ln[k] == "$":
                    return i
                j = k
                continue
            if ln[j] == "$":
                break
            j += 1
        if j >= n:
            return None
        if j + 1 < n and ln[j + 1].isdigit():
            return i
        i = j + 1
    return None


def _flip(fence: str | None, ln: str) -> str | None:
    f = _FENCE.match(ln)
    if not f:
        return fence
    return None if fence and f.group(1).startswith(fence) else (fence or f.group(1))


# ------------------------------------------------------------------ characters that KaTeX does not take (S012)
# The characters past ASCII that KaTeX takes in math mode with the strict settings of site/tex.mjs (a Vietnamese
# letter is let through, every other strict fault is an error), as ranges of code points in hex, for the KaTeX of
# site/package-lock.json. A test checks the version against the lock file and, with node and KaTeX at hand
# (PHB_NODE_DIR), makes the list again.
KATEX_VERSION = "0.19.1"
KATEX_MATH_RANGES = """
a3 a5 a7 a9 ac b0-b3 b6-b7 b9 d7 f0 f7 131 237 2b0 2b2-2b3 2b7-2b8 2e1-2e3 391-3a1 3a3-3a9 3b1-3c9 3d1 3d5-3d6
3dd 3f1 3f5 1d2c 1d2e 1d30-1d31 1d33-1d3a 1d3c 1d3e-1d43 1d47-1d49 1d4d 1d4f-1d50 1d52 1d56-1d58 1d5b 1d5d-1d6a
1d9c 1da0 1dbb 1dbf 1ea0-1ea3 1ea8-1ea9 1eac-1ead 1eb2-1eb3 1eb6-1ebb 1ec2-1ec3 1ec6-1ecf 1ed4-1ed5 1ed8-1ef1
1ef4-1ef7 2026 203c 2070-2071 2074-208e 2090-2093 2095-209c 2102 210b-2113 2115 2118-211d 2124 2128 212c-212d
2130-2133 2135-2138 2141 2190-219b 219e 21a0 21a2-21a4 21a6 21a9-21ae 21b0-21b1 21b6-21b7 21ba-21c4 21c6-21d5
21da-21db 21dd 21e0 21e2 2200-2203 2207-2209 220b-220c 220f-2214 2216-2219 221d-221e 2220-2224 2226-2230
2234-2235 2237 2239 223c-223d 2240-2243 2245-2246 2248 224a 224d-2261 2264-226c 226e-2273 2276-2277 227a-2283
2286-228b 228e-229b 229d-22a3 22a8-22aa 22ac-22af 22b8 22ba-22bc 22c0-22c3 22c5 22c7-22d4 22d8-22db 22de-22e1
22e6-22e9 22ec-22ef 22f1 2308-230b 231c-231f 2322-2323 23b0-23b1 250c 2510 2514 2518 25ef 2660-2663 266d-266f
2713 27c2 27e6-27e9 27ee-27ef 27f5-27fa 27fc 2983-2984 29b5 2a00-2a02 2a04 2a06 2a5e 2a74 2a7d-2a7e 2a85-2a8c
2a95-2a96 2aaf-2ab0 2ab5-2aba 2ac5-2ac6 2acb-2acc 2c7c-2c7d 1d400-1d4b5 1d504-1d551 1d55c 1d56c-1d63b
1d670-1d6a3 1d7ce-1d7d7 1d7e2-1d7ff
"""
KATEX_MATH = frozenset(c for r in KATEX_MATH_RANGES.split()
                       for c in range(int(r.split("-")[0], 16), int(r.split("-")[-1], 16) + 1))
# the TeX of a character that KaTeX does not take, for the hint
KATEX_TEX = {"\u00b5": "\\mu", "\u2126": "\\Omega", "\u212b": "\\text{Å}", "Å": "\\text{Å}", "′": "'", "″": "''",
             "\u2013": "-", "\u2014": "-", "’": "'", "\u00a0": "~", "∶": ":"}
_TEXT_ARG = re.compile(r"\\(?:text(?:rm|it|bf|sf|tt|normal|up|md)?|mbox|hbox)(?![A-Za-z])\s*(?=\{)")
_QTY_ARGS = re.compile(r"\\qty(?![A-Za-z])\s*(?=\{)")
_UNIT_ARG = re.compile(r"\\(?:unit|const)(?![A-Za-z])(?:\[[^\]]*\])?\s*(?=\{)")


def _group_end(tex: str, k: int) -> int:
    """The index after the group in braces that starts at tex[k] == "{"."""
    depth, j = 0, k
    while j < len(tex):
        c = tex[j]
        if c == "\\":
            j += 2
            continue
        depth += (c == "{") - (c == "}")
        j += 1
        if depth == 0:
            return j
    return len(tex)


def _blank_text(tex: str) -> str:
    """The TeX with the body of each \\text{...} (and \\textrm, \\mbox and their kin), the unit of each
    \\qty{value}{unit}, and the argument of each \\unit{unit} and \\const{key} as spaces: KaTeX sets a body as text,
    and phb writes the unit and the constant as TeX."""
    keep = list(tex)
    spans = []
    for m in _TEXT_ARG.finditer(tex):
        spans.append((m.end(), _group_end(tex, m.end())))
    for m in _QTY_ARGS.finditer(tex):
        k = _group_end(tex, m.end())
        while k < len(tex) and tex[k].isspace():
            k += 1
        if k < len(tex) and tex[k] == "{":
            spans.append((k, _group_end(tex, k)))
    for m in _UNIT_ARG.finditer(tex):
        spans.append((m.end(), _group_end(tex, m.end())))
    for a, b in spans:
        keep[a:b] = " " * (b - a)
    return "".join(keep)


def _masked(md: str) -> str:
    """The Markdown with code, fenced blocks and comments as spaces, so that the math of what is left keeps its
    place."""
    blank = lambda m: re.sub(r"[^\n]", " ", m.group(0))  # noqa: E731
    out, fence = [], None
    for ln in md.split("\n"):
        was = fence
        fence = _flip(fence, ln)
        out.append(" " * len(ln) if was or fence else _CODE.sub(blank, ln))
    return re.sub(r"<!--.*?-->", blank, "\n".join(out), flags=re.S)


def _place(text: str, at: int) -> tuple[int, int]:
    """(line from 0, column from 1) of the index `at` of a text."""
    return text.count("\n", 0, at), at - text.rfind("\n", 0, at)


def unkatex(md: str) -> list[tuple[int, int, str]]:
    """(line from 0, column from 1, characters) of each formula of a Markdown text that has a character past ASCII
    that KaTeX does not take in math mode with the strict settings of the site, as the µ of $\\mathrm{µF}$. Code,
    comments, the body of \\text{...}, the unit of \\qty{value}{unit} and the argument of \\unit and \\const are left
    alone."""
    text = _masked(md)
    found = []
    for m in _MATH.finditer(text):
        tex = _blank_text(m.group(0))
        bad = [k for k, c in enumerate(tex) if ord(c) > 127 and ord(c) not in KATEX_MATH]
        if bad:
            found.append((*_place(text, m.start() + bad[0]), "".join(dict.fromkeys(tex[k] for k in bad))))
    return found


# ------------------------------------------------------------------ commands of math that a build does not know (S013)
# The control words of math that both the site and the PDF know: KaTeX of KATEX_VERSION in math mode (site/tex.mjs),
# and the LaTeX of the PDF (the book class with tex/physics3.sty, through Tectonic). Any other control word stops the
# site build or the PDF build, or both, with "Undefined control sequence". The macros of phb (\const, \qty, \unit) and
# of the notation registry are not in the list: phb writes them as LaTeX before KaTeX and LaTeX see them. A test checks
# the list with node and KaTeX (PHB_NODE_DIR) and with tectonic.
MATH_WORDS = frozenset("""
AA Alpha And Bbb Bbbk Beta Big Bigg Biggl Biggm Biggr Bigl Bigm Bigr Box Bumpeq Cap Chi Colonapprox Coloneq Coloneqq
Colonsim Cup DOTSB DOTSI DOTSX Delta Diamond Doteq Downarrow Epsilon Eqcolon Eqqcolon Eta Finv Game Gamma H Huge Im
Iota Join Kappa LARGE LaTeX Lambda Large Leftarrow Leftrightarrow Lleftarrow Longleftarrow Longleftrightarrow
Longrightarrow Lsh Mu N Nu Omega Omicron P Phi Pi Pr Psi R Re Rho Rightarrow Rrightarrow Rsh S Set Sigma Subset
Supset Tau TeX TextOrMath Theta Uparrow Updownarrow Upsilon Vdash Vert Vvdash Xi Z Zeta aa above acute aleph
allowbreak alpha amalg angle approx approxeq arccos arcsin arctan arg argmax argmin ast asymp atop backepsilon
backprime backsim backsimeq backslash bar barwedge because begin begingroup beta beth between bf bgroup big bigcap
bigcirc bigcup bigg biggl biggm biggr bigl bigm bigodot bigoplus bigotimes bigr bigsqcup bigstar bigtriangledown
bigtriangleup biguplus bigvee bigwedge binom blacklozenge blacksquare blacktriangle blacktriangledown
blacktriangleleft blacktriangleright bm bmod bold boldsymbol bot bowtie boxdot boxed boxminus boxplus boxtimes brace
brack breve bullet bumpeq c cal cap cdot cdotp cdots centerdot cfrac char check checkmark chi choose circ circeq
circlearrowleft circlearrowright circledR circledS circledast circledcirc circleddash clap clubsuit colon
colonapprox coloneq coloneqq colonsim color colorbox complement cong coprod copyright cos cosh cot coth csc cup
curlyeqprec curlyeqsucc curlyvee curlywedge curvearrowleft curvearrowright dag dagger daleth dashleftarrow
dashrightarrow dashv dbinom dblcolon ddag ddagger ddddot dddot ddot ddots def deg delta det dfrac diagdown diagup
diamond diamondsuit digamma dim displaystyle div divideontimes dot doteq doteqdot dotplus dots dotsb dotsc dotsi
dotsm dotso doublebarwedge doublecap doublecup downarrow downdownarrows downharpoonleft downharpoonright edef egroup
ell emph empty emptyset end endgroup enskip enspace epsilon eqcirc eqcolon eqqcolon eqsim eqslantgtr eqslantless
equiv errmessage eta eth exists exp expandafter fallingdotseq fbox fcolorbox flat footnotesize forall frac frak
frown futurelet gamma gcd gdef ge genfrac geq geqq geqslant gets gg ggg gggtr gimel global gnapprox gneq gneqq gnsim
grave gt gtrapprox gtrdot gtreqless gtreqqless gtrless gtrsim gvertneqq hat hbar hbox heartsuit hline hom
hookleftarrow hookrightarrow hphantom href hskip hslash hspace huge iff iiint iint imageof imath impliedby implies
in includegraphics inf infty injlim int intercal intop iota it jmath kappa ker kern lBrace lVert lambda land langle
large lbrace lbrack lceil ldotp ldots le leadsto left leftarrow leftarrowtail leftharpoondown leftharpoonup
leftleftarrows leftrightarrow leftrightarrows leftrightharpoons leftrightsquigarrow leftthreetimes leq leqq leqslant
lessapprox lessdot lesseqgtr lesseqqgtr lessgtr lesssim let lfloor lg lgroup lhd lim liminf limits limsup ll llap
llbracket llcorner lll llless lmoustache ln lnapprox lneq lneqq lnot lnsim log long longleftarrow longleftrightarrow
longmapsto longrightarrow looparrowleft looparrowright lor lozenge lparen lq lrcorner lt ltimes lvert lvertneqq
maltese mapsfrom mapsto mathbb mathbf mathbin mathcal mathchoice mathclap mathclose mathellipsis mathfrak mathinner
mathit mathllap mathnormal mathop mathopen mathord mathpunct mathrel mathring mathrlap mathrm mathscr mathsf
mathsfit mathsterling mathstrut mathtt max measuredangle medspace message mho mid middle min mkern mod models mp
mskip mu multimap nLeftarrow nLeftrightarrow nRightarrow nVDash nVdash nabla natural ncong ne nearrow neg
negmedspace negthickspace negthinspace neq newcommand newline nexists ngeq ngeqq ngeqslant ngtr ni nleftarrow
nleftrightarrow nleq nleqq nleqslant nless nmid nobreak nobreakspace noexpand nolimits nonumber normalsize not notag
notin nparallel nprec npreceq nrightarrow nshortmid nshortparallel nsim nsubseteq nsubseteqq nsucc nsucceq nsupseteq
nsupseteqq ntriangleleft ntrianglelefteq ntriangleright ntrianglerighteq nu nvDash nvdash nwarrow odot oiiint oiint
oint omega omicron ominus operatorname operatornamewithlimits oplus ordinarycolon origof oslash otimes over
overbrace overbracket overleftarrow overleftharpoon overleftrightarrow overline overrightarrow overrightharpoon
overset owns parallel partial perp phantom phi pi pitchfork pm pmb pmod pod pounds prec precapprox preccurlyeq
preceq precnapprox precneqq precnsim precsim prime prod projlim propto providecommand psi qquad quad r rBrace rVert
raisebox rangle ratio rbrace rbrack rceil real reflectbox relax renewcommand restriction rfloor rgroup rhd rho right
rightarrow rightarrowtail rightharpoondown rightharpoonup rightleftarrows rightleftharpoons rightrightarrows
rightsquigarrow rightthreetimes risingdotseq rlap rm rmoustache rparen rq rrbracket rtimes rule rvert
scriptscriptstyle scriptsize scriptstyle searrow sec setminus sf sharp shortmid shortparallel show sigma sim simeq
sin sinh small smallfrown smallint smallsetminus smallsmile smash smile space spadesuit sphericalangle sqcap sqcup
sqrt sqsubset sqsubseteq sqsupset sqsupseteq square stackrel star subset subseteq subseteqq subsetneq subsetneqq
substack succ succapprox succcurlyeq succeq succnapprox succneqq succnsim succsim sum sup supset supseteq supseteqq
supsetneq supsetneqq surd swarrow tag tan tanh tau tbinom text textbf textcircled textcolor textcopyright textit
textmd textnormal textregistered textrm textsf textstyle texttt textup tfrac th therefore theta thickapprox thicksim
thickspace thinspace tilde times tiny tmspace to top triangle triangledown triangleleft trianglelefteq triangleq
triangleright trianglerighteq tt twoheadleftarrow twoheadrightarrow u ulcorner underbar underbrace underbracket
underleftarrow underleftrightarrow underline underrightarrow underset unlhd unrhd uparrow updownarrow upharpoonleft
upharpoonright uplus upsilon upuparrows urcorner url v vDash varDelta varGamma varLambda varOmega varPhi varPi
varPsi varSigma varTheta varUpsilon varXi varepsilon varinjlim varkappa varliminf varlimsup varnothing varphi varpi
varprojlim varpropto varrho varsigma varsubsetneq varsubsetneqq varsupsetneq varsupsetneqq vartheta vartriangle
vartriangleleft vartriangleright vcentcolon vcenter vdash vdots vec vee veebar verb vert vphantom wedge widecheck
widehat widetilde wp wr xLeftarrow xLeftrightarrow xRightarrow xdef xhookleftarrow xhookrightarrow xi xleftarrow
xleftharpoondown xleftharpoonup xleftrightarrow xleftrightharpoons xmapsto xrightarrow xrightharpoondown
xrightharpoonup xrightleftharpoons yen zeta
""".split())
PHB_WORDS = frozenset({"const", "qty", "unit"})
_CONTROL = re.compile(r"\\(?:([A-Za-z]+)|.)", re.S)


def unknown_words(md: str, known: set[str] | frozenset[str] = frozenset()) -> list[tuple[int, int, str]]:
    """(line from 0, column from 1, word) of each control word in the math of a Markdown text that is not in
    MATH_WORDS, not a macro of phb and not in `known` (the macros of the notation registry, with no backslash), as
    \\foo in $\\foo{x}$. Code, comments, the body of \\text{...}, the unit of \\qty{value}{unit} and the argument of
    \\unit and \\const are left alone."""
    text = _masked(md)
    found = []
    for m in _MATH.finditer(text):
        for w in _CONTROL.finditer(_blank_text(m.group(0))):
            word = w.group(1)
            if word and word not in MATH_WORDS and word not in PHB_WORDS and word not in known:
                found.append((*_place(text, m.start() + w.start()), word))
    return found


class Converter:
    """Converts the Markdown files of one volume. One converter for each volume and pass."""

    def __init__(self, volume, strings, state: State, refs: Refs, root: str, figdir: str = "",
                 collect: bool = False, diags: Diags | None = None, concepts=None, allowed: set[str] | None = None,
                 codes: set[str] | None = None, drafts: set[str] | None = None):
        self.volume = volume            # content.Volume
        self.s = strings
        self.text_lang = strings.lang    # the language of the file being converted
        self.fig_variant = ""            # in a translated book: ".vi", the translated pictures <name>.vi.pdf
        self.state = state
        self.labels = state.labels
        self.refs = refs
        self.root = root
        self.figdir = figdir            # .cache/figs/<code>, with <name>.pdf and <name>.svg
        self.collect = collect          # the first pass: collect labels and do not complain
        self.diags = diags if diags is not None else Diags()
        self.figures: list[str] = []    # the figure programs of the volume, in order
        self.exercises: list[Exercise] = []
        self.solutions: list[Block] = []
        self._taken = False   # the converter reads the body of a solution, a hint or an answer
        self.answers: list[Block] = []
        self.lean_reasons: list[tuple[str, str, str, int]] = []   # label, reason, path, line
        self.formal: list[Formal] = []   # the formal statements, for the Lean checks
        self.boxes: list[tuple[str, str, int]] = []               # ::: lean boxes: label, path, line
        self.blocks: list[blocks.Block] = []                      # the physics blocks, in the order of the text
        self._programs: dict[str, str] | None = None              # figure name: its program, for the sidecars
        self.links: list[tuple[str, str, str, int]] = []          # Link sections: label, volume, path, line
        self.index: list = []           # index.Place
        self.prose: list = []           # index.Prose
        self.case: Counter = Counter()
        self.scope = ""
        self.cited: list[str] = []      # the works cited by the chapter, in order
        self.cited_all: set[str] = set()   # by the volume
        self.macros: set[str] = set()   # the macros of the notation registry, with no backslash (S013)
        self.concepts = concepts        # concepts.Registry, or None for no concept checks
        self.quantities = None          # gives the Markdown of the table of a ::: quantities block (book.py)
        self.allowed = allowed if allowed is not None else {volume.code}   # the volume and its prerequisites
        self.codes = codes or set()     # the volume codes of the series
        # the volume codes that are drafts (`status: draft`, or with no status a chapter not written yet)
        self.drafts = drafts if drafts is not None else ({volume.code} if getattr(volume, "draft", None) else set())
        self.here = ""                  # the home key of the file: A1/03-bases/02-basis
        self.place: tuple = (0, 0, 0)   # its place in the reading order: volume, chapter, section
        self.bolded: set[str] = set()   # the concepts whose bold term the volume prints at their home
        self.used: set[str] = set()     # the concepts named with [[...]] in the chapter
        self.seen: set[str] = set()     # the labels referred to so far, for R004
        self._link: tuple | None = None   # the open Link section: (volumes, heading level, label)
        self.chap = ""
        self.sec = ""
        self.role = "section"
        self._n: Counter = Counter()
        self._path, self._line0 = "", 1
        self._names: dict[str, str] | None = None

    # ------------------------------------------------------------------ diagnostics
    def fault(self, i: int, code: str, msg: str, hint: str = "", col: int = 1):
        if not self.collect:
            self.diags.fault(self._path, self._line0 + i, col, code, msg, hint)

    def warn(self, i: int, code: str, msg: str, hint: str = "", col: int = 1):
        if not self.collect:
            self.diags.warn(self._path, self._line0 + i, col, code, msg, hint)

    def listed(self, i: int, code: str, msg: str, hint: str = "", col: int = 1):
        if not self.collect:
            self.diags.listed(self._path, self._line0 + i, col, code, msg, hint)

    # ------------------------------------------------------------------ chapters and files
    def start_chapter(self, chap: str, scope: str = ""):
        """Reset the counters of a chapter (its number, "A" for an appendix, "" for the front matter). The scope
        names a file of the front matter, so that the works it cites have anchors of their own."""
        self.chap = chap
        self.scope = scope
        self.sec = chap
        self.cited = []
        self.used = set()
        self._n = Counter()

    def number(self, counter: str) -> str:
        self._n[counter] += 1
        n = self._n[counter]
        return f"{self.chap}.{n}" if self.chap else str(n)

    def register(self, key: str, kind: str, number: str, anchor: str, i: int, title: str = ""):
        """Record a label in the first pass. A label must have the prefix of its kind and be unique in the book."""
        if not self.collect:
            return
        want = KINDS[kind].prefix if kind in KINDS else {"section": "sec", "equation": "eq", "table": "tbl"}[kind]
        if key.split(":")[0] != want:
            self.diags.fault(self._path, self._line0 + i, 1, "R001", f"the label {key} of a {kind} must start with "
                             f"{want}:")
        old = self.labels.get(key)
        if old is not None:
            self.diags.fault(self._path, self._line0 + i, 1, "R001", f"the label {key} is defined twice",
                             f"the first is at {old.path}:{old.line}")
            return
        self.labels[key] = Label(self.volume.code, kind, number, anchor, self._path, self._line0 + i, self.sec,
                                 title)

    def heading(self, level: int, f, number: str, key: str = "", ident: str = "") -> str:
        """The heading of a file: a chapter (level 1) or a section (level 2), with its label and number. A heading
        with no number is unnumbered; `ident` is its anchor when it has no label."""
        self._path, self._line0 = f.rel, 1
        self._katex(f.title or "", 1)
        title = self.inline(f.title, 1, plain=True) if f.title else ""
        if level == 2 and number:
            self.sec = number
        if key:
            ident = label_id(key)
            self.register(key, "section", number, ident, 0, f.title)
        attrs = [f"#{ident}"] if ident else []
        attrs.append(f'num="{number}"' if number else ".unnumbered" if level > 1 else "")
        return f"{'#' * level} {title} {{{' '.join(a for a in attrs if a)}}}\n"

    def file(self, f, role: str = "section") -> str:
        """Convert the body of a file. `role` is section, index, part (notes, summary, exercises), solutions, front
        or back."""
        self._path, self._line0 = f.rel, f.line0
        self.text_lang = "en" if getattr(f, "fallback", False) else self.s.lang   # an untranslated file stays English
        self.role = role
        self._link = None
        self._katex(f.body, 0)
        return self.text(f.body)

    def _katex(self, md: str, i: int):
        """S012: a character in math that KaTeX does not take with the strict settings of the site, which then
        stops the build of the site at the end. S013: a control word in math that KaTeX or the LaTeX of the PDF does
        not know, which stops the build of the site or of the PDF."""
        if self.collect:
            return
        for line, col, word in unknown_words(md, self.macros):
            self.fault(i + line, "S013", f"\\{word} is not a command of the math of the site (KaTeX) and of the PDF "
                       "(LaTeX), and the build stops there",
                       "use a command of KaTeX that LaTeX also knows, a macro of phb (\\qty, \\unit, \\const) or a "
                       "macro of the notation registry", col=col)
        for line, col, chars in unkatex(md):
            fix = ", ".join(f"{c} as {KATEX_TEX[c]}" for c in chars if c in KATEX_TEX)
            self.fault(i + line, "S012", f"KaTeX does not take {', '.join(repr(c) for c in chars)} in math, and the "
                       "build of the site stops there",
                       (f"write {fix}; " if fix else "") + "put words in \\text{...} and a unit in \\qty{value}{unit}, "
                       "as \\qty{2.0}{µF}", col=col)

    def at(self, here: str, place: tuple):
        """Set the home key and the place in the reading order of the file that comes next."""
        self.here, self.place = here, place

    # ------------------------------------------------------------------ inline
    def inline(self, s: str, i: int = 0, plain: bool = False) -> str:
        """Concept references, citations and cross references in a line of prose, outside code and mathematics.
        `plain` is for a title or a name: a concept is its term there, with no link and no home reference."""
        keep: list[str] = []

        def hold(m: re.Match) -> str:
            keep.append(m.group(0))
            return f"\x00{len(keep) - 1}\x00"

        s = _CODE.sub(hold, s)
        s = _MATH.sub(hold, s)
        if "[[" in s:
            s = _CONCEPT.sub(lambda m: self._concept(m, i, plain), s)
        s = CITE.sub(lambda m: self._cite(m, i), s)
        s = _XREF.sub(lambda m: self._xref(m, i), s)
        if "idx" in s:
            s = index.plain(s)
        while "\x00" in s:
            s = re.sub(r"\x00(\d+)\x00", lambda m: keep[int(m[1])], s)
        return s

    def _cite(self, m: re.Match, i: int) -> str:
        keys = [m[1]] + re.findall(r"@([A-Za-z][A-Za-z0-9_+-]*)", m[2] or "")
        out = []
        for k in keys:
            r = self.refs.get(k)
            if r is None:
                self.fault(i, "R005", f"the citation key {k} is not in refs/")
                out.append(k)
                continue
            if k not in self.cited:
                self.cited.append(k)
            self.cited_all.add(k)
            for o in self._open_blocks():
                o.block.cites.add(k)
            out.append(f"[{r.short_in(self.s)}](#{self.cite_anchor(k)})")
        loc = f", {m[3]}" if m[3] else ""
        return "[" + "; ".join(out) + loc + "]"

    def _concept(self, m: re.Match, i: int, plain: bool) -> str:
        """`[[id]]`, `[[id|text]]` or `[[id>]]`: the term (or the text), with a link to the home in this volume, and
        at the first use in a chapter a short reference to the home, as "A1 §3.2", in the margin of the PDF."""
        cid, forward, alias = m[1], bool(m[2]), m[3]
        reg = self.concepts
        c = reg.get(cid) if reg is not None else None
        if c is None:
            self.fault(i, "C003", f"[[{cid}]] names no concept of the registry",
                       "add the concept to concepts/<shelf>.yaml, or correct the id")
            return alias or cid.replace("-", " ")
        lang = self.text_lang
        text = alias or c.term_of(lang)
        if not alias and lang not in c.term:
            self.warn(i, "I002", f"[[{cid}]] has no {self.s.lang} term in the registry, so it prints the English "
                      f"term {text}", f"write [[{cid}|...]] with the word of the text, or add `term: {self.s.lang}:` "
                      f"to {cid} in {c.path}")
        h = c.home
        if h is None:
            if forward:
                self.listed(i, "C009", f"[[{cid}>]] is a promise: the concept {cid} has no home yet")
            else:
                self.fault(i, "C003", f"the concept {cid} has no home yet", f"mark the reference forward: [[{cid}>]]")
            return text
        link = self._link[0] if self._link else []
        if not forward:
            # a Link section may use the concepts of its volume wherever that volume stands in the series
            if h.volume in link:
                pass
            elif h.volume not in self.allowed:
                self.fault(i, "C006", f"the concept {cid} has its home in {h.volume}, which is not a prerequisite of "
                           f"{self.volume.code}", f"add {h.volume} to the prerequisites, or put the text in a Link "
                           f"section: ## Title {{#sec:... link={h.volume}}}")
            elif h.place > self.place and h.volume in self.codes:
                self.fault(i, "C003", f"the concept {cid} is used before its home {c.home_key}",
                           f"mark the reference forward: [[{cid}>]]")
        if plain or self.collect:
            return text
        lab = self.labels.get(h.label)
        local = lab is not None and lab.volume == self.volume.code
        out = f"[{text}](#{lab.anchor})" if local else text
        if lab is not None and cid not in self.used and (h.volume, str(h.chapter)) != (self.volume.code, self.chap):
            where = self.s("concept.home", volume=h.volume, section=lab.number or lab.title)
            where = f"[{where}](#{lab.anchor})" if local else where
            out += f"[{where}]{{.homeref latex-cmd=\"phbhomeref\"}}"
        self.used.add(cid)
        return out

    def cite_anchor(self, key: str) -> str:
        return f"ref-{self.chap or self.scope or 'front'}-{key}".replace(".", "-")

    def ref_text(self, key: str, part: str = "", bare: bool = False) -> tuple[str, Label | None]:
        """The text of a reference to a label: "Theorem 4.2", "Theorem 4.2(b)", "(4.1)", "A1, Theorem 4.2". `bare` is
        for a reference that stands alone in round brackets: an equation is "4.1" there, so (@eq:x) prints "(4.1)". An
        equation of another volume keeps its brackets, "(A1, (4.1))", because "A1, 4.1" reads as a section."""
        lab = self.labels.get(key)
        if lab is None:
            return self.open_text(key, part, bare), None
        if lab.kind == "equation":
            text = lab.number + part
            if not bare or lab.volume != self.volume.code:
                text = self.s("ref.equation", number=text)
        elif lab.kind == "section" and "." not in lab.number and lab.number:
            word = "appendix" if lab.number.isalpha() else "chapter"
            text = self.s("ref.number", word=self.s(f"kind.{word}"), number=lab.number + part)
        elif lab.number:
            text = self.s("ref.number", word=self.s(f"kind.{lab.kind}"), number=lab.number + part)
        elif lab.kind == "section":
            text = lab.title + part
        else:
            text = self.s("ref.unnumbered", word=self.s(f"kind.{lab.kind}"), section=lab.section) + part
        if lab.volume != self.volume.code:
            return self.s("ref.other_volume", volume=lab.volume, ref=text), lab
        return text, lab

    def open_text(self, key: str, part: str = "", bare: bool = False) -> str:
        """The text of an open reference, to a label that does not exist yet: "Theorem (limit algebra)", made of the
        kind of its prefix and the words of the label, with names of people as names ("Theorem
        (Bolzano-Weierstrass)"). An equation prints only its name, as "(sum rule)", as it prints only its number
        once it exists. Never "??" or the label itself."""
        prefix, _, words = key.partition(":")
        kind = {"chk": "check", "pit": "pitfall"}.get(prefix) or PREFIXES.get(prefix, "")
        name = self.name_words(words)
        if kind == "equation":
            return (name if bare else self.s("ref.equation", number=name)) + part
        word = self.s(f"kind.{kind}") if kind else ""
        return self.s("ref.open", word=word, name=name).strip() + part

    def known_names(self) -> dict[str, str]:
        """The names of people and the other words with a capital: NAMES, and the words with a capital in the
        English terms of the concepts registry ("Cauchy sequence", "LU decomposition"), by their lower case."""
        if self._names is None:
            names = dict(NAMES)
            reg = self.concepts
            for c in (reg.concepts.values() if reg is not None else []):
                for t in [c.term.get("en", "")] + list(c.forms.get("en") or []):
                    for w in re.findall(r"[^\W\d_]+", t or ""):
                        if w[:1].isupper() and w.lower() not in PARTICLES:
                            names.setdefault(w.lower(), w)
            self._names = names
        return self._names

    def name_words(self, words: str) -> str:
        """The words of a label as text: "bolzano-weierstrass" is "Bolzano-Weierstrass", "cauchy-sequence" is
        "Cauchy sequence", "lu-decomposition" is "LU decomposition". Two names of people in a row keep the hyphen."""
        names = self.known_names()
        out: list[str] = []
        person = False
        for w in words.split("-"):
            p = names.get(w)
            is_person = p is not None and not p.isupper()
            if out:
                out.append("-" if person and is_person else " ")
            out.append(p or w)
            person = is_person
        return "".join(out)

    def ref_word(self, key: str, lab: Label | None) -> str:
        """The kind word that the text of a reference prints, as "Exercise" for "Exercise 6.3", or "" for a reference
        that prints no word: an equation "(4.1)", or a section with no number that prints its title."""
        if lab is None:
            prefix = key.partition(":")[0]
            kind = {"chk": "check", "pit": "pitfall"}.get(prefix) or PREFIXES.get(prefix, "")
            return "" if kind in ("", "equation") else self.s(f"kind.{kind}")
        if lab.kind == "equation":
            return ""
        if lab.kind == "section":
            if not lab.number:
                return ""
            if "." not in lab.number:
                return self.s("kind.appendix" if lab.number.isalpha() else "kind.chapter")
        return self.s(f"kind.{lab.kind}")

    def doubled_word(self, m: re.Match, i: int, key: str, lab: Label | None, text: str):
        """R011: the kind word right before a reference, as "Exercise @exr:x", prints twice: "Exercise Exercise 6.3".
        The reference prints its kind word itself."""
        word = self.ref_word(key, lab)
        if not word or self.collect:
            return
        hit = re.search(r"(?<!\w)(" + re.escape(word) + r"s?)\s+$", m.string[:m.start()], re.I)
        if hit:
            self.warn(i, "R011", f"the word {hit[1]} before @{key} prints twice: \"{hit[1]} {text}\"",
                      f"write @{key} alone: it prints \"{text}\"")

    def open_ref(self, i: int, key: str):
        """A reference to no label. In a draft volume the label may come with a chapter that is not written yet
        (writers write chapters in parallel), so it is an open reference (R010, a warning). In a complete volume it
        is a fault (R002). A label that a release had and that is gone is R003 in any case."""
        if self.volume.code in self.drafts:
            self.warn(i, "R010", f"@{key} names no label yet: an open reference of the draft volume {self.volume.code}",
                      f"the chapter that defines {key} is not merged yet; it is a fault (R002) once "
                      f"{self.volume.code} is complete. Check the spelling of the label")
        else:
            self.fault(i, "R002", f"@{key} names no label")

    def _xref(self, m: re.Match, i: int) -> str:
        key, part = m[1], (m[2] or "")[1:-1]
        alone = m.string[:m.start()].endswith("(") and m.string.startswith(")", m.end())
        text, lab = self.ref_text(key, part, bare=alone)
        for o in self._open_blocks():
            o.block.refs.add(key)
        if lab is not None or key.split(":")[0] in PREFIXES or key.split(":")[0] in ("chk", "pit"):
            self.doubled_word(m, i, key, lab, text)
        if lab is not None and not self.collect:
            self.seen.add(key)
            if key in self.state.link_sections and (self._link is None or self._link[2] != key):
                self.fault(i, "C006", f"@{key} refers to a Link section",
                           "a Link section ties to another volume, and no other text may depend on it")
        if lab is None:
            if key.split(":")[0] in PREFIXES or key.split(":")[0] in ("chk", "pit"):
                self.open_ref(i, key)
                return text
            return m.group(0)          # not a reference, as an address
        if lab.volume != self.volume.code:
            return text
        return f"[{text}](#{lab.anchor})"

    # ------------------------------------------------------------------ the index
    def _terms(self, ln: str, i: int) -> str:
        """Put an anchor before each term and mark of a line of prose, and keep its words for the checks."""
        if self.collect or self.role == "solutions" or not self.chap:
            return ln
        ws, caps = index.words(ln)
        self.case.update(w for w in ws if w.islower())
        self.case.update("^" + w for w in caps)
        line = self._line0 + i
        refs = [lab.number for lab in (self.labels.get(k) for k, _ in _XREF.findall(ln))
                if lab and lab.volume == self.volume.code and lab.number]
        self.prose.append(index.Prose(self.sec, len(self.index), self._path, line, ws, refs))
        if "**" not in ln and "idx" not in ln:
            return ln
        found = index.hits(ln)
        names = []
        for h in found:
            if h.kind == "term" and self.concepts is not None:
                self._bold(h.text, i, ln.find(h.text) + 1)
            names.append(f"idx-{len(self.index)}")
            self._place(h, names[-1], i, refs)
        for h, a in reversed(list(zip(found, names, strict=True))):
            ln = ln[:h.pos] + f"[]{{#{a}}}" + ln[h.pos:]
        return ln

    def _bold(self, text: str, i: int, col: int):
        """C001: a bold term is the term of a concept whose home is this section. In another language the term is the
        one of that language in the registry (I002, a warning); a concept with no term in the language takes any bold
        text at its home."""
        lang = self.text_lang
        if lang != "en":
            from .concepts import norm
            mine = self.concepts.homed_in(self.here)
            hit = [c for c in mine if lang in c.term and norm(text) in {norm(x) for x in c.names(lang)}]
            free = [c for c in mine if lang not in c.term and c.id not in self.bolded]
            if hit or free:
                self.bolded.update(c.id for c in (hit or free[:1]))
                return
            want = ", ".join(f"**{c.term[lang]}** ({c.id})" for c in mine if lang in c.term)
            self.warn(i, "I002", f"the bold term {text} is not the {lang} term of a concept homed here" +
                      (f"; the registry has {want}" if want else ""),
                      "use the term of the concept registry, or do not make the text bold", col=max(col, 1))
            return
        cs = self.concepts.find(text)
        mine = [c for c in cs if c.home and c.home.key == self.here]
        if mine:
            self.bolded.update(c.id for c in mine)
            return
        if cs:
            c = cs[0]
            self.fault(i, "C001", f"the bold term {text} is the term of the concept {c.id}, whose home is "
                       f"{c.home_key or 'not set'}",
                       f"write [[{c.id}]] here, or move the home of {c.id} to {self.here}", col=max(col, 1))
        else:
            self.fault(i, "C001", f"the bold term {text} is not the term of a concept of the registry",
                       f"add a concept with home {self.here} to concepts/{self.volume.shelf}.yaml, or do not make it "
                       "bold", col=max(col, 1))

    def _place(self, hit, anchor_id: str, i: int, refs: list[str] | None = None):
        if hit is None or self.collect or not self.chap:
            return
        self.index.append(index.Place(hit.kind, hit.text, hit.key, anchor_id, self.sec, hit.start, len(self.index),
                                      self._path, self._line0 + i, refs or []))

    # ------------------------------------------------------------------ the text
    def text(self, md: str) -> str:
        lines = md.split("\n")
        self._out: list[str] = []
        self._stack: list[_Open] = []
        self._display: int | None = None   # the output line where an open display starts
        self._listing: _Listing | None = None   # the open Go listing
        self._cap: tuple[int, int] | None = None   # the open table caption: its first output line, and the next one
        fence: str | None = None
        for i, ln in enumerate(lines):
            top = self._stack[-1] if self._stack else None
            own = next((o.block for o in reversed(self._stack) if o.block is not None), None)
            if own is not None:                 # the line belongs to the nearest physics block (safety.py reads it)
                own.src.append(ln)
            if fence is None and (top is None or top.kind not in OUT_OF_TEXT):   # their body is read again, below
                self._curly(ln, i)
            if fence is None and top is None and self.role == "solutions" and not self._taken:
                self._loose(ln, i)
            if top is not None and top.kind in CAPTURED:
                if fence is None and _CLOSE.match(ln) and not top.depth:
                    self._close(i)
                    continue
                if _FENCE.match(ln) or fence:
                    fence = _flip(fence, ln)
                elif _CLOSE.match(ln):
                    top.depth -= 1
                elif _OPEN.match(ln):
                    top.depth += 1
                top.body.append(ln)
                continue
            if _FENCE.match(ln) or fence:
                was = fence
                fence = _flip(fence, ln)
                if was is None and fence:
                    ln = self._code_open(ln, i)
                elif was and fence is None and self._listing is not None:
                    self._emit(ln)
                    self._code_close(i)
                    continue
                elif self._listing is not None:
                    self._listing.lines.append(ln)
                self._emit(ln)
                continue
            if _CLOSE.match(ln):
                if not self._stack:
                    self.fault(i, "S004", "a ::: closes no block")
                    continue
                self._close(i)
                continue
            m = _OPEN.match(ln)
            if m:
                self._open(m, i)
                continue
            m = _HEAD.match(ln)
            if m:
                self._head(m, i)
                continue
            self._line(ln, i)
        if fence:
            self.fault(len(lines) - 1, "S004", "a code block is not closed")
        while self._stack:
            self.fault(self._stack[-1].start, "S004", f"the block {self._stack[-1].kind} is not closed")
            self._close(len(lines) - 1)
        return "\n".join(self._out)

    def _open_blocks(self) -> list[_Open]:
        return [o for o in getattr(self, "_stack", []) if o.block is not None]

    def _emit(self, ln: str):
        """Add a line of output; a statement head that waits goes in front of the first paragraph."""
        top = next((o for o in reversed(self._stack) if o.head), None)
        if top is not None:
            if not ln.strip():
                return
            head, top.head = top.head, ""
            if re.match(r"^\s*(\$\$|[-*+] |\d+\. |```|~~~|:::|:\s|\||#|>)", ln):
                self._out += [head, ""]
            else:
                ln = f"{head} {ln}"
        self._out.append(ln)

    def _code_open(self, ln: str, i: int) -> str:
        """Check the line that opens a code block, and give the line that pandoc reads. Pandoc takes an info string
        of one word, or attributes in braces: ```go file=examples/A1/lu/lu.go region=factor is no code block for it,
        so a Go listing becomes ```{.go data-file="..." data-region="..."}."""
        lang = re.sub(r"^(`{3,}|~{3,})\s*", "", ln).strip("{} .")
        if not lang:
            self.fault(i, "S004", "a code block needs a language, as ```text")
        m = _INFO.match(ln)
        if m:
            fence, lang, rest = m.groups()
            a = attrs(rest)
            if not a or _ATTR.sub("", rest).strip():
                self.fault(i, "S004", f"pandoc cannot read the code block ```{lang} {rest}",
                           "write the language alone, as ```go, then file=... and region=... for a Go listing")
                return f"{fence}{lang}"
            self._listing = _Listing(a.get("file", ""), a.get("region", ""), i)
            if a.get("file"):   # the name of the file, over the listing
                self._emit(f'::: codesrc\n[`{a["file"]}`]{{latex-cmd="phbcodesrc"}}\n:::\n')
            return f"{fence}{{.{lang} " + " ".join(f'data-{k}="{v}"' for k, v in a.items()) + "}"
        if lang == "go":
            self.fault(i, "X001", "a Go listing needs file= and region=",
                       "the Go code of the text comes from examples/: write ```go file=examples/<code>/<pkg>/<file>.go "
                       "region=<name>, with the code between // region <name> and // endregion in that file")
        return ln

    def _code_close(self, i: int):
        """The end of a Go listing: check it against its region."""
        lst, self._listing = self._listing, None
        self._check_listing(lst)

    def _check_listing(self, lst: _Listing):
        if self.collect:
            return
        i, name, f = lst.start, lst.region, lst.file
        hint = f"the code between ``` and ``` is a copy of the lines between // region {name} and // endregion in {f}"
        if not f or not name:
            self.fault(i, "X001", "a Go listing needs file= and region=", hint)
            return
        path = os.path.normpath(os.path.join(self.root, f))
        if not f.startswith("examples/") or not path.startswith(os.path.join(os.path.normpath(self.root), "examples")):
            self.fault(i, "X001", f"the listing names {f}, which is not under examples/", hint)
            return
        if not os.path.isfile(path):
            self.fault(i, "X001", f"the listing names {f}, which does not exist", hint)
            return
        got = region(open(path, encoding="utf-8").read(), name)
        if got is None:
            self.fault(i, "X001", f"{f} has no region {name}",
                       f"mark the code in {f} with a line // region {name} before it and // endregion after it")
            return
        want, at = got
        text, code = _code_lines(lst.lines), _code_lines(want)
        if text == code:
            return
        k = next((k for k, (a, b) in enumerate(zip(text, code, strict=False)) if a != b), min(len(text), len(code)))
        off = next((j for j, ln in enumerate(lst.lines) if ln.strip()), 0)   # the first line of code in the text
        line = i + 1 + off + min(k, len(text) - 1) if text else i
        fl = at + 1 + next((j for j, ln in enumerate(want) if ln.strip()), 0) + k
        if k < len(text) and k < len(code):
            msg = f"the listing differs from region {name} of {f}:{fl}: the file has {code[k].strip()!r}"
        elif k < len(code):
            msg = f"the listing stops before the end of region {name} of {f}: the file goes on at line {fl}"
        else:
            msg = f"the listing has more lines than region {name} of {f}"
        self.fault(line, "X001", msg, hint + "; copy the region again")

    def _line(self, ln: str, i: int):
        """A line of text outside a code block."""
        s = ln.strip()
        if self._display is None and _COMMENT.match(ln):
            return                  # a comment, as <!-- phb:allow W003 reason -->, is not printed, and the paragraph
                                    # around it stays one paragraph
        if self._display is None and s.startswith("$$"):
            self._display = len(self._out)
            ends = s.count("$$") >= 2
        elif self._display is not None:
            ends = "$$" in s
        else:
            self._forms(ln, i)
            first = _CAPTION.match(ln) is not None
            more = bool(s) and self._cap is not None and self._cap[1] == len(self._out)   # the caption goes on
            label = _CAPTION_LABEL.match(ln) if first or more else None
            if label:
                ln = label[1]
            if not s.startswith("|") and not (self._stack and self._stack[-1].kind == "figure"):
                ln = self._terms(ln, i)
            self._emit(self.inline(ln, i))
            if first or more:
                at = len(self._out) - 1 if first else self._cap[0]
                self._cap = (at, len(self._out))
                if label:
                    self._table(label[2], at, i)
            return
        m = _EQ.match(ln) if ends else None
        if m:
            self._equation(m, i)
            return
        self._emit(ln)
        if ends:
            self._display = None

    def _forms(self, ln: str, i: int):
        """Faults for the forms that the format does not allow, outside code and mathematics."""
        if self.collect:
            return
        bare = _MATH.sub("", _CODE.sub("", ln))
        m = _RAW_HTML.search(bare)
        if m:
            self.fault(i, "S004", f"raw HTML {m.group(0)} is not allowed", col=ln.find(m.group(0)) + 1)
        if "\\begin" in bare or "\\newcommand" in bare:
            self.fault(i, "S004", "raw LaTeX outside mathematics is not allowed")
        if re.search(r"\[\^[^\]]+\]", bare):
            self.fault(i, "S004", "footnotes are not allowed: put the note into the text or into notes.md")
        if re.search(r"!\[[^\]]*\]\(", bare):
            self.fault(i, "S004", "images are not allowed: draw a figure with a figure program")
        self._dollars(ln, i)
        self._table_bars(ln, i)

    def _table_bars(self, ln: str, i: int):
        """S011: a bare bar | in the inline math of a row of a pipe table. Pandoc and phb read the math as one piece,
        but GitHub and other Markdown readers split the cell at the bar, so the row breaks there."""
        if self.collect or not ln.lstrip().startswith("|"):
            return
        for k, tex in table_bars(ln):
            self.fault(i, "S011", f"a bar | in the math ${tex}$ of a table row; GitHub and other Markdown readers "
                       "split the cell there",
                       f"write ${unbar(tex)}$: \\lvert and \\rvert for |x|, \\mid for \"such that\", "
                       "\\| or \\lVert and \\rVert for a norm", col=k + 1)

    def _dollars(self, ln: str, i: int):
        """S006: a dollar sign that pandoc does not take for inline mathematics prints as it is."""
        if self.collect:
            return
        k = dollars(ln)
        if k is not None:
            self.fault(i, "S006", "pandoc does not read this $ as inline math, and the page prints the dollar sign",
                       "write no space after the opening $ and none before the closing $, and no digit right after "
                       "it, as $c_1 =$ or $c_1 = 0$; write \\$ for a dollar sign", col=k + 1)

    def _curly(self, ln: str, i: int):
        """S007: a curly quote in the braces of pandoc attributes. Pandoc then does not read the attributes, and the
        page prints the mark as text, as {.idx sub=“của vectơ”}."""
        if self.collect:
            return
        k = curly(ln)
        if k is not None:
            self.fault(i, "S007", "pandoc does not read attributes with curly quotes, and the page prints them as text",
                       'write straight quotes in the braces, as {.idx sub="..."}', col=k + 1)

    def _loose(self, ln: str, i: int):
        """S008: a line of solutions.md outside its solution, hint and answer blocks. The build keeps only these
        blocks (the solutions go to the appendix, the answers to the end of the chapter), so a loose figure or
        paragraph is in neither the PDF nor the site. Blank lines, headings and comments are not printed anyway."""
        if self.collect or not ln.strip() or _HEAD.match(ln) or _COMMENT.match(ln) or _CLOSE.match(ln):
            return
        m = _OPEN.match(ln)
        s = _SPEC.match(m.group(2)) if m else None
        if s and s.group(1) in OUT_OF_TEXT:
            return
        self.fault(i, "S008", "solutions.md keeps only its solution, hint and answer blocks; the build drops this "
                   "line, so it is in neither the PDF nor the site",
                   "put it inside the solution, hint or answer block that it belongs to")

    def _equation(self, m: re.Match, i: int):
        key = m.group(2)
        start = self._display if self._display is not None else len(self._out)
        if self.collect:
            num = self.number("eq")
            self.register(key, "equation", num, label_id(key), i)
        else:
            self.number("eq")
            lab = self.labels.get(key)
            num = lab.number if lab else "?"
        self._emit(f"{m.group(1)}\\tag{{{num}}}$$")
        self._out.insert(start, f"[]{{#{label_id(key)}}}")
        self._display = None

    def _table(self, key: str, at: int, i: int):
        """A table caption with a label, `: caption {#tbl:x}`: the table has a number from its own counter in the
        chapter, and the caption, which starts at the output line `at`, starts with the anchor on "Table 6.1."."""
        num = self.number("table")
        anchor = label_id(key)
        self.register(key, "table", num, anchor, i)
        head = f"[{self._head_text(self.s('kind.table'), num, None, i)}]{{#{anchor} latex-cmd=\"phbtblhead\"}}"
        self._out[at] = _CAPTION.sub(lambda m: f"{m[1]} {head} ", self._out[at], count=1)
        self._cap = None

    def _head(self, m: re.Match, i: int):
        level, title, extra = len(m.group(1)), m.group(2), m.group(3) or ""
        if self._stack:
            self.fault(i, "S004", "a heading inside a block is not allowed")
        if level == 1 or level > 3:
            self.fault(i, "S004", "inside a file only ## and ### headings are allowed")
            level = min(max(level, 2), 3)
        key_m = re.search(r"#(\S+)", extra)
        key = key_m.group(1) if key_m else ""
        a = attrs(extra)
        anchor_id = label_id(key) if key else ""
        if key:
            if not re.fullmatch(LABEL, key):
                self.fault(i, "S004", f"{key} is not a label")
            self.register(key, "section", self.sec if self.chap else "", anchor_id, i, title)
        if self._link and level <= self._link[1]:
            self._link = None
        if "link" in a:
            codes = [c.strip() for c in a["link"].split(",") if c.strip()]
            for c in codes:
                if self.codes and c not in self.codes:
                    self.fault(i, "C006", f"link={c} names no volume of the series")
            if not key:
                self.fault(i, "S004", "a Link section needs a label, as {#sec:basis-link link=A1}")
            self._link = (codes, level, key)
            self.links.append((key, a["link"], self._path, self._line0 + i))
            if self.collect and key:
                self.state.link_sections[key] = codes
        ident = f"#{anchor_id}" if anchor_id else ""
        self._emit(f"{'#' * (level + 1)} {self.inline(title, i, plain=True)} {{{ident} .unnumbered}}"
                   .replace("{ ", "{"))

    # ------------------------------------------------------------------ blocks
    def _open(self, m: re.Match, i: int):
        colons, spec = m.group(1), m.group(2)
        s = _SPEC.match(spec)
        if not s or s.group(1) not in KINDS:
            word = spec.split()[0]
            self.fault(i, "S004", f"::: {word} is not a block of the format",
                       f"the blocks are {', '.join(KINDS)}")
            self._stack.append(_Open("unknown", start=i, close=colons))
            self._emit(f"{colons} {{.unknown}}")
            return
        kind, key, name, a = s.group(1), s.group(2) or "", s.group(3), attrs(s.group(4) or s.group(5) or "")
        k = KINDS[kind]
        if key and k.prefix and key.split(":")[0] != k.prefix and not (kind == "answer" and key.startswith("exr:")):
            what = "name" if k.refers else "have"
            also = " or exr:..." if kind == "answer" else ""
            self.fault(i, "R001", f"a {kind} must {what} a label {k.prefix}:...{also}, not {key}")
        if k.refers and not key:
            of = "check or problem" if kind == "answer" else "block"
            self.fault(i, "S004", f"::: {kind} needs the label of its {of}")
        inside = self._stack[-1].kind if self._stack else ""
        if kind == "safety" and inside != "lab":
            self.fault(i, "S004", "a safety block belongs inside a lab", "put it in the ::: lab block it is for")
        elif inside and kind not in ("proof", "figure", "informal", "note", "safety"):
            self.fault(i, "S004", f"a {kind} block cannot be inside a {inside} block")
        o = _Open(kind, key, label_id(key) if key and not k.refers else "", start=i, close=colons,
                  out_at=len(self._out), attrs=a)
        if kind in blocks.PHYSICS and not self.collect:
            o.block = blocks.Block(kind, key, a, self._path, self._line0 + i, parent=inside, lang=self.text_lang)
            self.blocks.append(o.block)
            outer = next((x.block for x in reversed(self._stack) if x.block is not None), None)
            if outer is not None:
                outer.inner.append(o.block)
        self._stack.append(o)
        getattr(self, f"_open_{kind}", self._open_box)(o, name, k, i)

    def _anchor(self, o: _Open, number: str) -> str:
        if not o.anchor:
            o.anchor = f"{o.kind}-{(self.chap or 'front').lower()}-{number or self._n['anon']}".replace(".", "-")
            self._n["anon"] += 1
        return o.anchor

    def _numbered(self, o: _Open, k: Kind, i: int) -> str:
        num = self.number(k.counter)
        if o.label:
            if self.collect:
                self.register(o.label, o.kind, num, o.anchor, i)
        self._anchor(o, num)
        return num

    def _head_text(self, word: str, number: str, name: str | None, i: int, extra: str = "") -> str:
        t = f"{word} {number}".strip() + extra
        if name:
            t += f" ({self.inline(name, i, plain=True)})"
        return t + "."

    def _open_statement(self, o: _Open, name: str | None, k: Kind, i: int):
        num = self._numbered(o, k, i)
        if "lean" in o.attrs and k.formal:
            self.lean_reasons.append((o.label, o.attrs["lean"], self._path, self._line0 + i))
        if k.formal and not self.collect:
            self.formal.append(Formal(o.kind, o.label, o.attrs.get("lean"), self._path, self._line0 + i))
        if name and o.kind in ("theorem", "algorithm"):
            self._place(index.name_hit(name), o.anchor, i)
        head = f"[{self._head_text(self.s(f'kind.{o.kind}'), num, name, i)}]{{latex-cmd=\"phbsthead\"}}"
        if o.kind == "algorithm":
            self._emit(f"[]{{#{o.anchor}}}{head}")
            self._emit("")
            return
        self._emit(f"{o.close} {{#{o.anchor} .stmt .{o.kind} latex-env=\"{k.env}\"}}")
        o.head = head

    _open_definition = _open_theorem = _open_proposition = _open_lemma = _open_corollary = _open_statement
    _open_example = _open_remark = _open_algorithm = _open_statement
    _open_law = _open_model = _open_derivation = _open_estimate = _open_experiment = _open_statement

    def _numbered_box(self, o: _Open, name: str | None, k: Kind, i: int, extra: str = "") -> None:
        """A lab or a simulation: a box with a number from the counter of the statements in its title."""
        num = self._numbered(o, k, i)
        title = self._head_text(self.s(f"kind.{o.kind}"), num, name, i)[:-1]
        self._box(o, o.kind, title, extra)

    def _meta(self, parts: list[str]):
        """The line under the title of a box: the kind of a lab, its kit, the program of a simulation."""
        if parts:
            self._emit(f"[{' · '.join(parts)}]{{.boxmeta latex-cmd=\"phbboxmeta\"}}")
            self._emit("")

    def _open_lab(self, o: _Open, name: str | None, k: Kind, i: int):
        self._numbered_box(o, name, k, i)
        a = o.attrs
        kind, kit, adult = a.get("kind", ""), a.get("kit", ""), a.get("adult", "")
        if kind not in blocks.LAB_KINDS:
            kinds = f"{', '.join(blocks.LAB_KINDS[:-1])} or {blocks.LAB_KINDS[-1]}"
            self.fault(i, "S004", f"a lab needs kind={kinds}" + (f", not {kind}" if kind else ""),
                       "as {kind=home kit=phone}")
        if kit and kit not in blocks.KITS:
            self.fault(i, "S004", f"the kit of a lab is one of {', '.join(blocks.KITS)}, not {kit}")
        if kind == "data" and not a.get("data"):
            self.fault(i, "S004", "a data lab names its data set, as {kind=data data=horizons-mars}")
        if adult and adult not in blocks.YES + blocks.NO:
            self.fault(i, "S004", f"adult= of a lab is true or false, not {adult}")
        parts = [self.s(f"lab.{kind}")] if kind in blocks.LAB_KINDS else []
        if kit in blocks.KITS:
            parts.append(self.s(f"kit.{kit}"))
        if kind == "data" and a.get("data"):
            parts.append(self.s("lab.data_set", name=f"`{a['data']}`"))
        if adult in blocks.YES:
            parts.append(self.s("lab.adult"))
        self._meta(parts)

    def _open_simulation(self, o: _Open, name: str | None, k: Kind, i: int):
        self._numbered_box(o, name, k, i, self._interactive(o, i))
        prog = o.attrs.get("sim", "")
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", prog):
            self.fault(i, "S004", "a simulation names its program in sims/, as {sim=orbit}")
        else:
            self._meta([self.s("sim.program", path=f"`sims/{self.volume.code}/{prog}`")])

    def _open_safety(self, o: _Open, name: str | None, k: Kind, i: int):
        self._box(o, "safety", self.s("kind.safety"))

    def _open_state(self, o: _Open, name: str | None, k: Kind, i: int):
        if o.label:
            self.register(o.label, o.kind, "", o.anchor, i)
        date = o.attrs.get("date", "")
        title = self.s("state.title", date=date) if date else self.s("kind.state")
        if name:
            title += f" ({self.inline(name, i, plain=True)})"
        self._box(o, "state", title)

    def _open_exercise(self, o: _Open, name: str | None, k: Kind, i: int):
        num = self._numbered(o, k, i)
        lvl = o.attrs.get("level", "")
        level = int(lvl) if lvl.isdigit() and int(lvl) in LEVELS else 0
        if not level:
            self.fault(i, "S004", "a problem needs a level from 1 to 3, as {level=2}")
        kind = o.attrs.get("kind", "")
        if kind not in PROBLEM_KINDS:
            self.fault(i, "S004", f"a problem needs a kind, one of {', '.join(PROBLEM_KINDS)}, as {{kind=data}}"
                       + (f", not {kind}" if kind else ""))
        for w in ("lean", "compute"):
            if w in o.attrs and o.attrs[w] not in blocks.YES + blocks.NO:
                self.fault(i, "S004", f"{w}={o.attrs[w]} on a problem must be true or false")
        sim = o.attrs.get("sim", "")
        if "sim" in o.attrs and not blocks.SLUG.match(sim):
            self.fault(i, "S004", f"sim={sim} on a problem must name a simulation, as {{sim=orbit}}")
        elif sim and not self.collect and not os.path.isdir(blocks.sim_dir(self.root, self.volume.code, sim)):
            what = f"the problem {o.label}" if o.label else "a problem"
            self.fault(i, "E006", f"{what} uses sim={sim}, but sims/{self.volume.code}/{sim}/ does not exist",
                       "write the simulation first, or name one that exists")
        src = o.attrs.get("source", "")
        if src and src not in self.refs:
            self.fault(i, "R005", f"the source {src} of the exercise is not in refs/")
        if src and src not in self.cited and src in self.refs:
            self.cited.append(src)
            self.cited_all.add(src)
        yes = ("true", "yes")
        ex = Exercise(o.label, num, level, src, o.attrs.get("lean") in yes, o.attrs.get("compute") in yes,
                      self._path, self._line0 + i, kind=kind, sim=sim)
        if not self.collect:
            self.exercises.append(ex)
            self._solved(ex, i)
        stars = self.s("exercise.stars", level=level) if level else ""
        marks = "".join(f" ({self.s(f'exercise.{w}')})" for w, on in (("lean", ex.lean), ("compute", ex.compute)) if on)
        head = self._head_text(self.s("kind.exercise"), num, name, i, (f" {stars}" if stars else "") + marks)
        self._emit(f"{o.close} {{#{o.anchor} .exercise latex-env=\"{k.env}\"}}")
        o.head = f"[{head}]{{latex-cmd=\"phbsthead\"}}"

    def _solved(self, ex: Exercise, i: int):
        """E005: a problem has an answer in solutions.md; a problem of level 1 or 2 has a solution, and a problem of
        level 3 has a hint. A problem with no answer is a fault only with ANSWER_IS_FAULT (phb v0.2.0 on)."""
        if not ex.label or not ex.level:
            return
        got = self.state.solved.get(ex.label, set())
        other = "solution" if ex.level < 3 else "hint"
        if other not in got:
            self.fault(i, "E005", f"the problem {ex.label} (level {ex.level}) has no {other} in solutions.md",
                       "each problem has an answer; levels 1 and 2 have a solution, level 3 a hint")
        if "answer" not in got:
            say = self.fault if ANSWER_IS_FAULT else self.warn
            say(i, "E005", f"the problem {ex.label} (level {ex.level}) has no answer in solutions.md",
                f"add ::: answer {ex.label} with the result to solutions.md, before its solution or hint")

    def _open_figure(self, o: _Open, name: str | None, k: Kind, i: int):
        num = self._numbered(o, k, i)
        prog = o.attrs.get("fig", "")
        if not prog:
            self.fault(i, "S004", "a figure needs the name of its program, as {fig=a1-planes-meet}")
        elif not self.collect:
            self.figures.append(prog)
            if o.label and self.role != "index" and o.label not in self.seen:
                self.warn(i, "R004", f"the figure {o.label} comes before the text refers to it",
                          f"refer to it with @{o.label} before the figure")
            if not _figure_exists(self.root, self.volume.code, prog):
                self.fault(i, "F001", f"the figure program figs/{self.volume.code}/{prog}.py does not exist")
        base = os.path.join(self.figdir, prog)
        if self.fig_variant and self.text_lang != "en" and any(
                os.path.exists(base + self.fig_variant + e) for e in (".pdf", ".png")):
            base += self.fig_variant     # the picture with the labels of the language (phb figs --lang)
        pdf = next((base + e for e in (".pdf", ".png") if os.path.exists(base + e)), base + ".pdf")
        svg = next((base + e for e in (".svg", ".png") if os.path.exists(base + e)), base + ".svg")
        if self.fig_variant and self.text_lang != "en" and not base.endswith(self.fig_variant):
            # not in the cache (phb figs does not draw a picture that is current by its record): the web pages take
            # the picture of the language beside the program
            beside = os.path.join(self.root, "figs", self.volume.code, prog + self.fig_variant)
            svg = next((beside + e for e in (".svg", ".png") if os.path.exists(beside + e)), svg)
        width = o.attrs.get("width", "")
        try:
            w = float(width) if width else 0.8
        except ValueError:
            self.fault(i, "S004", f"the width {width} of a figure must be a number from 0.1 to 1")
            w = 0.8
        word = self.s("kind.figure")
        alt = self._alt(o, prog, i) if prog else ""
        alt_attr = ' alt="' + alt.replace("\\", "\\\\").replace('"', '\\"') + '"' if alt else ""
        self._emit(f"{o.close} {{#{o.anchor} .phbfig num=\"{num}\" word=\"{word}\" pdf=\"{pdf}\" svg=\"{svg}\" "
                   f"name=\"{prog}\" width=\"{w:g}\"{alt_attr}{self._interactive(o, i)}}}")

    def _alt(self, o: _Open, prog: str, i: int) -> str:
        """The alt text of a figure: alt= on the block, else the alt of its program (@figure(..., alt=ALT)), as the
        record of the picture figs/<code>/<name>.svg has it. In a translated file the alt of the program comes from
        the sidecar of the program, i18n/<folder>/figs/<code>/<file>.yaml, as the other words of the figure do.
        F006 (a warning until M1 is released, then a fault): a figure with no alt text."""
        own = norm_space(o.attrs.get("alt", ""))
        if own:
            return own
        from . import figs
        code = self.volume.code
        rec = next((r for r in (figs.read_record(os.path.join(self.root, "figs", code, prog + e))
                                for e in (".svg", ".png")) if r), None) or {}
        alt = norm_space(str(rec.get("alt") or ""))
        what = f"the figure {o.label}" if o.label else f"the figure {prog}"
        if not alt:
            if not self.collect:
                self.warn(i, "F006", f"{what} has no alt text: no alt= on the block and no alt in its program",
                          "add alt=\"...\" to the block, or alt=ALT to @figure(...) in its program and draw it again")
            return ""
        if self.text_lang == "en" or not self.fig_variant:
            return alt
        from .figlib import i18n
        if self._programs is None:
            self._programs = {p.name: p.path for p in figs.programs(self.root, code)}
        path = self._programs.get(prog)
        side = i18n.sidecar(self.root, self.fig_variant[1:], path) if path else ""
        words = i18n.load(side) if side else {}
        if words.get(i18n.norm(alt)):
            return words[i18n.norm(alt)]
        if not self.collect:
            rel = os.path.relpath(side, self.root).replace(os.sep, "/") if side else f"the sidecar of {prog}"
            self.warn(i, "F006", f"{what} has no alt text in {self.text_lang}: {rel} does not translate the alt of "
                      "its program", "add the alt text of the program and its translation to the sidecar, or alt= "
                      "to the block")
        return alt

    def _interactive(self, o: _Open, i: int) -> str:
        """The attribute interactive="name" of a figure or a simulation that the site shows as a moving figure, after
        the check of the name (S004 for its form, K006 for the registry of phb). A name that is not in the registry is
        a planned moving figure: a warning (a fault with PLANNED_MOVING_IS_FAULT), and no attribute, so that the page
        shows the still picture of the figure and the box of the simulation with its text."""
        name = o.attrs.get("interactive", "")
        if "interactive" not in o.attrs:
            return ""
        if not blocks.SLUG.match(name):
            self.fault(i, "S004", f"interactive= names a moving figure in lower case with hyphens, not {name!r}",
                       "as {interactive=orbit}")
            return ""
        known = blocks.moving_figures(self.root)
        if name not in known:
            say = self.fault if PLANNED_MOVING_IS_FAULT else self.warn
            say(i, "K006", f"the moving figure {name} is planned: there is no interactive/{name}/ yet, so the site "
                "shows the still picture", f"add interactive/{name}/ with a figure.yaml and a figure.js "
                "(docs/figures.md)")
            return ""
        return f' interactive="{name}"'

    def _box(self, o: _Open, kind: str, title: str, extra: str = ""):
        k = KINDS[kind]
        ident = f"#{o.anchor} " if o.anchor else ""
        title = title.replace('"', "&quot;")
        self._emit(f"{o.close} {{{ident}.box .{kind} latex-env=\"{k.env}\" title=\"{title}\"{extra}}}")

    def _open_box(self, o: _Open, name: str | None, k: Kind, i: int):
        """pitfall, check, informal and misconception: a box with a title."""
        if o.label:
            self.register(o.label, o.kind, "", o.anchor, i)
        title = self.s(f"kind.{o.kind}")
        if name:
            title += f" ({self.inline(name, i, plain=True)})"
        self._box(o, o.kind, title)

    def _open_note(self, o: _Open, name: str | None, k: Kind, i: int):
        who = o.attrs.get("for", "")
        if who not in NOTES:
            self.fault(i, "S004", "a note needs for=parents, for=teachers or for=history")
            who = "history"
        title = self.s(f"note.{who}")
        if name:
            title += f" ({self.inline(name, i, plain=True)})"
        self._box(o, "note", title)

    def _open_proof(self, o: _Open, name: str | None, k: Kind, i: int):
        self._emit(f"{o.close} {{.proof latex-env=\"phbproof\"}}")
        title = self.inline(name, i, plain=True) if name else self.s("kind.proof")
        o.head = f"[{title}.]{{.prooftitle latex-cmd=\"phbprooftitle\"}}"

    def _open_lean(self, o: _Open, name: str | None, k: Kind, i: int):
        if o.label and o.label.split(":")[0] not in TIED:
            self.fault(i, "R001", f"a lean box names a statement, not {o.label}")
        self._box(o, "lean", self.s("kind.lean"))
        if o.label and not self.collect:
            self.boxes.append((o.label, self._path, self._line0 + i))
        if o.label and not self.collect and o.label not in self.labels:
            self.fault(i, "R002", f"the lean box names {o.label}, which is no label")
        d = self.state.lean.get(o.label)
        if d is None:
            self._emit(self.s("lean.missing", label=o.label))
            return
        self._emit(self.s("lean.name", name=f"`{d.get('name', '')}`"))
        self._emit("")
        self._emit("```lean")
        self._out += str(d.get("statement", "")).split("\n")
        self._emit("```")
        self._emit("")
        done = "sorryAx" not in (d.get("axioms") or [])
        self._emit(self.s("lean.complete" if done else "lean.open"))

    def _open_answer(self, o: _Open, name, k, i):
        self._out_of_text(o, i)

    _open_solution = _open_hint = _open_answer

    def _out_of_text(self, o: _Open, i: int):
        if self.role != "solutions" and not self.collect:
            self.fault(i, "S004", f"a {o.kind} block belongs in solutions.md")
        if o.kind == "answer" and not o.label.startswith("exr:"):
            if self.collect:
                self.state.answered.add(o.label)
        elif self.collect:
            got = self.state.solved.setdefault(o.label, set())
            if o.kind in got:
                self.diags.fault(self._path, self._line0 + i, 1, "E002", f"the exercise {o.label} has two {o.kind}s")
            got.add(o.kind)

    # ------------------------------------------------------------------ the end of a block
    def _close(self, i: int):
        o = self._stack.pop()
        if o.head:                       # a block with no body: the head stands alone
            self._out.append(o.head)
            o.head = ""
        if o.kind == "algorithm":
            self._algorithm(o)
            return
        if o.kind == "quantities":
            self._quantities(o)
            return
        if o.kind in OUT_OF_TEXT:
            self._take_out(o, i)
            return
        if o.kind == "proof":
            self._qed()
        if o.kind == "exercise" and o.label:
            self._links([("answer", f"ans-{label_id(o.label)}"), ("solution", f"sol-{label_id(o.label)}"),
                         ("hint", f"hint-{label_id(o.label)}")], self.state.solved.get(o.label, set()))
            if not self.collect and self.exercises:
                self.exercises[-1].text = "\n".join(self._out[o.out_at:])
        if o.kind == "check" and o.label and o.label in self.state.answered:
            self._links([("answer", f"ans-{label_id(o.label)}")], {"answer"})
        self._out.append(o.close)

    def _links(self, targets: list[tuple[str, str]], have: set[str]):
        links = [f"[{self.s(f'kind.{k}')}](#{a}){{.pageref}}" for k, a in targets if k in have]
        if links:
            self._out += ["", f"[{' · '.join(links)}]{{latex-cmd=\"phbsolrefs\"}}"]

    def _algorithm(self, o: _Open):
        self._out.append(f"{o.close} {{.algorithm latex-env=\"phbalgo\"}}")
        for j, ln in enumerate(o.body):
            m = _ALG_LINE.match(ln)
            if not m:
                self._out.append(self.inline(ln, o.start + 1 + j))
                continue
            num, bars, text = m.groups()
            self._dollars(text, o.start + 1 + j)
            cm = ""
            if " ▷ " in text:
                text, c = text.split(" ▷ ", 1)
                cm = f" [{self.inline(c, o.start + 1 + j)}]{{.cm latex-cmd=\"phbalcm\"}}"
            self._out.append(f"[{num}]{{.ln depth=\"{bars.count('|')}\"}}{self.inline(text, o.start + 1 + j)}{cm}")
            self._out.append("")
        self._out.append(o.close)

    def _open_quantities(self, o: _Open, name, k, i):
        if self.role != "back":
            self.fault(i, "S004", "a quantities block belongs in a file of 99-back/")
        if name or o.attrs:
            self.fault(i, "S004", "a quantities block has no title and no attributes: write ::: quantities")

    def _quantities(self, o: _Open):
        """The table of the quantities of the volume, in place of the empty block."""
        if any(ln.strip() for ln in o.body):
            self.fault(o.start, "S004", "a quantities block is empty: phb fills it from quantities.yaml")
        if self.collect or self.role != "back":
            return
        got = self.quantities() if self.quantities is not None else ""
        if got:
            self._out += ["", got]

    def _take_out(self, o: _Open, i: int):
        """Convert a solution, a hint or an answer for the appendix or the end of the chapter."""
        if self.collect:
            return
        if o.kind == "answer" and not o.label.startswith("exr:"):
            lab = self.labels.get(o.label)
            if lab is None:
                self.fault(o.start, "R002", f"the answer names {o.label}, which is no check")
                return
            number, stars, target = lab.section, "", lab.anchor
        else:
            lab = self.labels.get(o.label)
            if lab is None or lab.kind != "exercise":
                self.fault(o.start, "R002", f"the {o.kind} names {o.label}, which is no exercise")
                return
            ex = next((e for e in self.exercises if e.label == o.label), None)
            number, target = lab.number, lab.anchor
            stars = self.s("exercise.stars", level=ex.level) if ex and ex.level else ""
        prefix = {"answer": "ans", "solution": "sol", "hint": "hint"}[o.kind]
        anchor = f"{prefix}-{label_id(o.label)}"
        keep = (self._out, self._stack, self._display, self.role, self._line0, self._taken)
        self._line0, self._taken = self._line0 + o.start + 1, True
        body = self.text("\n".join(o.body))
        self._out, self._stack, self._display, self.role, self._line0, self._taken = keep
        block = Block(o.kind, number, target, anchor, stars, self.chap, body)
        (self.answers if o.kind == "answer" and not o.label.startswith("exr:") else self.solutions).append(block)

    def _qed(self):
        """Put the end mark of a proof at the end of its last paragraph, or on a line of its own after a display,
        a list or a block."""
        out = self._out
        j = len(out) - 1
        while j >= 0 and not out[j].strip():
            j -= 1
        last = out[j] if j >= 0 else ""
        mark = "[∎]{.qed latex-cmd=\"phbqed\"}"
        if j >= 0 and last.strip() and not re.match(r"^\s*(\$\$|[-*+] |\d+\. |```|~~~|:::|\||#)", last) \
                and not last.rstrip().endswith("$$"):
            out[j] = last.rstrip() + " " + mark
        else:
            out += ["", mark]


def glue(head: str, text: str) -> str:
    """Put a head in front of the first paragraph of a text, or on its own line when the text starts with a display,
    a list or a block."""
    body = text.strip("\n")
    if body and not re.match(r"^\s*(\$\$|[-*+] |\d+\. |```|~~~|:::|\||#|\[\]\{#|>)", body):
        return f"{head} {body}"
    return f"{head}\n\n{body}"


def norm_space(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _figure_exists(root: str, code: str, name: str) -> bool:
    """A program figs/<code>/<name>.py, or a module of figs/<code>/ that registers <name> with @figure."""
    if os.path.exists(os.path.join(root, "figs", code, name + ".py")):
        return True
    from .figs import known
    return name in known(root, code)
