"""Tests of the site tools for Physics 3.0: the 12 shelves on the map and on the home page, the names of the shelves
in English and Vietnamese, the Worker and the domain, and the env file of the deploy.

    uv run pytest tests/test_site_physics.py
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import stat
import subprocess
import sys

import pytest

from phb import cover as covers
from phb import publish, website
from phb.strings import Strings

SHELVES = ["S", "F", "M", "E", "T", "Q", "R", "C", "H", "A", "B", "X"]
LEVELS = {"S": "elementary", "F": "undergraduate", "M": "undergraduate", "E": "graduate", "T": "graduate",
          "Q": "undergraduate", "R": "graduate", "C": "research", "H": "research", "A": "graduate",
          "B": "undergraduate", "X": "research"}


def gen():
    spec = importlib.util.spec_from_file_location("gen_of_the_site", website.tool("gen.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_names_of_the_shelves_are_the_same_everywhere():
    g = gen()
    en, vi = Strings("en"), Strings("vi")
    assert [code for code, _ in g.SHELVES] == SHELVES == list(covers.CLOTH)
    for code, names in g.SHELVES:
        (name, subject), (name_vi, subject_vi) = names["en"], names["vi"]
        assert name == covers.SHELF_NAMES[code] == en(f"shelf.{code}")
        assert name_vi == vi(f"shelf.{code}") != name                   # the map and the home page say the same
        assert subject and subject_vi
    assert "shelf.N" not in en.msgs and "shelf.P" not in en.msgs          # no old shelf of the copy is left


def test_the_shelf_map_has_the_181_volumes_of_the_12_shelves():
    g = gen()
    table = g.shelf_map_table()
    assert "Volumes planned on each shelf at each level: 181 in all." in table
    rows = re.findall(r'<tr><th scope="row"><span class="code">([A-Z])</span> <span class="name">([^<]*)</span>', table)
    assert [code for code, _ in rows] == SHELVES
    totals = dict(re.findall(r'<span class="code">([A-Z])</span>.*?<td class="tot">(\d+)</td>', table, re.S))
    assert sum(int(n) for n in totals.values()) == 181
    assert totals == {"S": "25", "F": "17", "M": "13", "E": "14", "T": "11", "Q": "15", "R": "8", "C": "17",
                      "H": "19", "A": "19", "B": "14", "X": "9"}
    assert set(g.COUNTS) == set(g.LEVELS)
    assert all(code in SHELVES for counts in g.COUNTS.values() for code in counts)


def test_gen_fills_the_map_page_of_the_shell(tmp_path):
    """The markers that the shell of tamnd/physics3 must hold: gen:orbit, gen:orbit-readout, gen:projectile,
    gen:projectile-readout and gen:shelf-map, and each of them with -vi, on some page of shell/ outside
    shell/layout/."""
    shell = tmp_path / "shell"
    names = ("orbit", "orbit-readout", "projectile", "projectile-readout")
    for sfx, folder in (("", shell), ("-vi", shell / "vi")):
        (folder / "map").mkdir(parents=True)
        (folder / "about").mkdir()
        (folder / "about" / "index.html").write_text("".join(f"<!-- gen:{n}{sfx} --><!-- /gen:{n}{sfx} -->\n"
                                                             for n in names))
        (folder / "map" / "index.html").write_text(f"<main><!-- gen:shelf-map{sfx} --><!-- /gen:shelf-map{sfx} -->"
                                                   "</main>\n")
    out = subprocess.run([sys.executable, website.tool("gen.py"), str(tmp_path)], capture_output=True, text=True)
    assert out.returncode == 0, out.stdout
    page = (shell / "map" / "index.html").read_text()
    page_vi = (shell / "vi" / "map" / "index.html").read_text()
    vi = Strings("vi")
    for code in SHELVES:
        assert f'<span class="code">{code}</span> <span class="name">{covers.SHELF_NAMES[code]}</span>' in page
        assert f'<span class="code">{code}</span> <span class="name">{vi(f"shelf.{code}")}</span>' in page_vi
    assert 'class="fig-svg fig-orbit"' in (shell / "about" / "index.html").read_text()
    assert "Hình 2" in (shell / "vi" / "about" / "index.html").read_text()
    out = subprocess.run([sys.executable, website.tool("gen.py"), "--check", str(tmp_path)], capture_output=True,
                         text=True)
    assert out.returncode == 0 and "current" in out.stdout


@pytest.mark.parametrize("lang", ["en", "vi"])
def test_the_home_page_has_a_card_for_a_volume_of_each_shelf(tmp_path, lang):
    """home.py puts a volume of each of the 12 shelves on the shelf of its stage, in English and in Vietnamese, and
    the volumes that come next get the cloth of their shelf."""
    page = tmp_path / "index.html"
    page.write_text("<head><!-- shelf:css --></head>\n<!-- shelf:books --><!-- /shelf:books -->\n"
                    "<!-- shelf:next --><!-- /shelf:next -->\n", encoding="utf-8")
    prefix = "" if lang == "en" else "/vi"
    vols = [{"code": f"{k}1", "title": f"Volume {k}1", "url": f"{prefix}/read/{k.lower()}1/",
             "first": f"{prefix}/read/{k.lower()}1/preface/", "level": LEVELS[k], "level_name": LEVELS[k],
             "status": "Draft", "cover_html": covers.cover_html(f"{k}1", f"Volume {k}1", LEVELS[k], "/c.svg"),
             "files": {}} for k in SHELVES]
    nxt = [{"code": f"{k}2", "title": f"Next {k}2", "shelf": k, "level": LEVELS[k], "cloth": covers.cloth(f"{k}2")}
           for k in SHELVES]
    data = {"lang": lang, "css": f"{prefix}/read/covers-1.css", "volumes": vols, "next": nxt if lang == "en" else []}
    other = dict(data, lang="en", next=nxt) if lang == "vi" else None
    (tmp_path / "a.json").write_text(json.dumps(data), encoding="utf-8")
    args = [sys.executable, website.tool("home.py"), str(page), str(tmp_path / "a.json")]
    if other:
        (tmp_path / "b.json").write_text(json.dumps(other), encoding="utf-8")
        args.append(str(tmp_path / "b.json"))
    subprocess.run(args, check=True, capture_output=True)
    out = page.read_text(encoding="utf-8")
    school = out[out.index('id="shelf-school"'):out.index('id="shelf-university"')]
    university = out[out.index('id="shelf-university"'):out.index('id="shelf-beyond"')]
    beyond = out[out.index('id="shelf-beyond"'):]
    for k in SHELVES:
        part = {"elementary": school, "undergraduate": university}.get(LEVELS[k], beyond)
        assert f'class="cover shelf-{k} cloth-{k}1"' in part
        assert f'<li class="spine shelf-{k} cloth-{k}2"><span class="spine-code">{k}2</span>' in out
    sub = "The first years of a degree in physics." if lang == "en" else "Những năm đầu của ngành vật lý ở đại học."
    assert sub in out and "toán" not in out and "mathematics" not in out
    assert "style=" not in out


def test_each_shelf_has_its_colour_on_the_site():
    css = covers.shelf_css([f"{k}1" for k in SHELVES])
    for k in SHELVES:
        assert f".shelf-{k} {{ --cloth: #{covers.CLOTH[k]};" in css
        assert f".cloth-{k}1 {{ --cloth: #{covers.cloth(k + '1')}; }}" in css
    assert "tamnd/physics3-agent" in css


def test_the_site_is_physics3():
    assert publish.WORKER_NAME == "physics3"
    assert publish.SITE_URL == "https://physics3.tamnd.com"
    assert publish.SITE_GIT == "https://github.com/tamnd/physics3"
    assert website.HANDBOOK == "https://github.com/tamnd/physics3-handbook"


def _deploy(tmp_path, env_file: str, extra: dict | None = None) -> subprocess.CompletedProcess:
    """deploy.sh --no-build on a site with a fake npx, which says if it got the two secrets."""
    site = tmp_path / "site"
    (site / "public").mkdir(parents=True, exist_ok=True)
    (site / "public" / "index.html").write_text("<!doctype html><title>T</title>\n")
    (site / "wrangler.jsonc").write_text('{"name": "physics3", "assets": {"directory": "./public"}}\n')
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    npx = bin_dir / "npx"
    npx.write_text('#!/usr/bin/env bash\necho "npx $*"\n'
                   '[ -n "${CLOUDFLARE_API_TOKEN:-}" ] && [ -n "${CLOUDFLARE_ACCOUNT_ID:-}" ] \\\n'
                   '  && echo "npx: secrets set"\n'
                   "exit 0\n")
    npx.chmod(npx.stat().st_mode | stat.S_IEXEC)
    env = {k: v for k, v in os.environ.items() if not k.startswith("CLOUDFLARE_")}
    env.update({"PATH": f"{bin_dir}{os.pathsep}{env['PATH']}", "PHYSICS3_ENV": env_file, "PYTHON": sys.executable},
               **(extra or {}))
    return subprocess.run(["bash", website.tool("deploy.sh"), "--no-build", str(site)], capture_output=True,
                          text=True, env=env)


def test_the_deploy_reads_physics3_env_and_prints_no_secret(tmp_path):
    token, account = "t0k3n-of-the-deploy-test", "acct-of-the-deploy-test"
    env_file = tmp_path / "deploy.env"
    env_file.write_text(f"CLOUDFLARE_API_TOKEN={token}\nCLOUDFLARE_ACCOUNT_ID={account}\n")
    out = _deploy(tmp_path, str(env_file))
    assert out.returncode == 0, out.stderr
    assert "npx -y wrangler@4 deploy" in out.stdout and "npx: secrets set" in out.stdout
    assert token not in out.stdout + out.stderr and account not in out.stdout + out.stderr


def test_the_deploy_without_secrets_stops_and_names_the_file(tmp_path):
    missing = str(tmp_path / "no.env")
    out = _deploy(tmp_path, missing)
    assert out.returncode == 1 and missing in out.stderr and "npx" not in out.stdout
    # without PHYSICS3_ENV the deploy reads $HOME/data/.env
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / ".env").write_text("CLOUDFLARE_API_TOKEN=t0k3n-in-home\nCLOUDFLARE_ACCOUNT_ID=acct-in-home\n")
    out = _deploy(tmp_path, "", {"HOME": str(tmp_path)})
    assert out.returncode == 0 and "npx: secrets set" in out.stdout
    assert "t0k3n-in-home" not in out.stdout + out.stderr
    dry = subprocess.run(["bash", website.tool("deploy.sh"), "--no-build", "--dry-run", str(tmp_path / "site")],
                         capture_output=True, text=True,
                         env={**{k: v for k, v in os.environ.items() if not k.startswith("CLOUDFLARE_")},
                              "PATH": f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}",
                              "PHYSICS3_ENV": missing, "PYTHON": sys.executable})
    assert dry.returncode == 0 and "npx -y wrangler@4 deploy --dry-run" in dry.stdout
