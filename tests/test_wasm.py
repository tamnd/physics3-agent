"""The moving figures that run a WebAssembly bundle of the handbook (phb/wasm.py, sim: of figure.yaml): the field
sim:, the attribute data-sim and the meta tags of a page, and, with Go and Node, the build of a small bundle, its
files in out/figures/wasm/ and the checks of a model that calls it.

    uv run pytest tests/test_wasm.py
"""

from __future__ import annotations

import os
import shutil

import pytest

from phb import interactive, wasm

GO = shutil.which("go")
NODE = shutil.which("node")
needs_go_node = pytest.mark.skipif(GO is None or NODE is None, reason="needs go and node")

YAML = """
sim: {sim}
inputs:
  - {{key: a, label: "<var>a</var>", min: 0, max: 10, step: 1, start: 2}}
readout:
  - {{key: x, label: "<var>x</var>", digits: 1}}
checks:
  - in: {{a: 3}}
    out: {{x: {want}}}
"""
JS = ('phbFigure("twice", {view: "0 0 10 10", model: function (v) { return {x: phbSim.twice.f(v.a)}; }, '
      'draw: function () { return ""; }});\n')
GO_MOD = "module example.org/sims\n\ngo 1.21\n"
MAIN = """//go:build js && wasm

package main

import "syscall/js"

func main() {
	f := js.FuncOf(func(this js.Value, args []js.Value) any { return 2 * args[0].Float() })
	js.Global().Set("phbSim", map[string]any{"twice": map[string]any{"f": f}})
	js.Global().Call("phbSimReady", "X1")
	select {}
}
"""


def handbook(tmp_path, sim: str = "X1", want: int = 6) -> str:
    root = tmp_path / "handbook"
    d = root / "interactive" / "twice"
    d.mkdir(parents=True)
    (d / "figure.yaml").write_text(YAML.format(sim=sim, want=want), encoding="utf-8")
    (d / "figure.js").write_text(JS, encoding="utf-8")
    web = root / "sims" / "web" / "X1"
    web.mkdir(parents=True)
    (root / "sims" / "go.mod").write_text(GO_MOD, encoding="utf-8")
    (web / "main.go").write_text(MAIN, encoding="utf-8")
    return str(root)


def test_sim_is_the_code_of_a_volume(tmp_path):
    root = handbook(tmp_path)
    fig, faults = interactive.load(os.path.join(root, "interactive", "twice"))
    assert faults == [] and fig.sim == "X1"
    for bad in ("x1", "M", "3", "[M1]"):
        shutil.rmtree(tmp_path / "handbook")
        root = handbook(tmp_path, sim=bad)
        fig, faults = interactive.load(os.path.join(root, "interactive", "twice"))
        assert fig is None and any("sim is the code of a volume" in f for f in faults), bad


def test_the_page_names_the_bundle(tmp_path):
    root = handbook(tmp_path)
    fig, _ = interactive.load(os.path.join(root, "interactive", "twice"))
    page = '<figure id="fig-t" data-figure="twice"><svg class="fig-img"></svg><figcaption>A</figcaption></figure>'
    out, used = interactive.apply(page, {"twice": fig}, "en", "Move", "Reset")
    assert used == ["twice"] and '<figure id="fig-t" data-figure="twice" data-sim="X1">' in out
    assert interactive.FIGURE_SIM.findall(out) == ["X1"]
    head = interactive.head("/read/", used, {"X1": "wasm/X1.abc.wasm", wasm.EXEC: "wasm/wasm_exec.def.js"})
    assert '<meta name="phb-wasm-X1" content="/read/figures/wasm/X1.abc.wasm">' in head
    assert '<meta name="phb-wasm-exec" content="/read/figures/wasm/wasm_exec.def.js">' in head
    assert "phb-wasm" not in interactive.head("/read/", used, {wasm.EXEC: "wasm/wasm_exec.def.js"})


def test_with_no_go_the_figures_stay_still(tmp_path, monkeypatch):
    monkeypatch.setenv("PHB_GO", "")
    monkeypatch.setattr(wasm.shutil, "which", lambda name: None)
    names, faults = wasm.publish(str(tmp_path / "out"), handbook(tmp_path), ["X1"])
    assert names == {} and len(faults) == 1 and faults[0].startswith("warning: no go")
    assert wasm.build(str(tmp_path / "handbook"), "X1")[0] is None


@needs_go_node
def test_the_bundle_builds_once_and_runs_the_checks(tmp_path, monkeypatch):
    monkeypatch.setenv("PHB_WASM_DIR", str(tmp_path / "cache"))
    root = handbook(tmp_path)
    path, fault = wasm.build(root, "X1")
    assert fault == "" and path and os.path.getsize(path) > 1000
    stamp = os.path.getmtime(path)
    assert wasm.build(root, "X1") == (path, "") and os.path.getmtime(path) == stamp
    assert wasm.build(root, "Y2")[0] is None

    out = str(tmp_path / "out")
    names, faults = wasm.publish(out, root, ["X1"])
    assert faults == [] and set(names) == {"X1", wasm.EXEC}
    assert names["X1"].startswith("wasm/X1.") and names["X1"].endswith(".wasm")
    for n in names.values():
        assert os.path.isfile(os.path.join(out, "figures", n))

    figs, faults = interactive.registry(root)
    assert faults == [] and figs["twice"].sim == "X1"
    assert interactive.check_models({"twice": figs["twice"]}) == []

    shutil.rmtree(tmp_path / "handbook")
    root = handbook(tmp_path, want=7)
    figs, _ = interactive.registry(root)
    assert interactive.check_models({"twice": figs["twice"]}) == ["twice: check 1: x is 6, not 7"]


@needs_go_node
def test_a_bundle_that_does_not_build_is_a_fault_of_its_figure(tmp_path, monkeypatch):
    monkeypatch.setenv("PHB_WASM_DIR", str(tmp_path / "cache"))
    root = handbook(tmp_path)
    with open(os.path.join(root, "sims", "web", "X1", "main.go"), "a", encoding="utf-8") as f:
        f.write("func broken( {\n")
    figs, _ = interactive.registry(root)
    faults = interactive.check_models({"twice": figs["twice"]})
    assert len(faults) == 1 and faults[0].startswith("twice: go build of sims/web/X1/ for js/wasm fails")
