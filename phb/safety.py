"""The safety check of the labs (H001 to H003), after section 41.6 of docs/plan/41-experiments.md in the handbook.

- H001 (fault): a home lab has a ::: safety block, with text, that names the hazards and how to avoid them. A
  safety block of any lab has text.
- H002 (fault): in an elementary or a middle volume, an activity or a home lab whose text names heat, a sharp tool,
  small parts, or water and electricity together has `adult=true`. The book prints it as "With an adult".
- H003 (fault): the text of an activity or a home lab names nothing that a lab must never use: mains electricity,
  high voltage, a laser above class 2, a strong acid or base, a flame beyond a candle, a pressure vessel, a
  radioactive source, the inside of a smoke detector or a microwave oven, a lithium cell opened or shorted, the Sun
  through optics. The safety block may name these things, to warn the reader.

The words are in phb/i18n/<lang>/safety.yaml. A text takes the words of its language, so that `phb check --lang vi`
checks the Vietnamese labs with the Vietnamese words. A handbook may add words in safety/<lang>.yaml. A word matches
as a whole word, in any case; a word in capitals (LED, USB) matches only in capitals.
"""

from __future__ import annotations

import functools
import os
import re
from dataclasses import dataclass

import yaml

from .blocks import YES
from .diag import Diags
from .paths import HERE

ADULT_LEVELS = ("elementary", "middle")     # the volumes where heat, tools and small parts ask for an adult
ADULT_KINDS = ("activity", "home")          # the labs that the reader does with things


@dataclass
class Words:
    adult: dict[str, list[re.Pattern]]      # heat, sharp tool, small parts: the words that ask for an adult
    water: list[re.Pattern]
    electricity: list[re.Pattern]
    never: dict[str, list[re.Pattern]]      # what a lab never uses, in the words of the message


def _pattern(word: str) -> re.Pattern:
    body = r"\s+".join(re.escape(w) for w in word.split())
    return re.compile(r"(?<!\w)" + body + r"(?!\w)", 0 if word.isupper() else re.I)


def _read(p: str) -> dict:
    try:
        with open(p, encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except OSError:
        return {}


@functools.cache
def _phb_words(lang: str) -> dict:
    return _read(os.path.join(HERE, "i18n", lang, "safety.yaml"))


def words(lang: str, root: str) -> Words:
    """The words of the language: those of phb and those of the handbook (safety/<lang>.yaml)."""
    data: dict = {}
    for more in (_phb_words(lang), _read(os.path.join(root, "safety", f"{lang}.yaml"))):
        for k, v in more.items():
            if isinstance(v, dict):
                for kk, vv in v.items():
                    data.setdefault(k, {}).setdefault(kk, []).extend(vv or [])
            else:
                data.setdefault(k, []).extend(v or [])
    return Words(
        adult={k: [_pattern(str(w)) for w in v] for k, v in (data.get("adult") or {}).items()},
        water=[_pattern(str(w)) for w in data.get("water") or []],
        electricity=[_pattern(str(w)) for w in data.get("electricity") or []],
        never={k: [_pattern(str(w)) for w in v] for k, v in (data.get("never") or {}).items()},
    )


def _found(patterns: list[re.Pattern], text: str) -> str:
    """The first word of the patterns in the text, as the text has it, or ""."""
    for p in patterns:
        m = p.search(text)
        if m:
            return m.group(0)
    return ""


def _text(lines: list[str]) -> str:
    """The prose of the lines: no block fences, no mathematics, no attributes and no references."""
    t = " ".join(ln for ln in lines if not ln.lstrip().startswith(":::"))
    t = re.sub(r"\$\$.*?\$\$|\$[^$]*\$", " ", t)
    t = re.sub(r"\{[^{}]*\}|\[@[^\]]*\]|@[a-z]+:[\w.:-]*\w", " ", t)
    return t


def _a(word: str) -> str:
    return f"an {word}" if word[:1] in "aeiou" else f"a {word}"


def _all(b) -> list[str]:
    """The lines of the block and of the blocks in it."""
    return b.src + [ln for x in b.inner for ln in _all(x)]


def check_volume(book, v, conv, diags: Diags):
    """H001 to H003 for the labs of the volume v, from what the converter read (conv.blocks)."""
    cache: dict[str, Words] = {}
    for b in conv.blocks:
        if b.kind != "lab":
            continue
        kind = b.attrs.get("kind", "")
        what = f"the lab {b.label}" if b.label else "a lab with no label"
        safety = [x for x in b.inner if x.kind == "safety"]
        if kind == "home" and not safety:
            diags.fault(b.path, b.line, 1, "H001", f"{what} is a home lab with no safety block",
                        "add a ::: safety block inside the lab that names the hazards and how to avoid them")
        for s in safety:
            if not _text(_all(s)).strip():
                diags.fault(s.path, s.line, 1, "H001", f"the safety block of {what} is empty",
                            "name the hazards of the lab and how to avoid them")
        if kind not in ADULT_KINDS:
            continue
        if b.lang not in cache:
            cache[b.lang] = words(b.lang, book.root)
        w = cache[b.lang]
        body = _text(b.src + [ln for x in b.inner if x.kind != "safety" for ln in _all(x)])
        for thing, patterns in w.never.items():
            word = _found(patterns, body)
            if word:
                diags.fault(b.path, b.line, 1, "H003", f"{what} uses '{word}': a lab never uses {thing}",
                            "change the lab (the list is in section 41.6 of docs/plan/41-experiments.md); "
                            "a warning goes in the ::: safety block")
        if v.level in ADULT_LEVELS and b.attrs.get("adult", "") not in YES:
            text = body + " " + " ".join(_text(_all(s)) for s in safety)
            why = next(((k, x) for k, p in w.adult.items() if (x := _found(p, text))), None)
            if why is None and (x := _found(w.water, text)) and (y := _found(w.electricity, text)):
                why = ("water and electricity", f"'{x}' and '{y}'")
            elif why is not None:
                why = (why[0], f"'{why[1]}'")
            if why:
                diags.fault(b.path, b.line, 1, "H002", f"{what} in {_a(v.level)} volume names {why[1]} ({why[0]}), "
                            "so the reader does it with an adult", "add adult=true to the lab; the book prints "
                            "With an adult")
