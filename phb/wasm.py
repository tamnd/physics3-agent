"""The WebAssembly bundles of the simulations, for the moving figures that run one (docs/plan/52-webassembly.md of
the handbook).

A bundle is the Go command `sims/web/<code>/` of the handbook, one for each volume, built with GOOS=js GOARCH=wasm.
It puts one object for each simulation on globalThis.phbSim and then calls globalThis.phbSimReady("<code>"). A moving
figure that runs a bundle has `sim: <code>` in its figure.yaml (interactive.py), and site/figures/figures.js loads the
bundle when the figure comes near the screen.

build() compiles a bundle into the cache ($PHB_WASM_DIR, else $XDG_CACHE_HOME/phb/wasm, else ~/.cache/phb/wasm),
under a hash of the Go version and of the Go files of sims/, so a site build compiles it again only when the code
changes. publish() copies the bundles of a site into out/figures/wasm/, with the hash of each file in its name, and
wasm_exec.js of the same Go beside them. The go command is $PHB_GO, else go on PATH.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess

CODE = re.compile(r"^[A-Z][0-9]+$")       # a volume code, as M1
FOLDER = "wasm"                            # out/figures/wasm/
EXEC = "exec"                              # the name of wasm_exec.js in the result of publish()


def go_cmd() -> str | None:
    return os.environ.get("PHB_GO") or shutil.which("go")


def cache_dir() -> str:
    return os.environ.get("PHB_WASM_DIR") or os.path.join(
        os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "phb", "wasm")


def _go(go: str, *args: str) -> str:
    return subprocess.run([go, *args], capture_output=True, text=True, check=True, timeout=60).stdout.strip()


def _key(sims: str, code: str, version: str) -> str:
    """The hash of a bundle: the Go version, the code and each go.mod, go.sum and .go file of sims/ with its path."""
    h = hashlib.sha256(f"{version}\0{code}\0".encode())
    for d, dirs, files in os.walk(sims):
        dirs[:] = sorted(x for x in dirs if not x.startswith((".", "_")) and x != "out")
        for f in sorted(files):
            if f.endswith(".go") or f in ("go.mod", "go.sum"):
                p = os.path.join(d, f)
                h.update(os.path.relpath(p, sims).encode() + b"\0")
                with open(p, "rb") as fh:
                    h.update(hashlib.sha256(fh.read()).digest())
    return h.hexdigest()[:16]


def build(root: str, code: str, go: str | None = None) -> tuple[str | None, str]:
    """Build the bundle sims/web/<code>/ of the handbook at root. (the path of the .wasm in the cache, or None; the
    fault)."""
    if not CODE.match(code):
        return None, f"{code!r} is not a volume code"
    sims = os.path.join(root, "sims")
    if not os.path.isdir(os.path.join(sims, "web", code)):
        return None, f"no bundle sims/web/{code}/ in the handbook"
    go = go or go_cmd()
    if not go:
        return None, f"no go to build the bundle sims/web/{code}/ (set PHB_GO or put go on PATH)"
    try:
        version = _go(go, "env", "GOVERSION")
    except (OSError, subprocess.SubprocessError) as e:
        return None, f"go does not run: {e}"
    path = os.path.join(cache_dir(), f"{code}-{_key(sims, code, version)}.wasm")
    if os.path.isfile(path):
        return path, ""
    os.makedirs(cache_dir(), exist_ok=True)
    tmp = f"{path}.{os.getpid()}.tmp"
    env = dict(os.environ, GOOS="js", GOARCH="wasm")
    r = subprocess.run([go, "build", "-trimpath", "-ldflags=-s -w", "-o", tmp, f"./web/{code}"], cwd=sims, env=env,
                       capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        if os.path.exists(tmp):
            os.remove(tmp)
        return None, f"go build of sims/web/{code}/ for js/wasm fails: {r.stderr.strip()[:500]}"
    os.replace(tmp, path)
    return path, ""


def exec_js(go: str | None = None) -> str | None:
    """wasm_exec.js of the Go that builds the bundles: lib/wasm/ of GOROOT (misc/wasm/ before Go 1.24)."""
    go = go or go_cmd()
    if not go:
        return None
    try:
        goroot = _go(go, "env", "GOROOT")
    except (OSError, subprocess.SubprocessError):
        return None
    for sub in (("lib", "wasm"), ("misc", "wasm")):
        p = os.path.join(goroot, *sub, "wasm_exec.js")
        if os.path.isfile(p):
            return p
    return None


def _hashed(src: str, d: str, stem: str, ext: str) -> str:
    with open(src, "rb") as f:
        data = f.read()
    name = f"{stem}.{hashlib.sha256(data).hexdigest()[:12]}{ext}"
    with open(os.path.join(d, name), "wb") as f:
        f.write(data)
    return f"{FOLDER}/{name}"


def publish(out: str, root: str, codes, go: str | None = None) -> tuple[dict[str, str], list[str]]:
    """Build the bundles of codes and copy them into out/figures/wasm/ with wasm_exec.js. (the names of the files
    from out/figures/, by code and EXEC for wasm_exec.js; the faults). A bundle that does not build is left out, and
    its figures keep the still picture. With no Go the faults are only a warning."""
    codes = sorted(set(codes))
    names: dict[str, str] = {}
    faults: list[str] = []
    if not codes:
        return names, faults
    go = go or go_cmd()
    if not go:
        return names, [f"warning: no go to build the bundles {', '.join(codes)} (set PHB_GO or put go on PATH), so "
                       "their moving figures stay still"]
    d = os.path.join(out, "figures", FOLDER)
    os.makedirs(d, exist_ok=True)
    js = exec_js(go)
    if js is None:
        return names, ["no wasm_exec.js of Go, so no bundle of the simulations goes to the site"]
    names[EXEC] = _hashed(js, d, "wasm_exec", ".js")
    for code in codes:
        path, fault = build(root, code, go)
        if path is None:
            faults.append(fault)
            continue
        names[code] = _hashed(path, d, code, ".wasm")
    return names, faults
