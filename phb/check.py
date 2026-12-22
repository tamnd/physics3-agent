"""The checks of `phb check`.

Each diagnostic has a code of the list of codes, a file, a line and a column. The checks run in these steps:

1. The loader reads series.yaml, volume.yaml, chapter.yaml and the tree (S001, S003), the concept registry
   concepts/*.yaml (S003, C002 for a home that is no section, C005 for the graph) and the notation registry
   notation/registry.yaml (S003, C007, C008).
2. The text rules of style.py run on each Markdown and YAML file under content/ (W001, S004, S005, S014), and the
   prose checks of prose.py on each Markdown file (W002 to W006). S014 (double-encoded UTF-8) runs on the other
   Markdown and YAML files of the handbook too, but the files of the languages that `--lang` checks.
3. The converter reads every volume twice, as the build does, and reports the forms it cannot read (S004), labels with a
   wrong prefix or defined twice (R001), references to no label (R002 in a complete volume; R010, a warning, an open
   reference, in a draft volume, whose label may come with a chapter not written yet), a kind word right before a
   reference that prints it again (R011, a warning), figures that come before the text refers to them (R004), citations
   of works that are not in refs/ (R005), an exercise with two solutions or two hints (E002), figures with no program
   (F001), bold terms that are not at the home of their concept (C001), concepts used before their home (C003) or from a
   volume that is not a prerequisite (C006), references to a Link section (C006), and the promises, forward references
   to concepts with no home (C009, listed).
4. For each volume that the converter read: each concept homed in the volume has its bold term at its home and is
   in the `concepts` of its chapter (C002); each chapter has the parts of its anatomy (S002) and a summary with an
   item for each section (S015); the pages keep to the budgets (B001, B002); and each figure program has its picture
   figs/<code>/<name>.svg beside it, drawn from the program as it is now (F003), and set in the PDF so that its
   labels print at 8.9 pt or more (F007); and
   the Lean checks of lean.py: each formal statement has a tie or a reason (L001), each tie has a proof at the
   levels that need one (L003, L004), and the Lean boxes agree with the ties (L006); and
   the checks of the physics blocks of blocks.py (K001 to K005): the evidence of a law, the source of an experiment,
   the program of a simulation, the link of a misconception, and the date and the sources of a state; and
   the units check of quantities.py (U001 for quantities.yaml, U002 to U004 for the formulas), and the checks of
   constants.py (U005 for \\qty, U006 for constants.yaml, U007 for \\const, U008 for a constant typed by hand),
   the check of the examples and estimates of examples.py (N001 to N005), and the safety check of the labs of
   safety.py (H001 to H003): a safety block in each home lab, an adult where the lab needs one, and nothing from the
   never list.
5. A dry run of the web reader of reader.py on the same volumes, in English and in each language of the site, as
   the deploy runs it (P001: a figure that the reader cannot use, or an error of the reader). It needs pandoc, and it
   runs again only for a volume that changed after its last dry run that passed.
6. For the whole series: the tables of symbols of every volume agree with the notation registry (C007, C008), also
   with `--volume`, because a new form of the registry can take the symbols of another volume; each entry of
   lean/book.json names a label of a matching kind (L002), book.json is clean and comes from the pin of EDITION
   (L005), each released label still exists (R003), each record of refs/ is cited (R005, a warning) and keeps to
   the schema of refs.py (R006), the list of languages is well formed (S003), and the
   strings of each language agree with English (I003, in languages.py).

With `--lang` (a book of another language), `check_lang` runs instead: the checks of translation.py on the files of
i18n/<folder>/ (I001 for the structure and the front matter, I004 for a banned word, I005 for text that is not in NFC,
and the text rules W001, S005 and S014), the faults that the converter finds in them (R002), the terms of the concept
registry (I002, a warning), the labels of the figures that no sidecar translates (I006, a warning), the pictures
of the language as their programs and sidecars are now (F003), the size of the labels of the pictures of the
language in print (F007), and the strings (I003), and the dry run of the reader of the language (P001).

A comment `<!-- phb:allow CODE reason -->` (in YAML `# phb:allow CODE reason`) on the line before allows the
diagnostics of that code on its line. The reason is required. `phb check --allowed` lists the allowances. A comment
that allows nothing is a warning (S004). `--lang` does not run the checks of the units (U), the computed examples (N)
and Lean (L), so a translated file can keep the comment of its English file for such a code: the comment is a
warning only when the English file has no phb:allow comment for the code.

The diagnostics come out sorted by file and line. A fault fails the check; a warning does not.
"""

from __future__ import annotations

import contextlib
import dataclasses
import functools
import json
import math
import os
import re
import sys
from dataclasses import dataclass

from . import blocks, budget, constants, examples, languages, lean, notation, prose, quantities, safety, style
from .book import Book
from .content import _line_of
from .diag import FAULT, WARNING, Diag, Diags

ALLOW = re.compile(r"^\s*(?:<!--|#)\s*phb:allow\s+([A-Z][0-9]{3}(?:\s*,\s*[A-Z][0-9]{3})*)\s*(.*?)\s*(?:-->)?\s*$")
WARNINGS = ("W003", "W004", "W005", "W006", "W008")
# The families of the codes that only `phb check` gives, on the English files: the units and the constants (U), the
# computed examples (N) and Lean (L) read the mathematics, which a translation keeps from its English file, so
# `phb check --lang` does not run them. A translated file can keep the phb:allow comment of its English file for such
# a code: the language check does not call it a comment that allows nothing, when the English file has the code in a
# phb:allow comment too.
ENGLISH_ONLY = ("U", "N", "L")


@dataclass(frozen=True)
class Allowance:
    path: str
    line: int          # the line of the comment
    codes: tuple[str, ...]
    reason: str
    used: int = 0      # the diagnostics it allowed

    def __str__(self) -> str:
        return f"{self.path}:{self.line}: {', '.join(self.codes)} allowed ({self.used}): {self.reason}"


def _files(book: Book):
    """(path, relative path) of each Markdown and YAML file under content/."""
    base = os.path.join(book.root, "content")
    for d, dirs, files in os.walk(base):
        dirs.sort()
        for name in sorted(files):
            if name.endswith((".md", ".yaml")):
                path = os.path.join(d, name)
                yield path, os.path.relpath(path, book.root).replace(os.sep, "/")


def _style_salt(book: Book) -> bytes:
    """What the style faults of a file depend on beside its text: the code of style.py and prose.py, and the word
    lists (phb/i18n/<lang>/style.yaml and style/banned.yaml of the handbook)."""
    import hashlib
    h = hashlib.sha256()
    for p in (style.__file__, prose.__file__, os.path.join(prose.HERE, "i18n", book.s.lang, "style.yaml"),
              os.path.join(book.root, "style", "banned.yaml")):
        with contextlib.suppress(OSError):
            h.update(p.rsplit(os.sep, 1)[-1].encode() + b"\0" + open(p, "rb").read() + b"\0")
    return h.digest()


def _style(book: Book, diags: Diags):
    """W001 and the faults of prose.py, file by file. The faults of a file are kept in check_store()/style/ by the
    sha256 of its text and of _style_salt(), so a check after a change of one chapter reads the style of that
    chapter only (PHB_NO_CHECK_CACHE=1 reads all again)."""
    import hashlib
    words = None
    salt = _style_salt(book)
    keep = os.environ.get("PHB_NO_CHECK_CACHE", "") in ("", "0")
    top = os.path.join(check_store(), "style")
    for path, rel in _files(book):
        raw = open(path, "rb").read()
        md = rel.endswith(".md")
        k = hashlib.sha256(salt + (b"md" if md else b"yaml") + b"\0" + raw).hexdigest()
        f_ = os.path.join(top, k[:2], k + ".json")
        found = None
        if keep:
            with contextlib.suppress(OSError, ValueError, TypeError):
                found = [style.Fault(**x) for x in json.load(open(f_, encoding="utf-8"))]
                _touch_file(f_)
        if found is None:
            text = raw.decode("utf-8")
            found = style.check_text(text, md)
            if md:
                words = words or prose.load_words(book.root, book.s.lang)
                found += prose.check(text, words)
            with contextlib.suppress(OSError):
                os.makedirs(os.path.dirname(f_), exist_ok=True)
                tmp = f"{f_}.{os.getpid()}"
                with open(tmp, "w", encoding="utf-8") as fh:
                    json.dump([dataclasses.asdict(x) for x in found], fh)
                os.replace(tmp, f_)
        for f in found:
            add = diags.warn if f.code in WARNINGS else diags.fault
            add(rel, f.line, f.col, f.code, f.message, f.hint)


def _concepts(book: Book, v, conv, diags: Diags):
    """C002: each concept homed in the volume has its bold term at its home, and chapter.yaml lists the concepts
    homed in the chapter."""
    reg = book.concepts
    for c in reg.concepts.values():
        if c.home and c.home.volume == v.code and c.id not in conv.bolded:
            diags.fault(c.path, c.line, 1, "C002", f"the concept {c.id} has no bold term **{c.term_of()}** at its "
                        f"home {c.home_key}", f"write **{c.term_of()}** where {c.home.file} defines it")
    for ch in v.chapters:
        homed = {c.id for c in reg.concepts.values() if c.home and c.home.volume == v.code
                 and c.home.chapter == ch.num}
        for cid in ch.concepts:
            c = reg.get(cid)
            line = _line_of(book.root, ch.yaml_rel, cid)
            if c is None:
                diags.fault(ch.yaml_rel, line, 1, "C002", f"`concepts` names {cid}, which is not in concepts/")
            elif cid not in homed:
                diags.fault(ch.yaml_rel, line, 1, "C002", f"`concepts` names {cid}, whose home is "
                            f"{c.home_key or 'not set'}, not this chapter")
        for cid in sorted(homed - set(ch.concepts)):
            diags.fault(ch.yaml_rel, _line_of(book.root, ch.yaml_rel, "concepts"), 1, "C002",
                        f"the chapter is the home of the concept {cid}, but `concepts` does not list it")


SUMMARY_SKIP = re.compile(r"^(?:#|:::|\||<!--|\$\$|\\\[|\s)")
SUMMARY_BLOCK = re.compile(r"^\$\$[^\n]*?\$\$[ \t]*$|^\$\$.*?^\$\$|^\\\[.*?^\\\]|^(```|~~~).*?^\1|<!--.*?-->",
                           re.S | re.M)


def summary_items(text: str) -> int:
    """The items of a chapter summary before its first heading (## Symbols): each list item and each paragraph, one
    line each (S005). A heading, a fenced block, a table, a comment or display math is no item."""
    n = 0
    head = re.split(r"^## ", text, maxsplit=1, flags=re.M)[0]
    head = SUMMARY_BLOCK.sub("", head)
    for line in head.split("\n"):
        if line.strip() and not SUMMARY_SKIP.match(line):
            n += 1
    return n


def _summary_length(v, diags: Diags):
    """S015 (a warning): the summary of a chapter has at least one item (a list item or a paragraph) for each
    section of the chapter. A review found a summary of six lines for a chapter of seven sections."""
    for ch in v.chapters:
        if ch.summary is None or not ch.sections:
            continue
        n, m = summary_items(ch.summary.body), len(ch.sections)
        if n < m:
            diags.warn(ch.summary.rel, 1, 1, "S015", f"the summary has {n} item{'s' if n != 1 else ''} for the {m} "
                       "sections of the chapter, fewer than one for each section",
                       "give each section at least one item: its main result, with the conditions under which it "
                       "holds")


def _anatomy(v, diags: Diags):
    """S002: a chapter has its opening (index.md) with a figure and then a list of goals, at least one section,
    notes, a summary and exercises."""
    for ch in v.chapters:
        missing = [name for name, f in (("index.md", ch.index), ("notes.md", ch.notes), ("summary.md", ch.summary),
                                        ("exercises.md", ch.exercises)) if f is None]
        if not ch.sections:
            missing.insert(0, "section file")
        if missing:
            diags.fault(ch.yaml_rel, 1, 1, "S002", f"chapter {ch.num} has no {', no '.join(missing)}",
                        "a chapter has an opening, sections, notes, a summary and exercises")
        if ch.index is None:
            continue
        body = ch.index.body
        fig = re.search(r"^:::+\s*figure\b", body, re.M)
        goals = re.search(r"^(?:[-*+]|\d+\.)\s+\S", body, re.M)
        if not fig:
            diags.fault(ch.index.rel, 1, 1, "S002", "the opening of the chapter has no figure")
        if not goals:
            diags.fault(ch.index.rel, 1, 1, "S002", "the opening of the chapter has no list of goals")
        if fig and goals and goals.start() < fig.start():
            line = ch.index.line0 + body[:goals.start()].count("\n")
            diags.fault(ch.index.rel, line, 1, "S002", "the goals come before the opening figure")


def _moving(book: Book, diags: Diags):
    """K006: each folder of interactive/ is a moving figure with a figure.yaml and a figure.js, and its model passes
    the checks of its figure.yaml (in Node, when the machine has it)."""
    from . import interactive

    if not os.path.isdir(os.path.join(book.root, interactive.FOLDER)):
        return
    mine = set(os.listdir(os.path.join(book.root, interactive.FOLDER)))
    figs, faults = interactive.registry(book.root)
    local = {n: f for n, f in figs.items() if not f.folder.startswith(interactive.shipped())}
    for msg in faults + (interactive.check_models(local) or []):
        m = re.match(interactive.FOLDER + r"/([^/:]+)", msg) or re.match(r"([a-z][a-z0-9-]*):", msg)
        if m and m.group(1) not in mine:
            continue        # a fault of a figure that phb ships: the tests of phb catch it
        where = f"{interactive.FOLDER}/{m.group(1)}/figure.yaml" if m else interactive.FOLDER
        diags.fault(where, 1, 1, "K006", msg)


def _pictures(book: Book, code: str, diags: Diags):
    """F003: the picture beside each figure program exists and has the sha256 of the program and its helpers. A
    picture with no record (drawn before phb wrote records) gives one warning for the volume, not a fault. So does a
    picture whose record has the legacy hash of phb 0.2.16 (all the helpers of the folder): it is current, but each
    run of `phb figs` writes it again, so a writer of one volume finds pictures of another volume in the diff. A
    picture (in English or in a language) whose record has other labels than the figure blocks of the text is a
    fault too: it was drawn before its block had a label, and the next run of `phb figs` changes it."""
    from . import figs

    bare, legacy = [], []
    used = figs.uses(book.root, code)
    for p in figs.programs(book.root, code):
        why = figs.stale(book.root, p)
        rel = os.path.relpath(p.path, book.root).replace(os.sep, "/")
        if "no record" in why:
            bare.append(rel)
        elif why:
            diags.fault(rel, p.line, 1, "F003", why, f"run phb figs --volume {code}, and commit the picture")
        drift = figs.label_drift(p, used)
        if drift:
            path, old, new = drift[0]
            what = os.path.relpath(path, book.root).replace(os.sep, "/")
            more = f" (and {len(drift) - 1} more of its pictures)" if len(drift) > 1 else ""
            had, has = ", ".join(old) or "none", ", ".join(new) or "none"
            diags.fault(rel, p.line, 1, "F003", f"the record of the picture {what}{more} has the labels {had}, but "
                        f"the figure blocks of the text have {has}", f"run phb figs --volume {code}, and commit the "
                        "pictures")
        legacy += [os.path.relpath(x[0], book.root).replace(os.sep, "/") for x in figs.legacy_pictures(p)]
    if legacy:
        n = len(legacy)
        what = "1 picture of figs/{c}/ has" if n == 1 else f"{n} pictures of figs/{{c}}/ have"
        diags.warn(legacy[0], 1, 1, "F003", what.format(c=code) + " the hash of phb 0.2.16 in the record, and each run "
                   "of phb figs writes it again", f"run phb figs --rehash --volume {code}, and commit the pictures")
    if bare:
        n = len(bare)
        what = "1 picture of figs/{c}/ has" if n == 1 else f"{n} pictures of figs/{{c}}/ have"
        diags.warn(bare[0], 1, 1, "F003", what.format(c=code) + " no record of the program",
                   f"run phb figs --volume {code}, and commit the pictures")


def _label_sizes(book: Book, code: str, diags: Diags, lang=None):
    """F007 (a fault): a figure block that prints the labels of its picture under 8.9 pt, or the tick numbers of a
    picture with no other text under 7.9 pt. The figure library draws each label at 9 pt and each tick number at
    8 pt; the picture is wider than the place that its block gives it (`width=` of the line), and the PDF sets it
    at that width (figs.small_labels). With a language, the blocks of the translation and the pictures of
    the language. The pictures of figs/<code>/small-labels.yaml (figs.small_list) are allowed while their record
    has the hash of the entry and their labels are no smaller than the entry says. The English check warns on an
    entry that holds no more: its picture prints at 8.9 pt or more, or was drawn again."""
    from . import figs

    allowed = figs.small_list(book.root, code)
    suffix, folder = (f".{lang.folder}", f"i18n/{lang.folder}") if lang else ("", "content")
    listed = f"figs/{code}/{figs.SMALL_LIST}"
    for u, rel, wide, size, drawn in figs.small_labels(book.root, code, suffix, folder):
        key = os.path.basename(rel)[:-4]
        entry = allowed.get(key)
        sha = (figs.read_record(os.path.join(book.root, rel)) or {}).get("sha256", "")
        if entry and sha.startswith(entry.sha) and size >= entry.size - 0.05:
            continue
        slot = u.width * figs.LINE_PT
        need = math.ceil(round(wide / figs.LINE_PT * 100, 6)) / 100
        fix = f"set width={need:g} on the block, or " if need <= 1 else ""
        why = f"; {listed} allowed it before the figure was drawn again" if entry else ""
        what = "labels" if drawn == figs.LABEL_PT else "tick numbers"
        least = drawn - figs.SLACK_PT
        shown = f"{size:.1f}" if round(size, 1) < least else f"{size:.2f}"     # not "8.9 pt, under 8.9 pt"
        diags.fault(u.path, u.line, 1, "F007", f"the picture {rel} is {wide:.0f} pt wide, and width={u.width:g} "
                    f"gives it {slot:.0f} pt of the line: its {drawn:g} pt {what} print at {shown} pt, under the "
                    f"least of {least:g} pt{why}", f"{fix}draw the figure {(slot - 4) / 72:.2f} in wide or less "
                    "(the size= of its @figure), and run phb figs")
    if lang is not None or not allowed:
        return
    small: dict[str, float] = {}
    for f in {k.partition(".")[2] for k in allowed}:
        args = (f".{f}", f"i18n/{f}") if f else ("", "content")
        for _, rel, _, size, _ in figs.small_labels(book.root, code, *args):
            key = os.path.basename(rel)[:-4]
            small[key] = min(size, small.get(key, size))
    for key, entry in allowed.items():
        rel = f"figs/{code}/{key}.svg"
        sha = (figs.read_record(os.path.join(book.root, rel)) or {}).get("sha256", "")
        if key not in small:
            why = f"the picture {rel} prints its labels large enough now" if sha else f"no picture {rel}"
        elif not sha.startswith(entry.sha):
            why = f"the picture {rel} was drawn again from another version of its program"
        else:
            continue
        diags.warn(listed, entry.line, 1, "F007", f"the entry {key} holds no more: {why}", "remove the line")


def _blurbs(book: Book, diags: Diags):
    """P002: a blurb of the plan that the site cannot show (catalogue.blurb_faults), found here and not by the check
    of the site at the end of a deploy."""
    from . import catalogue
    for rel, line, msg in catalogue.blurb_faults(book.root):
        diags.fault(rel, line, 0, "P002", f"the blurb of the plan: {msg}",
                    "the site shows Why read it. on the shelf and the volume page; write the math as $...$")


def _released(book: Book, diags: Diags):
    """R003: each label of .phb/labels-released.txt is still defined."""
    rel = ".phb/labels-released.txt"
    p = os.path.join(book.root, rel)
    if not os.path.exists(p):
        return
    for i, ln in enumerate(open(p, encoding="utf-8").read().split("\n"), 1):
        key = ln.split("#")[0].strip()
        if key and key not in book.state.labels:
            diags.fault(rel, i, 1, "R003", f"the released label {key} is gone",
                        "a released label stays: put it back, or keep it on the block that took its place")


def _rules_doc(book: Book, diags: Diags):
    """S010 (warning): the tables of the rules in docs/quality.md, between the marks of rules.py, are the list of the
    rules of phb. A file with no marks is not checked."""
    from . import rules

    p = os.path.join(book.root, rules.DOC)
    if not os.path.exists(p):
        return
    text = open(p, encoding="utf-8").read()
    have = rules.part(text)
    if have is not None and have != rules.markdown():
        diags.warn(rules.DOC, text[:text.find(rules.BEGIN)].count("\n") + 1, 1, "S010",
                   "the tables of the rules differ from the rules of phb", f"run phb rules --write {rules.DOC}")


def _encoding(book: Book, diags: Diags):
    """S014 in the Markdown and YAML files that the text rules of _style() and of the check of a language do not read:
    the registries, refs/, interactive/, docs/, the files of a language in i18n/<folder>/ itself, and the like."""
    for rel in _handbook_files(book.root):
        parts = rel.split("/")
        if not rel.endswith((".md", ".yaml")) or parts[0] == "content" or (parts[0] == "i18n" and len(parts) > 3):
            continue
        try:
            text = open(os.path.join(book.root, rel), encoding="utf-8").read()
        except (OSError, UnicodeDecodeError):
            continue
        for f in style.encoding_faults(text):
            diags.fault(rel, f.line, f.col, f.code, f.message, f.hint)


def _uncited(book: Book, cited: set[str], diags: Diags):
    """R005 (warning): each record of refs/ is cited by the text, an exercise or a chapter.yaml."""
    for v in book.volumes:
        for ch in v.chapters:
            cited.update(ch.sources)
    for key, r in sorted(book.refs.refs.items()):
        if key not in cited:
            diags.warn(os.path.relpath(r.path, book.root).replace(os.sep, "/"), 1, 1, "R005",
                       f"the record {key} is cited nowhere")


def _records(book: Book, diags: Diags):
    """R006: each record of refs/ is YAML whose key is the name of its file (a fault), and has a title, a year, the
    authors and a way to find the work, and only the fields of the schema in refs.py (a warning)."""
    for err in book.refs.errors:
        path, _, msg = err.partition(": ")
        diags.fault(os.path.relpath(path, book.root).replace(os.sep, "/"), 1, 1, "R006", msg)
    for _, r in sorted(book.refs.refs.items()):
        for line, msg in book.refs.check(r):
            hint = "the fields are in the docstring of phb/refs.py; journal and booktitle are other names for venue"
            diags.warn(os.path.relpath(r.path, book.root).replace(os.sep, "/"), line, 1, "R006", msg.split(": ", 1)[1],
                       hint if "the field" in msg else "")


def allowances(book: Book, diags: Diags, files=None, english=None) -> tuple[Diags, list[Allowance]]:
    """Drop the diagnostics that a comment on the line before allows. A comment with no reason is a fault, and a
    comment that allows nothing is a warning. `english` (for the files of a translation) gives the English file of a
    translated file: a comment whose codes are all ENGLISH_ONLY allows nothing in the language check, and it is a
    warning only when the English file has no phb:allow comment for one of its codes."""
    texts: dict[str, list[str]] = {}

    def lines(rel: str) -> list[str]:
        if rel not in texts:
            try:
                texts[rel] = open(os.path.join(book.root, rel), encoding="utf-8").read().split("\n")
            except OSError:
                texts[rel] = []
        return texts[rel]

    found: dict[tuple[str, int], Allowance] = {}
    keep = Diags()
    for d in diags:
        ls = lines(d.path) if d.line > 1 else []
        m = ALLOW.match(ls[d.line - 2]) if 1 < d.line <= len(ls) + 1 else None
        codes = tuple(c.strip() for c in m.group(1).split(",")) if m else ()
        if m and d.code in codes and m.group(2):
            a = found.get((d.path, d.line - 1)) or Allowance(d.path, d.line - 1, codes, m.group(2))
            found[(d.path, d.line - 1)] = Allowance(a.path, a.line, a.codes, a.reason, a.used + 1)
            continue
        keep.append(d)
    for _, rel in (_files(book) if files is None else files):
        for i, ln in enumerate(lines(rel), 1):
            if "phb:allow" not in ln:
                continue
            m = ALLOW.match(ln)
            if not m:
                keep.fault(rel, i, 1, "S004", "an phb:allow comment needs a code, as <!-- phb:allow W003 reason -->")
            elif not m.group(2):
                keep.fault(rel, i, 1, "S004", "an phb:allow comment needs a reason after the code")
            elif (rel, i) in found:
                continue
            elif english is not None and all(c.strip()[0] in ENGLISH_ONLY for c in m.group(1).split(",")):
                en = english(rel)
                theirs = {c.strip() for x in (lines(en) if en else []) if (e := ALLOW.match(x)) and e.group(2)
                          for c in e.group(1).split(",")}
                missing = [c.strip() for c in m.group(1).split(",") if c.strip() not in theirs]
                if missing:
                    keep.warn(rel, i, 1, "S004", f"the phb:allow comment allows nothing: phb check --lang does not "
                              f"give {', '.join(missing)}, and {en or 'the English file'} has no phb:allow comment "
                              f"for {', '.join(missing)}", "remove the comment, or allow the code in the English file")
            else:
                keep.warn(rel, i, 1, "S004", f"the phb:allow comment allows nothing: the next line has no "
                          f"{m.group(1)}")
    return keep, sorted(found.values(), key=lambda a: (a.path, a.line))


def check(book: Book, codes: list[str] | None = None, web_pages: bool = True) -> Diags:
    """The diagnostics of run_checks, from the store of past checks when nothing that the check reads changed since a
    check with the same key (see check_key): the files of the handbook, phb, pandoc, the page counts of the budgets
    and the pictures that the reader takes. PHB_NO_CHECK_CACHE=1 runs the checks in any case."""
    if os.environ.get("PHB_NO_CHECK_CACHE", "") not in ("", "0"):
        return run_checks(book, codes, web_pages)
    try:
        key = check_key(book, codes, web_pages)
    except OSError:
        return run_checks(book, codes, web_pages)
    f = os.path.join(check_store(), key[:2], f"{key}.json")
    try:
        with open(f, encoding="utf-8") as fh:
            data = json.load(fh)
        out = Diags(Diag(**d) for d in data["diags"])
        out.allowed = [Allowance(a["path"], a["line"], tuple(a["codes"]), a["reason"], a["used"])
                       for a in data["allowed"]]
        _touch_file(f)
        print("phb check: nothing that the check reads changed since a check that gave these results; "
              "PHB_NO_CHECK_CACHE=1 checks again", file=sys.stderr)
        return out
    except (OSError, ValueError, KeyError, TypeError):
        pass
    out = run_checks(book, codes, web_pages)
    try:
        os.makedirs(os.path.dirname(f), exist_ok=True)
        tmp = f"{f}.{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({"diags": [d.json() for d in out],
                       "allowed": [{"path": a.path, "line": a.line, "codes": list(a.codes), "reason": a.reason,
                                    "used": a.used} for a in getattr(out, "allowed", [])]}, fh)
        os.replace(tmp, f)
    except OSError:
        pass
    return out


def check_store() -> str:
    """The results of past checks, by key: $PHB_CHECK_DIR, else $XDG_CACHE_HOME/phb/check (~/.cache/phb/check)."""
    return os.environ.get("PHB_CHECK_DIR") or os.path.join(
        os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "phb", "check")


def _handbook_files(root: str) -> list[str]:
    """The files of the handbook that a check reads: those git tracks or would track (not .cache/ nor build/)."""
    import subprocess
    r = subprocess.run(["git", "-C", root, "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                       capture_output=True)
    if r.returncode == 0:
        return sorted({x for x in r.stdout.decode("utf-8", "surrogateescape").split("\0") if x})
    out = []
    for d, dirs, names in os.walk(root):
        dirs[:] = [x for x in dirs if x not in (".git", ".cache", "build", "node_modules", ".venv")]
        out += [os.path.relpath(os.path.join(d, n), root) for n in names]
    return sorted(out)


@functools.cache
def check_builder_hash() -> str:
    """A hash of phb (each file of the package) and of the version of pandoc: a new phb checks again."""
    import glob
    import hashlib
    import shutil
    import subprocess
    here = os.path.dirname(os.path.abspath(__file__))
    h = hashlib.sha256()
    for f in sorted(glob.glob(os.path.join(here, "**", "*"), recursive=True)):
        if os.path.isfile(f) and "__pycache__" not in f:
            h.update(os.path.relpath(f, here).encode() + b"\0" + open(f, "rb").read())
    if shutil.which("pandoc"):
        h.update(subprocess.run(["pandoc", "--version"], capture_output=True, text=True).stdout.split("\n")[0]
                 .encode())
    return h.hexdigest()


def check_key(book: Book, codes: list[str] | None, web_pages: bool) -> str:
    """What a check reads: phb and pandoc, the arguments, the files of the handbook, the page counts of the budgets
    (budget.py, in the clone and in the shared store), the names of the drawn pictures in .cache/figs/ (the dry run
    of the reader, P001, takes them), and the names of the moving figures (K006)."""
    import glob
    import hashlib
    import shutil
    h = hashlib.sha256()
    web = web_pages and os.environ.get("PHB_NO_WEB", "") in ("", "0") and shutil.which("pandoc") is not None
    for part in (check_builder_hash(), book.lang.tag if book.lang else "", ",".join(codes or ["*"]), str(web)):
        h.update(part.encode() + b"\0")
    for rel in _handbook_files(book.root):
        p = os.path.join(book.root, rel)
        if os.path.isfile(p):
            h.update(rel.encode() + b"\0" + open(p, "rb").read() + b"\0")
    pages = glob.glob(os.path.join(book.root, ".cache", "pages", "*.json"))
    pages += glob.glob(os.path.join(budget.store_dir(), "*.json"))
    for p in sorted(pages):
        h.update(p.encode() + b"\0" + open(p, "rb").read())
    for p in sorted(glob.glob(os.path.join(book.root, ".cache", "figs", "*", "*"))):
        h.update(os.path.relpath(p, book.root).encode() + b"\0")
    moving = blocks.moving_figures(book.root)   # K006 reads the registry of the moving figures
    h.update(("-" if moving is None else ",".join(sorted(moving))).encode())
    return h.hexdigest()


def _touch_file(p: str) -> None:
    try:
        os.utime(p)
    except OSError:
        pass


def run_checks(book: Book, codes: list[str] | None = None, web_pages: bool = True) -> Diags:
    """All diagnostics of the volumes `codes` (all volumes when None). The loader and the first pass always read the
    whole series, because references cross volumes. The allowances are in the attribute `allowed` of the result.
    A translated book gives the checks of its language instead. With `web_pages` (the default), a dry run of the
    web reader on the volumes (P001)."""
    if book.lang is not None:
        return check_lang(book, codes, web_pages)
    _style(book, book.diags)
    book.collect()
    cited: set[str] = set()
    all_codes = [v.code for v in book.volumes]
    qs = quantities.load(book.root, book.diags)
    consts = constants.check_file(book.root, book.diags)
    for v in book.volumes:
        if codes is not None and v.code not in codes:
            continue
        _, _, conv = book.markdown(v)
        cited |= conv.cited_all
        _concepts(book, v, conv, book.diags)
        _anatomy(v, book.diags)
        _summary_length(v, book.diags)
        budget.check(book.root, v, all_codes, book.diags)
        _pictures(book, v.code, book.diags)
        _label_sizes(book, v.code, book.diags)
        lean.check_volume(book, v, conv, book.diags)
        blocks.check_volume(book, v, conv, book.diags)
        quantities.check_volume(book, v, book.diags, qs)
        constants.check_volume(book, v, book.diags, consts)
        examples.check_volume(book, v, book.diags, qs)
        safety.check_volume(book, v, conv, book.diags)
    # the tables of symbols of every volume, also with `codes`: a new form in notation/registry.yaml can take the
    # symbols of a table in another volume (C007, C008), and the check of all the tables takes less than a second
    for v in book.volumes:
        homes: dict[str, list[str]] = {}
        for c in book.concepts.concepts.values():
            if c.home and c.home.volume == v.code:
                homes.setdefault(str(c.home.chapter), []).append(c.id)
        notation.check_tables(v, notation.collect(v), book.notation, homes, book.diags)
    lean.check_ties(book, codes, book.diags)
    lean.check_pin(book, book.diags)
    if web_pages:
        web(book, codes, book.diags)
    _released(book, book.diags)
    languages.check_strings(book.root, book.diags)
    _blurbs(book, book.diags)
    _moving(book, book.diags)
    _encoding(book, book.diags)
    if codes is None:
        _uncited(book, cited, book.diags)
        _records(book, book.diags)
        _rules_doc(book, book.diags)
    kept, allowed = allowances(book, Diags(dict.fromkeys(book.diags)))
    out = Diags(sorted(kept, key=lambda d: (d.path, d.line, d.col, d.code, d.msg)))
    out.allowed = allowed
    return out


FIGURE = re.compile(r"^(\w+): the figure (\S+) is not drawn")


def web(book: Book, codes: list[str] | None, diags: Diags, english: bool = True) -> None:
    """P001: a dry run of the web reader (reader.py, the step `phb site pages` of a deploy) on the volumes `codes`
    with written chapters, into a temporary folder that it removes. A fault of the reader, as a figure with no
    picture that the reader can use, or an error, is a fault of the check, so that a pull request shows it and not
    the next deploy. The check of English also runs the reader of each language of the site (active or released)
    on its translated volumes, because the deploy writes those pages too; `phb check --lang` runs only its own.
    A dry run that passed leaves its key in web_store(), so the next check runs the reader only on the volumes whose
    Markdown, pictures or strings changed, or on all after a change of phb that shapes the pages (see
    web_builder_hash). With no pandoc on PATH there is no reader and no dry run; PHB_NO_WEB=1 (or `phb check
    --no-web`) skips it too."""
    import shutil
    import tempfile

    from . import reader, website

    if os.environ.get("PHB_NO_WEB", "") not in ("", "0") or shutil.which("pandoc") is None:
        return
    books = [book]
    if english:
        books += [Book(book.root, x.tag) for x in website.site_languages(book.root)]
    for b in books:
        who = f"{b.lang.tag}: " if b.lang is not None else ""
        prefix = f"{b.lang.url}read/" if b.lang is not None else "/read/"
        b.collect()
        for v in b.volumes:
            if not v.chapters or (codes is not None and v.code not in codes):
                continue
            if b.lang is not None and v.translation.get("total", 0) <= v.translation.get("missing", 0):
                continue
            mark = len(b.diags)
            key = _web_key(b, v, prefix)
            done = os.path.join(web_store(), key)
            faults = []
            if not os.path.exists(done):
                out = tempfile.mkdtemp(prefix="phb-web-")
                try:
                    _, faults = reader.run(b, os.path.join(out, "read"), volumes=v.code, prefix=prefix,
                                           downloads="yes")
                except Exception as e:      # noqa: BLE001 - any error stops `phb site pages`, so it is a fault here
                    faults = [f"{v.code}: the reader stops: {type(e).__name__}: {str(e).strip()[:500]}"]
                finally:
                    shutil.rmtree(out, ignore_errors=True)
                if not any(not f.startswith("warning:") for f in faults):
                    _touch(done)
            else:
                _touch(done)        # in use: the prune of phb publish keeps it
            if b is book:
                del b.diags[mark:]      # the converter ran again: its diagnostics are in the list already
            for f in faults:
                if f.startswith("warning:"):
                    continue
                path = (v.yaml_rel if b.lang is None else
                        f"i18n/{b.lang.folder}/" + v.yaml_rel.removeprefix("content/"))     # the files of check_lang
                hint = f"run phb site pages --volume {v.code} to see the fault"
                m = FIGURE.match(f)
                if m:
                    prog = f"figs/{v.code}/{m.group(2)}.py"
                    if b.lang is None and os.path.exists(os.path.join(book.root, prog)):
                        path = prog
                    hint = (f"commit the picture figs/{v.code}/{m.group(2)}.svg (or .png) beside the program, "
                            f"drawn with phb figs --volume {v.code}")
                diags.fault(path, 0, 0, "P001", f"{who}the web reader cannot make the pages: {f}", hint)


def web_store() -> str:
    """The folder of the dry runs of the reader that passed, which all the clones on the computer share:
    $PHB_WEB_DIR, else $XDG_CACHE_HOME/phb/web, else ~/.cache/phb/web."""
    if os.environ.get("PHB_WEB_DIR"):
        return os.environ["PHB_WEB_DIR"]
    base = os.environ.get("XDG_CACHE_HOME") or os.path.join(os.path.expanduser("~"), ".cache")
    return os.path.join(base, "phb", "web")


def _web_key(b: Book, v, prefix: str) -> str:
    """What the pages of a volume come from: phb, the Markdown of the volume (with the numbers and the references),
    its pictures, and the strings of the language. A dry run with the same key passed before, so it runs only for
    the volumes that changed."""
    import glob
    import hashlib

    from .__main__ import web_builder_hash
    h = hashlib.sha256()
    for part in (web_builder_hash(), prefix, v.code, b.markdown(v)[0]):
        h.update(part.encode() + b"\0")
    files = glob.glob(os.path.join(b.root, "figs", v.code, "*")) + glob.glob(os.path.join(b.figdir(v), "*"))
    files += [os.path.join(b.root, "i18n", "languages.yaml")]
    if b.lang is not None:
        files += [os.path.join(b.root, "i18n", b.lang.folder, "strings.yaml")]
    for f in sorted(files):
        if os.path.isfile(f):
            h.update(os.path.relpath(f, b.root).encode() + b"\0" + open(f, "rb").read())
    return h.hexdigest()[:32]


def _touch(p: str) -> None:
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w").close()
    except OSError:
        pass


def counts(diags: Diags) -> tuple[int, int]:
    return sum(d.level == FAULT for d in diags), sum(d.level == WARNING for d in diags)


def figure_labels(book: Book, v, diags: Diags) -> None:
    """I006 (a warning): the labels of the figures of a translated volume that its sidecars do not translate, and
    the entries of a sidecar that are no label of its figures (phb/figlib/i18n.py). F003 (a fault): a picture of the
    language beside the program (figs/<code>/<name>.<folder>.svg) that is missing, or drawn from another version of
    its program or of its sidecar (by the hashes in its record, not the file times). A picture whose record has no
    hash of its sidecar (phb 0.1.6 and before) gives one F003 warning for the volume."""
    from . import figs

    lang = book.lang
    unsealed: list[str] = []
    for p, rel, missing, extra in figs.label_report(book.root, lang.tag, v.code):
        if missing:
            shown = ", ".join(f"“{x}”" for x in missing[:8]) + (", ..." if len(missing) > 8 else "")
            n = len(missing)
            diags.warn(rel, 0, 0, "I006", f"figure {p.name}: {n} label{'s' if n != 1 else ''} with no {lang.tag} "
                       f"entry: {shown}", f"map each English label to its translation in {rel}")
        if os.path.exists(os.path.join(book.root, rel)):
            why = figs.stale(book.root, p, f".{lang.folder}")
            if why:
                diags.fault(rel, 0, 0, "F003", f"figure {p.name}: {why}",
                            f"run phb figs --volume {p.code} --lang {lang.tag}, and commit the picture")
            elif figs.unsealed(book.root, p, f".{lang.folder}"):
                unsealed.append(rel)            # the sidecar: the check of a language keeps the diagnostics of i18n/
        for w in extra:
            diags.warn(rel, _line_of_key(book.root, rel, w), 1, "I006",
                       f"“{w}” is no label of the figures of {os.path.relpath(p.path, book.root)}",
                       "the program changed its labels, or the entry has a typo")
    if unsealed:
        n = len(unsealed)
        what = "1 picture of" if n == 1 else f"{n} pictures of"
        diags.warn(unsealed[0], 1, 1, "F003", f"{what} figs/{v.code}/ in {lang.tag} {'has' if n == 1 else 'have'} no "
                   "hash of the sidecar in the record, so phb cannot tell whether the pictures follow their sidecars",
                   f"run phb figs --rehash --volume {v.code} when the pictures follow their sidecars, else phb "
                   f"figs --volume {v.code} --lang {lang.tag}, and commit the pictures")


_OTHER_FIGS = re.compile(r"""["']\.\.["']\s*,\s*["']([A-Z]\d+)["']""")


def figure_labels_stored(book: Book, v, diags: Diags) -> None:
    """figure_labels, from check_store()/figlabels/ when nothing that it reads changed: phb, the language, and the
    files of figs/<code>/ (the programs, their helpers and the pictures beside them) and of the sidecars,
    i18n/<folder>/figs/<code>/, and the Python files of the folder of another volume that a file of the volume names
    as `os.path.join(..., "..", "D1")` (d3kit.py of D3 imports from D1). figure_labels runs every program of the
    volume: on server1 that was 3 of the 4 minutes of a vi check after an edit of one section."""
    import glob
    import hashlib

    lang = book.lang
    h = hashlib.sha256()
    for part in (check_builder_hash(), lang.tag, lang.folder, v.code):
        h.update(part.encode() + b"\0")
    other: set[str] = set()         # the folders of other volumes that a helper imports from, as D3 from D1
    for d in (os.path.join(book.root, "figs", v.code), os.path.join(book.root, "i18n", lang.folder, "figs", v.code)):
        for top, dirs, names in os.walk(d):
            dirs[:] = sorted(x for x in dirs if x != "__pycache__")
            for n in sorted(names):
                f = os.path.join(top, n)
                with contextlib.suppress(OSError):
                    data = open(f, "rb").read()
                    h.update(os.path.relpath(f, book.root).encode() + b"\0" + data + b"\0")
                    if n.endswith(".py"):
                        other.update(_OTHER_FIGS.findall(data.decode("utf-8", "replace")))
    for c in sorted(other - {v.code}):
        for f in sorted(glob.glob(os.path.join(book.root, "figs", c, "*.py"))):
            with contextlib.suppress(OSError):
                h.update(os.path.relpath(f, book.root).encode() + b"\0" + open(f, "rb").read() + b"\0")
    key = h.hexdigest()
    f = os.path.join(check_store(), "figlabels", key[:2], f"{key}.json")
    try:
        with open(f, encoding="utf-8") as fh:
            found = [Diag(**d) for d in json.load(fh)]
        _touch_file(f)
    except (OSError, ValueError, KeyError, TypeError):
        mine = Diags()
        figure_labels(book, v, mine)
        found = list(mine)
        with contextlib.suppress(OSError):
            os.makedirs(os.path.dirname(f), exist_ok=True)
            tmp = f"{f}.{os.getpid()}.tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump([d.json() for d in found], fh)
            os.replace(tmp, f)
    diags.extend(found)


def _line_of_key(root: str, rel: str, key: str) -> int:
    try:
        for i, ln in enumerate(open(os.path.join(root, rel), encoding="utf-8"), 1):
            if ln.lstrip("\"'").startswith(key):
                return i
    except OSError:
        pass
    return 0


def check_lang(book: Book, codes: list[str] | None = None, web_pages: bool = True) -> Diags:
    """The checks of a translation (`phb check --lang vi`): the checks of translation.py on the translated files, the
    faults that the converter finds in them (as R002 for a reference to no label), the terms (I002), the physics
    blocks (K001 to K006), the safety of the labs (H001 to H003), and the strings
    of the languages (I003). The diagnostics of the English files are the business of `phb check`."""
    from . import translation

    lang = book.lang
    translation.check(book, lang, codes, book.diags)
    book.collect()
    for v in book.volumes:
        if codes is not None and v.code not in codes:
            continue
        _, _, conv = book.markdown(v)
        translation.terms(book, v, conv, book.diags)
        blocks.check_volume(book, v, conv, book.diags)     # K001 to K005 on the translated files
        safety.check_volume(book, v, conv, book.diags)     # H001 to H003, with the words of the language
        if v.translation.get("total", 0) > v.translation.get("missing", 0):
            figure_labels_stored(book, v, book.diags)
            _label_sizes(book, v.code, book.diags, lang)
    languages.check_strings(book.root, book.diags)
    if web_pages:
        web(book, codes, book.diags, english=False)
    mine = (f"i18n/{lang.folder}/", "phb/i18n/")
    found = Diags(d for d in dict.fromkeys(book.diags)
                  if d.path.startswith(mine) or (d.code == "I007" and d.path.startswith("interactive/")))
    base = f"i18n/{lang.folder}/"
    kept, allowed = allowances(book, found, list(translation.files(book.root, lang)),
                               lambda rel: "content/" + rel.removeprefix(base) if rel.startswith(base) else None)
    out = Diags(sorted(kept, key=lambda d: (d.path, d.line, d.col, d.code, d.msg)))
    out.allowed = allowed
    return out
