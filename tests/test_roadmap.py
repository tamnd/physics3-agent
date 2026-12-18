"""Tests of `phb roadmap` (phb/roadmap.py) against the Python prototype of the plan.

testdata/roadmap-prototype/ has tools/catalogue.py and tools/regen.py of docs/plan/roadmap/ in tamnd/physics3-handbook
(commit d3bbd2d), as they are. Each test makes a plan folder with them, runs the prototype and phb on the same
files, and compares the outputs and the exit codes.

    uv run pytest tests/test_roadmap.py
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys

import pytest

from phb import roadmap
from phb.__main__ import main

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROTO = os.path.join(HERE, "testdata", "roadmap-prototype")
GEN = ["coverage", "graph", "paths", "phases"]       # the plan files with a generated block, as in the handbook


def make(root, physh=None, edit=None) -> str:
    """A plan folder in root: the prototype, a shelf file for each shelf, and the files with generated blocks.
    `physh(v)` gives the disciplines of a volume (default: all of them for a graduate or a research volume, else
    General Physics), and `edit(text)` changes the text of catalogue.py."""
    plan = os.path.join(root, "docs", "plan", "roadmap")
    os.makedirs(os.path.join(plan, "tools"), exist_ok=True)
    for name in ("catalogue.py", "regen.py"):
        shutil.copy(os.path.join(PROTO, name), os.path.join(plan, "tools", name))
    if edit:
        p = os.path.join(plan, "tools", "catalogue.py")
        with open(p, encoding="utf-8") as f:
            text = edit(f.read())
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
    cat = roadmap.Plan(plan)
    every = cat.physh
    physh = physh or (lambda v: every if v["level"] in ("graduate", "research") else ["General Physics"])
    for sh, name in cat.files.items():
        with open(os.path.join(plan, name), "w", encoding="utf-8") as f:
            f.write(f"# {cat.shelves[sh]}\n\n")
            for v in cat.vols:
                if v["code"][0] == sh:
                    f.write(f"### {v['code']} {v['title']}\n\n```yaml\ncode: {v['code']}\nlevel: {v['level']}\n"
                            f"physh: [{', '.join(physh(v))}]\n```\n\nThe plan of the volume.\n\n")
    for name in GEN:
        with open(os.path.join(plan, f"{name}.md"), "w", encoding="utf-8") as f:
            f.write(f"# {name.capitalize()}\n\nThe text.\n\n<!-- gen:{name} -->\nold\n<!-- /gen -->\n\nThe end.\n")
    with open(os.path.join(plan, "volumes.md"), "w", encoding="utf-8") as f:
        f.write("# All volumes\n")
    return plan


def proto(plan: str, *args: str, script: str = "catalogue.py") -> tuple[str, int]:
    r = subprocess.run([sys.executable, os.path.join(plan, "tools", script), *args], capture_output=True,
                       text=True, timeout=120)
    return r.stdout.replace("(set MATH3_ROADMAP)", "(set PHB_ROADMAP)"), r.returncode       # the variable of phb


def proto_check(plan: str) -> tuple[str, int]:
    """What the three scripts print, one after the other, and 1 when one fails."""
    outs = [proto(plan, "check"), proto(plan, "coverage"), proto(plan, "--check", script="regen.py")]
    return "".join(o for o, _ in outs), 1 if any(c for _, c in outs) else 0


def phb(capsys, *args: str) -> tuple[str, int]:
    capsys.readouterr()
    code = main(["roadmap", *args])
    return capsys.readouterr().out, code


@pytest.fixture(autouse=True)
def _no_math3(monkeypatch, tmp_path_factory):
    none = str(tmp_path_factory.mktemp("m3") / "none.yaml")
    monkeypatch.setenv("PHB_ROADMAP", none)
    monkeypatch.setenv("MATH3_ROADMAP", none)          # the variable of the prototype


def test_the_same_output_as_the_three_scripts(tmp_path, capsys):
    plan = make(tmp_path)
    want = proto_check(plan)
    assert want[1] == 1 and want[0].endswith("stale: volumes.md, coverage.md, graph.md, paths.md, phases.md\n")
    assert phb(capsys, "check", "--plan", plan) == want
    assert phb(capsys, "check", "--root", str(tmp_path)) == want


def test_regen_writes_what_the_prototype_writes(tmp_path, capsys):
    plan = make(tmp_path / "a")
    other = make(tmp_path / "b")
    assert phb(capsys, "regen", "--plan", plan) == (
        "updated: volumes.md, coverage.md, graph.md, paths.md, phases.md\n", 0)
    assert proto(other, script="regen.py")[1] == 0
    for name in ["volumes", *GEN]:
        a = open(os.path.join(plan, f"{name}.md"), encoding="utf-8").read()
        assert a == open(os.path.join(other, f"{name}.md"), encoding="utf-8").read(), name
        assert "The end." in a or name == "volumes"
    out, code = proto_check(plan)
    assert (out, code) == phb(capsys, "check", "--plan", plan)
    assert code == 0 and out.startswith("ok\n181 volumes 71640 pages\nCounter({") and out.endswith("stale: none\n")
    assert phb(capsys, "regen", "--plan", plan) == ("updated: none\n", 0)


@pytest.mark.parametrize("cmd", roadmap.CMDS)
def test_each_command_prints_what_the_prototype_prints(tmp_path, capsys, cmd):
    plan = make(tmp_path)
    assert phb(capsys, "print", cmd, "--plan", plan) == proto(plan, cmd)


def data_line(code: str, change):
    """An edit of catalogue.py: change(fields) on the DATA line of the volume code."""
    def edit(text: str) -> str:
        m = re.search(rf"^{code}\|.*$", text, re.M)
        return text[:m.start()] + "|".join(change(m.group(0).split("|"))) + text[m.end():]
    return edit


def setf(i: int, value: str):
    return lambda f: f[:i] + [value] + f[i + 1:]


@pytest.mark.parametrize("edit, fault", [
    (data_line("S3", setf(5, "S1,S99")), "S3: unknown S99"),
    (data_line("S5", setf(5, "S2,S8")), "S5: S8 higher level"),
    (data_line("F1", setf(5, "S15,F4")), "F1: F4 later year"),
    (data_line("S7", setf(5, "S1,S3,S4,S6")), "S7: S1 redundant"),
    (lambda t: t.replace("S2|Light and Sound|elementary|1,2|130||\n", "S2|Light and Sound|elementary|1,2|130||\n" * 2),
     "duplicate code"),
])
def test_the_faults_of_the_catalogue(tmp_path, capsys, edit, fault):
    plan = make(tmp_path, edit=edit)
    want = proto(plan, "check")
    assert want[1] == 1 and fault in want[0].split("\n")
    assert phb(capsys, "print", "check", "--plan", plan) == want


def test_a_cycle(tmp_path, capsys):
    """The prototype finds the cycle; its reading order would run for ever, and phb stops."""
    plan = make(tmp_path, edit=data_line("S1", setf(5, "S3")))
    want = proto(plan, "check")
    assert want[1] == 1 and "cycle S1->S3->S1" in want[0]
    assert phb(capsys, "print", "check", "--plan", plan) == want
    out, code = phb(capsys, "check", "--plan", plan)
    assert code == 1 and out.startswith(want[0])


def test_the_math3_codes(tmp_path, capsys, monkeypatch):
    m3 = tmp_path / "math3.yaml"
    m3.write_text("volumes:\n  - code: S6\n    level: elementary\n  - code: N1\n    level: graduate\n",
                  encoding="utf-8")
    monkeypatch.setenv("PHB_ROADMAP", str(m3))
    monkeypatch.setenv("MATH3_ROADMAP", str(m3))
    plan = make(tmp_path)
    want = proto(plan, "check")
    lines = want[0].split("\n")
    assert "M1: math3:N1 higher level" in lines and "S8: math3:S9 not in Math 3.0" in lines
    assert "S6: math3:S6 not in Math 3.0" not in lines and "math3 codes not checked" not in want[0]
    assert phb(capsys, "print", "check", "--plan", plan) == want
    monkeypatch.delenv("PHB_ROADMAP")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))       # phb reads PHB_ROADMAP, not MATH3_ROADMAP
    out, _ = phb(capsys, "print", "check", "--plan", plan)
    assert "math3 codes not checked: no roadmap.yaml of math3-handbook (set PHB_ROADMAP)" in out


def test_the_faults_of_the_coverage(tmp_path, capsys):
    plan = make(tmp_path, physh=lambda v: ["General Physics", "Fluid Dynamics"] if v["level"] == "graduate" else
                ["General Physics"] if v["code"] != "X3" else [])
    want = proto(plan, "coverage")
    assert want[1] == 1 and "Volumes without disciplines: X3." in want[0]
    assert "Disciplines without a graduate or a research volume: Accelerators & Beams;" in want[0]
    assert phb(capsys, "print", "coverage", "--plan", plan) == want


def test_the_command_line(tmp_path, capsys):
    assert main(["roadmap", "check", "--plan", str(tmp_path)]) == 1
    assert "phb roadmap: no catalogue" in capsys.readouterr().err
    plan = make(tmp_path)
    assert main(["roadmap", "print", "--plan", plan]) == 2
    assert "give one of check, yaml" in capsys.readouterr().err
    (tmp_path / "docs" / "plan" / "roadmap" / "tools" / "catalogue.py").write_text("DATA = ''\n", encoding="utf-8")
    assert main(["roadmap", "check", "--plan", plan]) == 1
    assert "has no SHELVES, FILES, PHYSH, PATHS" in capsys.readouterr().err
