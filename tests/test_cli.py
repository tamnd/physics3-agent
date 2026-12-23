"""Tests of the command line: the root, the exit codes, the formats of the diagnostics and the LaTeX of a build.

    uv run pytest
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys

import pytest

from phb import __main__ as cli
from phb import __version__
from phb.__main__ import edition_warning, find_root, main

PAIRS = "content/Y1-counting/01-small-numbers/02-pairs.md"


def test_check_exit_codes(handbook, capsys):
    root = handbook()
    assert main(["check", "--root", root]) == 0
    assert "0 faults, 0 warnings" in capsys.readouterr().err
    assert main(["check", "--bad"]) == 2
    root = handbook({PAIRS: "---\ntitle: Pairs\n---\n\nBy @thm:none.\n"})
    assert main(["--root", root, "check"]) == 1
    out = capsys.readouterr()
    assert f"{PAIRS}:5:" in out.out and "R002 fault" in out.out


def test_the_summary_of_check_is_the_last_line_of_a_log(handbook):
    """In a file that takes both streams, the summary has a line of its own after the list. stdout waits in a buffer
    there, and the summary on stderr came in the middle of a line of it."""
    root = handbook({PAIRS: "---\ntitle: Pairs\n---\n\n" + "By @thm:none and more.\n\n" * 150})
    r = subprocess.run([sys.executable, "-m", "phb", "check", "--root", root], stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, cwd=os.path.join(os.path.dirname(__file__), ".."))
    lines = r.stdout.splitlines()
    assert r.returncode == 1 and len(r.stdout) > 10_000
    assert re.fullmatch(r"150 faults, \d+ warnings", lines[-1])
    assert sum("R002 fault" in ln for ln in lines) == 150 and "faults," not in "".join(lines[:-1])


def test_check_formats(handbook, capsys):
    root = handbook({PAIRS: "---\ntitle: Pairs\n---\n\nBy @thm:none.\n"})
    main(["check", "--root", root, "--format", "json"])
    got = json.loads(capsys.readouterr().out)
    assert [(d["code"], d["path"], d["line"]) for d in got] == [("R002", PAIRS, 5)]
    main(["check", "--root", root, "--format", "github"])
    assert capsys.readouterr().out.startswith(f"::error file={PAIRS},line=5,")


def test_the_summary_of_the_units_warnings(handbook, capsys):
    from phb.diag import WARNING, Diag, summary

    root = handbook()
    assert main(["check", "--root", root, "--summary"]) == 0
    assert capsys.readouterr().out == "No U or N diagnostics.\n"
    ch = "content/M1-mechanics/03-newtons-laws/"
    diags = [Diag(ch + "01-first-law.md", 5, 1, "U003", WARNING, "x"),
             Diag(ch + "02-second.md", 9, 1, "U003", WARNING, "x"),
             Diag(ch + "02-second.md", 9, 1, "N001", WARNING, "x"),
             Diag("quantities.yaml", 3, 1, "U007", WARNING, "x"),
             Diag(ch + "02-second.md", 4, 1, "R002", WARNING, "x"),
             Diag("content/E1-electricity/02-field/01-a.md", 1, 1, "N002", WARNING, "x")]
    assert summary(diags).splitlines() == [
        "| Chapter | N001 | N002 | U003 | U007 | Total |",
        "|---|---:|---:|---:|---:|---:|",
        "| E1-electricity/02-field |  | 1 |  |  | 1 |",
        "| M1-mechanics/03-newtons-laws | 1 |  | 2 |  | 3 |",
        "| quantities.yaml |  |  |  | 1 | 1 |",
        "| Total | 1 | 1 | 2 | 1 | 5 |"]


INSTALL = "run the pin with uvx --python 3.14 --from git+https://github.com/tamnd/physics3-agent@"


def pin(root: str, version: str) -> None:
    with open(os.path.join(root, "EDITION"), "w") as f:
        f.write(f"edition: 1\nagent_repo: tamnd/physics3-agent\nagent_version: {version}\npython: \"3.14\"\n")


def test_the_edition_pins_a_version(handbook, capsys, monkeypatch):
    # another version than the pin gives a warning on the first line, with the command that installs the pin, and phb
    # still runs
    root = handbook()
    monkeypatch.setattr(cli, "phb_source", lambda: ("", ""))
    pin(root, "v0.0.0")
    assert main(["check", "--root", root]) == 0
    err = capsys.readouterr().err
    assert err.startswith(f"phb: warning: running phb {__version__}, the handbook pins v0.0.0: {INSTALL}v0.0.0 phb\n")
    for p in (f"v{__version__}", "pending", ""):
        pin(root, p)
        assert edition_warning(root) == ""


def test_an_editable_checkout_or_a_git_ref_is_not_the_release_of_the_pin(handbook, monkeypatch):
    # an editable install of main reports the version of the last release, with code that is not in it (the L001
    # count of 2026-12-21 came from such an install): only the tag of the pin is the pin
    root = handbook()
    pin(root, f"v{__version__}")
    for how, tag in (("editable @ 0123456789ab", ""), ("editable @ 0123456789ab, changed", ""),
                     ("git @ main (0123456789ab)", "main"), ("from the folder /src/physics3-agent", "")):
        monkeypatch.setattr(cli, "phb_source", lambda how=how, tag=tag: (how, tag))
        assert edition_warning(root) == (f"phb: warning: running phb {__version__} ({how}), the handbook pins "
                                         f"v{__version__}: {INSTALL}v{__version__} phb")
    for how, tag in (("", ""), ("editable @ 0123456789ab", f"v{__version__}"),
                     (f"git @ v{__version__} (0123456789ab)", f"v{__version__}")):
        monkeypatch.setattr(cli, "phb_source", lambda how=how, tag=tag: (how, tag))
        assert edition_warning(root) == ""
    # the tag of an editable checkout is not the pin when the version is another one
    monkeypatch.setattr(cli, "phb_source", lambda: ("editable @ 0123456789ab", "v0.0.1"))
    pin(root, "v0.0.1")
    assert f"running phb {__version__} (editable @ 0123456789ab), the handbook pins v0.0.1" in edition_warning(root)


def test_strict_and_ci_stop_on_another_phb_than_the_pin(handbook, tmp_path, capsys, monkeypatch):
    root = handbook()
    pin(root, "v0.0.0")
    monkeypatch.setattr(cli, "phb_source", lambda: ("editable @ 0123456789ab", ""))
    stop = f"phb: running phb {__version__} (editable @ 0123456789ab), the handbook pins v0.0.0: {INSTALL}v0.0.0 phb"
    with pytest.raises(SystemExit) as e:
        main(["check", "--root", root, "--strict"])
    assert e.value.code == stop + " (--strict or CI stops here)"
    site = tmp_path / "site"
    (site / "shell").mkdir(parents=True)
    with pytest.raises(SystemExit) as e:
        main(["site", "pages", "--root", root, "--site", str(site), "--strict"])
    assert e.value.code == stop + " (--strict or CI stops here)"
    assert not (site / "site").exists()
    monkeypatch.setenv("CI", "true")
    with pytest.raises(SystemExit) as e:
        main(["check", "--root", root])
    assert str(e.value.code).startswith(stop)
    # the commands that only read or draw warn and go on
    assert main(["number", "--root", root, "--volume", "Y1"]) == 0
    assert capsys.readouterr().err.startswith(f"phb: warning: running phb {__version__} (editable @ 0123456789ab)")
    monkeypatch.setenv("CI", "false")
    assert main(["check", "--root", root]) == 0


def test_where_this_phb_comes_from(tmp_path, monkeypatch):
    import importlib.metadata
    import subprocess
    if os.path.exists(os.path.join(os.path.dirname(cli.HERE), ".git")):
        sha = subprocess.run(["git", "-C", os.path.dirname(cli.HERE), "rev-parse", "--short=12", "HEAD"],
                             capture_output=True, text=True).stdout.strip()
        assert cli.phb_source()[0].startswith(f"editable @ {sha}")
    monkeypatch.setattr(cli, "HERE", str(tmp_path / "site-packages" / "phb"))

    class Dist:
        def __init__(self, text):
            self.text = text

        def read_text(self, name):
            assert name == "direct_url.json"
            return self.text

    for text, want in ((None, ("", "")),
                       ('{"url": "https://github.com/tamnd/physics3-agent", "vcs_info": {"vcs": "git", '
                        '"requested_revision": "v0.1.6", "commit_id": "0123456789abcdef"}}',
                        ("git @ v0.1.6 (0123456789ab)", "v0.1.6")),
                       ('{"url": "https://github.com/tamnd/physics3-agent", "vcs_info": {"vcs": "git", '
                        '"commit_id": "0123456789abcdef"}}', ("git @ 0123456789ab", "")),
                       ('{"url": "file:///src/physics3-agent", "dir_info": {"editable": true}}',
                        ("from the folder /src/physics3-agent", "")),
                       ('{"url": "file:///w/phb-0.1.6-py3-none-any.whl", "archive_info": {}}', ("", ""))):
        monkeypatch.setattr(importlib.metadata, "distribution", lambda name, text=text: Dist(text))
        assert cli.phb_source() == want


def test_the_root(handbook, tmp_path, monkeypatch):
    root = handbook()
    (tmp_path / "EDITION").write_text("1\n")
    sub = tmp_path / "content" / "Y1-counting"
    monkeypatch.chdir(sub)
    monkeypatch.delenv("PHB_ROOT", raising=False)
    assert find_root() == root
    monkeypatch.setenv("PHB_ROOT", "/elsewhere")
    assert find_root() == "/elsewhere" and find_root("x") == str(sub / "x")


def test_number_prints_the_labels(handbook, capsys):
    assert main(["number", "--root", handbook(), "--volume", "Y1"]) == 0
    out = capsys.readouterr().out
    assert "Y1\tthm:three\ttheorem\t1.2\tcontent/Y1-counting/01-small-numbers/01-sets.md:11" in out.split("\n")
    assert "Y2" not in out


@pytest.mark.skipif(not shutil.which("pandoc"), reason="pandoc is not installed")
def test_build_writes_balanced_latex(handbook):
    root = handbook()
    assert main(["build", "--root", root, "--volume", "Y1", "--formats", "tex", "--version", "0.1.0",
                 "--date", "2026-12-14"]) == 0
    with open(os.path.join(root, "build", "Y1", "body.tex"), encoding="utf-8") as f:
        body = f.read()
    for env in ("phbproof", "phbthm", "phbdefn", "phbcheck", "phbnote", "phbinformal", "phbpitfall", "phbexercise"):
        begins = [m.start() for m in re.finditer(r"\\begin\{" + env + r"\}", body)]
        ends = [m.start() for m in re.finditer(r"\\end\{" + env + r"\}", body)]
        assert begins and len(begins) == len(ends) and all(b < e for b, e in zip(begins, ends, strict=True)), env
    assert "\\phbchapter{1}{Small numbers}{sec-small-numbers}" in body
    assert "\\phbsection{1.1}{Sets}{sec-sets}" in body
    assert "\\begin{phbcheck}{Check yourself}" in body and "\\begin{phbnote}{For parents}" in body
    assert "\\phbseeref{sol-exr-to-three}{Solution}" in body
    assert "\\tag{1.1}" in body and "\\phbsthead{Problem 1.2 ★★★ (Compute).}" in body
