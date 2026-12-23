"""phb: check the source of the handbook and build its volumes.

    phb check  [--volume A1,A2|all] [--lang vi] [--format text|json|github] [--allowed] [--summary]
    phb build  [--volume A1|all] [--lang vi] [--formats tex,pdf,epub] [--out build] [--date YYYY-MM-DD]
               [--no-cache] [--jobs N] [--draft [--chapter N]]
    phb figs   [--volume A1|all] [--only NAME] [--force] [--index] [--where NAME|fig:LABEL] [--lang vi]
    phb number [--volume A1|all]
    phb i18n status [--lang vi|all] [--volume A1|all] [--files]
    phb site build|check|gen|deploy|pages|sync [--site DIR]   (the website, see phb/website.py)
    phb release vX.Y.Z [--dry-run]                             (a GitHub release, see phb/release.py)
    phb publish [--dry-run] [--release vX.Y.Z|patch]          (all steps from clean clones, see phb/publish.py)
    phb roadmap check|regen|print CMD [--plan DIR]           (the roadmap of the plan, see phb/roadmap.py)

Each command takes --root DIR, the checkout of the handbook. Without it the root is $PHB_ROOT, else the nearest
folder above the current folder with an EDITION file, else the current folder. The exit code is 0 for success, 1
when a check or a build fails, and 2 for a wrong command line. When this phb is not the release that `agent_version`
in EDITION pins (another version, or an editable checkout or a git ref that is not the tag of the pin), the first line
on stderr says so with the command that runs the pin, and the command still runs. `phb check --strict` and
`phb site build|pages|sync --strict` stop there with exit code 1, and so do they when CI is set.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime
import functools
import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor

import yaml

from . import __version__, publish, release, roadmap, rules, website
from .paths import ASSETS, HERE


def find_root(arg: str = "") -> str:
    if arg:
        return os.path.abspath(arg)
    if os.environ.get("PHB_ROOT"):
        return os.path.abspath(os.environ["PHB_ROOT"])
    d = os.getcwd()
    while True:
        if os.path.exists(os.path.join(d, "EDITION")):
            return d
        up = os.path.dirname(d)
        if up == d:
            return os.getcwd()
        d = up


def version_of(root: str) -> str:
    """The version of the handbook: its tag at HEAD, or <last tag>-<n>-g<commit> between tags, without the v."""
    try:
        r = subprocess.run(["git", "-C", root, "describe", "--tags"], capture_output=True, text=True, timeout=10)
    except OSError:
        return "0.0.0"
    out = r.stdout.strip() if r.returncode == 0 else ""
    return out[1:] if out.startswith("v") else out or "0.0.0"


def phb_source() -> tuple[str, str]:
    """Where this phb comes from, as (how, tag). how is "" for an install of a wheel or of a package index, where
    __version__ tells the release. Else it is "editable @ <commit>" for a checkout of physics3-agent (with ", changed"
    when the checkout has changes), "git @ <ref> (<commit>)" for an install of git+URL@ref, or "from the folder X".
    tag is the release tag of that source when there is one: the tag of a checkout at a tag with no changes, or the
    ref of git+URL@ref. A checkout of main reports the version of the last release with code that is not in it."""
    src = os.path.dirname(HERE)
    if os.path.exists(os.path.join(src, ".git")):
        def git(*a: str) -> str:
            try:
                r = subprocess.run(["git", "-C", src, *a], capture_output=True, text=True, timeout=10)
            except (OSError, subprocess.SubprocessError):
                return ""
            return r.stdout.strip() if r.returncode == 0 else ""
        sha = git("rev-parse", "--short=12", "HEAD") or "unknown"
        changed = bool(git("status", "--porcelain", "--untracked-files=no"))
        tag = "" if changed else git("describe", "--tags", "--exact-match", "HEAD")
        return f"editable @ {sha}" + (", changed" if changed else ""), tag
    from importlib import metadata
    try:
        url = json.loads(metadata.distribution("phb").read_text("direct_url.json") or "{}")
    except (metadata.PackageNotFoundError, ValueError, OSError):
        return "", ""
    if isinstance(vcs := url.get("vcs_info"), dict):
        rev, sha = str(vcs.get("requested_revision") or ""), str(vcs.get("commit_id") or "")[:12]
        return (f"git @ {rev} ({sha})" if rev else f"git @ {sha}"), rev
    if "dir_info" in url:
        return f"from the folder {str(url.get('url', '')).removeprefix('file://')}", ""
    return "", ""


def in_ci() -> bool:
    """A CI runner sets CI (GitHub Actions sets CI=true)."""
    return os.environ.get("CI", "").strip().lower() in ("1", "true", "yes")


def edition_warning(root: str) -> str:
    """A warning when this phb is not the release of physics3-agent that EDITION pins, else "". It is another version,
    or the version of the pin from a checkout or a ref that is not the tag of the pin (an editable install of main
    reports the version of the last release). The warning gives the command that runs the pin: uvx keeps one
    environment for each release, so it never changes the phb of another run, as `uv tool install --force` does."""
    p = os.path.join(root, "EDITION")
    try:
        ed = yaml.safe_load(open(p, encoding="utf-8")) or {}
        pin = str(ed.get("agent_version") or "")
    except (OSError, yaml.YAMLError, AttributeError):
        return ""
    want = pin.removeprefix("v")
    if not want or want == "pending":
        return ""
    how, tag = phb_source()
    if want == __version__ and (not how or tag.removeprefix("v") == want):
        return ""
    repo = str(ed.get("agent_repo") or "tamnd/physics3-agent")
    python = str(ed.get("python") or "3.14")
    running = f"phb {__version__}" + (f" ({how})" if how else "")
    return (f"phb: warning: running {running}, the handbook pins {pin}: run the pin with "
            f"uvx --python {python} --from git+https://github.com/{repo}@{pin} phb")


def edition_guard(root: str, strict: bool) -> None:
    """Print the warning of edition_warning; with strict (--strict, or CI set) stop with exit code 1."""
    if not (w := edition_warning(root)):
        return
    if strict:
        raise SystemExit(w.replace("phb: warning: ", "phb: ", 1) + " (--strict or CI stops here)")
    print(w, file=sys.stderr)


def load(args, lang: str = ""):
    """The book of the handbook, in the language of --lang (English by default)."""
    from .book import Book
    root = find_root(args.root)
    if not os.path.isdir(os.path.join(root, "content")):
        raise SystemExit(f"phb: {root} has no content/ folder; give the handbook with --root")
    edition_guard(root, hasattr(args, "strict") and (args.strict or in_ci()))
    lang = lang or getattr(args, "lang", "en") or "en"
    try:
        return Book(root, lang)
    except ValueError as e:
        raise SystemExit(f"phb: {e}") from None


def pick(book, which: str):
    if which == "all":
        return list(book.volumes)
    codes = [c.strip() for c in which.split(",") if c.strip()]
    missing = [c for c in codes if book.volume(c) is None]
    if missing:
        raise SystemExit(f"phb: no volume {', '.join(missing)} in {book.root}")
    return [book.volume(c) for c in codes]


def print_diags(diags, fmt: str):
    if fmt == "json":
        print(json.dumps([d.json() for d in diags], indent=1, ensure_ascii=False))
        return
    for d in diags:
        print(d.github() if fmt == "github" else d)


def cmd_check(args) -> int:
    from .check import check, counts
    from .diag import summary
    book = load(args)
    diags = check(book, None if args.volume == "all" else [v.code for v in pick(book, args.volume)],
                  web_pages=not args.no_web)
    if args.summary:
        print(summary(diags))
    else:
        print_diags(diags, args.format)
    allowed = getattr(diags, "allowed", [])
    if args.allowed:
        for a in allowed:
            print(a)
    faults, warns = counts(diags)
    extra = f", {sum(a.used for a in allowed)} allowed" if allowed else ""
    if book.lang is not None:
        extra += behind_note(book, None if args.volume == "all" else [v.code for v in pick(book, args.volume)])
    sys.stdout.flush()      # in a log that takes both streams, the summary comes after the last line of the list
    print(f"{faults} faults, {warns} warnings{extra}", file=sys.stderr)
    return 1 if faults else 0


def behind_note(book, codes: list[str] | None) -> str:
    """The translated files that are behind their English file, by volume: "; 16 files behind English (A1 12, S15
    4)". Their differences from English are I001 warnings, and a release leaves out their volumes."""
    from . import languages

    n = {code: sum(1 for f in fs if f.state == "stale" or f.behind)
         for code, fs in languages.status(book, book.lang, codes).items()}
    n = {k: c for k, c in n.items() if c}
    if not n:
        return ""
    total = sum(n.values())
    return (f"; {total} file{'s' if total != 1 else ''} behind English ("
            + ", ".join(f"{k} {c}" for k, c in n.items()) + ")")


def cmd_figs(args) -> int:
    from . import figs
    root = find_root(args.root)
    if args.where:
        lines = figs.where(root, args.where)
        print("\n".join(lines) if lines else f"no figure {args.where}")
        return 0 if lines else 1
    if args.rehash:
        for path in figs.rehash(root, args.volume):
            print(path)
        return 0

    def kept() -> str:
        n, figs.COUNTS["kept"] = figs.COUNTS["kept"], 0
        return f", {n} not in the cache but current by the record of the picture (--force draws them)" if n else ""

    drawn, failed = figs.run(root, args.volume, only=args.only, force=args.force, keep=True)
    print(f"{drawn} figures drawn, {len(failed)} failed{kept()}", file=sys.stderr)
    for tag in figs.picture_langs(root) if args.lang == "" else [] if args.lang == "en" else [args.lang]:
        try:
            n, bad = figs.run(root, args.volume, only=args.only, force=args.force, lang=tag, keep=True)
        except ValueError as e:
            raise SystemExit(f"phb: {e}") from None
        print(f"{n} figures drawn with the labels of {tag} (the sidecars of i18n/), {len(bad)} failed{kept()}",
              file=sys.stderr)
        failed += bad
    for f in failed:
        print(f"failed: {f}")
    if args.index:
        for path in figs.write_index(root, args.volume):
            print(f"index: {os.path.relpath(path, root)}", file=sys.stderr)
    return 1 if failed else 0


def cmd_number(args) -> int:
    """Print each label with its volume, kind and number, in the order of the book."""
    book = load(args)
    book.collect()
    codes = {v.code for v in pick(book, args.volume)}
    for key, lab in book.state.labels.items():
        if lab.volume in codes:
            print(f"{lab.volume}\t{key}\t{lab.kind}\t{lab.number}\t{lab.path}:{lab.line}")
    return 0


def cmd_i18n(args) -> int:
    """Print the state of the translation of each volume in each language, and with --files the state of each file
    that is not current."""
    from . import languages
    book = load(args, "en")
    langs = languages.load(book.root)[1:]
    if args.lang != "all":
        want = {t.strip().lower() for t in args.lang.split(",")}
        unknown = want - {x.tag.lower() for x in langs} - {x.folder for x in langs}
        if unknown:
            raise SystemExit(f"phb: no language {', '.join(sorted(unknown))} in i18n/languages.yaml")
        langs = [x for x in langs if x.tag.lower() in want or x.folder in want]
    codes = None if args.volume == "all" else [v.code for v in pick(book, args.volume)]
    for lang in langs:
        done, total = languages.strings_done(book.root, lang)
        print(f"{lang.tag} {lang.name} ({lang.state}): {done} of {total} strings")
        for code, files in languages.status(book, lang, codes).items():
            ready = "; a release includes it" if languages.whole(files) else ""
            print(f"  {code}: {languages.summary(files)}{ready}")
            if not args.files:
                continue
            for f in files:
                if f.state == "stale" or f.behind:
                    print(f"    {'behind' if f.behind else 'stale':8} {f.path}: from {f.recorded or 'no hash'}, "
                          f"the English file is now {f.hash}")
                elif f.state != "current":
                    print(f"    {f.state:8} {f.path}: source_hash {f.hash}")
    return 0


# The modules of phb that do not shape the pages of the web reader: the releases, the deploys, the stamp and the
# version. A new phb that changes only these keeps the dry runs of the reader (check.web_store()).
NOT_WEB = ("__init__.py", "publish.py", "release.py", "gitsync.py", "stamp.py", "csp.py", "lean.py", "budget.py")


@functools.cache
def web_builder_hash() -> str:
    """A hash of what shapes the pages of a volume besides its Markdown and its pictures: the modules of phb but
    NOT_WEB, the assets of web/ and filters/, the strings of phb/i18n/, and the version of pandoc. The names are
    relative, so all the clones and the copies on a computer share the key."""
    h = hashlib.sha256()
    files = sorted(f for f in glob.glob(os.path.join(HERE, "*.py")) if os.path.basename(f) not in NOT_WEB)
    files += sorted(glob.glob(os.path.join(HERE, "i18n", "**", "*.yaml"), recursive=True))
    for pat in ("web/**/*", "filters/*"):
        files += sorted(f for f in glob.glob(os.path.join(ASSETS, pat), recursive=True) if os.path.isfile(f))
    for f in files:
        h.update(os.path.relpath(f, ASSETS if f.startswith(ASSETS) else HERE).encode() + b"\0")
        h.update(open(f, "rb").read())
    try:
        h.update(subprocess.run(["pandoc", "--version"], capture_output=True, text=True).stdout.split("\n", 1)[0]
                 .encode())
    except OSError:
        pass
    return h.hexdigest()


# The modules of phb that turn the Markdown of a volume into its PDF and EPUB. The Markdown itself (book.markdown)
# carries what the other modules make of the source, so a change of the check or of publish builds no book again.
BOOK_MODULES = ("latex.py", "epub.py", "cover.py", "fonts.py", "codestyle.py", "util.py", "paths.py", "strings.py")


@functools.cache
def book_builder_hash() -> str:
    """A hash of what shapes a book besides its Markdown: the modules of BOOK_MODULES, the templates and the fonts of
    tex/, the filters, the strings of phb/i18n/, and the versions of pandoc and tectonic. The version of phb is not in
    it: a release of phb that does not change these builds no book again."""
    h = hashlib.sha256()
    files = [os.path.join(HERE, m) for m in BOOK_MODULES]
    files += sorted(glob.glob(os.path.join(HERE, "i18n", "*", "strings.yaml")))    # not the style rules of the check
    files += [os.path.join(HERE, "i18n", "languages.yaml")]
    for pat in ("tex/**/*", "filters/*"):
        files += sorted(f for f in glob.glob(os.path.join(ASSETS, pat), recursive=True) if os.path.isfile(f))
    for f in files:
        h.update(os.path.relpath(f, ASSETS if f.startswith(ASSETS) else HERE).encode() + b"\0")
        h.update(open(f, "rb").read())
    for tool in ("pandoc", "tectonic"):
        try:
            r = subprocess.run([tool, "--version"], capture_output=True, text=True)
            h.update(r.stdout.split("\n", 1)[0].encode())
        except OSError:
            pass
    return h.hexdigest()


def books_store() -> str:
    """The store of built books that every clone on the computer shares (see bookstore.py)."""
    from . import bookstore
    return bookstore.root()


def volume_key(book, v, md: str, fmts: set[str]) -> str:
    """The input key of a volume: its Markdown (the text, the numbers, the references, the concepts and the notation,
    in its language), its pictures, its title page and its metadata, and the modules of phb that make a book of
    them. It is quick (no pandoc), and bookstore.lookup() gives the output key that it had before. The version and
    the date are not in it: a volume that did not change keeps the book of the release that built it, with the
    version and the date printed in it. The pictures count by their bytes (without a date and without the record of
    phb figs), and only those of the language of the book. The folder of the clone is not in the key, so all the
    clones on a computer share the books."""
    from . import bookstore, epub, latex
    h = hashlib.sha256()
    for part in (book_builder_hash(), ",".join(sorted(fmts)), v.code, v.slug, v.title, v.lang, md,
                 latex.main_tex(book, v, "@VERSION@", "@DATE@"), epub.metadata(book, v, "@VERSION@", "@DATE@"),
                 epub.copyright_md(book, v, "@VERSION@", "@DATE@")):
        h.update(part.replace(os.path.abspath(book.root), "@ROOT@").encode())     # the same in each clone
        h.update(b"\0")
    for f in bookstore.figures(book.figdir(v), None if book.lang is None else book.lang.folder):
        h.update(os.path.relpath(f, book.root).encode() + b"\0" + bookstore.figure_bytes(f))
    # the words of the title page, the cover and the running heads, as the handbook gives them. Of series.yaml only
    # the title, the author and the license: a new volume in the list of the edition changes no other book
    se = book.series
    h.update(f"series\0{se.title}\0{se.author}\0{se.license}\0".encode())
    files = [os.path.join(book.root, "i18n", "languages.yaml")]
    files += sorted(glob.glob(os.path.join(book.root, "i18n", "*", "strings.yaml")))
    for f in files:
        if os.path.isfile(f):
            h.update(os.path.relpath(f, book.root).encode() + b"\0" + open(f, "rb").read())
    return h.hexdigest()[:20]


def book_jobs() -> int:
    """The books built at once: $PHB_JOBS, else the cores less two (one tectonic or pandoc uses one core; two stay
    for the rest of the computer). The builds run under nice."""
    return int(os.environ.get("PHB_JOBS") or 0) or max(1, (os.cpu_count() or 1) - 2)


def cmd_draft(args) -> int:
    """phb build --draft: a quick PDF of each volume, for a look while writing, and with --chapter N the PDF of
    chapter N of one volume alone. A draft has the preamble and the LaTeX of the book, but no cover, title page,
    copyright page, contents or EPUB. For a chapter, the Markdown of the volume is cut before each heading of level 1
    (latex.cut_parts) and only the part of chapter N goes to pandoc and tectonic; a reference to another chapter
    prints as ??. Tectonic starts from the aux files of the last draft (<store>/aux/<code>-draft or
    <code>-draft-<N>) and runs until they are stable. A draft goes into no store of books and no budget record."""
    import re

    from . import bookstore, figs, latex, tools
    from .fonts import ensure_fonts
    book = load(args)
    vols = [v for v in pick(book, args.volume) if v.chapters]
    if not vols or (args.chapter and len(vols) != 1):
        print("phb build --draft: give one volume with chapters for --chapter, as --volume M1", file=sys.stderr)
        return 2
    if args.chapter and args.chapter not in (nums := [str(ch.num) for ch in vols[0].chapters]):
        print(f"phb build --draft: {vols[0].code} has no chapter {args.chapter}; its chapters are "
              f"{', '.join(nums)}", file=sys.stderr)
        return 2
    tools.need(["pandoc", "tectonic"], "phb build --draft")     # each draft runs both: stop before the figures
    version = args.version or version_of(book.root)
    date = args.date or datetime.date.today().isoformat()
    out = os.path.abspath(args.out if os.path.isabs(args.out) else os.path.join(book.root, args.out))
    codes = ",".join(v.code for v in vols)
    failed = figs.run(book.root, codes)[1]
    if book.lang is not None:
        failed += figs.run(book.root, codes, lang=book.lang.tag)[1]
    if failed:
        print(f"figures that failed: {', '.join(failed)}", file=sys.stderr)
    ensure_fonts()
    head = re.compile(rf'# [^\n]*\{{[^{{}}\n]*\bnum="{re.escape(args.chapter)}"')
    lock = threading.Lock()

    def one(v) -> bool:
        """Build the draft of one volume or chapter; give back True when it failed."""
        t0, log = time.time(), []
        name = v.code + ("" if book.lang is None else f"-{book.lang.folder}") + "-draft"
        name += f"-{args.chapter}" if args.chapter else ""
        d = os.path.join(out, name)
        try:
            md, _, _ = book.markdown(v)
            if args.chapter:
                md = next(p for p in latex.cut_parts(md) if head.match(p))
            info, _ = latex.prepare(book, v, md, d, version, date, log=log, draft=True)
            info.update(latex.compile_pdf(book, v, d, seed=bookstore.seed_dir(d), record=False))
            if os.path.exists(os.path.join(d, "main.pdf")):
                shutil.copyfile(os.path.join(d, "main.pdf"), os.path.join(out, name + ".pdf"))
                info["pdf"] = os.path.join(out, name + ".pdf")
        except Exception as e:      # noqa: BLE001  report it, and go on with the other volumes
            info = {"ok": False, "error": tools.missing(e) or traceback.format_exc()}
        info["build_s"] = round(time.time() - t0, 1)
        err = info.pop("error", None)
        what = f", chapter {args.chapter}" if args.chapter else ""
        text = f"{v.code} {v.title}{what} (draft): " + json.dumps(info) + "\n" + "".join(x.rstrip() + "\n" for x in log)
        with lock:
            sys.stderr.write(text + (err.rstrip() + "\n" if err else ""))
        return info.get("ok") is not True

    with ThreadPoolExecutor(max(1, min(args.jobs or book_jobs(), len(vols)))) as pool:
        bad = [v.code for v, b in zip(vols, pool.map(one, vols), strict=True) if b]
    if bad:
        print(f"phb build --draft: failed: {', '.join(bad)}", file=sys.stderr)
    return 1 if bad else 0


def cmd_build(args) -> int:
    """Build the books of the volumes. First the figures of all the volumes, a process for each volume and as many
    processes as figs.fig_jobs() gives ($PHB_FIG_JOBS, else $PHB_JOBS, else the cores). Then, one volume at a time,
    the Markdown and the input key: a volume whose key is in the store (bookstore.py) takes its books from there.
    Then the other volumes, `--jobs` at a time: the LaTeX and EPUB sources, their output key, and tectonic and
    pandoc only when the store has no book under that key. Tectonic and the pandoc of the EPUB of a volume run at
    the same time. A volume that fails does not stop the others; each volume writes its own build.log, and the
    summary at the end names the volumes that failed."""
    if args.all:
        args.volume = "all"
    if args.draft or args.chapter:
        return cmd_draft(args)

    from . import bookstore, epub, figs, latex, tools
    from .book import out_name
    from .fonts import ensure_fonts
    book = load(args)
    version = args.version or version_of(book.root)
    date = args.date or datetime.date.today().isoformat()
    fmts = set(args.formats.split(","))
    out = os.path.abspath(args.out if os.path.isabs(args.out) else os.path.join(book.root, args.out))
    os.makedirs(out, exist_ok=True)
    use_store = not args.no_cache and "tex" not in fmts
    exts = [e for e in ("pdf", "epub") if e in fmts]
    lang = None if book.lang is None else book.lang.folder
    report, todo, stored = {}, [], 0
    lock = threading.Lock()

    def deliver(info: dict, src_dir: str, name: str):
        for ext in exts:
            src = os.path.join(src_dir, f"main.{ext}")
            if os.path.exists(src):
                shutil.copyfile(src, os.path.join(out, f"{name}.{ext}"))
                info[ext] = os.path.join(out, f"{name}.{ext}")
        if "pdf" in info and (n := latex.pdf_pages(info["pdf"])):
            info["pages"] = n

    vols = [v for v in pick(book, args.volume) if v.chapters]
    for v in pick(book, args.volume):
        if not v.chapters:
            print(f"{v.code} {v.title}: no chapters yet, not built", file=sys.stderr)
    # the figures of all the volumes at once, a process for each volume, figs.fig_jobs() at a time (figs.run_volumes)
    codes = ",".join(v.code for v in vols)
    failed = figs.run(book.root, codes)[1] if vols else []
    if book.lang is not None and vols:        # the pictures with translated labels, where a sidecar gives them
        failed += figs.run(book.root, codes, lang=book.lang.tag)[1]
    for v in vols:
        bad = [f for f in failed if f.startswith(f"{v.code}/")]
        if bad:
            print(f"{v.code}: figures that failed: {', '.join(bad)}", file=sys.stderr)
    for v in vols:                             # the Markdown and the input key, one volume at a time
        md, info, _ = book.markdown(v)
        if book.lang is not None:
            info["translation"] = dict(v.translation)
        d = os.path.join(out, v.code if book.lang is None else f"{v.code}-{lang}")
        os.makedirs(d, exist_ok=True)
        name = out_name(v, version)
        ikey = volume_key(book, v, md, fmts) if use_store else ""
        okey = bookstore.lookup(ikey) if ikey else ""
        if okey and bookstore.complete(okey, fmts):
            deliver(info, bookstore.entry(okey), name)
            bookstore.touch(bookstore.entry(okey))     # in use: the prune keeps it
            info["cached"] = True
            report[v.code] = info
            stored += 1
            print(f"{v.code} {v.title}: unchanged, from the store", file=sys.stderr)
            continue
        todo.append((v, md, info, d, name, ikey))

    def one(v, md, info, d, name, ikey) -> bool:
        """Build one volume; give back True when it failed. No exception leaves: the other volumes go on."""
        log: list[str] = []
        t0 = time.time()
        try:
            parts: dict = {}
            if fmts & {"tex", "pdf"}:
                i, p = latex.prepare(book, v, md, d, version, date, log=log)
                info.update(i)
                parts.update(p)
            if "epub" in fmts:
                parts.update(epub.prepare(book, v, md, d, version, date, cover=parts.get("cover")))
            okey = bookstore.output_key(parts, bookstore.figures(book.figdir(v), lang), book.root, fmts) \
                if ikey else ""
            if okey and bookstore.complete(okey, fmts):     # the same sources as a book in the store: no tectonic
                deliver(info, bookstore.entry(okey), name)
                bookstore.touch(bookstore.entry(okey))
                bookstore.link(ikey, okey)
                info["cached"] = "sources"
            else:
                steps = []
                if "pdf" in fmts:
                    # the seed also with --no-cache: tectonic still runs until the aux files are stable
                    steps.append(lambda: latex.compile_pdf(book, v, d, seed=bookstore.seed_dir(d)))
                if "epub" in fmts:
                    steps.append(lambda: epub.compile_epub(book, v, d))
                # tectonic and pandoc for the EPUB at the same time: both read the sources that prepare() wrote
                with ThreadPoolExecutor(len(steps) or 1) as both:
                    for result in list(both.map(lambda step: step(), steps)):
                        info.update(result)
                deliver(info, d, name)
                ok = info.get("ok") is not False and info.get("epub_ok") is not False \
                    and all(os.path.exists(os.path.join(d, f"main.{e}")) for e in exts)
                if okey and ok:
                    try:
                        bookstore.put(okey, [os.path.join(d, f"main.{e}") for e in exts])
                        bookstore.link(ikey, okey)
                    except OSError as e:
                        log.append(f"the book is not kept in the store {bookstore.root()}: {e}")
        except Exception as e:        # noqa: BLE001  a bug or a missing tool in one volume: report it, go on
            info["ok"] = False
            info["error"] = tools.missing(e) or traceback.format_exc()
        info["build_s"] = round(time.time() - t0, 1)
        err = info.pop("error", None)
        failed_build = info.get("ok") is False or info.get("epub_ok") is False
        text = f"{v.code} {v.title}: " + json.dumps(info) + "\n" + "".join(x.rstrip() + "\n" for x in log)
        if err:
            text += err.rstrip() + "\n"
        with contextlib.suppress(OSError):
            open(os.path.join(d, "build.log"), "w", encoding="utf-8").write(text)
        with lock:            # one block per volume, whole, in the order they finish
            report[v.code] = info
            sys.stderr.write(text)
            sys.stderr.flush()
        return failed_build

    jobs = max(1, min(args.jobs or book_jobs(), len(todo) or 1))
    failures = []
    if todo:
        # the books that the store does not have run pandoc, and tectonic for a PDF: stop before the first of them
        tools.need(["pandoc"] + (["tectonic"] if "pdf" in fmts else []), "phb build")
        print(f"phb build: {len(todo)} book{"s" * (len(todo) != 1)} to build, {jobs} at a time", file=sys.stderr)
        if fmts & {"tex", "pdf"}:
            ensure_fonts()             # once, before the builds that read the fonts at the same time
        with ThreadPoolExecutor(jobs) as pool:        # tectonic and pandoc run as processes, one core each
            for t, failed_build in zip(todo, pool.map(lambda t: one(*t), todo), strict=True):
                if failed_build:
                    failures.append(t[0].code)
    report = {v.code: report[v.code] for v in pick(book, args.volume) if v.code in report}
    json.dump(report, open(os.path.join(out, "report.json"), "w"), indent=1)
    reused = sum(1 for i in report.values() if i.get("cached") == "sources")
    print(f"phb build: {len(todo) - reused - len(failures)} built, {stored + reused} from the store"
          + (f" ({reused} by their sources)" if reused else "")
          + (f", {len(failures)} failed: {', '.join(failures)}" if failures else ""), file=sys.stderr)
    return 1 if failures else 0


def main(argv=None) -> int:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", default=argparse.SUPPRESS,
                        help="the checkout of the handbook (default: $PHB_ROOT, else the nearest folder above with an "
                        "EDITION file, else the current folder)")
    ap = argparse.ArgumentParser(prog="phb", parents=[common], description="Check and build the handbook.")
    ap.add_argument("--version", action="version", version=f"phb {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", parents=[common], help="check the source and print the diagnostics")
    c.add_argument("--volume", default="all")
    c.add_argument("--format", choices=("text", "json", "github"), default="text")
    c.add_argument("--allowed", action="store_true", help="list the phb:allow comments and what each allows")
    c.add_argument("--summary", action="store_true", help="print a table of the U and N diagnostics for each chapter "
                   "(Markdown) in place of the list")
    c.add_argument("--lang", default="en", help="check the translation into this language (as vi) instead of English")
    c.add_argument("--no-web", action="store_true", help="skip the dry run of the web reader (P001), which takes "
                   "pandoc and about 5 seconds a volume")
    c.add_argument("--strict", action="store_true", help="stop when this phb is not the release that EDITION pins "
                   "(also when CI is set)")
    b = sub.add_parser("build", parents=[common], help="write the PDF and the EPUB of each volume")
    b.add_argument("--volume", default="all")
    b.add_argument("--formats", default="pdf,epub", help="a list of tex, pdf and epub")
    b.add_argument("--out", default="build", help="the output folder, relative to the root (default build/)")
    b.add_argument("--date", default="", help="the date on the title page (default today)")
    b.add_argument("--version", dest="version", default="", help="the version in the file names (default git tag)")
    b.add_argument("--no-cache", action="store_true", help="build again even when the cache has the volume "
                   "(tectonic still starts from the aux files of the last build)")
    b.add_argument("--all", action="store_true", help="all the volumes (the same as --volume all)")
    b.add_argument("--draft", action="store_true", help="a quick PDF of each volume, with no cover, title page, "
                   "contents or EPUB, into <out>/<code>-draft.pdf")
    b.add_argument("--chapter", default="", metavar="N", help="with --draft: chapter N of one volume alone, "
                   "into <out>/<code>-draft-N.pdf")
    b.add_argument("--jobs", type=int, default=0,
                   help="the books built at once (default $PHB_JOBS, else the cores less two)")
    b.add_argument("--lang", default="en", help="build the volume in this language (as vi): the English volume with "
                   "the translated text, and English where a file is not translated yet")
    f = sub.add_parser("figs", parents=[common],
                       help="draw the changed figures of figs/<code>/ beside their programs and into .cache/figs/")
    f.add_argument("--volume", default="all")
    f.add_argument("--only", default="", help="draw only the figures whose names contain this text")
    f.add_argument("--force", action="store_true", help="draw again even when the cache has the figure or the "
                   "record of its picture is current")
    f.add_argument("--rehash", action="store_true", help="write the hash of the program, the helpers it imports and "
                   "the data files they read into the records of the pictures that have the hash of phb 0.2.16 or "
                   "0.1.6, and the hash of the sidecar into the records of the pictures of a language with none, and "
                   "draw nothing")
    f.add_argument("--index", action="store_true", help="also write figs/<code>/README.md, the map of the figures")
    f.add_argument("--lang", default="", help="also draw the pictures with the labels of this language (as vi), "
                   "for the programs with a sidecar i18n/<folder>/figs/<code>/<program>.yaml; with no --lang, of each "
                   "active language that has sidecars; --lang en draws only the English pictures")
    f.add_argument("--where", default="", metavar="NAME", help="print the program of a figure (name or fig: label) "
                   "and the places that use it, and draw nothing")
    n = sub.add_parser("number", parents=[common], help="print the labels with their numbers")
    n.add_argument("--volume", default="all")
    t = sub.add_parser("i18n", parents=[common], help="the state of the translations")
    t.add_argument("action", choices=("status",))
    t.add_argument("--lang", default="all", help="a list of language tags (default all but English)")
    t.add_argument("--volume", default="all")
    t.add_argument("--files", action="store_true", help="list each file that is not current, with its hash")
    website.add_parser(sub, common)
    release.add_parser(sub, common)
    publish.add_parser(sub, common)
    rules.add_parser(sub, common)
    roadmap.add_parser(sub, common)
    try:
        args = ap.parse_args(argv)
    except SystemExit as e:
        return int(e.code or 0) and 2
    args.root = getattr(args, "root", "")
    cmds = {"check": cmd_check, "build": cmd_build, "figs": cmd_figs, "number": cmd_number, "i18n": cmd_i18n,
            "site": website.cmd_site, "release": release.cmd_release,
            "publish": publish.cmd_publish, "rules": rules.cmd_rules,
            "roadmap": roadmap.cmd_roadmap}
    return cmds[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
