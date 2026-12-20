#!/usr/bin/env python3
"""Put the pages of each chapter of the reader into one file, so that the site has far fewer static files.

    python3 pack.py [--force] <site>/public

For each chapter folder of the reader (read/<volume>/<chapter>/ and <lang>/read/<volume>/<chapter>/) that has the
page of at least one section, the page of the chapter and the pages of its sections go into
<chapter>/pack.txt, and their index.html files are removed. The Worker of the site (worker.js, which build.sh copies
to public/_worker.js) gives each page from the pack at its own URL, with the same bytes; nav.js in the browser
loads the pack of the chapter once and shows the next section with no new request.

The pack: a first line "PHBPACK 1 <n>", then n bytes of JSON {"headers": {...}, "pages": {key: [offset, length, sha,
full]}} with sorted keys, then the pages in the order of the keys. headers are those that _headers sets on each URL
(/*), as the security headers, which the Worker sends when the response of the pack lacks them. The key of the
chapter page is "", the key of a section page is its folder name. The offset counts from the first byte after the
JSON. sha is the first 16 hex digits of the SHA-256 of the page (the ETag), and full is 1 when the page has a script
in its body or a moving figure (phb/interactive.py): nav.js then loads it as a whole page, which runs its scripts.
Each packed page gets <meta name="phb-pack" content="<the URL path of the pack>"> in its head, which tells nav.js
that the page is in a pack. The same pages give the same bytes, so a deploy uploads only the packs of the chapters
that changed.

The pages are packed only when PHB_PACK=1. The default is no pack: each page is a static file, which runs no Worker
code, so a page load does not count against the 100,000 Worker requests a day of Workers Free (on 2026-12-20 the
site used them up, and every packed page gave 429 until the next day). The code stays for a site near the limit of
20,000 static files. With PHB_PACK=1 the pages are still not packed when wrangler.jsonc next to public/ names no
Worker ("main"), as with no Worker the URL of a packed page would give 404, or when its not_found_handling is not
"none", as Cloudflare then gives a page load of a packed page the 404 page and runs no Worker. --force packs with
no check of PHB_PACK or wrangler.jsonc. A chapter whose pack would be over MOST bytes stays as it is. A chapter
that is already packed (no index.html) stays as it is.

Before it packs, pack.py stops a deploy (exit 1) that would make a page load run the Worker (faults()):
wrangler.jsonc with "run_worker_first", and a public/ with packed pages when PHB_PACK is not 1 or wrangler.jsonc
names no Worker. deploy.sh and phb publish run pack.py before wrangler.

Only the Python standard library.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path

MAGIC = b"PHBPACK 1 "
MOST = 20 * 1024 * 1024      # Cloudflare takes static files of at most 25 MiB
NAME = "pack.txt"
LANG = re.compile(r"^[a-z]{2,3}(-[A-Za-z0-9]+)?$")
BODY_SCRIPT = re.compile(rb"<body\b.*<script\b", re.S | re.I)
MOVING = re.compile(rb"<figure\b[^>]*\sdata-figure=", re.I)    # a moving figure: its scripts are in the head
HEAD_END = b"</head>"


def readers(public: Path) -> list[Path]:
    """The folders of the reader: public/read and public/<lang>/read."""
    out = [public / "read"] if (public / "read").is_dir() else []
    for d in sorted(public.iterdir()):
        if d.is_dir() and LANG.match(d.name) and (d / "read").is_dir():
            out.append(d / "read")
    return out


def chapters(public: Path) -> list[Path]:
    """The chapter folders with a page of their own and the page of at least one section."""
    out = []
    for read in readers(public):
        for vol in sorted(p for p in read.iterdir() if p.is_dir()):
            for ch in sorted(p for p in vol.iterdir() if p.is_dir()):
                if not (ch / "index.html").is_file():
                    continue
                if any((s / "index.html").is_file() for s in ch.iterdir() if s.is_dir()):
                    out.append(ch)
    return out


def url_path(public: Path, folder: Path) -> str:
    return "/" + folder.relative_to(public).as_posix() + "/"


def mark(page: bytes, pack_url: str) -> bytes:
    tag = f'<meta name="phb-pack" content="{pack_url}">\n'.encode()
    if b'name="phb-pack"' in page or HEAD_END not in page:
        return page
    return page.replace(HEAD_END, tag + HEAD_END, 1)


def site_headers(public: Path) -> dict[str, str]:
    """The headers that public/_headers sets on each URL (the rule /*), with names in lower case. The Worker sends
    them with a page when the response of the pack lacks them."""
    try:
        lines = (public / "_headers").read_text(encoding="utf-8").splitlines()
    except OSError:
        return {}
    out, rule = {}, ""
    for line in lines:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not line[0].isspace():
            rule = line.strip()
        elif rule == "/*" and ":" in line:
            name, value = line.split(":", 1)
            out[name.strip().lower()] = value.strip()
    return out


def build(pages: dict[str, bytes], headers: dict[str, str] | None = None) -> bytes:
    """The bytes of a pack of these pages (key: bytes), with the headers of the site for each page."""
    index, data, at = {}, [], 0
    for key in sorted(pages):
        b = pages[key]
        full = 1 if BODY_SCRIPT.search(b) or MOVING.search(b) else 0
        index[key] = [at, len(b), hashlib.sha256(b).hexdigest()[:16], full]
        data.append(b)
        at += len(b)
    head = json.dumps({"headers": headers or {}, "pages": index}, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode()
    return MAGIC + str(len(head)).encode() + b"\n" + head + b"".join(data)


def read(pack: bytes) -> dict[str, bytes]:
    """The pages of a pack (key: bytes); the check of the tests and of verify."""
    nl = pack.index(b"\n")
    if not pack.startswith(MAGIC):
        raise ValueError("not a pack")
    n = int(pack[len(MAGIC):nl])
    head = json.loads(pack[nl + 1:nl + 1 + n])
    data = pack[nl + 1 + n:]
    return {k: data[v[0]:v[0] + v[1]] for k, v in head["pages"].items()}


def index(pack: bytes) -> dict[str, list]:
    nl = pack.index(b"\n")
    n = int(pack[len(MAGIC):nl])
    return json.loads(pack[nl + 1:nl + 1 + n])["pages"]


def pack_chapter(public: Path, ch: Path, headers: dict[str, str] | None = None) -> tuple[int, int]:
    """Pack one chapter. (pages packed, bytes of the pack); (0, 0) when it stays as it is."""
    pack_url = url_path(public, ch) + NAME
    files = {"": ch / "index.html"}
    for s in sorted(p for p in ch.iterdir() if p.is_dir()):
        if (s / "index.html").is_file():
            files[s.name] = s / "index.html"
    pages = {k: mark(f.read_bytes(), pack_url) for k, f in files.items()}
    data = build(pages, headers)
    if len(data) > MOST:
        return 0, 0
    tmp = ch / (NAME + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, ch / NAME)
    for k, f in files.items():
        f.unlink()
        if k and not any(f.parent.iterdir()):
            f.parent.rmdir()
    return len(files), len(data)


def packing() -> bool:
    """Whether PHB_PACK asks for packs: 1, yes, on or true. The default is no pack."""
    return os.environ.get("PHB_PACK", "").strip().lower() in ("1", "yes", "on", "true")


def packed(public: Path) -> list[Path]:
    """The chapter folders of public/ whose pages are in a pack: a pack.txt and no index.html."""
    return [f.parent for read in readers(public) for f in sorted(read.glob(f"*/*/{NAME}"))
            if not (f.parent / "index.html").is_file()]


def config(conf: Path) -> str | None:
    """The text of wrangler.jsonc with no comments (// and /* */ outside strings), or None when there is no file.
    So a comment that names a setting, as "run_worker_first", does not count."""
    try:
        text = conf.read_text(encoding="utf-8")
    except OSError:
        return None
    return re.sub(r'("(?:[^"\\\n]|\\.)*")|//[^\n]*|/\*.*?\*/', lambda m: m.group(1) or "", text, flags=re.S)


def faults(public: Path) -> list[str]:
    """Why a deploy of public/ would make a page load run the Worker, which Workers Free allows 100,000 times a day:
    run_worker_first in wrangler.jsonc sends the paths it names to the Worker before the static files, and a packed
    page has no static file, so only the Worker serves it."""
    conf = public.parent / "wrangler.jsonc"
    text = config(conf) or ""
    out = []
    if re.search(r'"run_worker_first"\s*:', text):
        out.append(f'{conf} has "run_worker_first": each request of the paths it names runs the Worker, and Workers '
                   "Free allows 100,000 a day; take it out, so the static files serve each page")
    chs = packed(public)
    if chs and (not packing() or not re.search(r'"main"\s*:', text)):
        why = "wrangler.jsonc names no Worker (main), so they give 404" if packing() else (
            "only the Worker serves them, and PHB_PACK is not 1")
        out.append(f"{len(chs)} chapters of {public} are packed, as {url_path(public, chs[0])}: {why}; "
                   "build public/ again with no PHB_PACK")
    return out


def wanted(public: Path, force: bool = False) -> str:
    """Why the pages are not packed, or "" when they are."""
    if force:
        return ""
    if not packing():
        return "PHB_PACK is not 1, the default: each page is a static file"
    conf = public.parent / "wrangler.jsonc"
    text = config(conf)
    if text is None:
        return f"no {conf}"
    if not re.search(r'"main"\s*:', text):
        return f"{conf} names no Worker (main)"
    m = re.search(r'"not_found_handling"\s*:\s*"([^"]*)"', text)
    if m and m.group(1) != "none":
        # With a 404 page, Cloudflare gives a page load of a URL with no file the 404 page and runs no Worker.
        return f'{conf} has "not_found_handling": "{m.group(1)}", and a packed page needs "none"'
    return ""


def main(argv: list[str]) -> int:
    force = "--force" in argv
    args = [a for a in argv if a != "--force"]
    if len(args) != 1:
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    public = Path(args[0]).resolve()
    if not public.is_dir():
        print(f"pack: {public} is not a folder", file=sys.stderr)
        return 1
    bad = [] if force else faults(public)
    for f in bad:
        print(f"pack: fault: {f}", file=sys.stderr)
    if bad:
        return 1
    why = wanted(public, force)
    if why:
        print(f"pack: the pages are not packed ({why})", file=sys.stderr)
        return 0
    packs = pages = size = 0
    headers = site_headers(public)
    for ch in chapters(public):
        n, b = pack_chapter(public, ch, headers)
        if n:
            packs, pages, size = packs + 1, pages + n, size + b
    print(f"pack: {pages} pages in {packs} packs of {size // 1024} KB; "
          f"{max(0, pages - packs)} fewer static files", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
