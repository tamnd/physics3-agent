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

The pages are not packed when PHB_PACK=0, or when wrangler.jsonc next to public/ names no Worker ("main"): with no
Worker, the URL of a packed page would give 404. With a not_found_handling other than "none", wrangler.jsonc must also
have "/read/*" and "/*/read/*" in run_worker_first, else Cloudflare gives a packed page the 404 page and runs no
Worker. --force packs with no check of wrangler.jsonc. A chapter whose pack
would be over MOST bytes stays as it is. A chapter that is already packed (no index.html) stays as it is.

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
# The patterns of run_worker_first in wrangler.jsonc that send the pages of the reader to the Worker (worker.js)
RUN_FIRST = ("/read/*", "/*/read/*")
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


def wanted(public: Path, force: bool = False) -> str:
    """Why the pages are not packed, or "" when they are."""
    if os.environ.get("PHB_PACK", "1").strip().lower() in ("0", "no", "off", "false"):
        return "PHB_PACK=0"
    if force:
        return ""
    conf = public.parent / "wrangler.jsonc"
    try:
        text = conf.read_text(encoding="utf-8")
    except OSError:
        return f"no {conf}"
    if not re.search(r'"main"\s*:', text):
        return f"{conf} names no Worker (main)"
    m = re.search(r'"not_found_handling"\s*:\s*"([^"]*)"', text)
    if not m or m.group(1) == "none":
        return ""
    # With a 404 page, Cloudflare gives a navigation to a URL with no file the 404 page and runs no Worker, unless
    # run_worker_first names the path: the paths of the reader must go to the Worker first.
    first = re.search(r'"run_worker_first"\s*:\s*\[([^\]]*)\]', text)
    names = set(re.findall(r'"([^"]*)"', first.group(1))) if first else set()
    lack = [p for p in RUN_FIRST if p not in names]
    if lack:
        return (f'{conf} has "not_found_handling": "{m.group(1)}", and a packed page needs "none" or '
                f'"run_worker_first" with {", ".join(lack)}')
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
