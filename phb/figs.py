"""Draw the figures: figs/<code>/<name>.py to figs/<code>/<name>.svg beside the program, and to
.cache/figs/<code>/<name>.pdf and <name>.svg for the build.

A figure program is a Python file in one of three forms:

    def tikz() -> str            the body of a tikzpicture, in the fonts and colours of the book
    def draw(base: str) -> None  writes base.pdf and base.svg (or base.png) itself, for example with matplotlib
    @figure("name", size=...)    one or more figures of the library phb.figlib (see docs/figures.md)

The first two forms make one figure, named after the file. A module with the decorator makes one figure for each
decorated function, named in the decorator. Files whose names start with "_" are helpers.

The TikZ figures of a volume are compiled in standalone documents with Tectonic, one figure per page and at most
CHUNK figures per document, and the documents run fig_jobs() at a time (chunks()). pdfseparate splits the pages into
<name>.pdf, and pdftocairo makes <name>.svg. The cache keeps <name>.hash, the sha256 of the
program, of the helpers of its folder, of the preamble and of the library, so a figure is drawn again only when one
of them changes. Each drawing also goes to a store outside the clone, keyed by that hash (store_dir()), so that
each clone of the handbook on a computer takes the figures that did not change from there. `phb figs` also leaves out a
figure that neither has when the picture beside the program is current by its record (_keep()); the builds draw it.

The picture beside the program, figs/<code>/<name>.svg, is the SVG of the cache made small (numbers rounded) and
stamped with a <metadata id="m3-figure"> element: the name, the source path, the function, the labels of the
figure blocks that use it, and the sha256 of its source (the program and the helpers). The PDF of the cache carries
the same record in its document information (M3Figure, and the source in Subject). Two runs give the same bytes.
F003 of `phb check` compares the sha256 of the picture with the source, and the labels of its record with the
labels of the figure blocks of the text (label_drift()).
"""

from __future__ import annotations

import ast
import contextlib
import glob
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from . import tools

FONT = r"""\usepackage{fontspec}
\usepackage{amsmath}
\usepackage[warnings-off={mathtools-colon,mathtools-overbracket}]{unicode-math}
\setmainfont{LibertinusSerif}[Extension=.otf,UprightFont=*-Regular,ItalicFont=*-Italic,BoldFont=*-Bold,BoldItalicFont=*-BoldItalic]
\setsansfont{LibertinusSans}[Extension=.otf,UprightFont=*-Regular,ItalicFont=*-Italic,BoldFont=*-Bold]
\setmathfont{LibertinusMath-Regular.otf}
"""
META = "m3-figure"      # the id of the <metadata> element of the SVG, and (as M3Figure) the key of the PDF


def preamble(code: str) -> str:
    from .figlib.style import preamble_colours

    return ("\\documentclass[tikz,border=2pt]{standalone}\n" + FONT + "\\usepackage{xcolor}\n"
            "\\usetikzlibrary{arrows.meta,calc,positioning,decorations.pathreplacing}\n" + preamble_colours(code))


def document(code: str, pictures: list[str]) -> str:
    pics = [p if "\\begin{tikzpicture}" in p else f"\\begin{{tikzpicture}}\n{p}\n\\end{{tikzpicture}}"
            for p in pictures]
    return preamble(code) + "\\begin{document}\n" + "\n".join(pics) + "\n\\end{document}\n"


@dataclass
class Program:
    code: str      # the volume
    name: str      # the name of the figure
    path: str
    function: str = ""     # the decorated function, in the decorator form
    line: int = 1          # the line of the decorator, or 1

    @property
    def folder(self) -> str:
        return os.path.dirname(self.path)

    def source(self, root: str) -> str:
        """The place of the program from the root of the handbook, as path:line, with the function in the decorator
        form: figs/A1/a1-planes.py:12 (function planes)."""
        rel = os.path.relpath(self.path, root).replace(os.sep, "/")
        return f"{rel}:{self.line}" + (f" (function {self.function})" if self.function else "")


PROGRAM = re.compile(r"^(?:@(?:\w+\.)?figure\(|def (?:tikz|draw)\()", re.M)
# The arguments of @figure may go on to indented lines (a long alt text), and other decorators may follow.
DECORATOR = re.compile(r"""^@(?:\w+\.)?figure\(\s*["']([A-Za-z0-9][\w-]*)["'][^\n]*\n(?:[ \t][^\n]*\n|@[^\n]*\n)*"""
                       r"""def\s+(\w+)""", re.M)


def scan(path: str, code: str) -> list[Program]:
    """The figures of one program file, from its text (no Python runs): the decorated functions, or the file."""
    text = open(path, encoding="utf-8").read()
    found = [Program(code, m.group(1), path, m.group(2), text.count("\n", 0, m.start()) + 1)
             for m in DECORATOR.finditer(text)]
    return found or [Program(code, os.path.basename(path)[:-3], path)]


def programs(root: str, code: str = "all") -> list[Program]:
    out = []
    for d in sorted(glob.glob(os.path.join(root, "figs", "*"))):
        c = os.path.basename(d)
        if not os.path.isdir(d) or (code != "all" and c not in code.split(",")):
            continue
        files = sorted(glob.glob(os.path.join(d, "*.py")))
        imported = set().union(*(_imports(f) for f in files)) if files else set()
        for f in files:
            name = os.path.basename(f)[:-3]
            if name.startswith("_") or (name in imported and not PROGRAM.search(open(f, encoding="utf-8").read())):
                continue                    # a helper module of the folder, not a figure
            out += scan(f, c)
    return out


def known(root: str, code: str) -> set[str]:
    """The names of the figures of volume `code`."""
    return {p.name for p in programs(root, code)}


def cache_dir(root: str, code: str) -> str:
    return os.path.join(root, ".cache", "figs", code)


def store_dir() -> str:
    """The store of drawn figures that every clone of the handbook on this computer shares: $PHB_FIG_DIR, else
    $XDG_CACHE_HOME/phb/figs (~/.cache/phb/figs). An entry is <stamp[:2]>/<stamp>/ with the drawing (fig.pdf, fig.svg
    or fig.png) as the program gave it, before the record of the labels goes into the PDF. The stamp has the name of
    the figure, its program and helpers, the preamble, phb.figlib and the renderer, so a clone that is new, or that
    lost its .cache/, takes each figure that did not change from the store. An entry also keeps alt.txt, the alt
    text that the program gives (store_alt()), so that a figure from the store needs no run of its program, and
    fig.ticks when the only text of the picture is tick numbers (mark_ticks())."""
    return os.environ.get("PHB_FIG_DIR") or os.path.join(
        os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "phb", "figs")


FIG_EXTS = (".pdf", ".svg", ".png", ".ticks")


def fig_jobs() -> int:
    """The drawings at once (tectonic and matplotlib use one core each): $PHB_FIG_JOBS, else $PHB_JOBS, else the
    cores. Many runs of `phb figs` or `phb build` on one computer each take this many processes, so each run can set
    a small number. A value that is not a positive whole number counts as not set."""
    for name in ("PHB_FIG_JOBS", "PHB_JOBS"):
        v = os.environ.get(name, "").strip()
        if v.isdigit() and int(v) > 0:
            return int(v)
    return max(1, os.cpu_count() or 4)


_CLONE = None


def copy(src: str, dst: str) -> None:
    """Copy src to dst. On macOS (APFS) the copy is a clone: it shares the blocks of src until one of the two
    changes, so a clone of the handbook that takes its figures from the store takes no new space for them."""
    global _CLONE
    if sys.platform == "darwin":
        if _CLONE is None:
            try:
                import ctypes
                _CLONE = ctypes.CDLL(None, use_errno=True).clonefile
            except (OSError, AttributeError):
                _CLONE = False
        if _CLONE:
            with contextlib.suppress(FileNotFoundError):
                os.remove(dst)
            if _CLONE(os.fsencode(src), os.fsencode(dst), 0) == 0:
                return
    shutil.copyfile(src, dst)


def to_store(base: str, key: str) -> None:
    """Keep the drawing base.pdf/.svg/.png under its stamp in the store (once; a failure to write is no fault)."""
    d = os.path.join(store_dir(), key[:2], key)
    have = [e for e in FIG_EXTS if os.path.exists(base + e)]
    if os.path.isdir(d):
        with contextlib.suppress(OSError):
            os.utime(d)      # in use: the prune keeps it
        return
    if not have:
        return
    try:
        os.makedirs(os.path.dirname(d), exist_ok=True)
        tmp = tempfile.mkdtemp(prefix=".new-", dir=os.path.dirname(d))
        for e in have:
            copy(base + e, os.path.join(tmp, "fig" + e))
        os.rename(tmp, d)
    except OSError:
        shutil.rmtree(locals().get("tmp", ""), ignore_errors=True)


def from_store(base: str, key: str) -> bool:
    """Copy the drawing of the stamp from the store to base.*; False when the store does not have it."""
    d = os.path.join(store_dir(), key[:2], key)
    files = [e for e in FIG_EXTS if os.path.exists(os.path.join(d, "fig" + e))]
    if not any(e in files for e in (".pdf", ".png")):
        return False
    os.makedirs(os.path.dirname(base), exist_ok=True)
    for e in FIG_EXTS:
        if e in files:
            copy(os.path.join(d, "fig" + e), base + e)
        elif os.path.exists(base + e):
            os.remove(base + e)
    with contextlib.suppress(OSError):
        os.utime(d)          # in use: the prune keeps it
    return True


def stored_alt(key: str) -> str | None:
    """The alt text kept with the drawing of the stamp, or None when the entry has none (an entry of an older phb)."""
    try:
        return open(os.path.join(store_dir(), key[:2], key, "alt.txt"), encoding="utf-8").read()
    except (OSError, UnicodeDecodeError):
        return None


def store_alt(key: str, alt: str) -> None:
    """Keep the alt text of the program with the drawing of the stamp. The stamp has the program, its helpers and
    its data, so the alt text of a stamp does not change. A failure to write is no fault."""
    d = os.path.join(store_dir(), key[:2], key)
    if not os.path.isdir(d) or os.path.exists(os.path.join(d, "alt.txt")):
        return
    try:
        fd, tmp = tempfile.mkstemp(prefix=".alt-", dir=d)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(alt)
        os.replace(tmp, os.path.join(d, "alt.txt"))
    except OSError:
        with contextlib.suppress(OSError, UnboundLocalError):
            os.remove(tmp)


def prune_store(days: int = 14, before: float = 0) -> int:
    """Remove the entries of the store that no run used in `days` days (or since the time `before`); give back the
    count removed."""
    import time
    root, n = store_dir(), 0
    cut = before or time.time() - days * 86400
    for top in glob.glob(os.path.join(root, "??")):
        for d in glob.glob(os.path.join(top, "*")):
            if os.path.isdir(d) and os.path.getmtime(d) < cut:
                shutil.rmtree(d, ignore_errors=True)
                n += 1
    return n


_IMPORTS: dict[tuple, frozenset[str]] = {}


def _imports(path: str) -> frozenset[str]:
    """The top modules a Python file imports (by its text; a file that does not parse imports nothing). Kept in a
    process by the path, size and time of the file: a check asks for the same helpers thousands of times."""
    try:
        st = os.stat(path)
    except OSError:
        return frozenset()
    key = (os.path.abspath(path), st.st_size, st.st_mtime_ns)
    if key not in _IMPORTS:
        _IMPORTS[key] = _parse_imports(path)
    return _IMPORTS[key]


def _parse_imports(path: str) -> frozenset[str]:
    try:
        tree = ast.parse(open(path, "rb").read(), path)
    except (SyntaxError, ValueError):
        return frozenset()
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            out.add(node.module.split(".")[0])
    return frozenset(out)


def helpers(p: Program, every: bool = False) -> list[str]:
    """The other Python files of the folder that the picture depends on: each module of the folder that the program
    imports (_s6.py or header.py, say), and the modules those import in turn. A new helper changes only the hashes
    of the figures that import it. With `every`, all the helpers _*.py of the folder too, as phb 0.2.16 and before
    did (see legacy_hash)."""
    out = set(glob.glob(os.path.join(p.folder, "_*.py"))) if every else set()
    todo = [p.path, *out]
    while todo:
        for m in _imports(todo.pop()):
            f = os.path.join(p.folder, m + ".py")
            if os.path.isfile(f) and f not in out and os.path.abspath(f) != os.path.abspath(p.path):
                out.add(f)
                todo.append(f)
    return sorted(out)


_STRINGS: dict[tuple, frozenset[str]] = {}
_FILES: dict[tuple, bytes] = {}
DATA_TOPS = ("data", "sims")      # the folders of the handbook whose files a program may read


def _strings(path: str) -> frozenset[str]:
    """The words of the string constants of a Python file, each constant and each part of it between slashes ("data",
    "A1", "sky.csv" of "data/A1/sky.csv"). Kept in a process by the path, size and time of the file."""
    try:
        st = os.stat(path)
        key = (os.path.abspath(path), st.st_size, st.st_mtime_ns)
        if key not in _STRINGS:
            tree = ast.parse(open(path, "rb").read(), path)
            words = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Constant) and isinstance(node.value, str) and len(node.value) < 300:
                    words.add(node.value)
                    words.update(w for w in re.split(r"[/\\]", node.value) if w)
            _STRINGS[key] = frozenset(words)
        return _STRINGS[key]
    except (OSError, SyntaxError, ValueError):
        return frozenset()


def _all_files(d: str) -> list[str]:
    out = []
    for top, dirs, names in os.walk(d):
        dirs[:] = sorted(x for x in dirs if not x.startswith(".") and x != "__pycache__")
        out += [os.path.join(top, n) for n in sorted(names) if not n.startswith(".")]
    return out


def _named(d: str, words: frozenset[str]) -> list[str]:
    """The files under the folder d that the words name. A folder or a file named by a word is taken, and the walk
    goes into each folder so named. In a folder where no word names a file or a folder (the program makes the name,
    as metal + ".csv"), each file under it is taken."""
    try:
        names = sorted(n for n in os.listdir(d) if not n.startswith(".") and n != "__pycache__")
    except OSError:
        return []
    dirs = [n for n in names if n in words and os.path.isdir(os.path.join(d, n))]
    files = [n for n in names if (n in words or os.path.splitext(n)[0] in words) and os.path.isfile(os.path.join(d, n))]
    if not dirs and not files:
        return _all_files(d)
    out = [os.path.join(d, n) for n in files]
    for n in dirs:
        out += _named(os.path.join(d, n), words)
    return out


def data_files(p: Program, every: bool = False) -> list[str]:
    """The files of data/ and sims/ of the handbook that the program or its helpers read, as the string constants of
    their text name them: os.path.join(ROOT, "data", "E1", "millikan1913", "extract", "table20.csv") names
    data/E1/millikan1913/extract/table20.csv. A part of the path that the program makes (name + ".csv") takes each
    file of the folder above it, so a change of a file that the picture may be from is never missed. Only the
    folders of data/ and sims/ that a word names count (data/E1/, sims/A1/): a label "data" takes nothing. The paths
    are from the root of the handbook (figs/<code>/ is two folders under it), with "/"."""
    words = frozenset().union(*(_strings(f) for f in [p.path, *helpers(p, every)]))
    root = os.path.dirname(os.path.dirname(os.path.abspath(p.folder)))
    out = []
    for top in DATA_TOPS:
        d = os.path.join(root, top)
        if top in words and os.path.isdir(d):
            for n in sorted(os.listdir(d)):
                if n in words and os.path.isdir(os.path.join(d, n)):
                    out += _named(os.path.join(d, n), words)
    return sorted({os.path.relpath(f, root).replace(os.sep, "/") for f in out})


def _file_hash(path: str) -> bytes:
    """The sha256 of a file, kept in a process by its path, size and time."""
    st = os.stat(path)
    key = (path, st.st_size, st.st_mtime_ns)
    if key not in _FILES:
        _FILES[key] = hashlib.sha256(open(path, "rb").read()).digest()
    return _FILES[key]


def source_hash(p: Program, every: bool = False, data: bool = True) -> str:
    """The sha256 of the program file, of the helpers that it imports (see helpers()) and of the files of data/ and
    sims/ that they read (see data_files()): what the picture beside it is from. A new table of data or a new output
    of a simulation makes the picture stale, as a change of the program does. data=False gives the hash of phb 0.1.6
    and before, with no data files (see rehash())."""
    h = hashlib.sha256(open(p.path, "rb").read())
    for f in helpers(p, every):
        h.update(os.path.basename(f).encode() + b"\0" + open(f, "rb").read())
    root = os.path.dirname(os.path.dirname(os.path.abspath(p.folder)))
    for rel in data_files(p, every) if data else []:
        h.update(b"\0data\0" + rel.encode() + b"\0" + _file_hash(os.path.join(root, rel)))
    return h.hexdigest()


def legacy_hash(p: Program) -> str:
    """The source_hash of phb 0.2.16 and before, with all the helpers _*.py of the folder. The record of a picture
    with this hash is still current, so the pictures need no new commit; `phb figs` writes the new hash."""
    return source_hash(p, every=True)


_LIBRARY: list[str] = []


def _library() -> str:
    """The sha256 of the source of phb.figlib (read once in a process)."""
    if _LIBRARY:
        return _LIBRARY[0]
    h = hashlib.sha256()
    d = os.path.join(os.path.dirname(__file__), "figlib")
    for f in sorted(glob.glob(os.path.join(d, "*.py"))):
        h.update(os.path.basename(f).encode() + b"\0" + open(f, "rb").read())
    _LIBRARY.append(h.hexdigest())
    return _LIBRARY[0]


def uses_figlib(p: Program) -> bool:
    """The program, or one of its helpers, imports phb.figlib."""
    return any(re.search(r"\bphb\.figlib\b|\bfrom\s+phb\s+import\b[^\n]*\bfiglib\b", open(f, encoding="utf-8").read())
               for f in [p.path, *helpers(p)])


_RENDERER: list[str] = []
# the count of this process, for the summary of a publish; "kept" is of run(keep=True)
COUNTS = {"drawn": 0, "reused": 0, "failed": 0, "kept": 0}


def renderer() -> str:
    """The versions of the programs that draw: tectonic (TikZ) and matplotlib."""
    if not _RENDERER:
        out = []
        try:
            out.append(subprocess.run(["tectonic", "--version"], capture_output=True, text=True).stdout.strip())
        except OSError:
            out.append("no tectonic")
        try:
            from importlib.metadata import version
            out.append("matplotlib " + version("matplotlib"))
        except Exception:       # noqa: BLE001 - no matplotlib: the programs that need it fail on their own
            out.append("no matplotlib")
        _RENDERER.append("; ".join(out))
    return _RENDERER[0]


def stamp(p: Program) -> str:
    """What the cached drawing is from: the program and its helpers, its name, the preamble of the volume, the source
    of phb.figlib when the program uses it, and the versions of tectonic and matplotlib. A change of any of them
    draws the figure again. The files of data/ and sims/ that the program reads are in the source hash, and the
    files of figs/<code>/data/ are in the stamp."""
    h = hashlib.sha256(source_hash(p).encode())
    h.update(renderer().encode())
    for f in sorted(glob.glob(os.path.join(p.folder, "data", "**", "*"), recursive=True)):
        if os.path.isfile(f):
            h.update(os.path.relpath(f, p.folder).encode() + b"\0" + open(f, "rb").read())
    h.update(p.name.encode())
    h.update(preamble(p.code).encode())
    if uses_figlib(p):
        h.update(_library().encode())
    return h.hexdigest()


def current(root: str, p: Program) -> bool:
    """The cache has the figure, drawn from this program and this style."""
    base = os.path.join(cache_dir(root, p.code), p.name)
    have = os.path.exists(base + ".pdf") or os.path.exists(base + ".png")
    return have and os.path.exists(base + ".hash") and open(base + ".hash").read() == stamp(p)


def _load(path: str, code: str):
    """Run a program file; give back the module and the figures it registered with the decorator."""
    from . import figlib
    from .figlib import style

    style.use_volume(code)
    name = "phbfig_" + re.sub(r"\W", "_", os.path.relpath(path))
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    figlib._collect = []
    sys.path.insert(0, os.path.dirname(path))      # the helpers _*.py of the folder
    keep, sys.dont_write_bytecode = sys.dont_write_bytecode, True     # no __pycache__ in figs/
    try:
        spec.loader.exec_module(mod)
        return mod, {f.name: f for f in figlib._collect}
    finally:
        folder = os.path.dirname(os.path.abspath(path))
        sys.path.remove(os.path.dirname(path))
        sys.dont_write_bytecode = keep
        figlib._collect = None
        # the helpers of this folder leave sys.modules: figs/P1/c12kit.py is not figs/A1/c12kit.py
        for k, m in list(sys.modules.items()):
            f = getattr(m, "__file__", None)
            if f and os.path.dirname(os.path.abspath(f)) == folder:
                del sys.modules[k]


CHUNK = 30        # the most pictures in one document of tectonic
MIN_CHUNK = 8     # the fewest when there are more: each run of tectonic loads the fonts again, a few seconds
_SLOTS = None     # the runs of tectonic and pdftocairo at once over all the processes of run_volumes, or None
TIKZ = "the TikZ figures"   # what needs tectonic, pdfseparate and pdftocairo, in the message of a missing tool


def chunks(items: list, jobs: int) -> list[list]:
    """Cut the pictures of a volume into documents for tectonic: at most CHUNK each, and as many as `jobs` when each
    still has MIN_CHUNK. The order of the pictures stays, so the same pictures give the same documents."""
    size = max(MIN_CHUNK, min(CHUNK, -(-len(items) // max(1, jobs))))
    return [items[i:i + size] for i in range(0, len(items), size)]


def _slot():
    """A place among the drawings at once of all the volumes (run_volumes), or no limit in one process."""
    return _SLOTS if _SLOTS is not None else contextlib.nullcontext()


def _init_slots(slots) -> None:
    global _SLOTS
    _SLOTS = slots


def _compile_doc(code: str, items: list[tuple[str, str]], outdir: str) -> list[str]:
    """Compile one document of the pictures [(name, tikz)] and put <name>.pdf in outdir; give back the names that
    failed. When the document fails, its halves are compiled again, down to the single bad pictures."""
    with tempfile.TemporaryDirectory() as tmp:
        open(os.path.join(tmp, "f.tex"), "w").write(document(code, [t for _, t in items]))
        with _slot():
            r = tools.run(["tectonic", "-X", "compile", "f.tex"], TIKZ, cwd=tmp, capture_output=True, text=True)
        if r.returncode:
            if len(items) == 1:
                print(f"figure {items[0][0]} failed:\n{(r.stdout + r.stderr)[-3000:]}", file=sys.stderr)
                return [items[0][0]]
            half = len(items) // 2     # find the bad figures by halves
            return _compile_doc(code, items[:half], outdir) + _compile_doc(code, items[half:], outdir)
        tools.run(["pdfseparate", "f.pdf", "p-%d.pdf"], TIKZ, cwd=tmp, check=True)
        for i, (name, _) in enumerate(items, 1):
            shutil.move(os.path.join(tmp, f"p-{i}.pdf"), os.path.join(outdir, f"{name}.pdf"))
    return []


def compile_tikz(code: str, items: list[tuple[str, str]], outdir: str, jobs: int = 0) -> list[str]:
    """Compile the pictures [(name, tikz)] of one volume into outdir; give back the names that failed. The pictures
    go in documents of at most CHUNK (chunks()); `jobs` is the documents and the pdftocairo runs at once
    (0: fig_jobs())."""
    if not items:
        return []
    jobs = jobs or fig_jobs()
    docs = chunks(items, jobs)
    if len(docs) == 1:
        bad = _compile_doc(code, items, outdir)
    else:
        with ThreadPoolExecutor(min(jobs, len(docs))) as ex:
            bad = [n for b in ex.map(lambda d: _compile_doc(code, d, outdir), docs) for n in b]

    def svg(name):
        with _slot():
            tools.run(["pdftocairo", "-svg", os.path.join(outdir, f"{name}.pdf"), os.path.join(outdir, f"{name}.svg")],
                      TIKZ, check=True)

    with ThreadPoolExecutor(jobs) as ex:
        list(ex.map(svg, [n for n, _ in items if n not in set(bad)]))
    return bad


def trim(png: str, pad: int = 24):
    """Cut the white margin of a raster figure, and keep a pad of white pixels round the drawing."""
    from PIL import Image, ImageChops
    im = Image.open(png).convert("RGB")
    box = ImageChops.difference(im, Image.new("RGB", im.size, (255, 255, 255))).getbbox()
    if not box:
        return
    x0, y0, x1, y1 = box
    im.crop((max(0, x0 - pad), max(0, y0 - pad), min(im.width, x1 + pad), min(im.height, y1 + pad))).save(
        png, dpi=(300, 300))


# ---------------------------------------------------------------------------------------------- where figures are used
@dataclass
class Use:
    label: str       # fig:x, or "" for a figure block with no label
    path: str        # from the root of the handbook
    line: int
    width: float = 0.8      # the width= of the block: the share of the line that the PDF gives the picture at most


FIGURE = re.compile(r"^:::+\s*figure\b(?:\s+(fig:[\w-]+))?[^\n{]*\{([^}\n]*)\}", re.M)
FIGNAME = re.compile(r"(?:^|\s)fig=([\w-]+)")
FIGWIDTH = re.compile(r"(?:^|\s)width=([\d.]+)(?=\s|$)")


def uses(root: str, code: str = "all", folder: str = "content") -> dict[str, list[Use]]:
    """For each figure name, the figure blocks of the text that use it: `::: figure fig:x {fig=name}`. folder is
    content, or i18n/<folder> for the blocks of a translation."""
    out: dict[str, list[Use]] = {}
    pattern = ["*"] if code == "all" else [f"{c.strip()}-*" for c in code.split(",")]
    for vol in sorted(x for pat in pattern for x in glob.glob(os.path.join(root, folder, pat))):
        for f in sorted(glob.glob(os.path.join(vol, "**", "*.md"), recursive=True)):
            text = open(f, encoding="utf-8").read()
            rel = os.path.relpath(f, root).replace(os.sep, "/")
            for m in FIGURE.finditer(text):
                n = FIGNAME.search(m.group(2))
                if n:
                    line = text.count("\n", 0, m.start()) + 1
                    w = FIGWIDTH.search(m.group(2))
                    try:
                        width = float(w.group(1)) if w else 0.8
                    except ValueError:
                        width = 0.8     # S004 of the converter
                    out.setdefault(n.group(1), []).append(Use(m.group(1) or "", rel, line, width))
    return out


# ---------------------------------------------------------------------------------------------- the size of the labels
LABEL_PT = 9.0                  # the least size of a label (figlib.style.LABEL_MIN)
TICK_PT = 8.0                   # the least size of a number on a tick (figlib.style.TICK_MIN)
SLACK_PT = 0.1                  # a label of 8.9 pt passes: the 2 pt border of a picture of the default size
LINE_PT = 5.35 * 72             # the text block of the PDF, figlib.style.TEXT_WIDTH, in points of 1/72 in
SVG_WIDTH = re.compile(r"<svg\b[^>]*?\swidth=\"([\d.]+)(pt)?\"")
# the text of a picture: the glyphs of pdftocairo (TikZ), or the glyph paths of matplotlib (svg.fonttype "path")
SVG_TEXT = re.compile(r'\sid="(?:glyph-?\d|[A-Z][A-Za-z]*(?:-[A-Za-z]+)?-[0-9a-f]{2,5}")')


def picture_width(path: str) -> float | None:
    """The width of a picture in points of 1/72 in, from the width of its <svg> element; None for a picture with no
    text (a picture with no labels can shrink) or with no width."""
    try:
        text = open(path, encoding="utf-8").read()
    except OSError:
        return None
    m = SVG_WIDTH.search(text[:4000])
    if not m or not SVG_TEXT.search(text):
        return None
    return float(m.group(1)) if m.group(2) else float(m.group(1)) * 0.75     # an SVG pixel is 0.75 pt


# a node of TikZ with its options and the first character of its text
NODE = re.compile(r"\bnode\s*(?:\[((?:[^\[\]]|\[[^\]]*\])*)\])?[^{};]*?\{(.)", re.S)
TICK_FONTS = ("footnotesize", "scriptsize", "tiny")


def ticks_only(t: str) -> bool:
    """True when the only text of a TikZ picture is in nodes of 8 pt or less: the numbers on the ticks, which the
    figure library sets at 8 pt (style.TICK_MIN) and each other label at 9 pt or more (style.LABEL_MIN). A node with
    no font of its own (as in a scope with a font), or with a label= or pin= option, counts as a label."""
    small = False
    for m in NODE.finditer(t):
        opts, first = m.group(1) or "", m.group(2)
        if first == "}":
            continue
        font = re.search(r"font=\\(\w+)", opts)
        if not font or font.group(1) not in TICK_FONTS or re.search(r"\b(?:label|pin)=", opts):
            return False
        small = True
    return small


def mark_ticks(base: str, t: str | None) -> None:
    """Write base.ticks when the TikZ picture t has only tick numbers as its text (ticks_only); else remove it. The
    record of the picture then says "text": "ticks", and F007 holds its text to 8 pt, not 9 pt."""
    if t is not None and ticks_only(t):
        open(base + ".ticks", "w").close()
    elif os.path.exists(base + ".ticks"):
        os.remove(base + ".ticks")


SMALL_LIST = "small-labels.yaml"
SMALL_ENTRY = re.compile(r"^([\w-]+(?:\.[A-Za-z-]+)?):\s*([0-9a-f]{12,64})\s+([\d.]+)\s*(?:#.*)?$")


@dataclass
class Allowed:
    sha: str         # the start of the sha256 of the record of the picture when it was allowed
    size: float      # the size of its labels (or tick numbers) in print then
    line: int


def small_list(root: str, code: str) -> dict[str, Allowed]:
    """The pictures of figs/<code>/ that printed their labels under 8.9 pt when F007 came (phb 0.1.7), from
    figs/<code>/small-labels.yaml: one line `<name>[.<folder>]: <sha256 of the record, 12 hex or more> <size in pt>`.
    The entry holds while the record of the picture has that hash, so it ends when the program changes and the
    figure is drawn again. phb writes no entry: a new figure is drawn at the width of its place."""
    out: dict[str, Allowed] = {}
    try:
        lines = open(os.path.join(root, "figs", code, SMALL_LIST), encoding="utf-8").read().split("\n")
    except OSError:
        return out
    for i, line in enumerate(lines, 1):
        m = SMALL_ENTRY.match(line.strip())
        if m:
            out[m.group(1)] = Allowed(m.group(2), float(m.group(3)), i)
    return out


def small_labels(root: str, code: str, suffix: str = "",
                 folder: str = "content") -> list[tuple[Use, str, float, float, float]]:
    """The figure blocks of volume `code` whose picture prints its text under the least size less 0.1 pt, as (use,
    the picture from the root, its width in points, the size of its text in print, the size as drawn). The figure
    library sets each label at 9 pt or more and a number on a tick at 8 pt or more, at the size of the figure. The
    least size is 9 pt, or 8 pt for a picture whose record says that its only text is tick numbers ("text":
    "ticks", see mark_ticks); the tick numbers of a picture with labels shrink with the labels, so the labels fail
    first. The PDF (\\phbfig of tex/physics3.sty) sets a
    picture that is wider than `width=` times the text block (5.35 in, 385.2 pt) at that width, so its labels shrink
    by the same ratio; a narrower picture keeps its size. suffix is ".vi" for the pictures of a language, with the
    blocks of the translation (folder i18n/vi); a block whose picture of the language is missing is the business of
    I006."""
    out = []
    for name, found in uses(root, code, folder).items():
        rel = f"figs/{code}/{name}{suffix}.svg"
        wide = picture_width(os.path.join(root, rel))
        if not wide:
            continue
        drawn = TICK_PT if (read_record(os.path.join(root, rel)) or {}).get("text") == "ticks" else LABEL_PT
        for u in found:
            size = drawn * min(1.0, u.width * LINE_PT / wide)
            if size < drawn - SLACK_PT:
                out.append((u, rel, wide, size, drawn))
    return out


# ---------------------------------------------------------------------------------------------- the picture beside it
@dataclass
class Record:
    name: str
    source: str
    function: str
    labels: list[str] = field(default_factory=list)
    sha256: str = ""
    alt: str = ""
    text: str = ""       # "ticks" when the only text of the picture is tick numbers (mark_ticks)
    sidecar: str = ""    # the picture of a language: the sha256 of the sidecar that translated it

    def json(self) -> str:
        d = {"name": self.name, "source": self.source, "function": self.function, "labels": self.labels,
             "sha256": self.sha256}
        if self.text:
            d["text"] = self.text
        if self.sidecar:
            d["sidecar"] = self.sidecar
        if self.alt:
            d["alt"] = self.alt
        return json.dumps(d, ensure_ascii=False, separators=(", ", ": "))


def text_labels(p: Program, used: dict[str, list[Use]]) -> list[str]:
    """The labels of the figure blocks of the text that use the program, in order."""
    return sorted({u.label for u in used.get(p.name, []) if u.label})


def sidecar_hash(root: str, p: Program, suffix: str) -> str:
    """The sha256 of the sidecar of the program for the language of suffix (".vi": i18n/vi/figs/<code>/<name>.yaml,
    as figlib.i18n.sidecar gives it), or "" when there is none."""
    rel = os.path.relpath(p.path, root).replace(os.sep, "/")
    try:
        data = open(os.path.join(root, "i18n", suffix[1:], rel[:-3] + ".yaml"), "rb").read()
    except OSError:
        return ""
    return hashlib.sha256(data).hexdigest()


def record(root: str, p: Program, used: dict[str, list[Use]], alt: str = "", suffix: str = "") -> Record:
    """The record of the picture of a program (with a suffix such as ".vi", of a language, with the hash of its
    sidecar), from the drawing in the cache."""
    rel = os.path.relpath(p.path, root).replace(os.sep, "/")
    ticks = os.path.exists(os.path.join(cache_dir(root, p.code), p.name + suffix + ".ticks"))
    return Record(p.name, rel, p.function, text_labels(p, used), source_hash(p), alt, "ticks" if ticks else "",
                  sidecar_hash(root, p, suffix) if suffix else "")


NUM = re.compile(r"-?\d+\.\d+")
METAEL = re.compile(r'<!-- figure [^\n]*-->\n<metadata id="' + META + r'">[^<]*</metadata>\n')


def _round(m: re.Match, nd: int) -> str:
    s = f"{float(m.group(0)):.{nd}f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def small_svg(svg: str) -> str:
    """The SVG of pdftocairo made smaller: numbers of paths to 2 decimals (1/100 pt), others to 3, colours as
    #rrggbb, no attributes that repeat a default, and no blank space between elements."""
    def attr(m: re.Match) -> str:
        nd = 2 if m.group(1) == "d" else 3
        return f'{m.group(1)}="' + NUM.sub(lambda k: _round(k, nd), m.group(2)) + '"'

    svg = re.sub(r'\b(d|transform|x|y|width|height|viewBox|points|stroke-width|stroke-dasharray|stroke-miterlimit|'
                 r'x1|y1|x2|y2|cx|cy|r|rx|ry)="([^"]*)"', attr, svg)
    svg = re.sub(r">\s+<", ">\n<", svg)
    # colours as #rrggbb, and no attribute that only repeats the default of SVG
    svg = re.sub(r"rgb\(\s*([\d.]+)%,\s*([\d.]+)%,\s*([\d.]+)%\)",
                 lambda m: "#" + "".join(f"{round(float(x) * 2.55):02x}" for x in m.groups()), svg)
    svg = re.sub(r' (?:stroke-linecap="butt"|stroke-linejoin="miter"|stroke-opacity="1"|fill-opacity="1"|'
                 r'fill-rule="nonzero")(?=[\s/>])', "", svg)
    # the size in points, as the newer pdftocairo writes it (a bare number would be read as pixels)
    svg = re.sub(r'(<svg\b[^>]*?\b(?:width|height)="[\d.]+)(")', r"\1pt\2", svg, count=1)
    svg = re.sub(r'(<svg\b[^>]*?\b(?:width|height)="[\d.]+)(")', r"\1pt\2", svg, count=1)
    return svg.strip() + "\n"


def stamp_svg(svg: str, rec: Record) -> str:
    """The SVG with the record of the figure as a comment and a <metadata> element after the opening <svg> tag (any
    old record is replaced)."""
    svg = METAEL.sub("", svg)
    m = re.search(r"<svg\b[^>]*>\n?", svg)
    if not m:
        raise ValueError("not an SVG")
    where = f"{rec.source}, function {rec.function}" if rec.function else rec.source
    labels = ", ".join(rec.labels) or "no label"
    text = rec.json().replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    head = (f"<!-- figure {rec.name} from {where}; {labels} -->\n"
            f'<metadata id="{META}">{text}</metadata>\n')
    end = m.end()
    return svg[:end] + ("" if svg[end - 1] == "\n" else "\n") + head + svg[end:]


def read_record(path: str) -> dict | None:
    """The record of a picture beside a program (SVG metadata or PNG text chunk), or None."""
    if path.endswith(".png"):
        try:
            from PIL import Image
            return json.loads(Image.open(path).text.get(META, "null"))
        except (OSError, ValueError):
            return None
    try:
        text = open(path, encoding="utf-8").read(400_000)
    except OSError:
        return None
    m = re.search(r'<metadata id="' + META + r'">([^<]*)</metadata>', text)
    if not m:
        return None
    try:
        return json.loads(m.group(1).replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&"))
    except ValueError:
        return None


def pdf_info(path: str, rec: Record):
    """Add the record to the document information of a PDF, as an incremental update: Title is the name, Subject
    the source, Keywords the labels, and M3Figure the record in JSON."""
    data = open(path, "rb").read()
    m = list(re.finditer(rb"startxref\s+(\d+)", data))
    if not m:
        return
    prev = int(m[-1].group(1))
    size = max(int(x) for x in re.findall(rb"/Size\s+(\d+)", data))
    root = re.findall(rb"/Root\s+(\d+\s+\d+\s+R)", data)
    if not root:
        return

    def s(t: str) -> bytes:
        b = t.encode("utf-16-be")
        return b"<FEFF" + b.hex().upper().encode() + b">"

    src = f"{rec.source}:{rec.function}" if rec.function else rec.source
    obj = (f"{size} 0 obj\n<< /Title ".encode() + s(rec.name) + b" /Subject " + s(src) + b" /Keywords "
           + s(", ".join(rec.labels)) + b" /M3Figure " + s(rec.json()) + b" >>\nendobj\n")
    if not data.endswith(b"\n"):
        data += b"\n"
    off = len(data)
    xref = len(data) + len(obj)
    tail = (f"xref\n0 1\n0000000000 65535 f \n{size} 1\n{off:010d} 00000 n \ntrailer\n<< /Size {size + 1} /Root "
            ).encode() + root[-1] + f" /Info {size} 0 R /Prev {prev} >>\nstartxref\n{xref}\n%%EOF\n".encode()
    open(path, "wb").write(data + obj + tail)


def beside(root: str, p: Program, rec: Record, suffix: str = "") -> bool:
    """Write the picture beside the program from the cache, with its record; give back True when the file changed.
    With a suffix such as ".vi", the picture of a language: <name>.vi.svg from the cache <name>.vi.svg."""
    base = os.path.join(cache_dir(root, p.code), p.name + suffix)
    out = os.path.join(p.folder, p.name + suffix)
    ext = next((e for e in (".svg", ".png") if os.path.exists(base + e)), "")
    with contextlib.suppress(OSError, ValueError):   # newer than the drawing, with the same record: nothing to do
        if ext and os.path.getmtime(out + ext) >= os.path.getmtime(base + ext) \
                and read_record(out + ext) == json.loads(rec.json()):
            return False
    if os.path.exists(base + ".svg"):
        new = stamp_svg(small_svg(open(base + ".svg", encoding="utf-8").read()), rec).encode()
        target = out + ".svg"
    elif os.path.exists(base + ".png"):
        import io

        from PIL import Image, PngImagePlugin
        info = PngImagePlugin.PngInfo()
        info.add_text(META, rec.json())
        buf = io.BytesIO()
        Image.open(base + ".png").save(buf, "PNG", pnginfo=info, dpi=(300, 300), optimize=True)
        new = buf.getvalue()
        target = out + ".png"
    else:
        return False
    if os.path.exists(target) and open(target, "rb").read() == new:
        return False
    open(target, "wb").write(new)
    return True


def stale(root: str, p: Program, suffix: str = "") -> str:
    """Why the picture beside the program is not current, or "" when it is. With a suffix such as ".vi", the picture
    of a language: its record has the hash of the sidecar too, when phb 0.1.7 or later drew it (unsealed())."""
    out = os.path.join(p.folder, p.name + suffix)
    path = next((out + e for e in (".svg", ".png") if os.path.exists(out + e)), "")
    rel = os.path.relpath(out, root).replace(os.sep, "/")
    if not path:
        return f"the picture {rel}.svg beside the program is missing"
    rec = read_record(path)
    if rec is None:
        return f"the picture {os.path.relpath(path, root)} has no record of its program"
    if rec.get("sha256") not in (source_hash(p), legacy_hash(p)):
        return (f"the picture {os.path.relpath(path, root)} was drawn from another version of its program: the "
                "sha256 in its record is not the hash of the program, its helpers and the data files that they read")
    side = sidecar_hash(root, p, suffix) if suffix else ""
    if side and rec.get("sidecar", side) != side:
        return (f"the picture {os.path.relpath(path, root)} was drawn from another version of its sidecar: the "
                "sidecar hash in its record is not the hash of the sidecar")
    return ""


def unsealed(root: str, p: Program, suffix: str) -> str:
    """The picture of a language beside the program (from the root) whose record has no hash of its sidecar, as phb
    0.1.6 and before drew it, or "". stale() cannot tell whether such a picture follows its sidecar."""
    for e in (".svg", ".png"):
        path = os.path.join(p.folder, p.name + suffix + e)
        rec = read_record(path) if os.path.exists(path) else None
        if rec is not None:
            return os.path.relpath(path, root).replace(os.sep, "/") \
                if "sidecar" not in rec and sidecar_hash(root, p, suffix) else ""
    return ""


def pictures_of(p: Program) -> list[str]:
    """The pictures beside the program: <name>.svg (or .png) and the picture of each language, <name>.vi.svg."""
    pattern = re.escape(p.name) + r"(\.[A-Za-z-]+)?\.(svg|png)"
    return [x for x in sorted(glob.glob(os.path.join(glob.escape(p.folder), glob.escape(p.name) + ".*")))
            if re.fullmatch(pattern, os.path.basename(x))]


def label_drift(p: Program, used: dict[str, list[Use]]) -> list[tuple[str, list[str], list[str]]]:
    """The pictures of the program (in English and in each language) whose record has other labels than the figure
    blocks of the text that use it: (path, labels of the record, labels of the text) for each. A picture drawn before
    its figure block had a label keeps a record with no label until `phb figs` runs again; the run writes the labels
    of the text into the records and draws nothing that did not change."""
    want = text_labels(p, used)
    out = []
    for path in pictures_of(p):
        rec = read_record(path)
        if rec is not None and rec.get("labels") != want:
            out.append((path, list(rec.get("labels") or []), want))
    return out


def legacy_pictures(p: Program) -> list[tuple[str, dict, str, str]]:
    """The pictures of a program (in each language) whose record still has the legacy_hash of phb 0.2.16, where that
    hash is not the source_hash: (path, record, old hash, new hash) for each."""
    old, new = legacy_hash(p), source_hash(p)
    if old == new:
        return []
    out = []
    for path in pictures_of(p):
        rec = read_record(path)
        if rec and rec.get("sha256") == old:
            out.append((path, rec, old, new))
    return out


def _old_pictures(root: str, p: Program) -> list[tuple[str, dict, dict]]:
    """The pictures of a program (in each language) whose record is of an older phb, and the record that phb gives
    them now: (path, record, new record). The record has the legacy_hash of phb 0.2.16 or the hash of phb 0.1.6 with
    no data files (it gets the source_hash), or it is of a picture of a language and has no hash of its sidecar, as
    phb 0.1.6 drew it (it gets the sidecar hash)."""
    new = source_hash(p)
    olds = {legacy_hash(p), source_hash(p, data=False), source_hash(p, every=True, data=False)} - {new}
    out = []
    for path in pictures_of(p):
        rec = read_record(path)
        if not rec or rec.get("sha256") not in olds | {new}:
            continue
        suffix = os.path.basename(path)[len(p.name):-4]          # ".vi" for t5-line.vi.svg, "" for t5-line.svg
        side = sidecar_hash(root, p, suffix) if suffix else ""
        now = {**rec, "sha256": new, **({"sidecar": side} if side and "sidecar" not in rec else {})}
        if now != rec:
            out.append((path, rec, now))
    return out


def rehash(root: str, code: str = "all") -> list[str]:
    """Write the record of phb now into each picture beside a program (in each language) whose record is of an older
    phb (see _old_pictures), and change nothing else in the file: the source_hash for the legacy_hash of phb 0.2.16
    or the hash of phb 0.1.6 with no data files, and the hash of the sidecar for a picture of a language with none.
    Give back the paths changed. After this, a new helper changes only the pictures of the figures that import it. A
    record of phb 0.1.6 is a fault (F003) for phb check: its picture can be from an older table of data. Rehash it
    only when the data files did not change after the picture was drawn, and the pictures of a language only when
    they follow their sidecars; else run phb figs."""
    return [os.path.relpath(path, root).replace(os.sep, "/") for p in programs(root, code)
            for path, rec, now in _old_pictures(root, p) if _write_record(path, rec, now)]


def _write_record(path: str, rec: dict, now: dict) -> bool:
    """Put the record `now` in the place of the record `rec` of a picture, and change nothing else in the file. False,
    with the file as it was, when that is not possible."""
    try:
        old, new = Record(**rec), Record(**now)
    except TypeError:                                    # a key that this phb does not know
        return False
    data = open(path, "rb").read()
    if path.endswith(".svg"):
        esc = {"&": "&amp;", "<": "&lt;", ">": "&gt;"}
        a, b = ("".join(esc.get(c, c) for c in r.json()).encode() for r in (old, new))
        data = data.replace(a, b) if data.count(a) == 1 else None
    else:
        data = _png_replace(data, old.json(), new.json())
    if data is None:
        return False
    tmp = path[:-4] + ".rehash" + path[-4:]
    open(tmp, "wb").write(data)
    if read_record(tmp) == now:                          # only the record changed
        os.replace(tmp, path)
        return True
    os.remove(tmp)
    return False


def _keep(root: str, p: Program, used: dict[str, list[Use]], suffix: str = "") -> bool:
    """The picture beside the program (with a suffix such as ".vi", of a language) is current by its record, so
    `phb figs` does not draw it for a cache that lacks it. The labels of the text and the hash of this phb go into
    its record, and an old drawing leaves the cache, so that the web pages take the picture beside the program. A
    picture with no hash of its sidecar is not kept (unsealed()), nor one of a folder with figs/<code>/data/, which
    only the stamp of the cache covers."""
    if stale(root, p, suffix) or suffix and unsealed(root, p, suffix) or os.path.isdir(os.path.join(p.folder, "data")):
        return False
    out = os.path.join(p.folder, p.name + suffix)
    path = next(out + e for e in (".svg", ".png") if os.path.exists(out + e))
    rec = read_record(path)
    now = {**rec, "labels": text_labels(p, used), "sha256": source_hash(p)}
    if now != rec and not _write_record(path, rec, now):
        return False
    base = os.path.join(cache_dir(root, p.code), p.name + suffix)
    for e in (".pdf", ".svg", ".png", ".hash", ".ticks"):
        with contextlib.suppress(FileNotFoundError):
            os.remove(base + e)
    return True


def _png_replace(data: bytes, old: str, new: str) -> bytes | None:
    """The PNG with `old` replaced by `new` in its text chunks, each with its new CRC; None when it is not a PNG."""
    import struct
    import zlib
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return None
    out, i = [data[:8]], 8
    while i + 8 <= len(data):
        n, kind = struct.unpack(">I4s", data[i:i + 8])
        body = data[i + 8:i + 8 + n]
        if kind in (b"tEXt", b"iTXt"):
            body = body.replace(old.encode(), new.encode())
        out.append(struct.pack(">I4s", len(body), kind) + body + struct.pack(">I", zlib.crc32(kind + body)))
        i += 12 + n
    return b"".join(out)


# ---------------------------------------------------------------------------------------------- the run
def _produce(p: Program, loaded: dict, base: str, alts: dict[str, str], words: dict[str, str] | None = None,
             found: list[str] | None = None, comma: bool = False) -> str | None:
    """Draw the figure of a program into base.pdf and base.svg (or base.png), or give back its TikZ picture for
    compile_tikz. With `words` (a translation map), each label of the map is in its translation, and `found` gets the
    labels that need one. With comma=True the numbers of the TikZ labels get a decimal comma."""
    from .figlib import i18n

    capture = words is not None or found is not None
    found = [] if found is None else found
    if p.path not in loaded:
        loaded[p.path] = _load(p.path, p.code)
    mod, figs = loaded[p.path]
    words = words or {}

    def tikz(t: str) -> str:
        if capture:
            found.extend(x for x in i18n.labels(t, words) if x not in found)
        t = i18n.translate(t, words) if words else t
        return i18n.decimal_comma(t) if comma else t

    def labels():
        return i18n.matplotlib_labels(words, found) if capture else contextlib.nullcontext()

    if p.function:
        f = figs.get(p.name)
        if f is None:
            raise ValueError(f"the module registers no figure {p.name}")
        alts[p.name] = f.alt
        if f.backend != "mpl":
            from .figlib import make
            return tikz(make(f))
        with labels():
            _draw_mpl(f, p.code, base)
        return None
    if hasattr(mod, "tikz"):
        return tikz(str(mod.tikz()))
    if hasattr(mod, "draw"):
        for e in (".pdf", ".svg", ".png"):
            if os.path.exists(base + e):
                os.remove(base + e)
        with labels():
            mod.draw(base)
        return None
    raise ValueError("the program has no function tikz() or draw(base), and no @figure")


def run(root: str, code: str = "all", only: str = "", jobs: int = 0, force: bool = False,
        lang: str = "", keep: bool = False) -> tuple[int, list[str]]:
    """Draw the figures that are not current in the cache, and write the pictures beside the programs. Give back the
    number drawn and the names that failed. With `lang`, draw the translated pictures instead (run_lang). With `keep`
    (phb figs), a figure that is not in the cache but whose picture beside the program is current by its record is
    not drawn (_keep), and COUNTS["kept"] counts it. A build needs the drawing in the cache, so it has no `keep`. The
    volumes of `code` ("all", or codes with commas) are drawn `jobs` at a time, each in its own process (run_volumes);
    one volume, or jobs=1, draws in this process. `jobs` 0 is fig_jobs()."""
    jobs = jobs or fig_jobs()
    codes = volume_codes(root, code)
    if jobs > 1 and len(codes) > 1:
        return run_volumes(root, codes, only, jobs, force, lang, keep)
    if len(codes) > 1:
        drawn, failed = 0, []
        for c in codes:
            d, bad = run(root, c, only, jobs, force, lang, keep)
            drawn, failed = drawn + d, failed + bad
        return drawn, failed
    return run_volume(root, codes[0] if codes else code, only, jobs, force, lang, keep)


def volume_codes(root: str, code: str = "all") -> list[str]:
    """The volumes of `code` ("all", or codes with commas) that have a folder of figure programs."""
    have = sorted(os.path.basename(d) for d in glob.glob(os.path.join(root, "figs", "*")) if os.path.isdir(d))
    return have if code == "all" else [c for c in dict.fromkeys(x.strip() for x in code.split(",")) if c in have]


def run_volumes(root: str, codes: list[str], only: str = "", jobs: int = 0, force: bool = False,
                lang: str = "", keep: bool = False) -> tuple[int, list[str]]:
    """Draw the figures of the volumes in a pool of `jobs` processes, one volume to a process at a time, the volumes
    with the most programs first, so that a large volume does not start last. The counts of the workers add to
    COUNTS. A volume whose worker could not run (no process, or a worker that died) is drawn afterwards in this
    process, where its error shows as it would without the pool. The runs of tectonic and pdftocairo of all the
    workers share `jobs` slots (_SLOTS), so a volume that is left alone at the end uses all of them; the programs
    themselves (matplotlib, the TikZ text) run one in each worker."""
    import multiprocessing
    from concurrent.futures import ProcessPoolExecutor, as_completed

    def size(c: str) -> int:
        return len(glob.glob(os.path.join(root, "figs", c, "*.py")))

    jobs = jobs or fig_jobs()
    order = sorted(codes, key=lambda c: (-size(c), c))
    workers = max(1, min(jobs, len(order)))
    drawn, failed, done = 0, [], set()
    try:
        ctx = multiprocessing.get_context("spawn")      # no fork of a parent that may hold threads or locks
        # each volume may run `jobs` documents of tectonic at once, and the slots keep the runs of all the volumes
        # to `jobs`: the last large volume then has all of them, as M1 with its 300 TikZ figures on a cold store
        slots = ctx.BoundedSemaphore(jobs)
        with ProcessPoolExecutor(workers, mp_context=ctx, initializer=_init_slots, initargs=(slots,)) as ex:
            futures = {ex.submit(_volume_job, root, c, only, jobs, force, lang, keep): c for c in order}
            for f in as_completed(futures):
                try:
                    d, bad, counts = f.result()
                except tools.MissingTool:     # the other volumes need the same program: stop them all
                    for g in futures:
                        g.cancel()
                    raise
                except Exception:       # noqa: BLE001 - the volume is drawn again in this process, below
                    continue
                done.add(futures[f])
                drawn, failed = drawn + d, failed + bad
                for k in COUNTS:
                    COUNTS[k] += counts.get(k, 0)
    except (OSError, RuntimeError):     # no processes on this computer: the volumes left are drawn here
        pass
    for c in (c for c in order if c not in done):
        d, bad = run_volume(root, c, only, jobs, force, lang, keep)
        drawn, failed = drawn + d, failed + bad
    return drawn, failed


def _volume_job(root: str, code: str, only: str, jobs: int, force: bool, lang: str, keep: bool):
    """The work of one process of run_volumes: the figures of one volume, and its counts (a process of the pool draws
    several volumes, one after the other)."""
    for k in COUNTS:
        COUNTS[k] = 0
    d, bad = run_volume(root, code, only, jobs, force, lang, keep)
    return d, bad, dict(COUNTS)


def run_volume(root: str, code: str, only: str = "", jobs: int = 0, force: bool = False,
               lang: str = "", keep: bool = False) -> tuple[int, list[str]]:
    """Draw the figures of one volume (or of `code` as programs() reads it) in this process."""
    if lang:
        return run_lang(root, lang, code, only, jobs, force, keep)
    tikz: dict[str, list[tuple[Program, str]]] = {}
    drawn, failed = 0, []
    used = uses(root, code)
    loaded: dict[str, tuple] = {}
    alts: dict[str, str] = {}
    progs = [p for p in programs(root, code) if not only or only in p.name]
    for p in progs:
        base = os.path.join(cache_dir(root, p.code), p.name)
        if not force and current(root, p):
            COUNTS["reused"] += 1
            to_store(base, stamp(p))          # a cache of an older phb fills the store
            continue
        if not force and from_store(base, key := stamp(p)):
            # the drawing of the store has no record; its alt text is in the store, else the program gives it
            alt = stored_alt(key)
            if alt is None:
                alt = _program_alt(p, loaded)
                store_alt(key, alt)
            alts[p.name] = alt
            _done(root, p, used, alts)
            COUNTS["reused"] += 1
            continue
        if keep and not force and _keep(root, p, used):
            COUNTS["kept"] += 1
            continue
        out = cache_dir(root, p.code)
        os.makedirs(out, exist_ok=True)
        try:
            t = _produce(p, loaded, base, alts)
        except Exception as e:   # a broken program: report it and go on
            print(f"figure {p.code}/{p.name}: {type(e).__name__}: {e}", file=sys.stderr)
            failed.append(f"{p.code}/{p.name}")
            continue
        if t is not None:
            tikz.setdefault(p.code, []).append((p, t))
            continue
        mark_ticks(base, None)
        to_store(base, key := stamp(p))
        store_alt(key, alts.get(p.name, ""))
        _done(root, p, used, alts)
        drawn += 1
    for c, items in tikz.items():
        out = cache_dir(root, c)
        bad = set(compile_tikz(c, [(p.name, t) for p, t in items], out, jobs))
        for p, t in items:
            if p.name in bad:
                failed.append(f"{c}/{p.name}")
            else:
                mark_ticks(os.path.join(out, p.name), t)
                to_store(os.path.join(out, p.name), key := stamp(p))
                store_alt(key, alts.get(p.name, ""))
                _done(root, p, used, alts)
                drawn += 1
    COUNTS["drawn"] += drawn
    COUNTS["failed"] += len(failed)
    # the records of the pictures beside the programs follow the text: a new label updates them
    bad = set(failed)
    for p in progs:
        if f"{p.code}/{p.name}" not in bad and current(root, p):
            beside(root, p, record(root, p, used, _alt_now(p, loaded, alts)))
    return drawn, failed


# ---------------------------------------------------------------------------------------------- other languages
def lang_folder(root: str, lang: str) -> str:
    from . import languages

    tr = languages.language(lang, root)
    if tr is None:
        raise ValueError(f"no language {lang} in i18n/languages.yaml")
    return tr.folder


def picture_langs(root: str) -> list[str]:
    """The tags of the languages whose pictures `phb figs` with no --lang draws too: each active or released language
    with a folder of sidecars, i18n/<folder>/figs/. Its pictures follow a change of a program or of a helper as the
    English ones do; a picture that is current is not drawn again."""
    from . import languages

    return [x.tag for x in languages.load(root)[1:] if x.state in ("active", "released")
            and os.path.isdir(os.path.join(root, "i18n", x.folder, "figs"))]


def lang_stamp(p: Program, side: str) -> str:
    """What a translated picture is from: what the English one is from, and its sidecar."""
    return hashlib.sha256((stamp(p) + "\0").encode() + open(side, "rb").read()).hexdigest()


def run_lang(root: str, lang: str, code: str = "all", only: str = "", jobs: int = 0,
             force: bool = False, keep: bool = False) -> tuple[int, list[str]]:
    """Draw <name>.<folder>.pdf and .svg (or .png) in the cache for each figure whose program has a sidecar in
    i18n/<folder>/figs/ (see phb/figlib/i18n.py), and write the picture figs/<code>/<name>.<folder>.svg (or .png)
    beside the English one, for readers of the repository. A picture whose sidecar went away is removed. Give back the
    number drawn and the names that failed."""
    from .figlib import i18n

    folder = lang_folder(root, lang)
    tikz: dict[str, list[tuple[Program, str]]] = {}
    drawn, failed = 0, []
    loaded: dict[str, tuple] = {}
    sides: list[Program] = []
    used: dict[str, list[Use]] | None = None
    for p in programs(root, code):
        if only and only not in p.name:
            continue
        side = i18n.sidecar(root, folder, p.path)
        base = os.path.join(cache_dir(root, p.code), f"{p.name}.{folder}")
        if not os.path.exists(side):
            for b, exts in ((base, (".pdf", ".svg", ".png", ".hash")),
                            (os.path.join(p.folder, f"{p.name}.{folder}"), (".svg", ".png"))):
                for e in exts:
                    if os.path.exists(b + e):
                        os.remove(b + e)
            continue
        sides.append(p)
        h = lang_stamp(p, side)
        if not force and os.path.exists(base + ".hash") and open(base + ".hash").read() == h and any(
                os.path.exists(base + e) for e in (".pdf", ".png")):
            COUNTS["reused"] += 1
            to_store(base, h)
            continue
        if not force and from_store(base, h):
            open(base + ".hash", "w").write(h)
            COUNTS["reused"] += 1
            continue
        if keep and not force:
            used = uses(root, code) if used is None else used
            if _keep(root, p, used, f".{folder}"):
                COUNTS["kept"] += 1
                sides.pop()
                continue
        os.makedirs(os.path.dirname(base), exist_ok=True)
        try:
            t = _produce(p, loaded, base, {}, i18n.load(side), comma=folder in i18n.DECIMAL_COMMA)
        except Exception as e:
            print(f"figure {p.code}/{p.name} ({folder}): {type(e).__name__}: {e}", file=sys.stderr)
            failed.append(f"{p.code}/{p.name}")
            continue
        if t is not None:
            tikz.setdefault(p.code, []).append((p, t))
            continue
        mark_ticks(base, None)
        to_store(base, h)
        open(base + ".hash", "w").write(h)
        drawn += 1
    for c, items in tikz.items():
        out = cache_dir(root, c)
        bad = set(compile_tikz(c, [(f"{p.name}.{folder}", t) for p, t in items], out, jobs))
        for p, t in items:
            if f"{p.name}.{folder}" in bad:
                failed.append(f"{c}/{p.name}")
                continue
            side = i18n.sidecar(root, folder, p.path)
            h = lang_stamp(p, side)
            mark_ticks(os.path.join(out, f"{p.name}.{folder}"), t)
            to_store(os.path.join(out, f"{p.name}.{folder}"), h)
            open(os.path.join(out, f"{p.name}.{folder}.hash"), "w").write(h)
            drawn += 1
    COUNTS["drawn"] += drawn
    COUNTS["failed"] += len(failed)
    bad = set(failed)
    used = uses(root, code) if sides and used is None else used or {}
    for p in sides:
        if f"{p.code}/{p.name}" not in bad:
            beside(root, p, record(root, p, used, _alt_now(p, loaded), f".{folder}"), f".{folder}")
    return drawn, failed


def label_report(root: str, lang: str, code: str = "all") -> list[tuple[Program, str, list[str], list[str]]]:
    """For each figure of the volumes: its program, its sidecar (from the root), the labels that the sidecar does not
    translate, and the entries of the sidecar that match no label. The programs run, but nothing is drawn (a draw()
    program draws into a temporary folder). A program that fails is left out; `phb figs` reports it."""
    from .figlib import i18n

    folder = lang_folder(root, lang)
    out = []
    loaded: dict[str, tuple] = {}
    by_file: dict[str, list[str]] = {}
    with tempfile.TemporaryDirectory() as tmp:
        for p in programs(root, code):
            side = i18n.sidecar(root, folder, p.path)
            found: list[str] = []
            alts: dict[str, str] = {}
            try:
                # an entry of the sidecar that is the exact text of a label counts, even a single letter
                words = i18n.load(side)
                _produce(p, loaded, os.path.join(tmp, p.name), alts, words, found)    # the labels go to found
            except Exception:
                continue
            # the alt text of the figure is an entry of the sidecar too (md.py takes its translation, F006)
            by_file.setdefault(side, []).extend(found + [i18n.norm(a) for a in alts.values() if a])
            rel = os.path.relpath(side, root).replace(os.sep, "/")
            out.append((p, rel, [x for x in found if not words.get(x)], []))
    # an entry is stale when no figure of its program has the label
    for i, (p, rel, missing, _) in enumerate(out):
        side = os.path.join(root, rel)
        words = i18n.load(side) if os.path.exists(side) else {}
        last = max(j for j, x in enumerate(out) if x[1] == rel)
        if i == last:
            have = set(by_file.get(side, []))
            out[i] = (p, rel, missing, [w for w in words if w not in have])
    return out


def _alt_now(p: Program, loaded: dict, alts: dict[str, str] | None = None) -> str:
    """The alt text of the program as it is now, for the record of the picture beside it (F006 of md.py reads it). A
    figure drawn now or taken from the store has it in `alts`. A figure from the cache (not drawn again) takes the alt
    text of the store entry of its stamp, else the alt of the old record when that record is of this program (its
    sha256 is the source hash), else the alt that the program gives. Before, a figure from the cache kept the alt of
    the old record, so a program whose alt text changed, drawn into the cache by an earlier run, got the new picture
    and the new hash with the old alt text, and F003 passed (handbook #589). A program of another form (tikz() or
    draw()) gives no alt text, so its picture keeps the alt of its record."""
    if alts and alts.get(p.name):
        return alts[p.name]
    alt = stored_alt(stamp(p))
    if alt:
        return alt
    old = next((r for r in (read_record(os.path.join(p.folder, p.name + e)) for e in (".svg", ".png")) if r), {})
    if old.get("alt") and (not p.function or old.get("sha256") == source_hash(p)):
        return old["alt"]
    if alts is not None and p.name in alts:     # an empty alt, drawn now or from the store
        return ""
    return _program_alt(p, loaded)


def _program_alt(p: Program, loaded: dict) -> str:
    """The alt text of a figure as its program gives it, @figure(..., alt=ALT); "" for a program of another form or a
    program that fails (phb figs reports it when it draws)."""
    if not p.function:
        return ""
    try:
        if p.path not in loaded:
            loaded[p.path] = _load(p.path, p.code)
        f = loaded[p.path][1].get(p.name)
    except Exception:
        return ""
    return f.alt if f is not None else ""


def _done(root: str, p: Program, used, alts):
    base = os.path.join(cache_dir(root, p.code), p.name)
    if os.path.exists(base + ".pdf"):
        pdf_info(base + ".pdf", record(root, p, used, alts.get(p.name, "")))
    open(base + ".hash", "w").write(stamp(p))


def _draw_mpl(f, code: str, base: str):
    from .figlib import mpl

    mpl.setup(code)
    fig = mpl.new(*f.size)
    f.fn(fig)
    mpl.save(fig, base)


# ---------------------------------------------------------------------------------------------- the index
def where(root: str, key: str) -> list[str]:
    """The lines of `phb figs --where`: the program of a figure (by name or label) and the places that use it."""
    used = uses(root)
    names = {key} if not key.startswith("fig:") else {n for n, us in used.items() for u in us if u.label == key}
    out = []
    for p in programs(root):
        if p.name in names:
            out.append(f"{p.name}: {p.source(root)}")
            out += [f"  used at {u.path}:{u.line} {u.label}".rstrip() for u in used.get(p.name, [])]
            if not used.get(p.name):
                out.append("  not used in the text")
    return out


def _doc(p: Program) -> str:
    """The first line of the docstring of the function (decorator form) or of the module."""
    text = open(p.path, encoding="utf-8").read()
    if p.function:
        m = re.search(rf"def {p.function}\([^)]*\)[^:]*:\s*\n\s*(?:r?\"\"\"|r?''')(.*)", text)
    else:
        m = re.match(r"\s*(?:r?\"\"\"|r?''')(.*)", text)
    return m.group(1).strip().rstrip('"').rstrip("'") if m else ""


def index(root: str, code: str) -> str:
    """The text of figs/<code>/README.md: each figure with its picture, program, label and the places that use it."""
    used = uses(root, code)
    progs = programs(root, code)
    lines = [f"# The figures of {code}", "",
             f"Written by `phb figs --index --volume {code}`; do not edit. Each picture is drawn from its program by "
             "`phb figs`; `phb figs --where NAME` prints the same facts for one figure.", "",
             "| Figure | Program | Label | Used at |", "| --- | --- | --- | --- |"]
    unused = []
    for p in progs:
        pic = next((p.name + e for e in (".svg", ".png") if os.path.exists(os.path.join(p.folder, p.name + e))), "")
        img = f'<img src="{pic}" width="220" alt="{p.name}">' if pic else "(no picture)"
        prog = os.path.basename(p.path) + (f" `{p.function}`" if p.function else "")
        doc = _doc(p)
        cell = f"{img}<br>{p.name}" + (f"<br>{_cell(doc)}" if doc else "")
        us = used.get(p.name, [])
        if not us:
            unused.append(p.name)
        labels = "<br>".join(sorted({u.label for u in us if u.label})) or ""
        at = "<br>".join(f"[{u.path.split('/', 1)[1]}:{u.line}](../../{u.path}#L{u.line})" for u in us)
        lines.append(f"| {cell} | [{prog}]({os.path.basename(p.path)}#L{p.line}) | {labels} | {at} |")
    lines += ["", "## Figures no text uses", ""]
    lines += [f"- {n}" for n in unused] or ["None."]
    return "\n".join(lines) + "\n"


def _cell(s: str) -> str:
    return s.replace("|", "\\|")


def write_index(root: str, code: str = "all") -> list[str]:
    out = []
    for d in sorted(glob.glob(os.path.join(root, "figs", "*"))):
        c = os.path.basename(d)
        if os.path.isdir(d) and (code == "all" or c in code.split(",")):
            path = os.path.join(d, "README.md")
            text = index(root, c)
            if not os.path.exists(path) or open(path, encoding="utf-8").read() != text:
                open(path, "w", encoding="utf-8").write(text)
            out.append(path)
    return out
