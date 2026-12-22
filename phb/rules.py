"""The rules of `phb check`: the code, the level and the meaning of each rule, in one place.

`phb rules` prints this list as the tables of docs/quality.md of the handbook, section 1. `phb rules --check
docs/quality.md` tells whether the tables of the file are the tables of this list, and `phb check` gives the warning
S010 when they differ. A test of physics3-agent keeps this list and the codes of the checks the same: each code that a
check gives is in the list, and each rule of the list that is not `planned` is a code that a check gives.

The level is the level of the diagnostic: fault, warning, or listed (a fault does not let the check pass; a warning
and a listed item do). "planned" is a rule of the handbook that phb does not check yet.
"""

from __future__ import annotations

import dataclasses
import os
import sys

FAULT, WARNING, LISTED, PLANNED = "fault", "warning", "listed", "planned"


@dataclasses.dataclass(frozen=True)
class Rule:
    code: str
    level: str      # fault, warning, listed or planned; "fault, warning" when the rule gives both
    meaning: str    # one line of plain English


FAMILIES = (
    ("S", "Structure"),
    ("R", "Labels and references"),
    ("C", "Concepts and notation"),
    ("U", "Units, quantities and constants"),
    ("N", "Computed examples"),
    ("L", "Lean"),
    ("E", "Exercises"),
    ("F", "Figures"),
    ("W", "Style"),
    ("B", "Budgets"),
    ("I", "Translations"),
    ("P", "The web reader"),
    ("X", "Code listings"),
    ("K", "Physics blocks"),
    ("H", "Safety"),
)

RULES = (
    Rule("S001", FAULT, "Each volume, chapter and section file exists as `series.yaml`, `volume.yaml` and "
         "`chapter.yaml` list it, and nothing else is in content/"),
    Rule("S002", FAULT, "Each chapter has the parts of its anatomy ([writing.md](writing.md), section 3); the opening "
         "has a figure, then the list of goals"),
    Rule("S003", FAULT, "The front matter and the YAML files (volumes, chapters, concepts, notation, languages, "
         "`lean/book.json`) parse and match their schemas"),
    Rule("S004", FAULT, "Only the Markdown forms of [content-format.md](content-format.md): no raw HTML or LaTeX, no "
         "footnote, no image, no page break, and each block is known and closed"),
    Rule("S005", FAULT, "One paragraph is one line; no tab, no trailing space, and a final newline"),
    Rule("S006", FAULT, "Each `$` opens or closes inline math as pandoc reads it, so that the page prints no "
         "dollar sign"),
    Rule("S007", FAULT, "No curly quote in the braces of pandoc attributes, as `{.idx sub=“...”}`, which pandoc "
         "prints as text"),
    Rule("S008", FAULT, "solutions.md has nothing outside its solution, hint and answer blocks but headings and "
         "comments, because the build drops it"),
    Rule("S009", PLANNED, "Math uses only the commands of the MathML table"),
    Rule("S010", WARNING, "The tables of the rules in docs/quality.md are the list of phb (`phb rules`)"),
    Rule("S011", FAULT, "No bare bar in the inline math of a row of a pipe table, which GitHub reads as the end of "
         "the cell: write `\\lvert` and `\\rvert`, or `\\mid`"),
    Rule("S012", FAULT, "Math has no character that KaTeX does not take in math mode with the strict settings of the "
         "site, as the µ of `\\mathrm{µF}`: write `\\mu`, put words in `\\text{...}` and a unit in `\\qty`"),
    Rule("S013", FAULT, "Math uses only commands that both KaTeX and the LaTeX of the PDF know, the macros of phb "
         "(`\\qty`, `\\unit`, `\\const`) and the macros of the notation registry"),
    Rule("S014", FAULT, "No double-encoded UTF-8: UTF-8 that was read as cp1252 or Latin-1 and written again, as "
         "the two characters U+00C3 U+00B4 for \"ô\" (a lone U+00C3, a Vietnamese capital letter, is no fault)"),
    Rule("S015", WARNING, "The summary of a chapter has at least one item (a list item or a paragraph) for each "
         "section of the chapter"),

    Rule("R001", FAULT, "Each label is unique in the book and has the prefix of its kind"),
    Rule("R002", FAULT, "Each `@label` exists, and a solution, a hint or an answer names an exercise or a check"),
    Rule("R003", FAULT, "A released label is not removed (the list of released labels is in "
         "`.phb/labels-released.txt`)"),
    Rule("R004", WARNING, "Each figure is referenced in the text before it appears"),
    Rule("R005", "fault, warning", "Each citation key exists in `refs/` (fault); each record is cited (warning)"),
    Rule("R006", "fault, warning", "Each record of `refs/` parses and has the name of its file (fault), and has a "
         "title, a year, the authors, a way to find the work and only the fields of the schema (warning)"),
    Rule("R010", WARNING, "In a draft volume, an `@label` that names no label yet: an open reference"),
    Rule("R011", WARNING, "No kind word right before a reference that prints it again, as \"Theorem @thm:x\""),

    Rule("C001", FAULT, "Each bold term is the term of a concept whose home is that section"),
    Rule("C002", "fault, warning", "Each concept homed in a volume has its bold term at its home and is in the "
         "`concepts` of its chapter; a home that is not written yet is a warning"),
    Rule("C003", FAULT, "No concept used with `[[...]]` before its home in the reading order, unless marked forward"),
    Rule("C004", PLANNED, "The prerequisites of a chapter in the text match the concept graph"),
    Rule("C005", FAULT, "The concept graph has no cycle, and each prerequisite concept exists"),
    Rule("C006", FAULT, "A volume uses only concepts from itself and its prerequisite volumes (forward references "
         "excepted), and no reference names a Link section"),
    Rule("C007", "fault, warning", "Each symbol in the symbol table of a chapter is in the notation registry, and each "
         "new symbol of the chapter is in its table (fault); a symbol of the registry has a macro (warning)"),
    Rule("C008", FAULT, "A symbol is not used with two meanings in one scope (from the registry)"),
    Rule("C009", LISTED, "Open promises: forward references to concepts with no home"),

    Rule("U001", FAULT, "Each entry of `quantities.yaml` has a symbol, a name, a dimension, a unit of that dimension "
         "and a home, once for each home"),
    Rule("U002", FAULT, "Each symbol of a checked formula is in `quantities.yaml` or `constants.yaml`"),
    Rule("U003", FAULT, "The sides of each relation and the terms of each sum have the same dimension"),
    Rule("U004", FAULT, "The argument of exp, log, sin and the other functions, and each exponent, is a pure number"),
    Rule("U005", FAULT, "Each `\\qty{value}{unit}` has a number and a unit of SI symbols, and each `\\unit{unit}` a "
         "unit of SI symbols"),
    Rule("U006", FAULT, "Each entry of `constants.yaml` has a symbol, a name, a value, an uncertainty or `exact`, an "
         "SI unit, a source and a version"),
    Rule("U007", FAULT, "Each `\\const{key}` names a constant of `constants.yaml`, with no option or a number of "
         "digits or `full`"),
    Rule("U008", FAULT, "A number typed by hand is not the value of a constant of `constants.yaml`"),

    Rule("N001", FAULT, "Each printed result of an example or an estimate can be computed from the inputs of its "
         "block"),
    Rule("N002", FAULT, "Each printed result of an example is the computed one at the printed precision"),
    Rule("N003", FAULT, "Each printed result of an estimate is within a factor of 3 of the computed one"),
    Rule("N004", WARNING, "A printed value with = of a symbol that the block computed, in the same unit, that is not "
         "the computed value is a new value of the symbol, marked with an allow, and not a wrong restatement"),
    Rule("N005", WARNING, "A printed result of an example that is the computed one is also the value of the numbers of "
         "the page in the same relation, at the printed precision; in the solutions and the labs, a side with only "
         "numbers gives the printed value after it"),

    Rule("L001", "fault, warning", "Each formal statement has a tie in `book.json` or a reason `lean=\"none: ...\"`: "
         "a warning when there is neither, a fault for an empty reason or for a tie and a reason"),
    Rule("L002", "fault, warning", "Each tie names a label of a matching kind in its volume: a warning when the label "
         "does not exist, a fault for the wrong kind or volume"),
    Rule("L003", FAULT, "At the school and undergraduate levels, each tied declaration has a complete proof and "
         "only the three standard axioms"),
    Rule("L004", WARNING, "At the graduate and research levels, a statement-only tie (`def ... : Prop`)"),
    Rule("L005", "fault, warning", "`lean/book.json` is clean and comes from the commit pinned in `EDITION`, with the "
         "same Lean and Mathlib; a pin that is still pending is a warning"),
    Rule("L006", "fault, warning", "Each Lean box names a tied label (fault; a warning while there is no "
         "`lean/book.json`); a section with tied formal statements has a box, at each level but elementary (warning)"),

    Rule("E001", PLANNED, "Each chapter has at least 15 exercises, at least 3 at each of the levels 1 to 3"),
    Rule("E002", FAULT, "A problem has at most one answer, one solution and one hint"),
    Rule("E003", PLANNED, "No answer inside the text of an exercise"),
    Rule("E004", PLANNED, "Each Lean exercise has its statement in the library `Exercises` and its solution in "
         "`Solutions` of physics3-lean"),
    Rule("E005", FAULT, "Each problem has an answer in `solutions.md`; a problem of level 1 or 2 has a solution, "
         "and a problem of level 3 has a hint (a problem with no answer is a warning until phb v0.2.0)"),
    Rule("E006", FAULT, "The `sim=` of a problem names a simulation in `sims/<code>/<name>/`"),

    Rule("F001", FAULT, "Each `fig=` names a figure program that exists"),
    Rule("F002", PLANNED, "Each figure program is used in the text"),
    Rule("F003", "fault, warning", "The picture beside each figure program comes from the program as it is now, "
         "and its record has the labels of the figure blocks of the text; with `--lang`, the picture of the language "
         "comes from the program and from its sidecar as they are now (the `sidecar` hash of its record). A picture "
         "with no record of its program, or a picture of a language with no hash of its sidecar, is a warning"),
    Rule("F004", PLANNED, "Figures for each 1000 words of the chapter, against the target of the volume plan"),
    Rule("F005", PLANNED, "Text in a figure uses only symbols of the notation registry"),
    Rule("F006", WARNING, "Each figure has alt text: `alt=` on the block, or the alt of its program; in a translation, "
         "the sidecar of the program translates it (a warning until M1 is released in v0.5.0, then a fault)"),
    Rule("F007", FAULT, "Each label of a figure prints at 8.9 pt or more in the PDF (9 pt as drawn), and the tick "
         "numbers of a picture with no other text at 7.9 pt or more (8 pt as drawn): a picture that is wider than the "
         "place of its block (`width=` times the text block of 5.35 in) is set at that width, and its text shrinks "
         "with it; with `--lang`, the pictures of the language. The pictures of "
         "`figs/<code>/small-labels.yaml` are allowed until their program changes; an entry that holds no more is a "
         "warning"),

    Rule("W001", FAULT, "No em dash, no en dash, no ellipsis character"),
    Rule("W002", FAULT, "No word of the banned list"),
    Rule("W003", WARNING, "No sentence longer than 35 words"),
    Rule("W004", WARNING, "The passive voice in at most 25 percent of the sentences of a file"),
    Rule("W005", WARNING, "No word of the list of informal words (\"a lot\", \"kind of\", \"stuff\")"),
    Rule("W006", WARNING, "No word that the banned list bans in one sense only, used in that sense"),
    Rule("W007", PLANNED, "Spelling against a word list of US English plus the words of the registries"),
    Rule("W008", WARNING, "No subscript such as `S_4` in a box title outside `$...$` and backticks, because the PDF "
         "prints the underscore"),

    Rule("B001", "fault, warning", "Pages of a chapter against its budget: a warning at 10 percent over; a fault at 25 "
         "percent over, from the pages of a build"),
    Rule("B002", "fault, warning", "Pages of a volume against its budget, by the same rule"),

    Rule("I001", "fault, warning", "A translated file has the structure, the references and the front matter of its "
         "English file; a difference is a warning when the file is behind English"),
    Rule("I002", WARNING, "The bold term at the home of a concept is the term or a form of the language in the "
         "registry, and a concept reference has a term in the language"),
    Rule("I003", FAULT, "The strings of a language agree with the English strings"),
    Rule("I004", FAULT, "No word of the banned list of the language"),
    Rule("I005", FAULT, "The text of a translation is in Unicode NFC"),
    Rule("I006", WARNING, "Each label of a figure of a translated volume is in the sidecar of its program, and each "
         "entry of a sidecar is a label of its figures"),
    Rule("I007", FAULT, "A unit name in a translation has the written form of the language (phb/i18n/<folder>/"
         "units.yaml): in Vietnamese culông, niutơn, héc, kilô-, micrô-, not coulomb, newton, hertz, kilo-, micro-"),
    Rule("I008", WARNING, "A number in the prose of a translation has the decimal mark of the language: in Vietnamese "
         "1,176, not 1.176 (phb/i18n/<folder>/numbers.yaml)"),

    Rule("P001", FAULT, "The web reader makes the pages of each volume, in English and in each language of the site"),
    Rule("P002", FAULT, "The blurb of a volume in the plan (\"Why read it.\") is one the site can show: paired `$`, "
         "closed braces, TeX only inside `$...$`, and no dash"),

    Rule("X001", FAULT, "A Go listing names `file=` and `region=` of a file in `examples/`, and is a copy of that "
         "region"),

    Rule("K001", "fault, warning", "The evidence of a law names an experiment or a lab that exists (fault); a law with "
         "no evidence is a warning"),
    Rule("K002", FAULT, "An experiment cites its source"),
    Rule("K003", FAULT, "A simulation names its program with `sim=`, and `sims/<code>/<name>/` has `main.go`, a "
         "test and a `README.md`"),
    Rule("K004", FAULT, "A misconception refers to the section or the lab that settles it"),
    Rule("K005", FAULT, "A state of a question is in a research volume, has a date and cites its sources"),
    Rule("K006", "fault, warning", "The `interactive=` of a figure or a simulation names a moving figure of the "
         "registry `site/figures/` of phb or of `interactive/` of the handbook (a name that is not there yet is a "
         "warning until M1 is released, and the page shows the still picture), and each folder of `interactive/` "
         "holds a `figure.yaml` and a `figure.js` that pass their checks (fault)"),
    Rule("K007", PLANNED, "A model lists its assumptions, and a section tests it"),
    Rule("K008", PLANNED, "The test of each simulation passes"),
    Rule("K009", PLANNED, "An experiment names its data source when the reader uses the data"),
    Rule("H001", FAULT, "A home lab has a `::: safety` block, and a safety block has text"),
    Rule("H002", FAULT, "In an elementary or a middle volume, an activity or a home lab with heat, a sharp tool, small "
         "parts, or water and electricity has `adult=true` (With an adult)"),
    Rule("H003", FAULT, "An activity or a home lab uses nothing from the never list of section 41.6 of "
         "`docs/plan/41-experiments.md` (mains, high voltage, strong acids, pressure vessels and others)"),
)

DOC = "docs/quality.md"
BEGIN = "<!-- phb rules: begin. `phb rules` writes this part; do not change it by hand. -->"
END = "<!-- phb rules: end -->"


def by_code() -> dict[str, Rule]:
    return {r.code: r for r in RULES}


def markdown() -> str:
    """The tables of the rules, one for each family, between the two marks."""
    out = [BEGIN]
    for letter, name in FAMILIES:
        rows = [r for r in RULES if r.code.startswith(letter)]
        out += ["", f"### {name} ({letter})", "", "| Code | Check | Level |", "| --- | --- | --- |"]
        out += [f"| {r.code} | {r.meaning} | {r.level} |" for r in rows]
    return "\n".join(out + ["", END])


def part(text: str) -> str | None:
    """The part of a file between the two marks, with the marks, or None."""
    i, j = text.find(BEGIN), text.find(END)
    return text[i:j + len(END)] if 0 <= i < j else None


def add_parser(sub, common) -> None:
    p = sub.add_parser("rules", parents=[common], help="print the table of the rules of phb check")
    p.add_argument("--check", default="", metavar="FILE", help="tell whether the tables of FILE (as docs/quality.md "
                   "of the handbook) are the tables of phb; exit 1 when they differ")
    p.add_argument("--write", default="", metavar="FILE", help="write the tables into FILE, between the two marks")


def cmd_rules(args) -> int:
    want = markdown()
    path = args.check or args.write
    if not path:
        print(want)
        return 0
    if not os.path.isabs(path) and args.root:
        path = os.path.join(args.root, path)
    text = open(path, encoding="utf-8").read()
    have = part(text)
    if have is None:
        print(f"phb: {path} has no part between the marks {BEGIN} and {END}", file=sys.stderr)
        return 1
    if args.write:
        if have != want:
            with open(path, "w", encoding="utf-8") as f:
                f.write(text.replace(have, want))
            print(f"phb: wrote the rules into {path}")
        return 0
    if have != want:
        print(f"phb: the tables of {path} differ from the rules of phb; run phb rules --write {args.check}",
              file=sys.stderr)
        return 1
    print(f"phb: the tables of {path} are the rules of phb")
    return 0
