"""The moving figures of the web reader: the registry, the controls of a figure and the scripts of a page.

A moving figure is a folder with two files:

    figure.yaml   the inputs (sliders), the readout, the sentences of the readout and the checks of the model
    figure.js     phbFigure("<name>", {view, model, draw}): the model and the drawing, in JavaScript

phb ships the figures of site/figures/ (orbit, projectile), and a handbook adds its own in interactive/<name>/. A
figure of the text names one with `interactive=<name>` (md.py); the PDF and the EPUB show the still picture of
`fig=`, and the web page shows the same picture, with the controls of this module under it, which
site/figures/figures.js starts. docs/figures.md tells a writer how to add one.

A figure with `sim: <code>` in figure.yaml runs the WebAssembly bundle of a volume (wasm.py): its model calls
phbSim.<name> of the bundle, figure.js loads the bundle when the figure comes near the screen, and the checks run on
the bundle in Node.
"""

from __future__ import annotations

import html
import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from functools import lru_cache

import yaml

from . import wasm
from .paths import asset

FOLDER = "interactive"          # the moving figures of a handbook, beside content/ and figs/
NAME = re.compile(r"^[a-z][a-z0-9-]*$")
KEY = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
# the markup that a label may hold: the symbols of the readout, as <var>v</var><sub>c</sub>
MARKUP = re.compile(r"</?(?:var|sub|sup|i|b|em)>")
LANGS = ("en", "vi")
RUNTIME = ("figures.js", "figures.css")
FIGURE = re.compile(r'(<figure\b[^>]*\sdata-figure="([^"]*)"[^>]*>)(.*?)(<figcaption\b|</figure>)', re.S)
FIGURE_NAME = re.compile(r'<figure\b[^>]*\sdata-figure="([^"]+)"')
FIGURE_SIM = re.compile(r'<figure\b[^>]*\sdata-sim="([A-Z][0-9]+)"')


@dataclass
class Figure:
    name: str
    folder: str
    inputs: list[dict] = field(default_factory=list)
    readout: list[dict] = field(default_factory=list)
    say: dict[str, dict[str, str]] = field(default_factory=dict)
    checks: list[dict] = field(default_factory=list)
    sim: str = ""                   # the code of the WebAssembly bundle that the model runs (wasm.py), or ""

    @property
    def script(self) -> str:
        return os.path.join(self.folder, "figure.js")


def shipped() -> str:
    """The folder of the figures that phb ships (site/figures/ in the source, phb/assets/site/figures/ in the
    wheel)."""
    return asset("site", "figures")


def _text(value, where: str, faults: list[str]) -> dict[str, str]:
    """A text of figure.yaml: one string for each language, or one string for all of them."""
    if isinstance(value, str):
        out = dict.fromkeys(LANGS, value)
    elif isinstance(value, dict) and "en" in value and all(isinstance(v, str) for v in value.values()):
        out = {lang: value.get(lang, value["en"]) for lang in LANGS} | {k: v for k, v in value.items()}
    else:
        faults.append(f"{where} must be a text, or a text for each language with at least en")
        return dict.fromkeys(LANGS, "")
    for lang, s in out.items():
        rest = MARKUP.sub("", s)
        if "<" in rest or ">" in rest:
            faults.append(f"{where} ({lang}) may hold only <var>, <sub>, <sup>, <i>, <b> and <em>")
    return out


def _number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def load(folder: str) -> tuple[Figure | None, list[str]]:
    """Read and check the figure of a folder. (the figure, or None; the faults)."""
    name = os.path.basename(os.path.normpath(folder))
    where = f"{FOLDER}/{name}"
    faults: list[str] = []
    if not NAME.match(name):
        faults.append(f"{where}: the name of a moving figure is lower case letters, digits and hyphens")
    path, script = os.path.join(folder, "figure.yaml"), os.path.join(folder, "figure.js")
    for p in (path, script):
        if not os.path.isfile(p):
            faults.append(f"{where}: {os.path.basename(p)} is missing")
    if faults:
        return None, faults
    try:
        data = yaml.safe_load(open(path, encoding="utf-8")) or {}
    except yaml.YAMLError as e:
        return None, [f"{where}/figure.yaml: {e}"]
    if not isinstance(data, dict):
        return None, [f"{where}/figure.yaml: the file must be a mapping"]
    if not re.search(r"""phbFigure\(\s*["']""" + re.escape(name) + r"""["']""", open(script, encoding="utf-8").read()):
        faults.append(f'{where}/figure.js: it must call phbFigure("{name}", ...)')
    fig = Figure(name, folder)
    for i, x in enumerate(data.get("inputs") or []):
        w = f"{where}/figure.yaml: input {i + 1}"
        if not isinstance(x, dict) or not KEY.match(str(x.get("key", ""))):
            faults.append(f"{w} needs a key (letters, digits and _)")
            continue
        nums = [x.get(k) for k in ("min", "max", "step", "start")]
        if not all(_number(n) for n in nums):
            faults.append(f"{w} needs the numbers min, max, step and start")
            continue
        lo, hi, step, start = nums
        if not (lo < hi and step > 0 and lo <= start <= hi):
            faults.append(f"{w} needs min < max, step > 0 and min <= start <= max")
        fig.inputs.append({"key": x["key"], "label": _text(x.get("label", x["key"]), f"{w} label", faults),
                           "min": lo, "max": hi, "step": step, "start": start})
    if not fig.inputs:
        faults.append(f"{where}/figure.yaml: a moving figure needs at least one input")
    if len({x["key"] for x in fig.inputs}) != len(fig.inputs):
        faults.append(f"{where}/figure.yaml: two inputs have the same key")
    for i, x in enumerate(data.get("readout") or []):
        w = f"{where}/figure.yaml: readout {i + 1}"
        if not isinstance(x, dict) or not KEY.match(str(x.get("key", ""))):
            faults.append(f"{w} needs a key (letters, digits and _)")
            continue
        digits = x.get("digits", 0)
        if not isinstance(digits, int) or isinstance(digits, bool) or not 0 <= digits <= 6:
            faults.append(f"{w}: digits is a whole number from 0 to 6")
            digits = 0
        fig.readout.append({"key": x["key"], "label": _text(x.get("label", x["key"]), f"{w} label", faults),
                            "unit": _text(x.get("unit", ""), f"{w} unit", faults), "digits": digits})
    say = data.get("say") or {}
    if not isinstance(say, dict):
        faults.append(f"{where}/figure.yaml: say is a mapping of a key to a sentence")
        say = {}
    for key, text in say.items():
        if not NAME.match(str(key)):
            faults.append(f"{where}/figure.yaml: the say key {key} is lower case letters, digits and hyphens")
        fig.say[str(key)] = _text(text, f"{where}/figure.yaml: say {key}", faults)
    checks = data.get("checks") or []
    if not checks:
        faults.append(f"{where}/figure.yaml: a moving figure needs at least one check of its model")
    keys = {x["key"] for x in fig.inputs}
    for i, c in enumerate(checks):
        w = f"{where}/figure.yaml: check {i + 1}"
        if not isinstance(c, dict) or not isinstance(c.get("in"), dict) or not isinstance(c.get("out"), dict):
            faults.append(f"{w} needs in: and out:, each a mapping")
            continue
        if set(c["in"]) - keys:
            faults.append(f"{w}: in: names no input {', '.join(sorted(set(c['in']) - keys))}")
        if "say" in c["out"] and c["out"]["say"] not in fig.say:
            faults.append(f"{w}: the say key {c['out']['say']} is not in say:")
        fig.checks.append(c)
    if "sim" in data:
        if isinstance(data["sim"], str) and wasm.CODE.match(data["sim"]):
            fig.sim = data["sim"]
        else:
            faults.append(f"{where}/figure.yaml: sim is the code of a volume, as M1")
    unknown = set(data) - {"inputs", "readout", "say", "checks", "sim"}
    if unknown:
        faults.append(f"{where}/figure.yaml: unknown keys {', '.join(sorted(unknown))}")
    return (None if faults else fig), faults


def folders(root: str | None) -> list[str]:
    """The folders of the moving figures: the ones phb ships, then the ones of the handbook at root."""
    out = []
    for top in (shipped(), os.path.join(root, FOLDER) if root else ""):
        if top and os.path.isdir(top):
            out += [os.path.join(top, d) for d in sorted(os.listdir(top)) if os.path.isdir(os.path.join(top, d))
                    and not d.startswith((".", "_"))]
    return out


def registry(root: str | None) -> tuple[dict[str, Figure], list[str]]:
    """The moving figures for the handbook at root, by name, and the faults of their folders."""
    figs: dict[str, Figure] = {}
    faults: list[str] = []
    for d in folders(root):
        name = os.path.basename(d)
        if name in figs:
            faults.append(f"{FOLDER}/{name}: phb ships a moving figure of this name; choose another name")
            continue
        fig, bad = load(d)
        faults += bad
        if fig:
            figs[name] = fig
    return figs, faults


@lru_cache(maxsize=8)
def _names(root: str, ship: str, stamp: tuple) -> frozenset[str]:
    return frozenset(n for d in folders(root) if (n := os.path.basename(d)))


def names(root: str | None) -> frozenset[str]:
    """The names of the moving figures (the folders, checked or not: `phb check` reports a bad folder by itself)."""
    top = os.path.join(root, FOLDER) if root else ""
    stamp = tuple(sorted(os.listdir(top))) if top and os.path.isdir(top) else ()
    return _names(root or "", shipped(), stamp)


def controls(fig: Figure, lang: str, ident: str, help_text: str, reset: str) -> str:
    """The controls, the readout and the help of a figure in the language lang, hidden until figures.js starts the
    figure. ident is the id of the figure, for the ids of the sliders."""
    lang = lang if lang in LANGS else "en"

    def say(d: dict[str, str]) -> str:
        return d.get(lang) or d["en"]

    out = ['<div class="fig-controls" hidden>']
    for x in fig.inputs:
        i = f"{ident}-{x['key']}"
        out.append(f'<label for="{i}">{say(x["label"])}</label><input id="{i}" type="range" data-key="{x["key"]}" '
                   f'min="{x["min"]:g}" max="{x["max"]:g}" step="{x["step"]:g}" value="{x["start"]:g}">')
    out.append("</div>")
    cells = []
    for x in fig.readout:
        unit = say(x["unit"])
        unit = unit if not unit or unit.startswith("°") else f" {unit}"
        cells.append(f'<span class="ro-eq">{say(x["label"])} = <span class="ro-v" data-key="{x["key"]}" '
                     f'data-digits="{x["digits"]}"></span>{unit}</span>')
    says = "".join(f' data-say-{k}="{html.escape(say(v))}"' for k, v in fig.say.items())
    cells.append(f'<span class="ro-say"{says}></span>')
    out.append(f'<p class="readout" aria-live="polite" hidden>{" ".join(cells)}</p>')
    out.append(f'<p class="fig-help" hidden>{html.escape(help_text)} <button type="button" class="fig-reset">'
               f"{html.escape(reset)}</button></p>")
    return "\n".join(out) + "\n"


def apply(page: str, figs: dict[str, Figure], lang: str, help_text: str, reset: str,
          faults: list[str] | None = None) -> tuple[str, list[str]]:
    """Put the controls of each <figure data-figure=NAME> of a page before its caption, or at its end when it has no
    caption (the figure of a simulation). (the page, the names of its moving figures in order). A name with no
    figure goes to faults, and its figure stays still."""
    used: list[str] = []

    def one(m: re.Match) -> str:
        name = m.group(2)
        fig = figs.get(name)
        if fig is None:
            if faults is not None:
                faults.append(f"the moving figure {name} is not in the registry")
            return m.group(0)
        if name not in used:
            used.append(name)
        ident = re.search(r'\sid="([^"]+)"', m.group(1))
        ident = f"{ident.group(1) if ident else name}-{len(used)}"
        tag = m.group(1)
        if fig.sim and " data-sim=" not in tag:
            tag = f'{tag[:-1]} data-sim="{fig.sim}">'
        return tag + m.group(3) + controls(fig, lang, ident, help_text, reset) + m.group(4)

    return FIGURE.sub(one, page), used


def head(prefix: str, used: list[str], bundles: dict[str, str] | None = None) -> str:
    """The links of a page with the moving figures used: the style sheet, the runtime, then one script each. bundles
    gives the files of the WebAssembly bundles of the page (wasm.publish), by code and wasm.EXEC for wasm_exec.js:
    one meta tag each, which figures.js reads when it loads a bundle."""
    if not used:
        return ""
    out = [f'<link rel="stylesheet" href="{prefix}figures/figures.css">',
           f'<script src="{prefix}figures/figures.js" defer></script>']
    out += [f'<script src="{prefix}figures/{n}.js" defer></script>' for n in used]
    if bundles and wasm.EXEC in bundles and len(bundles) > 1:
        out += [f'<meta name="phb-wasm-{k}" content="{prefix}figures/{v}">' for k, v in sorted(bundles.items())]
    return "\n".join(out) + "\n"


def write_scripts(out: str, figs: dict[str, Figure], used) -> list[str]:
    """Copy the runtime and the script of each used figure into out/figures/ (figures.js, figures.css and
    <name>.js). The files written."""
    used = sorted(set(used))
    if not used:
        return []
    d = os.path.join(out, "figures")
    os.makedirs(d, exist_ok=True)
    done = []
    for f in RUNTIME:
        shutil.copyfile(os.path.join(shipped(), f), os.path.join(d, f))
        done.append(os.path.join(d, f))
    for n in used:
        shutil.copyfile(figs[n].script, os.path.join(d, f"{n}.js"))
        done.append(os.path.join(d, f"{n}.js"))
    return done


# The checks of the models, in Node: each check of figure.yaml gives the inputs (the start values for the others)
# and the values the model must give; the model must also give each key of the readout at the start values, and
# draw must return a text. The WebAssembly bundles of the figures with sim: run first, as in the browser, and each
# calls phbSimReady(code) when its phbSim objects are ready.
NODE_CHECK = r"""
const fs = require("fs");
let data = "";
process.stdin.on("data", (c) => { data += c; }).on("end", async () => {
  const job = JSON.parse(data);
  const rt = require(job.runtime);
  const out = [];
  const tools = { num: (x, d) => rt.num(x, d, false), f2: rt.f2, lang: "en" };
  const bad = {};
  if (Object.keys(job.bundles).length) require(job.exec);
  for (const [code, path] of Object.entries(job.bundles)) {
    try {
      await new Promise((resolve, reject) => {
        globalThis.phbSimReady = (c) => { if (c === code) resolve(); };
        const go = new Go();
        WebAssembly.instantiate(fs.readFileSync(path), go.importObject).then((r) => {
          go.run(r.instance).then(() => reject(new Error("it stops before phbSimReady")), reject);
        }, reject);
      });
    } catch (e) { bad[code] = e.message; }
  }
  for (const f of job.figures) {
    if (f.sim && bad[f.sim] !== undefined) {
      out.push(`${f.name}: the bundle ${f.sim} fails: ${bad[f.sim]}`);
      continue;
    }
    try { require(f.script); } catch (e) { out.push(`${f.name}: figure.js fails: ${e.message}`); continue; }
    const spec = rt.figures[f.name];
    if (!spec || typeof spec.model !== "function" || typeof spec.draw !== "function" || typeof spec.view !== "string") {
      out.push(`${f.name}: phbFigure needs view (a text), model and draw (functions)`);
      continue;
    }
    const cases = [{ in: {}, out: {} }].concat(f.checks);
    cases.forEach((c, i) => {
      const what = i === 0 ? "the start values" : `check ${i}`;
      const v = Object.assign({}, f.start, c.in);
      let m;
      try {
        m = spec.model(v);
        if (typeof spec.draw(v, m, tools) !== "string") throw new Error("draw does not return a text");
      } catch (e) { out.push(`${f.name}: ${what}: ${e.message}`); return; }
      if (i === 0) {
        for (const k of f.readout) {
          if (m[k] === undefined) out.push(`${f.name}: the model gives no ${k} for the readout`);
        }
        if (m.say && !f.say.includes(m.say)) out.push(`${f.name}: the model says ${m.say}, which is not in say:`);
      }
      for (const [k, want] of Object.entries(c.out)) {
        const got = m[k];
        const near = (x) => typeof x === "number" && Math.abs(x - want) <= 1e-9 * Math.max(1, Math.abs(want));
        const ok = want === null ? got === null || got === undefined
          : typeof want === "number" ? near(got) : got === want;
        if (!ok) out.push(`${f.name}: ${what}: ${k} is ${JSON.stringify(got)}, not ${JSON.stringify(want)}`);
      }
    });
  }
  fs.writeSync(1, JSON.stringify(out));
  process.exit(0);    // a bundle waits for calls for ever
});
"""


def check_models(figs: dict[str, Figure], node: str | None = None, go: str | None = None) -> list[str] | None:
    """Run the checks of figure.yaml on the models of figure.js in Node. The faults, or None with no Node. A figure
    with sim: needs Go to build its bundle (wasm.py) from the sims/ of its handbook; with no Go it is not checked."""
    node = node or shutil.which("node")
    if not node or not figs:
        return None if not node else []
    faults: list[str] = []
    bundles: dict[str, str] = {}
    go = go or wasm.go_cmd()
    sims = [f for f in figs.values() if f.sim]
    if sims and go:
        for f in sims:
            root = os.path.dirname(os.path.dirname(os.path.abspath(f.folder)))  # the handbook of interactive/<name>/
            if f.sim not in bundles:
                path, fault = wasm.build(root, f.sim, go)
                if path is None:
                    faults.append(f"{f.name}: {fault}")
                    continue
                bundles[f.sim] = path
    figs = {n: f for n, f in figs.items() if not f.sim or f.sim in bundles}
    if not figs:
        return faults
    job = {"runtime": os.path.abspath(os.path.join(shipped(), "figures.js")), "bundles": bundles,
           "exec": wasm.exec_js(go) if bundles else None, "figures": [
               {"name": f.name, "script": os.path.abspath(f.script), "checks": f.checks, "sim": f.sim,
                "start": {x["key"]: x["start"] for x in f.inputs}, "readout": [x["key"] for x in f.readout],
                "say": list(f.say)} for f in figs.values()]}
    if bundles and job["exec"] is None:
        return faults + [f"{f.name}: no wasm_exec.js of Go to run the bundle {f.sim}" for f in figs.values() if f.sim]
    r = subprocess.run([node, "-e", NODE_CHECK], input=json.dumps(job), capture_output=True, text=True, timeout=300)
    if r.returncode != 0 or not r.stdout.strip():
        return faults + [f"node could not run the checks of the moving figures: {r.stderr.strip()[:500]}"]
    return faults + json.loads(r.stdout)
