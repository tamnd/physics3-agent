"""The programs that phb runs, and where to get them. A program that is not on PATH stops the run with a message
that names the program and its package, not with a traceback of FileNotFoundError (handbook CI of 2026-12-21: the
runner had no poppler-utils, and `phb build --all --draft` stopped in figs.py with "No such file or directory:
'pdfseparate'")."""

from __future__ import annotations

import os
import shutil
import subprocess

POPPLER = "poppler-utils (apt install poppler-utils; brew install poppler)"
WHERE = {
    "tectonic": "Tectonic (https://tectonic-typesetting.github.io/)",
    "pandoc": "pandoc 3.x (https://pandoc.org/installing.html)",
    "pdfseparate": POPPLER,
    "pdftocairo": POPPLER,
    "pdfinfo": POPPLER,
    "node": "Node.js (https://nodejs.org/)",
    "go": "Go (https://go.dev/dl/)",
}


class MissingTool(SystemExit):
    """A program that phb needs is not on PATH. It is a SystemExit, so phb stops with the message and exit code 1,
    also from a thread or a process of a pool (the futures give it back as it is)."""


def message(tool: str, what: str = "") -> str:
    """The message for a program that is not on PATH: the program, what needs it, and where to get it."""
    where = WHERE.get(tool)
    return (f"phb: the program {tool} is not on PATH" + (f" (for {what})" if what else "")
            + (f"; install {where}" if where else ""))


def need(names: list[str], what: str = "") -> None:
    """Stop with a MissingTool when one of the programs `names` is not on PATH. For the programs that phb runs
    through `nice` (latex.py, epub.py): nice gives exit code 127 for a program it cannot find, not an error."""
    for name in names:
        if shutil.which(name) is None:
            raise MissingTool(message(name, what))


def missing(exc: BaseException) -> str:
    """The message for an error that is a program not on PATH, else "". subprocess gives FileNotFoundError with the
    name of the program when it cannot start it; a missing file (a path, or a program that is on PATH) is no
    missing program."""
    name = getattr(exc, "filename", None)
    if not isinstance(exc, FileNotFoundError) or not isinstance(name, str) or not name or os.sep in name:
        return ""
    return message(name) if shutil.which(name) is None else ""


def run(cmd: list[str], what: str = "", **kw) -> subprocess.CompletedProcess:
    """subprocess.run(cmd, **kw), with a MissingTool in place of the FileNotFoundError of a program not on PATH."""
    try:
        return subprocess.run(cmd, **kw)
    except FileNotFoundError as e:
        if missing(e):
            raise MissingTool(message(cmd[0], what)) from None
        raise
