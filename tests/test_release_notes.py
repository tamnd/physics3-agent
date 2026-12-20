"""Tests of the notes of `phb release` from the CHANGELOG, the chapters and the doubts, and of the command that a
release with --remote runs on the server. No GitHub, no ssh and no TeX build.

    uv run pytest tests/test_release_notes.py
"""

from __future__ import annotations

import json
import subprocess
from types import SimpleNamespace

import pytest

from phb import release
from phb.__main__ import main
from phb.release import changelog, chapter_list, notes, remote_command

CHANGELOG = """# Changelog

Some words.

## Unreleased

### Added

- Not yet.

## [0.1.2] - 2026-12-18

### Added

- M1 chapter 6, part 2 (#234).

### Changed

- EDITION pins physics3-agent v0.1.1.

## [0.1.1] - 2026-12-18

- Older.
"""

ROWS = [{"code": "M1", "title": "Mechanics", "name": "M1-mechanics", "state": "draft, 7 of 13 chapters",
         "pages": 402, "figures": 310, "exercises": 120, "pdf": "a.pdf", "epub": "a.epub",
         "chapters": "1 Describing motion, 12 Orbits"}]


def test_changelog_takes_the_section_of_the_version(tmp_path):
    (tmp_path / "CHANGELOG.md").write_text(CHANGELOG, encoding="utf-8")
    text = changelog(str(tmp_path), "v0.1.2")
    assert text.startswith("**Added**")
    assert "- M1 chapter 6, part 2 (#234)." in text and "**Changed**" in text
    assert "Older" not in text and "Not yet" not in text
    assert changelog(str(tmp_path), "0.1.1") == "- Older."
    assert changelog(str(tmp_path), "v0.1.3") == ""
    assert changelog(str(tmp_path), "v0.1.12") == ""          # 0.1.1 is not a prefix match of 0.1.12
    (tmp_path / "CHANGELOG.md").write_text("## v0.1.12 (2026-12-20)\n\n- Twelve.\n", encoding="utf-8")
    assert changelog(str(tmp_path), "v0.1.1") == ""
    assert changelog(str(tmp_path), "v0.1.12") == "- Twelve."


def test_changelog_with_no_file(tmp_path):
    assert changelog(str(tmp_path), "v0.1.2") == ""


def test_chapter_list():
    v = SimpleNamespace(chapters=[SimpleNamespace(num=1, title="Describing motion"),
                                  SimpleNamespace(num=12, title="Orbits")])
    assert chapter_list(v) == "1 Describing motion, 12 Orbits"
    assert chapter_list(SimpleNamespace(chapters=[1, 2])) == "1, 2"          # a stand-in volume of a test


def test_notes_have_the_changes_the_chapters_and_the_doubts():
    doubts = [{"number": 240, "title": "The sign of the work of friction"}]
    text = notes("v0.1.2", "8857947aaaaaaaaa", "0.1.1", ROWS, "tamnd/physics3-handbook", changes="- One change.",
                 doubts=doubts)
    assert text.index("## Changes") < text.index("- One change.") < text.index("## Volumes") < text.index("| M1")
    assert "- M1: 1 Describing motion, 12 Orbits." in text
    assert "## Open doubts" in text
    assert "- [#240](https://github.com/tamnd/physics3-handbook/issues/240) The sign of the work of friction" in text
    assert "—" not in text and "–" not in text


def test_notes_say_when_no_doubt_is_open_or_gh_fails():
    assert "No issue with the label `doubt` is open." in notes("v0.1.2", "a" * 40, "0.1.1", ROWS, "r/h", doubts=[])
    assert "could not read" in notes("v0.1.2", "a" * 40, "0.1.1", ROWS, "r/h", doubts=None)
    assert "Open doubts" not in notes("v0.1.2", "a" * 40, "0.1.1", ROWS, "r/h")      # a dry run asks nobody


def test_notes_take_the_soft_faults_from_a_stage_file():
    text = notes("v0.1.2", "a" * 40, "0.1.1", ROWS, "r/h", soft=[{"path": "content/M1", "msg": "over budget"}])
    assert "- content/M1: over budget" in text
    text = notes("v0.1.2", "a" * 40, "0.1.1", ROWS, "r/h",
                 soft=[{"code": "S002", "path": "content/M1/12-orbits", "msg": "chapter 12 has no notes.md"}])
    assert "Chapters in progress" in text and "Over the page budget" not in text


def test_a_patch_release_lets_a_chapter_in_progress_pass():
    assert release.is_patch("v0.1.3") and release.is_patch("0.2.1")
    assert not release.is_patch("v0.2.0") and not release.is_patch("v1.0.0")
    assert release.DRAFT == ("S002",) and "S002" not in release.SOFT


def test_open_doubts_reads_gh(monkeypatch):
    out = json.dumps([{"number": 9, "title": "b"}, {"number": 3, "title": "a"}])
    monkeypatch.setattr(release, "gh", lambda *a, **k: subprocess.CompletedProcess(a, 0, out, ""))
    assert [d["number"] for d in release.open_doubts("r/h")] == [3, 9]
    monkeypatch.setattr(release, "gh", lambda *a, **k: subprocess.CompletedProcess(a, 1, "", "no login"))
    assert release.open_doubts("r/h") is None


def test_remote_command_builds_a_clean_clone_at_the_commit():
    args = SimpleNamespace(volume="M1,E1", repo="tamnd/physics3-handbook", jobs=3)
    sha = "8857947" + "0" * 33
    cmd = remote_command("~/physics3/release", "~/physics3/release/env.sh", "https://github.com/x/h", sha, "v0.1.2",
                         args)
    assert cmd.startswith("if [ -f physics3/release/env.sh ]; then . physics3/release/env.sh; fi; ")
    assert f"checkout -q --force --detach {sha}" in cmd
    assert "clean -q -d -x --force -e .cache" in cmd           # only the cache of phb stays
    assert "--extra plots" in cmd                              # the figures need matplotlib
    assert "phb release v0.1.2 --root \"$HOME\"/physics3/release/handbook --stage build" in cmd
    assert "--volume M1,E1 --repo tamnd/physics3-handbook --jobs 3" in cmd
    assert "gh " not in cmd                                    # no GitHub login on the server


def test_target_commit_prefers_the_tag(monkeypatch):
    monkeypatch.setattr(release, "tag_commit", lambda tag, repo: "b" * 40)
    assert release.target_commit("v0.1.2", "r/h", "main") == "b" * 40
    monkeypatch.setattr(release, "tag_commit", lambda tag, repo: "")
    monkeypatch.setattr(release, "gh", lambda *a, **k: subprocess.CompletedProcess(a, 0, "c" * 40 + "\n", ""))
    assert release.target_commit("v0.1.2", "r/h", "main") == "c" * 40
    monkeypatch.setattr(release, "gh", lambda *a, **k: subprocess.CompletedProcess(a, 1, "", "Not Found"))
    with pytest.raises(SystemExit):
        release.target_commit("v0.1.2", "r/h", "nope")


def test_a_release_needs_its_changelog_section(tmp_path):
    """A real release (not a dry run) with no section for its version stops before the check and the build."""
    import os
    import shutil
    root = tmp_path / "h"
    shutil.copytree(os.path.join(os.path.dirname(__file__), "..", "testdata", "handbook"), root)
    (root / "CHANGELOG.md").write_text("## Unreleased\n", encoding="utf-8")
    for a in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
        subprocess.run(["git", "-C", str(root), *a], check=True)
    with pytest.raises(SystemExit, match="no section for v9.9.9"):
        main(["release", "v9.9.9", "--root", str(root), "--remote", ""])


def test_a_chapter_in_progress_stops_a_minor_release_only(monkeypatch, capsys):
    """S002 (a chapter with no problems yet) does not stop a patch release, which ships the draft of a volume in
    progress. A minor release closes a milestone and needs the whole anatomy of each chapter."""
    from phb import check
    from phb.diag import Diag
    diags = [Diag("content/M1/12-orbits/chapter.yaml", 1, 1, "S002", "fault", "chapter 12 has no notes.md"),
             Diag("content/M1/01-motion/index.md", 1, 1, "R001", "warning", "a word")]
    monkeypatch.setattr(check, "check", lambda book, only=None: diags)
    bad, nw, soft = release.faults(None, patch=True)
    assert bad == [] and nw == 1 and [d.code for d in soft] == ["S002"]
    assert "1 of the faults are chapters in progress (S002)" in capsys.readouterr().err
    bad, _, soft = release.faults(None)
    assert [d.code for d in bad] == ["S002"] and soft == []


def test_the_nice_level_of_the_work_on_the_server(monkeypatch):
    """--nice N sets the level of `nice` on HOST (default 10); a level that nice does not take stops before ssh."""
    args = SimpleNamespace(volume="all", repo="r", jobs=0)
    sha = "8857947" + "0" * 33
    assert "nice -n 10 uv run" in remote_command("~/r", "", "g", sha, "v0.1.2", args)
    args.nice = 0
    assert "nice -n 0 uv run" in remote_command("~/r", "", "g", sha, "v0.1.2", args)
    args.nice = 19
    assert "nice -n 19 uv run" in remote_command("~/r", "", "g", sha, "v0.1.2", args)
    monkeypatch.setattr(release, "target_commit", lambda *a: pytest.fail("no commit is looked up"))
    monkeypatch.setattr(release, "_ssh", lambda *a, **k: pytest.fail("no ssh"))
    for bad in (20, -21):
        with pytest.raises(SystemExit, match="nice level from -20 to 19"):
            release.remote_release(SimpleNamespace(nice=bad, remote="h", remote_dir="~/r", ref="main", repo="r"),
                                   "v0.1.2")
    import argparse
    ap = argparse.ArgumentParser()
    release.add_parser(ap.add_subparsers(dest="cmd"), argparse.ArgumentParser(add_help=False))
    assert ap.parse_args(["release", "v0.1.2"]).nice == 10
    assert ap.parse_args(["release", "v0.1.2", "--nice", "5"]).nice == 5
