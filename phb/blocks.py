"""The physics blocks of the content format, and their checks (K001 to K006).

The content format of Physics 3.0 (docs/content-format.md of the handbook, section 5) adds these kinds of block to
the kinds of Math 3.0:

    ::: law law:gravitation (Newton's law of gravitation) {evidence=xp:cavendish}
    ::: model mod:point-mass (The point mass)
    ::: derivation der:fall-distance (The distance of a fall)
    ::: estimate est:fall-one-second (A fall of one second)
    ::: experiment xp:cavendish (The Cavendish experiment)
    ::: lab lab:pendulum-g (g from a phone pendulum) {kind=home kit=phone}
    ::: safety                                         (inside a lab)
    ::: simulation sim:fall (A falling ball) {sim=fall}
    ::: misconception mis:heavy-falls-faster (Heavy things fall faster)
    ::: state state:dark-matter (What dark matter is) {date=2026-12}

A law, a model, a derivation, an estimate, an experiment, a lab and a simulation have a number from the counter of
the statements of the chapter (Law 2.1, Example 2.2, Lab 2.3). A misconception, a safety box and a state have no
number. md.py reads the blocks, gives them their numbers and heads, and checks the form of their attributes (S004).
This module has the words of the attributes and the checks that need the whole volume:

- K001: the evidence of a law names an experiment or a lab (`evidence=xp:...` or `evidence=lab:...`, more than one
  with commas) that exists (fault). A law with no evidence is a warning, because the lab may come later.
- K002 (fault): an experiment cites its source, as `[@cavendish1798]`.
- K003 (fault): a simulation names its program with `sim=<name>`, and `sims/<code>/<name>/` has `main.go`, a
  test and a README.md.
- K004 (fault): a misconception refers to a section or a lab, where the text settles it.
- K005 (fault): a state is in a research volume, has `date=YYYY-MM` (or a full date), and cites its sources.
- K006 (fault): `interactive=<name>` on a figure or a simulation names a moving figure of the registry
  (site/figures/<name>/ in phb). md.py checks it where it reads the block.
"""

from __future__ import annotations

import glob
import os
import re
from dataclasses import dataclass, field

from .diag import Diags
from .paths import asset

PHYSICS = ("law", "model", "derivation", "estimate", "experiment", "lab", "safety", "simulation", "misconception",
           "state")
LAB_KINDS = ("activity", "home", "data", "reproduction")
KITS = ("kitchen", "phone", "maker", "optics", "extras")
YES = ("true", "yes")
NO = ("false", "no")
EVIDENCE = ("xp", "lab")            # the prefixes that the evidence of a law may name
SETTLED_BY = ("sec", "lab")         # the prefixes that a misconception refers to
STATE_LEVELS = ("research",)
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
# The moving figures that a figure or a simulation may show with interactive=<name>: the folders of site/figures/ in
# phb, the registry that the site tools build. Until that folder exists, STUB is the list, and an empty STUB checks
# only the form of the name.
STUB: tuple[str, ...] = ()
_DATE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])(-(0[1-9]|[12]\d|3[01]))?$")


@dataclass
class Block:
    """A physics block, where the text has it, with what the checks need."""
    kind: str
    label: str
    attrs: dict
    path: str
    line: int
    refs: set[str] = field(default_factory=set)    # the labels that its text refers to
    cites: set[str] = field(default_factory=set)   # the keys of the works that it cites
    parent: str = ""                                # the kind of the block it is in, for a safety box
    src: list[str] = field(default_factory=list)   # the source lines of its body, not those of the inner blocks
    lang: str = "en"                                # the language of its text
    inner: list[Block] = field(default_factory=list)   # the physics blocks in it, as the safety block of a lab


def moving_figures() -> set[str] | None:
    """The names of the moving figures in the registry, or None when there is no registry and no stub yet."""
    d = asset("site", "figures")
    if os.path.isdir(d):
        return {n for n in os.listdir(d) if os.path.isdir(os.path.join(d, n)) and SLUG.match(n)}
    return set(STUB) or None


def sim_dir(root: str, code: str, name: str) -> str:
    return os.path.join(root, "sims", code, name)


def check_volume(book, v, conv, diags: Diags):
    """K001 to K005 for the volume v, from what the converter read."""
    labels = book.state.labels
    for b in conv.blocks:
        what = f"the {b.kind} {b.label}" if b.label else f"a {b.kind} with no label"
        if b.kind == "law":
            ev = [x.strip() for x in b.attrs.get("evidence", "").split(",") if x.strip()]
            if not ev:
                diags.warn(b.path, b.line, 1, "K001", f"{what} names no evidence",
                           "add {evidence=xp:...} or {evidence=lab:...}: the experiment or the lab that tests it")
            for e in ev:
                if e.split(":")[0] not in EVIDENCE:
                    diags.fault(b.path, b.line, 1, "K001", f"the evidence {e} of {what} is not an experiment or a "
                                "lab", "name a label xp:... or lab:...")
                elif e not in labels:
                    diags.fault(b.path, b.line, 1, "K001", f"the evidence {e} of {what} names no label")
        elif b.kind == "experiment" and not b.cites:
            diags.fault(b.path, b.line, 1, "K002", f"{what} cites no source",
                        "cite the paper or the book of the experiment, as [@cavendish1798]")
        elif b.kind == "simulation":
            name = b.attrs.get("sim", "")
            d = sim_dir(book.root, v.code, name)
            if name and not os.path.exists(os.path.join(d, "main.go")):
                diags.fault(b.path, b.line, 1, "K003", f"the program sims/{v.code}/{name}/main.go of {what} "
                            "does not exist")
            elif name and not glob.glob(os.path.join(d, "*_test.go")):
                diags.fault(b.path, b.line, 1, "K003", f"the program sims/{v.code}/{name}/ of {what} has no test",
                            "add a file *_test.go that checks what the text says it shows")
            elif name and not os.path.exists(os.path.join(d, "README.md")):
                diags.fault(b.path, b.line, 1, "K003", f"the program sims/{v.code}/{name}/ of {what} has no README.md",
                            "say in a few lines what the program computes and how to run it")
        elif b.kind == "misconception":
            if not any(r.split(":")[0] in SETTLED_BY for r in b.refs):
                diags.fault(b.path, b.line, 1, "K004", f"{what} refers to no section and no lab",
                            "refer to the section or the lab that settles it, as @sec:... or @lab:...")
        elif b.kind == "state":
            if v.level not in STATE_LEVELS:
                diags.fault(b.path, b.line, 1, "K005", f"{what} is in a {v.level} volume; a state is only for "
                            "research volumes")
            date = b.attrs.get("date", "")
            if not _DATE.match(date):
                diags.fault(b.path, b.line, 1, "K005", f"{what} has no date" if not date else
                            f"the date {date} of {what} is not YYYY-MM or YYYY-MM-DD",
                            "give the month when the text was true, as {date=2026-12}")
            if not b.cites:
                diags.fault(b.path, b.line, 1, "K005", f"{what} cites no source",
                            "cite the papers that give the state, as [@key]")
