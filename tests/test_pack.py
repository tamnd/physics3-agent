"""The packs of the chapters of the reader (site/pack.py), the Worker that gives their pages (site/worker.js), and
the checks of phb publish around them."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys

import pytest

from phb import publish, reader, website

PACK = website.pack_module()
HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(HERE, "..", "site")


def page(title: str, body: str = "") -> str:
    return (f'<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<title>{title}</title>\n'
            f'<script src="/read/build.js" defer></script>\n</head>\n<body class="reading ">\n'
            f'<div class="wrap page"><main id="main">{title}{body}</main></div>\n</body>\n</html>\n')


def site(tmp_path, worker: bool = True):
    """A site with a chapter of two sections, a chapter of one page, and the chapter in Vietnamese."""
    pub = tmp_path / "public"
    files = {
        "index.html": page("Home"),
        "read/index.html": page("Read"),
        "read/a1/index.html": page("A1"),
        "read/a1/ch/index.html": page("Chapter"),
        "read/a1/ch/one/index.html": page("One"),
        "read/a1/ch/two/index.html": page("Two", "<script src=/x.js></script>"),
        "read/a1/ch/two/fig.svg": "<svg/>",
        "read/a1/short/index.html": page("Short"),
        "vi/read/a1/ch/index.html": page("Chương"),
        "vi/read/a1/ch/one/index.html": page("Một"),
    }
    for rel, text in files.items():
        p = pub / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    (pub / "_headers").write_text("# the headers\n/*\n  X-Frame-Options: DENY\n"
                                  "  Content-Security-Policy: default-src 'self'\n\n"
                                  "/fonts/*\n  Cache-Control: immutable\n")
    conf = {"name": "physics3", "assets": {"directory": "./public", "binding": "ASSETS", "not_found_handling": "none"}}
    if worker:
        conf["main"] = "public/_worker.js"
    (tmp_path / "wrangler.jsonc").write_text(json.dumps(conf))
    return pub, files


@pytest.fixture(autouse=True)
def _packs_asked(monkeypatch):
    """The tests of the packs ask for them; the default is no pack (test_packs_are_off_by_default)."""
    monkeypatch.setenv("PHB_PACK", "1")


def test_a_chapter_with_sections_goes_into_one_pack(tmp_path):
    pub, files = site(tmp_path)
    assert PACK.main([str(pub)]) == 0
    pack = (pub / "read/a1/ch/pack.txt").read_bytes()
    pages = PACK.read(pack)
    assert sorted(pages) == ["", "one", "two"]
    for key, rel in (("", "read/a1/ch/index.html"), ("one", "read/a1/ch/one/index.html")):
        want = files[rel].replace("</head>", '<meta name="phb-pack" content="/read/a1/ch/pack.txt">\n</head>')
        assert pages[key] == want.encode()
        assert not (pub / rel).exists()
    index = PACK.index(pack)
    assert index["one"][2] == hashlib.sha256(pages["one"]).hexdigest()[:16]
    assert index["two"][3] == 1 and index["one"][3] == 0           # a script in the body: a whole page for nav.js
    assert (pub / "read/a1/ch/two/fig.svg").exists() and not (pub / "read/a1/ch/one").exists()
    assert (pub / "read/a1/short/index.html").exists()             # a chapter of one page stays a file
    assert (pub / "read/a1/index.html").exists() and (pub / "index.html").exists()
    assert set(PACK.read((pub / "vi/read/a1/ch/pack.txt").read_bytes())) == {"", "one"}
    assert b'content="/vi/read/a1/ch/pack.txt"' in PACK.read((pub / "vi/read/a1/ch/pack.txt").read_bytes())["one"]
    assert json.loads(pack[pack.index(b"\n") + 1:pack.index(b"\n") + 1 + int(pack[10:pack.index(b"\n")])])[
        "headers"] == {"x-frame-options": "DENY", "content-security-policy": "default-src 'self'"}
    assert PACK.main([str(pub)]) == 0                              # a second run changes nothing
    assert (pub / "read/a1/ch/pack.txt").read_bytes() == pack


def test_the_same_pages_give_the_same_pack(tmp_path):
    a, _ = site(tmp_path / "a")
    b, _ = site(tmp_path / "b")
    PACK.main([str(a)])
    PACK.main([str(b)])
    assert (a / "read/a1/ch/pack.txt").read_bytes() == (b / "read/a1/ch/pack.txt").read_bytes()


def test_no_pack_without_a_worker_or_with_phb_pack_0(tmp_path, monkeypatch):
    pub, _ = site(tmp_path / "a", worker=False)
    PACK.main([str(pub)])
    assert (pub / "read/a1/ch/one/index.html").exists() and not (pub / "read/a1/ch/pack.txt").exists()
    PACK.main(["--force", str(pub)])
    assert (pub / "read/a1/ch/pack.txt").exists()
    pub, _ = site(tmp_path / "c")           # Cloudflare would give each packed page the 404 page
    conf = tmp_path / "c" / "wrangler.jsonc"
    conf.write_text(conf.read_text().replace('"none"', '"404-page"'))
    assert PACK.wanted(pub).endswith('has "not_found_handling": "404-page", and a packed page needs "none"')
    PACK.main([str(pub)])
    assert not (pub / "read/a1/ch/pack.txt").exists()
    monkeypatch.setenv("PHB_PACK", "0")
    pub, _ = site(tmp_path / "b")
    PACK.main([str(pub)])
    assert not (pub / "read/a1/ch/pack.txt").exists()


def test_packs_are_off_by_default(tmp_path, monkeypatch):
    """With no PHB_PACK each page stays a static file, which runs no Worker code, also when a Worker is there."""
    monkeypatch.delenv("PHB_PACK")
    pub, _ = site(tmp_path)
    assert PACK.wanted(pub).startswith("PHB_PACK is not 1")
    r = subprocess.run([sys.executable, os.path.join(SITE, "pack.py"), str(pub)], capture_output=True, text=True)
    assert r.returncode == 0 and "the pages are not packed (PHB_PACK is not 1" in r.stderr
    assert (pub / "read/a1/ch/one/index.html").exists() and not (pub / "read/a1/ch/pack.txt").exists()


ASSETS_ONLY = {"name": "physics3", "compatibility_date": "2026-12-01",
               "assets": {"directory": "./public", "not_found_handling": "404-page",
                          "html_handling": "auto-trailing-slash"}}


@pytest.mark.parametrize("pack_env", ["", "1"])
def test_a_deploy_where_a_page_load_runs_the_worker_stops(tmp_path, monkeypatch, pack_env):
    """Workers Free allows 100,000 Worker requests a day: run_worker_first, or packed pages that only a Worker serves,
    stop pack.py, and so deploy.sh and phb publish, before wrangler. The site with static assets only passes."""
    if pack_env:
        monkeypatch.setenv("PHB_PACK", pack_env)
    else:
        monkeypatch.delenv("PHB_PACK")
    pub, _ = site(tmp_path)
    conf = tmp_path / "wrangler.jsonc"
    conf.write_text(json.dumps(ASSETS_ONLY))
    assert PACK.faults(pub) == [] and PACK.main([str(pub)]) == 0
    assert (pub / "read/a1/ch/one/index.html").exists()
    first = {**ASSETS_ONLY, "main": "public/_worker.js"}
    first["assets"] = {**ASSETS_ONLY["assets"], "binding": "ASSETS", "run_worker_first": ["/read/*", "/*/read/*"]}
    conf.write_text(json.dumps(first))
    assert len(PACK.faults(pub)) == 1 and '"run_worker_first": each request' in PACK.faults(pub)[0]
    r = subprocess.run([sys.executable, os.path.join(SITE, "pack.py"), str(pub)], capture_output=True, text=True)
    assert r.returncode == 1 and "pack: fault:" in r.stderr and "run_worker_first" in r.stderr
    assert not (pub / "read/a1/ch/pack.txt").exists()
    conf.write_text(json.dumps(ASSETS_ONLY))
    PACK.main(["--force", str(pub)])                 # a public/ packed before, as by an older phb
    got = PACK.faults(pub)
    assert len(got) == 1 and "2 chapters of" in got[0] and "as /read/a1/ch/:" in got[0]
    assert ("names no Worker" if pack_env else "PHB_PACK is not 1") in got[0]
    assert PACK.main([str(pub)]) == 1
    conf.write_text(json.dumps({**ASSETS_ONLY, "main": "public/_worker.js"}))
    assert (PACK.faults(pub) == []) == bool(pack_env)    # a Worker that serves the packs, asked for with PHB_PACK=1



def test_a_comment_of_wrangler_jsonc_is_not_a_setting(tmp_path, monkeypatch):
    """The comment of the wrangler.jsonc of the site names "main" and "run_worker_first": only a setting counts. A //
    in a string, as in a URL, is not a comment."""
    monkeypatch.setenv("PHB_PACK", "1")
    pub, _ = site(tmp_path)
    conf = tmp_path / "wrangler.jsonc"
    body = json.dumps({**ASSETS_ONLY, "routes": [{"pattern": "https://physics3.tamnd.com/*"}]}, indent=2)
    conf.write_text('// Do not add "main": or "run_worker_first": here.\n/* "main": "x.js" */\n' + body)
    assert PACK.faults(pub) == [] and "names no Worker" in PACK.wanted(pub)
    assert PACK.main([str(pub)]) == 0 and not (pub / "read/a1/ch/pack.txt").exists()
    assert "https://physics3.tamnd.com/*" in PACK.config(conf)
    conf.write_text(body.replace('"name"', '"main": "public/_worker.js", // the Worker\n  "name"', 1))
    assert PACK.wanted(pub).startswith(f'{conf} has "not_found_handling": "404-page"')

NODE_TEST = r"""
import {handle, locate} from %s;
import {readFileSync} from "node:fs";
import {join} from "node:path";
const root = process.argv[2];
// The static files as Cloudflare gives them with html_handling auto-trailing-slash and not_found_handling 404-page.
const env = {ASSETS: {async fetch(req) {
  const p = new URL(req.url).pathname;
  const file = (rel) => { try { return readFileSync(join(root, rel)); } catch (e) { return null; } };
  const body = p.endsWith("/") ? file(p + "index.html") : file(p);
  if (body) {
    return new Response(body, {status: 200, headers: {"content-security-policy": "default-src 'none'",
      "x-robots-tag": "noindex", "content-type": "text/plain"}});
  }
  if (!p.endsWith("/") && file(p + "/index.html")) {
    return new Response(null, {status: 307, headers: {location: p + "/"}});
  }
  return new Response("not found page", {status: 404, headers: {"content-type": "text/html"}});
}}};
const out = {};
for (const [name, url, opts] of JSON.parse(process.argv[3])) {
  const r = await handle(new Request("https://x.test" + url, opts || {}), env);
  out[name] = {status: r.status, headers: Object.fromEntries(r.headers), body: await r.text()};
}
out.locate = [locate("/read/a1/ch/"), locate("/vi/read/a1/ch/one/"), locate("/read/a1/"), locate("/x/read/a/b/c/d/")];
console.log(JSON.stringify(out));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_the_worker_gives_each_page_from_its_pack(tmp_path):
    pub, files = site(tmp_path)
    PACK.main([str(pub)])
    pages = PACK.read((pub / "read/a1/ch/pack.txt").read_bytes())
    sha = PACK.index((pub / "read/a1/ch/pack.txt").read_bytes())["two"][2]
    script = tmp_path / "t.mjs"
    script.write_text(NODE_TEST % json.dumps("file://" + os.path.abspath(os.path.join(SITE, "worker.js"))))
    asks = [["chapter", "/read/a1/ch/"], ["two", "/read/a1/ch/two/"], ["vi", "/vi/read/a1/ch/one/"],
            ["slash", "/read/a1/ch/one?q=1"], ["index", "/read/a1/ch/one/index.html"], ["none", "/read/a1/ch/three/"],
            ["nopack", "/read/a1/short/x/"], ["etag", "/read/a1/ch/two/", {"headers": {"if-none-match": f'"{sha}"'}}],
            ["head", "/read/a1/ch/two/", {"method": "HEAD"}], ["post", "/read/a1/ch/two/", {"method": "POST"}],
            ["other", "/nothing/"], ["volume", "/read/a1/"], ["short", "/read/a1/short/"], ["bare", "/read/a1"]]
    r = subprocess.run(["node", str(script), str(pub), json.dumps(asks)], capture_output=True, text=True, check=True)
    out = json.loads(r.stdout)
    assert out["chapter"]["status"] == 200 and out["chapter"]["body"] == pages[""].decode()
    two = out["two"]
    assert two["status"] == 200 and two["body"] == pages["two"].decode()
    assert two["headers"]["content-type"] == "text/html; charset=utf-8" and two["headers"]["etag"] == f'"{sha}"'
    assert two["headers"]["content-security-policy"] == "default-src 'none'" and "x-robots-tag" not in two["headers"]
    assert two["headers"]["x-frame-options"] == "DENY" and "cache-control" in two["headers"]   # from _headers
    assert out["vi"]["body"].startswith("<!doctype html>") and "Một" in out["vi"]["body"]
    assert out["slash"]["status"] == 307 and out["slash"]["headers"]["location"] == "/read/a1/ch/one/?q=1"
    assert out["index"]["status"] == 307 and out["index"]["headers"]["location"] == "/read/a1/ch/one/"
    for name in ("none", "nopack", "other"):
        assert out[name]["status"] == 404 and out[name]["body"] == "not found page"
    # run_worker_first sends each path of the reader here: what is not a page of a pack goes on to the static files
    assert out["volume"]["status"] == 200 and out["volume"]["body"] == files["read/a1/index.html"]
    assert out["short"]["status"] == 200 and out["short"]["body"] == files["read/a1/short/index.html"]
    assert out["bare"]["status"] == 307 and out["bare"]["headers"]["location"] == "/read/a1/"
    assert out["etag"]["status"] == 304 and out["etag"]["body"] == ""
    assert out["head"]["status"] == 200 and out["head"]["body"] == ""
    assert out["post"]["status"] == 405
    assert out["locate"] == [{"pack": "/read/a1/ch/pack.txt", "key": ""},
                             {"pack": "/vi/read/a1/ch/pack.txt", "key": "one"}, None, None]


PREFIX_TEST = r"""
const {Prefix} = await import(%s);
const data = new Uint8Array(300000).map((_, i) => i %% 251);
const plain = () => { let at = 0; return new ReadableStream({pull(c) {
  if (at >= data.length) return c.close();
  c.enqueue(data.slice(at, at + 1000)); at += 1000; }}); };
const out = {};
for (const [name, mk] of [["byob", () => new Response(data).body], ["plain", plain]]) {
  const p = new Prefix(mk());
  const ok = await p.fill(250000);
  out[name] = {byob: p.byob, ok, same: p.buf.subarray(0, 250000).every((v, i) => v === i %% 251),
               short: await new Prefix(mk()).fill(400000)};
}
const p = new Prefix(new Response(data).body);     // readAtLeast as Workers have it: one call fills the buffer
let calls = 0;
const r = p.r;
r.readAtLeast = async (min, view) => { calls++; let got = 0, buf = view.buffer;
  while (got < min) {
    const res = await r.read(new Uint8Array(buf, view.byteOffset + got, view.byteLength - got));
    buf = res.value.buffer;
    if (res.done) break;
    got += res.value.byteLength; }
  return {done: got === 0, value: new Uint8Array(buf, view.byteOffset, got)}; };
out.atLeast = {ok: await p.fill(200000), same: p.buf.subarray(0, 200000).every((v, i) => v === i %% 251), calls};
console.log(JSON.stringify(out));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_the_worker_reads_the_start_of_a_pack_into_one_buffer(tmp_path):
    """Prefix: a BYOB reader (with readAtLeast on Workers, one call) or a plain reader fills one buffer; a stream
    that ends first gives false."""
    script = tmp_path / "p.mjs"
    script.write_text(PREFIX_TEST % json.dumps("file://" + os.path.abspath(os.path.join(SITE, "worker.js"))))
    out = json.loads(subprocess.run(["node", str(script)], capture_output=True, text=True, check=True).stdout)
    assert out["byob"] == {"byob": True, "ok": True, "same": True, "short": False}
    assert out["plain"] == {"byob": False, "ok": True, "same": True, "short": False}
    assert out["atLeast"] == {"ok": True, "same": True, "calls": 1}


def test_the_reader_loads_nav_js():
    assert 'meta[name="phb-pack"]' in reader.NAV_SCRIPT and "pushState" in reader.NAV_SCRIPT
    assert 'out.join("\\n")' in reader.NAV_SCRIPT                  # a raw string: the script keeps its escapes


def test_the_static_files_leave_out_the_worker(tmp_path):
    for rel in ("_headers", "_worker.js", ".assetsignore", "index.html"):
        (tmp_path / rel).write_text("x")
    assert publish.asset_count(str(tmp_path)) == 1


def test_the_build_keeps_the_worker_out_of_the_static_files():
    """build.sh copies the Worker to public/_worker.js also for a site with static assets only (no "main"), so
    public/.assetsignore must name it, else Cloudflare serves the code of the Worker as a file."""
    text = open(os.path.join(SITE, "build.sh"), encoding="utf-8").read()
    copy = text.index('cp "$tools/worker.js" "$out/_worker.js"')
    assert text.index("printf '_worker.js\\n' >\"$out/.assetsignore\"") > copy


def test_the_worker_requests_of_today_decide_the_packs(monkeypatch, tmp_path):
    env = tmp_path / ".env"
    env.write_text("CLOUDFLARE_API_TOKEN=t0k3n-for-the-test\nCLOUDFLARE_ACCOUNT_ID=acct-of-the-test\n")
    monkeypatch.setenv("PHYSICS3_ENV", str(env))
    sent = []

    def post(body):
        sent.append(json.loads(body))
        return {"data": {"viewer": {"accounts": [{"workersInvocationsAdaptive": [{"sum": {"requests": 70}},
                                                                                 {"sum": {"requests": 5}}]}]}}}
    assert publish.worker_requests(day="2026-12-17", post=post) == 75
    assert sent[0]["variables"] == {"acct": "acct-of-the-test", "script": "physics3", "day": "2026-12-17"}
    assert publish.worker_requests(post=lambda b: {"errors": ["no"]}) is None
    monkeypatch.setenv("PHYSICS3_ENV", str(tmp_path / "none"))
    assert publish.worker_requests(post=post) is None

    class Run:
        def __init__(self):
            self.data, self.warnings = {}, []
    monkeypatch.setenv("PHB_WORKER_WARN", "50")
    monkeypatch.setenv("PHB_WORKER_MAX", "80")
    r = Run()
    assert publish.pack_choice(r, 10) and not r.warnings and r.data["pack"] == "on"
    r = Run()
    assert publish.pack_choice(r, 60) and "over 50" in r.warnings[0]
    r = Run()
    assert not publish.pack_choice(r, 81) and "PHB_PACK=0" in r.warnings[0] and r.data["pack"].startswith("off")
    r = Run()
    assert publish.pack_choice(r, None) and "cannot read" in r.warnings[0]
    monkeypatch.setenv("PHB_PACK", "0")
    r = Run()
    assert not publish.pack_choice(r, 1) and r.data["pack"] == "off: PHB_PACK is not 1"
    monkeypatch.delenv("PHB_PACK")                  # the default: no pack, and no question to Cloudflare
    r = Run()
    assert not publish.pack_asked() and not publish.pack_choice(r, None) and not r.warnings


def test_verify_reads_a_page_from_its_pack(tmp_path):
    pub, _ = site(tmp_path)
    PACK.main([str(pub)])
    path, sha = publish.packed_page(str(pub), ["/read/", "/read/a1/ch/"])
    assert path == "/read/a1/ch/two/"
    body = PACK.read((pub / "read/a1/ch/pack.txt").read_bytes())["two"].decode()

    def get(url, method="GET"):
        if "/version.json" in url:
            return publish.Response(200, {}, json.dumps({"build": "B"}))
        if url.endswith(path):
            return publish.Response(200, {"content-security-policy": "default-src 'none'; script-src 'self'"}, body)
        return publish.Response(200, {"content-security-policy": "default-src 'none'"},
                                '<meta name="physics3-build" content="B">')
    assert publish.verify("https://x.test", "B", [], get=get, sleep=lambda s: None, packed=(path, sha)) == []
    bad = publish.verify("https://x.test", "B", [], get=get, sleep=lambda s: None, tries=2, packed=(path, "0" * 16))
    assert bad == ["https://x.test/read/a1/ch/two/: 200, but not the bytes of the page in its pack"]


def test_verify_takes_out_the_beacon_that_the_edge_puts_in_a_page(tmp_path):
    pub, _ = site(tmp_path)
    PACK.main([str(pub)])
    path, sha = publish.packed_page(str(pub), ["/read/a1/ch/"])
    body = PACK.read((pub / "read/a1/ch/pack.txt").read_bytes())["two"].decode()
    assert "</body>" in body
    beacon = ('<script type="module" src="https://static.cloudflareinsights.com/beacon.min.js/v1" integrity="sha512-x"'
              ' data-cf-beacon=\'{"version":"2024.11.0","token":"t"}\' crossorigin="anonymous"></script>\n')
    edge = body.replace("</body>", beacon + "</body>")

    def get(url, method="GET"):
        if "/version.json" in url:
            return publish.Response(200, {}, json.dumps({"build": "B"}))
        if url.endswith(path):
            csp = ("default-src 'none'; script-src 'self' https://static.cloudflareinsights.com; "
                   "connect-src 'self' https://cloudflareinsights.com")
            return publish.Response(200, {"content-security-policy": csp}, edge)
        return publish.Response(200, {"content-security-policy": "default-src 'none'"},
                                '<meta name="physics3-build" content="B">')
    assert publish.verify("https://x.test", "B", [], get=get, sleep=lambda s: None, packed=(path, sha)) == []
    assert publish.unbeacon(edge) == body


def test_pack_runs_as_a_script(tmp_path):
    pub, _ = site(tmp_path)
    r = subprocess.run([sys.executable, os.path.join(SITE, "pack.py"), str(pub)], capture_output=True, text=True)
    assert r.returncode == 0 and "pack: 5 pages in 2 packs" in r.stderr and "3 fewer static files" in r.stderr
