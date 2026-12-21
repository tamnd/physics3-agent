"""Tests of phb/tools.py: a program that phb needs and that is not on PATH stops the run with a message that names
the program and its package, not with a traceback (handbook CI of 2026-12-21: no poppler-utils on the runner).

    uv run pytest tests/test_tools.py
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys

import pytest
from conftest import write

from phb import figs, tools


def test_a_program_not_on_path_gives_its_package(monkeypatch):
    monkeypatch.setenv("PATH", "/nonexistent")
    with pytest.raises(tools.MissingTool) as e:
        tools.run(["pdfseparate", "f.pdf", "p-%d.pdf"], "the TikZ figures", check=True)
    assert str(e.value) == ("phb: the program pdfseparate is not on PATH (for the TikZ figures); install "
                            "poppler-utils (apt install poppler-utils; brew install poppler)")
    assert isinstance(e.value, SystemExit)          # phb stops with the message and exit code 1
    with pytest.raises(tools.MissingTool, match="Tectonic"):
        tools.need(["tectonic"], "phb build --draft")


def test_a_missing_file_is_no_missing_program(tmp_path):
    """A program that is there and a missing folder or file give the error of subprocess as it is."""
    with pytest.raises(FileNotFoundError):
        tools.run([sys.executable, "-c", ""], cwd=str(tmp_path / "no-such-folder"))
    assert tools.missing(FileNotFoundError(2, "No such file or directory", str(tmp_path / "f.pdf"))) == ""
    assert tools.missing(FileNotFoundError(2, "No such file or directory", "no-such-program-of-phb")).startswith(
        "phb: the program no-such-program-of-phb is not on PATH")
    assert tools.missing(ValueError("pdfseparate")) == ""


def test_the_tikz_figures_without_poppler_stop_with_its_name(tmp_path, monkeypatch):
    """Tectonic runs, and pdfseparate is not there: the run stops at the first document with the name of the package,
    in place of the FileNotFoundError of _compile_doc."""
    real = subprocess.run

    def run(cmd, cwd=None, **kw):
        if cmd[0] == "tectonic":
            open(os.path.join(cwd, "f.pdf"), "w").write("pdf")
            return subprocess.CompletedProcess(cmd, 0, "", "")
        if cmd[0] in ("pdfseparate", "pdftocairo"):
            raise FileNotFoundError(2, "No such file or directory", cmd[0])
        return real(cmd, cwd=cwd, **kw)

    which = shutil.which
    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(shutil, "which", lambda n, *a, **k: None if n.startswith("pdf") else which(n, *a, **k))
    with pytest.raises(tools.MissingTool, match=r"pdfseparate is not on PATH \(for the TikZ figures\); install "
                                                r"poppler-utils"):
        figs.compile_tikz("T1", [(f"f{i}", r"\draw (0,0) -- (1,0);") for i in range(20)], str(tmp_path), jobs=2)


def test_phb_figs_without_tectonic_stops_with_a_message_and_no_traceback(tmp_path):
    """The volumes draw in a pool of processes (run_volumes): the MissingTool of a worker stops the run, and the
    volumes left do not draw again in this process. phb gives the message and exit code 1."""
    files = {}
    for c in ("T6", "T7", "T8"):
        files[f"figs/{c}/{c.lower()}-square.py"] = "def tikz():\n    return r\"\\draw (0,0) rectangle (1,1);\"\n"
    root = str(tmp_path / "hb")
    write(root, files)
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    env = {**os.environ, "PATH": str(bin_), "PHB_FIG_DIR": str(tmp_path / "store"), "PHB_FIG_JOBS": "3",
           "XDG_CACHE_HOME": str(tmp_path / "cache")}
    r = subprocess.run([sys.executable, "-m", "phb", "figs", "--root", root, "--lang", "en"], capture_output=True,
                       text=True, env=env, timeout=300)
    assert r.returncode == 1, r.stderr
    assert "Traceback" not in r.stderr
    assert "phb: the program tectonic is not on PATH (for the TikZ figures); install Tectonic" in r.stderr
