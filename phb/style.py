"""The text rules that hold for every Markdown and YAML file: of the handbook, and of this repository.

- W001: no em dash, no en dash, no ellipsis character.
- S004: no page break (a form feed or a LaTeX page break command).
- S005: one paragraph is one line; no tab, no trailing space, and a final newline.
- S014: no UTF-8 that was read as cp1252 or Latin-1 and written as UTF-8 again, as U+00C3 U+00B4 for "ô".

The rule on paragraphs applies to the body of a Markdown file only; the front matter, YAML files, code blocks and
the lines of lists, tables, quotes, headings, fenced divs and displays are not paragraphs.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

DASHES = {"\u2014": "em dash", "\u2013": "en dash", "\u2026": "ellipsis character"}
PAGEBREAK = re.compile(r"\\(newpage|clearpage|pagebreak)\b|\f")
# a line that opens or belongs to a block which is not a paragraph
BLOCK = re.compile(r"^\s*(:::|#|[-*+] |\d+\. |\||>|<|```|~~~|\$\$|---$|- \[|!\[)")


# S014: a run of two or more characters that are not ASCII; double-encoded UTF-8 is such a run
_NON_ASCII = re.compile(r"[^\x00-\x7f]{2,}")
# a UTF-8 sequence of two, three or four bytes
_UTF8 = re.compile(rb"[\xc2-\xdf][\x80-\xbf]|[\xe0-\xef][\x80-\xbf]{2}|[\xf0-\xf4][\x80-\xbf]{3}")
# what a double-encoded sequence of the handbook decodes to: Latin-1 letters and signs, the Vietnamese letters, the
# combining marks, Greek, and the punctuation, arrows and signs of mathematics. A pair of real characters that happens
# to be UTF-8 of something else, as "×²" (a Hebrew letter) or "Å³" (U+0173), is no fault.
_VI_EXTRA = set("ăĂđĐĩĨũŨơƠưƯ")


def _plausible(c: str) -> bool:
    o = ord(c)
    return (0xa0 <= o <= 0xff or c in _VI_EXTRA or 0x300 <= o <= 0x36f or 0x391 <= o <= 0x3c9
            or 0x1e00 <= o <= 0x1eff or 0x2000 <= o <= 0x22ff)


def _byte(c: str) -> int:
    """The byte of c in cp1252, else in Latin-1, else 0 (no byte, so no UTF-8 sequence runs over c)."""
    for enc in ("cp1252", "latin-1"):
        try:
            return c.encode(enc)[0]
        except UnicodeEncodeError:
            continue
    return 0


def double_encoded(line: str) -> list[tuple[int, str, str]]:
    """(column from 0, text, fixed text) of each run of `line` with UTF-8 in it that was read as cp1252 or Latin-1:
    the characters of the run give the bytes of a valid UTF-8 sequence again. "Ã" alone, a Vietnamese capital
    letter (ĐÃ), is no UTF-8 sequence, and neither is a letter that cp1252 cannot write."""
    out = []
    for m in _NON_ASCII.finditer(line):
        run = m.group()
        raw = bytes(_byte(c) for c in run)
        hits = [(h.start(), h.end(), fix) for h in _UTF8.finditer(raw)
                if all(map(_plausible, fix := h.group().decode("utf-8")))]
        if hits:
            a, e = hits[0][0], hits[-1][1]
            fixed, last = "", a
            for s0, e0, fix in hits:
                fixed += run[last:s0] + fix
                last = e0
            out.append((m.start() + a, run[a:e], fixed))
    return out


@dataclass(frozen=True)
class Fault:
    line: int
    col: int
    code: str
    message: str
    hint: str = ""


def encoding_faults(text: str, line0: int = 1) -> list[Fault]:
    """S014 on each line of `text` (the first line is line0)."""
    return [Fault(i, col + 1, "S014", f"“{bad}” is UTF-8 that was read as cp1252 and encoded again",
                  f"write “{fixed}”")
            for i, ln in enumerate(text.split("\n"), line0) for col, bad, fixed in double_encoded(ln)]


def front_end(lines: list[str]) -> int:
    """The number of lines of the YAML front matter of a Markdown file, with its two fences; 0 without one."""
    if not lines or lines[0] != "---":
        return 0
    return next((j + 1 for j in range(1, len(lines)) if lines[j] == "---"), 0)


def check_text(text: str, markdown: bool) -> list[Fault]:
    """The faults of the text of one file. `markdown` turns on the rule on paragraphs."""
    faults: list[Fault] = []
    if text and not text.endswith("\n"):
        faults.append(Fault(text.count("\n") + 1, 1, "S005", "the file does not end with a newline"))
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    front = front_end(lines) if markdown else 0
    fence = None
    for i, line in enumerate(lines, 1):
        for ch, name in DASHES.items():
            col = line.find(ch)
            if col >= 0:
                faults.append(Fault(i, col + 1, "W001", f"{name}"))
        faults += encoding_faults(line, i)
        m = PAGEBREAK.search(line)
        if m:
            faults.append(Fault(i, m.start() + 1, "S004", "page break"))
        if "\t" in line:
            faults.append(Fault(i, line.index("\t") + 1, "S005", "tab"))
        if line != line.rstrip():
            faults.append(Fault(i, len(line.rstrip()) + 1, "S005", "trailing space"))
        if not markdown or i <= front:
            continue
        f = re.match(r"^\s*(`{3,}|~{3,})", line)
        if f:
            if fence is None:
                fence = f.group(1)[0]
            elif fence == f.group(1)[0]:
                fence = None
            continue
        if fence or not line.strip() or BLOCK.match(line) or line.startswith("    "):
            continue
        if i < len(lines):
            nxt = lines[i]
            if nxt.strip() and not BLOCK.match(nxt) and not nxt.startswith("    "):
                faults.append(Fault(i, len(line) + 1, "S005", "the paragraph continues on the next line"))
    return faults
