"""Diagnostics: a fault, a warning or a listed item, with a code, a file, a line and a column.

The form is the one that editors and CI read:

    content/A1-linear-algebra/02-systems/03-row-reduction.md:41:17: R002 fault: @thm:rank-nulity names no label
        hint: did you mean @thm:rank-nullity?
"""

from __future__ import annotations

from dataclasses import dataclass

FAULT, WARNING, LISTED = "fault", "warning", "listed"


@dataclass(frozen=True)
class Diag:
    path: str      # relative to the root of the handbook, slash separated
    line: int      # from 1; 0 for a whole file
    col: int       # from 1, in characters
    code: str      # "R002"
    level: str     # fault, warning or listed
    msg: str
    hint: str = ""

    def __str__(self) -> str:
        s = f"{self.path}:{self.line}:{self.col}: {self.code} {self.level}: {self.msg}"
        return s + (f"\n    hint: {self.hint}" if self.hint else "")

    def github(self) -> str:
        kind = "error" if self.level == FAULT else "warning" if self.level == WARNING else "notice"
        where = f"file={self.path},line={max(self.line, 1)},col={max(self.col, 1)}"
        return f"::{kind} {where},title={self.code}::{self.msg}"

    def json(self) -> dict:
        return {"path": self.path, "line": self.line, "col": self.col, "code": self.code, "level": self.level,
                "msg": self.msg, "hint": self.hint}


class Diags(list):
    """A list of diagnostics with helpers to add them."""

    def fault(self, path: str, line: int, col: int, code: str, msg: str, hint: str = ""):
        self.append(Diag(path, line, col, code, FAULT, msg, hint))

    def warn(self, path: str, line: int, col: int, code: str, msg: str, hint: str = ""):
        self.append(Diag(path, line, col, code, WARNING, msg, hint))

    def listed(self, path: str, line: int, col: int, code: str, msg: str, hint: str = ""):
        self.append(Diag(path, line, col, code, LISTED, msg, hint))


def summary(diags: list[Diag], kinds: str = "UN") -> str:
    """A Markdown table of the diagnostics with a code that starts with a letter of `kinds` (the units checks U and the
    computed examples N), one row for each chapter (content/<volume>/<chapter>/) and one column for each code, with a
    total row and a total column. A file outside a chapter is a row of its own. It shows where the warnings are before
    a version makes them faults."""
    rows: dict[str, dict[str, int]] = {}
    for d in diags:
        if not d.code or d.code[0] not in kinds:
            continue
        parts = d.path.split("/")
        key = "/".join(parts[1:3]) if parts[0] == "content" and len(parts) > 3 else d.path
        row = rows.setdefault(key, {})
        row[d.code] = row.get(d.code, 0) + 1
    if not rows:
        return f"No {' or '.join(kinds)} diagnostics."
    codes = sorted({c for row in rows.values() for c in row})
    out = ["| Chapter | " + " | ".join(codes) + " | Total |", "|---|" + "---:|" * (len(codes) + 1)]
    for key in sorted(rows):
        row = rows[key]
        out.append(f"| {key} | " + " | ".join(str(row.get(c, "")) for c in codes) + f" | {sum(row.values())} |")
    total = {c: sum(row.get(c, 0) for row in rows.values()) for c in codes}
    out.append("| Total | " + " | ".join(str(total[c]) for c in codes) + f" | {sum(total.values())} |")
    return "\n".join(out)
