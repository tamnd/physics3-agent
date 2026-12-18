"""`phb roadmap`: the checks of the roadmap of the plan, and the parts of the plan files that it generates.

The plan of the volumes is in docs/plan/roadmap/ of the handbook. Its master catalogue is the data of
tools/catalogue.py there: DATA (one line for each volume), SHELVES, FILES, PHYSH and PATHS. phb reads these values as
data (with ast, so it runs no code of the handbook) and does what the Python prototype of the plan did:

    phb roadmap check            catalogue.py check, catalogue.py coverage and regen.py --check, one after the other
    phb roadmap regen            regen.py: write volumes.md and the generated blocks of the other plan files
    phb roadmap print CMD        catalogue.py CMD: check, yaml, table, order, paths, graph, phases, coverage, volumes

The output is the output of the prototype, line for line, so that the two can be compared on the same files. A
generated block of a plan file is the text between `<!-- gen:CMD -->` and `<!-- /gen -->`. The Math 3.0 codes are
checked against the roadmap.yaml of math3-handbook that $PHB_ROADMAP names (default
~/github/tamnd/math3-handbook/roadmap.yaml); without that file the check says so and goes on. The prototype reads
$MATH3_ROADMAP, so that line of its output names MATH3_ROADMAP where phb names PHB_ROADMAP.

Two cases differ from the prototype on purpose: on a cycle or an unknown prerequisite, the reading order stops
where the prototype runs for ever, and a generator that fails makes its file stale where regen.py stops with a
traceback.
"""

from __future__ import annotations

import ast
import glob
import io
import os
import re
import sys
import unicodedata
from collections import Counter

LEVELS = ["elementary", "middle", "high", "undergraduate", "graduate", "research"]
SCHOOL = ("elementary", "middle", "high")
NEEDED = ("DATA", "SHELVES", "FILES", "PHYSH", "PATHS")
CMDS = ("check", "yaml", "table", "order", "paths", "graph", "phases", "coverage", "volumes")
GEN = re.compile(r"(<!-- gen:([\w -]+) -->\n)(.*?)(<!-- /gen -->)", re.S)


class PlanError(Exception):
    pass


class Plan:
    """The catalogue of the plan folder `root` (docs/plan/roadmap of the handbook)."""

    def __init__(self, root: str):
        self.root = root
        path = os.path.join(root, "tools", "catalogue.py")
        try:
            tree = ast.parse(open(path, encoding="utf-8").read(), path)
        except OSError as e:
            raise PlanError(f"no catalogue: {e}") from None
        data = {}
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                try:
                    data[node.targets[0].id] = ast.literal_eval(node.value)
                except ValueError:
                    pass
        missing = [k for k in NEEDED if k not in data]
        if missing:
            raise PlanError(f"{path} has no {', '.join(missing)}")
        self.shelves: dict[str, str] = data["SHELVES"]
        self.files: dict[str, str] = data["FILES"]
        self.physh: list[str] = data["PHYSH"]
        self.paths: list[tuple[str, list[str]]] = [tuple(x) for x in data["PATHS"]]
        self.levels: list[str] = data.get("LEVELS", LEVELS)
        self.vols = self._load(data["DATA"])

    def _load(self, text: str) -> list[dict]:
        vols = []
        for n, line in enumerate(text.strip().splitlines(), 1):
            try:
                c, t, lv, y, p, pre, m = line.split("|")
                v = dict(code=c, title=t, level=lv, pages=int(p), prereqs=[x for x in pre.split(",") if x],
                         math3=["math3:" + x for x in m.split(",") if x])
                if lv in SCHOOL:
                    v["grades"] = [int(x) for x in y.split(",")]
                elif lv == "undergraduate":
                    v["year"] = int(y)
            except ValueError:
                raise PlanError(f"line {n} of DATA is not code|title|level|year or grades|pages|prereqs|math3: "
                                f"{line}") from None
            vols.append(v)
        return vols

    # ------------------------------------------------------------------ the graph
    def anchor(self, v: dict) -> str:
        h = (v["code"] + " " + v["title"]).lower()
        return re.sub(r"[^\w -]", "", h).replace(" ", "-")      # GitHub keeps letters such as é

    def link(self, v: dict) -> str:
        return f"[{v['code']}]({self.files[v['code'][0]]}#{self.anchor(v)})"

    def rank(self, v: dict) -> tuple[int, int]:
        return self.levels.index(v["level"]), v.get("year", 0) if v["level"] == "undergraduate" else 0

    def check(self) -> tuple[list[str], dict[str, set[str]]]:
        """The faults of the catalogue (codes, prerequisites, levels, years, cycles, redundant prerequisites, Math
        3.0 codes), and the closure of the prerequisites of each volume."""
        vols, lv = self.vols, self.levels
        by = {v["code"]: v for v in vols}
        errs = []
        if len(by) != len(vols):
            errs.append("duplicate code")
        for v in vols:
            for p in v["prereqs"]:
                if p not in by:
                    errs.append(f"{v['code']}: unknown {p}")
                    continue
                q = by[p]
                if lv.index(q["level"]) > lv.index(v["level"]):
                    errs.append(f"{v['code']}: {p} higher level")
                if q["level"] == v["level"] == "undergraduate" and q["year"] > v["year"]:
                    errs.append(f"{v['code']}: {p} later year")
        clo: dict[str, set[str]] = {}

        def closure(c: str, stack: tuple = ()) -> set[str]:
            if c in stack:
                errs.append("cycle " + "->".join(stack + (c,)))
                return set()
            if c in clo:
                return clo[c]
            s = set()
            for p in by[c]["prereqs"]:
                if p in by:
                    s |= {p} | closure(p, stack + (c,))
            clo[c] = s
            return s

        for v in vols:
            closure(v["code"])
        for v in vols:
            for p in v["prereqs"]:
                others = [o for o in v["prereqs"] if o != p and o in by]
                if any(p in clo[o] for o in others):
                    errs.append(f"{v['code']}: {p} redundant")
        m3 = math3_levels()
        if m3 is not None:
            for v in vols:
                for m in v["math3"]:
                    k = m[6:]
                    if k not in m3:
                        errs.append(f"{v['code']}: {m} not in Math 3.0")
                    elif lv.index(m3[k]) > lv.index(v["level"]):
                        errs.append(f"{v['code']}: {m} higher level")
        return errs, clo

    def order(self) -> list[str]:
        """Reading order: a topological order; ties go to the lower level and year, then to catalogue order. On a
        cycle or an unknown prerequisite it stops."""
        idx = {v["code"]: i for i, v in enumerate(self.vols)}
        done, seen = [], set()
        left = sorted(self.vols, key=lambda v: (self.rank(v), idx[v["code"]]))
        while left:
            for v in left:
                if all(p in seen for p in v["prereqs"]):
                    done.append(v["code"])
                    seen.add(v["code"])
                    left.remove(v)
                    break
            else:
                break
        return done

    def shelf_physh(self) -> dict[str, list[str]]:
        """The physh field of each YAML block in the shelf files."""
        out = {}
        for f in sorted(glob.glob(os.path.join(self.root, "[A-Z]-*.md"))):
            code = None
            with open(f, encoding="utf-8") as fh:
                for line in fh:
                    m = re.match(r"code:\s*(\S+)", line)
                    if m:
                        code = m.group(1)
                    if line.startswith("physh:") and code:
                        out[code] = [n for n in self.physh if n in line]
        return out

    # ------------------------------------------------------------------ the commands of catalogue.py
    def run(self, cmd: str) -> tuple[str, int]:
        """The output and the exit code of `catalogue.py CMD`."""
        buf = io.StringIO()

        def out(*a, **k):
            print(*a, **k, file=buf)

        code = getattr(self, f"_{cmd}", lambda out, errs, clo: 0)(out, *self.check()) if cmd in CMDS else 0
        return buf.getvalue(), code or 0

    def _check(self, out, errs, clo):
        vols = self.vols
        out("\n".join(errs) or "ok")
        out(len(vols), "volumes", sum(v["pages"] for v in vols), "pages")
        out(Counter(v["level"] for v in vols))
        out(Counter(v["code"][0] for v in vols))
        if math3_levels() is None:
            out("math3 codes not checked: no roadmap.yaml of math3-handbook (set PHB_ROADMAP)")
        return 1 if errs else 0

    def _yaml(self, out, errs, clo):
        for v in self.vols:
            out(f"### {v['code']} {v['title']}\n\n```yaml\ncode: {v['code']}\ntitle: {v['title']}\n"
                f"slug: {slug(v['title'])}\nshelf: {v['code'][0]}\nlevel: {v['level']}")
            if "year" in v:
                out(f"year: {v['year']}")
            if "grades" in v:
                out(f"grades: {v['grades']}")
            out(f"prereqs: [{', '.join(v['prereqs'])}]\nmath3: [{', '.join(v['math3'])}]\npages: {v['pages']}\n"
                "status: planned\n```\n")

    def _table(self, out, errs, clo):
        for sh, name in self.shelves.items():
            vs = [v for v in self.vols if v["code"][0] == sh]
            out(f"\n### {sh}: {name} ({len(vs)} volumes, {sum(v['pages'] for v in vs)} pages)\n")
            out("| Code | Title | Level | Year or grades | Pages | Prerequisites | Math 3.0 |\n"
                "| --- | --- | --- | --- | --- | --- | --- |")
            for v in vs:
                yg = str(v.get("year", "")) or ", ".join(map(str, v.get("grades", [])))
                out(f"| {v['code']} | {v['title']} | {v['level']} | {yg} | {v['pages']} | {', '.join(v['prereqs'])} "
                    f"| {', '.join(x[6:] for x in v['math3'])} |")

    def _order(self, out, errs, clo):
        out(", ".join(self.order()))

    def _common(self, clo):
        by = {v["code"]: v for v in self.vols}
        dep = {v["code"]: 0 for v in self.vols}
        for s in clo.values():
            for p in s:
                dep[p] += 1
        return by, self.order(), dep, lambda cs: sum(by[c]["pages"] for c in cs)

    def _paths(self, out, errs, clo):
        by, ordr, dep, pg = self._common(clo)
        out("| # | Reader | Goals | Codes | Volumes | Pages |\n| --- | --- | --- | --- | --- | --- |")
        for i, (r, g) in enumerate(self.paths):
            need = set(g)
            for x in g:
                need |= clo[x]
            uni = all(not x.startswith("S") for x in g)      # university paths assume the school path
            cs = [c for c in ordr if c in need and not (uni and c.startswith("S"))]
            out(f"| {i} | {r} | {', '.join(g)} | {', '.join(cs)} | {len(cs)} | {pg(cs):,} |")

    def _graph(self, out, errs, clo):
        by, ordr, dep, pg = self._common(clo)
        vols = self.vols
        n_edges = sum(len(v["prereqs"]) for v in vols)
        n_math = sum(len(v["math3"]) for v in vols)
        m3 = sorted({x for v in vols for x in v["math3"]})
        depth: dict[str, int] = {}
        for c in ordr:
            depth[c] = 1 + max([depth[p] for p in by[c]["prereqs"]], default=0)
        deep = max(ordr, key=lambda c: depth[c])
        chain = [deep]
        while by[chain[-1]]["prereqs"]:
            chain.append(max(by[chain[-1]]["prereqs"], key=lambda p: depth[p]))
        sinks = [c for c in ordr if dep[c] == 0]
        srcs = [c for c in ordr if not by[c]["prereqs"]]
        out(f"- volumes {len(vols)}; physics edges {n_edges}; math3 edges {n_math}; distinct math3 volumes {len(m3)}")
        out("- Math 3.0 volumes used:", ", ".join(x[6:] for x in m3))
        out(f"- longest chain {depth[deep]}: " + " -> ".join(reversed(chain)))
        out(f"- sources {len(srcs)}: {', '.join(srcs)}")
        out(f"- sinks {len(sinks)}: {', '.join(sinks)}\n")
        out("| Code | Title | Level | Direct prerequisites | Depth | Dependents (all) |\n"
            "| --- | --- | --- | --- | --- | --- |")
        for c in ordr:
            v = by[c]
            out(f"| {c} | {v['title']} | {v['level']} | {len(v['prereqs'])} | {depth[c]} | {dep[c]} |")

    def _phases(self, out, errs, clo):
        by, ordr, dep, pg = self._common(clo)

        def tab(cs):
            out("| Order | Volume | Pages | Dependents | Prerequisites |\n| --- | --- | --- | --- | --- |")
            for i, c in enumerate(cs, 1):
                v = by[c]
                out(f"| {i} | {c} {v['title']} | {v['pages']} | {dep[c]} | {', '.join(v['prereqs'])} |")
            out(f"\nTotal: {len(cs)} volumes, {pg(cs):,} pages.\n")

        def wave(sel):
            cs = [c for c in ordr if sel(by[c])]
            done, seen = [], set()           # inside a phase: topological, with more dependents first
            while cs:
                ready = [c for c in cs if all(p in seen or p not in cs for p in by[c]["prereqs"])]
                c = max(ready, key=lambda c: (dep[c], -ordr.index(c)))
                done.append(c)
                seen.add(c)
                cs.remove(c)
            return done

        phases = [("Phases 1 and 2: year 1", lambda v: v.get("year") == 1),
                  ("Phase 4: year 2", lambda v: v.get("year") == 2),
                  ("Phase 5: year 3", lambda v: v.get("year") == 3),
                  ("Phase 6: year 4", lambda v: v.get("year") == 4),
                  ("Phase 7: graduate", lambda v: v["level"] == "graduate"),
                  ("Phase 8: research", lambda v: v["level"] == "research"),
                  ("School track", lambda v: v["level"] in SCHOOL)]
        for name, sel in phases:
            out(f"### {name}\n")
            if name == "School track":       # written high school first, then middle, elementary, olympiad
                cs = [c for c in ordr if sel(by[c])]
                oly = ["S24", "S25"]
                tab(sorted([c for c in cs if c not in oly],
                           key=lambda c: ({"high": 0, "middle": 1, "elementary": 2}[by[c]["level"]], ordr.index(c)))
                    + oly)
            else:
                tab(wave(sel))

    def _coverage(self, out, errs, clo):
        by, ordr, dep, pg = self._common(clo)
        ph = self.shelf_physh()
        out("| Discipline | School | Undergraduate | Graduate | Research |\n| --- | --- | --- | --- | --- |")
        bad = []
        for d in self.physh:
            cs = [c for c in ordr if d in ph.get(c, [])]

            def f(levels, cs=cs):
                return ", ".join(self.link(by[c]) for c in cs if by[c]["level"] in levels) or "none"

            g, r = f(["graduate"]), f(["research"])
            if g == "none" or r == "none":
                bad.append(d)
            out(f"| {d} | {f(list(SCHOOL))} | {f(['undergraduate'])} | {g} | {r} |")
        out(f"\nThe shelf files give disciplines for {len(ph)} of {len(self.vols)} volumes.\n")
        out("Disciplines without a graduate or a research volume:", "; ".join(bad) or "none.")
        miss = [c for c in ordr if not ph.get(c)]
        if miss:
            out("\nVolumes without disciplines:", ", ".join(miss) + ".")
        return 1 if bad or miss else 0

    def _volumes(self, out, errs, clo):
        vols, levels = self.vols, self.levels
        ordr = self.order()

        def total(vs):
            return sum(v["pages"] for v in vs)

        def m3(v):
            return ", ".join(x[6:] for x in v["math3"])

        out("# All volumes\n")
        out("This file is generated from the master catalogue by `python3 tools/regen.py` (README.md, section \"The "
            "checks\"). Do not edit it by hand. It lists every volume of Physics 3.0 by level, and inside a level by "
            "shelf and code. Each code links to the plan of the volume in its shelf file.\n")
        out("## Totals\n\n| Level | Volumes | Pages |\n| --- | --- | --- |")
        for lv in levels:
            vs = [v for v in vols if v["level"] == lv]
            out(f"| {lv} | {len(vs)} | {total(vs):,} |")
        out(f"| total | {len(vols)} | {total(vols):,} |\n")
        out("| Shelf | Volumes | Pages |\n| --- | --- | --- |")
        for sh, name in self.shelves.items():
            vs = [v for v in vols if v["code"][0] == sh]
            out(f"| [{sh} {name}]({self.files[sh]}) | {len(vs)} | {total(vs):,} |")
        out("\n## Shelves by level\n")
        out("| Shelf | " + " | ".join(levels) + " |\n| --- |" + " --- |" * len(levels))
        for sh in self.shelves:
            c = Counter(v["level"] for v in vols if v["code"][0] == sh)
            out(f"| {sh} | " + " | ".join(str(c.get(lv, "")) for lv in levels) + " |")
        for lv in levels:
            vs = [v for v in vols if v["level"] == lv]
            out(f"\n## {lv.capitalize()}\n")
            if lv in SCHOOL:
                out("| Code | Title | Grades | Prerequisites | Math 3.0 | Pages |\n" + "| --- " * 6 + "|")
                for v in vs:
                    g = v["grades"]
                    gs = f"{g[0]} to {g[-1]}" if len(g) > 1 else str(g[0])
                    out(f"| {self.link(v)} | {v['title']} | {gs} | {', '.join(v['prereqs']) or 'none'} | {m3(v)} "
                        f"| {v['pages']} |")
            elif lv == "undergraduate":
                for y in (1, 2, 3, 4):
                    ys = [v for v in vs if v["year"] == y]
                    out(f"### Year {y} ({len(ys)} volumes, {total(ys):,} pages)\n")
                    out("| Code | Title | Prerequisites | Math 3.0 | Pages |\n| --- | --- | --- | --- | --- |")
                    for v in ys:
                        out(f"| {self.link(v)} | {v['title']} | {', '.join(v['prereqs'])} | {m3(v)} | {v['pages']} |")
                    out()
            else:
                out("| Code | Title | Shelf | Prerequisites | Math 3.0 | Pages |\n" + "| --- " * 6 + "|")
                for v in vs:
                    out(f"| {self.link(v)} | {v['title']} | {v['code'][0]} | {', '.join(v['prereqs'])} | {m3(v)} "
                        f"| {v['pages']} |")
        out("\n## Reading order\n\nA topological order of the graph: every volume comes after all its prerequisites, "
            "and ties go to the lower level and year, then to the order of the catalogue. The reading paths of "
            "paths.md are taken from this order.\n")
        out(", ".join(ordr))

    # ------------------------------------------------------------------ regen.py
    def regen(self, write: bool) -> list[str]:
        """The plan files whose generated parts are stale (volumes.md first); with `write`, write them."""
        files = {os.path.join(self.root, "volumes.md"): self._gen("volumes")}
        for f in sorted(glob.glob(os.path.join(self.root, "*.md"))):
            s = open(f, encoding="utf-8").read()
            t = GEN.sub(lambda m: m.group(1) + self._gen(m.group(2)) + m.group(4), s)
            if t != s:
                files[f] = t
        bad = []
        for f, t in files.items():
            try:
                old = open(f, encoding="utf-8").read()
            except OSError:
                old = None
            if old != t:
                bad.append(os.path.basename(f))
                if write:
                    with open(f, "w", encoding="utf-8") as fh:
                        fh.write(t)
        return bad

    def _gen(self, cmd: str) -> str:
        try:
            return self.run(cmd.split()[0] if cmd.split() else "")[0]
        except Exception as e:      # a generator that fails leaves its file stale, as the text says why
            return f"phb roadmap: {cmd} failed: {type(e).__name__}: {e}\n"


def math3_levels() -> dict[str, str] | None:
    """The levels of the Math 3.0 volumes from the roadmap.yaml of math3-handbook that $PHB_ROADMAP names."""
    p = os.environ.get("PHB_ROADMAP", os.path.expanduser("~/github/tamnd/math3-handbook/roadmap.yaml"))
    if not os.path.exists(p):
        return None
    out = {}
    for b in re.split(r"\n  - code: ", open(p, encoding="utf-8").read())[1:]:
        m = re.search(r"\n    level: (\S+)", b)
        if m:
            out[b.split("\n")[0].strip()] = m.group(1)
    return out


def slug(t: str) -> str:
    s = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower().replace("'", "")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def check(plan: Plan) -> tuple[str, int]:
    """What `catalogue.py check`, `catalogue.py coverage` and `regen.py --check` print, and 1 when one fails."""
    text, code = plan.run("check")
    more, code2 = plan.run("coverage")
    bad = plan.regen(write=False)
    return text + more + "stale: " + (", ".join(bad) or "none") + "\n", 1 if code or code2 or bad else 0


def add_parser(sub, common) -> None:
    p = sub.add_parser("roadmap", parents=[common], help="check the roadmap of the plan (docs/plan/roadmap/)")
    p.add_argument("action", choices=("check", "regen", "print"),
                   help="check: the catalogue, the coverage and the generated parts; regen: write the generated "
                   "parts; print CMD: the output of one command of catalogue.py")
    p.add_argument("what", nargs="?", default="", help=f"for print: one of {', '.join(CMDS)}")
    p.add_argument("--plan", default="", help="the roadmap folder of the plan (default docs/plan/roadmap/ of the root)")


def cmd_roadmap(args) -> int:
    from .__main__ import find_root
    root = args.plan or os.path.join(find_root(args.root), "docs", "plan", "roadmap")
    try:
        plan = Plan(root)
    except PlanError as e:
        print(f"phb roadmap: {e}", file=sys.stderr)
        return 1
    if args.action == "check":
        text, code = check(plan)
        sys.stdout.write(text)
        return code
    if args.action == "regen":
        print("updated: " + (", ".join(plan.regen(write=True)) or "none"))
        return 0
    if args.what not in CMDS:
        print(f"phb roadmap print: give one of {', '.join(CMDS)}", file=sys.stderr)
        return 2
    text, code = plan.run(args.what)
    sys.stdout.write(text)
    return code
