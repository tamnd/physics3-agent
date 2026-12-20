"""phb release: build the PDF and the EPUB of each volume with written chapters and publish them on GitHub.

    phb release v0.1.0 [--volume all] [--repo tamnd/physics3-handbook] [--dry-run]

The steps:

1. The handbook must be a clean checkout, and `phb check` must give no fault.
2. `phb build` writes each volume that has at least one chapter, with the version of the release in the title page.
3. Each file gets a stable name without the version, <code>-<slug>.pdf and <code>-<slug>.epub, so that a link to
   https://github.com/<repo>/releases/latest/download/S11-expressions-and-equations.pdf always gives the newest file.
4. The notes of the release list each volume: complete, or a draft with the chapters that are written, and its pages,
   figures and exercises.
5. Each translation whose state in i18n/languages.yaml is active or released adds the volumes that are whole in it:
   every file is translated, no draft follows an older English text, no file is stale, and `phb check --lang` gives
   no fault in the files of the volume. A draft that no reviewer has read yet is allowed; its copyright page says
   so. Those files are <code>-<slug>-<lang>.pdf and .epub, and the notes give the state of each language.
6. The notes also give the section of CHANGELOG.md for the version (`## [0.1.2] - 2026-12-18`, or `## v0.1.2`),
   the written chapters of each volume, and the open issues with the label `doubt`. A release with no section for
   its version in CHANGELOG.md stops; a dry run only warns.
7. `gh release create` makes the tag on the commit of HEAD and uploads the files. When the release exists already on
   the same commit, `gh release upload --clobber` replaces the files and `gh release edit` replaces the notes. A tag
   on another commit stops the release.

The checks of steps 1 and 5 (English on the whole handbook, and each active or released language on the volumes of
the release) run at the same time, each in its own process. Each result goes to the store of checks,
<check store>/release/, by the commit of the handbook, the version of phb (with a hash of its files), the language
and the volumes. A later release of the same commit with the same phb takes the result from the store and runs no
check again. `phb release vX --stage check` runs only these checks and stores them: scripts/prebuild.sh of the
handbook runs it after its builds, so that the release that follows checks nothing. A result is stored and read only
when the checkout is clean (`git status --porcelain` gives nothing); PHB_NO_CHECK_CACHE=1 checks again in any case.

With --remote HOST (or $PHB_RELEASE_REMOTE), steps 1 to 5 run on HOST over ssh, in a clean clone of the handbook at
the commit of the tag (or of --ref, default main, when the tag does not exist yet). rsync copies this phb to
<remote-dir>/agent; the clone is <remote-dir>/handbook, fetched with a forced checkout and `git clean`, so only the
cache that phb writes in .cache/ stays from one release to the next. The work on HOST runs with `nice -n 10`;
--nice N gives another level. This computer takes back the files, reads the doubts and uploads with gh. No secret
and no GitHub login goes to HOST.

`phb publish` (phb/publish.py) runs the same steps through faults(), build_files(), translations(), write_notes()
and publish().

The files stay in .cache/release/<version>/ in the handbook. Nothing here needs GitHub Actions.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys

DEFAULT_REPO = "tamnd/physics3-handbook"
HANDBOOK_GIT = "https://github.com/tamnd/physics3-handbook"
REMOTE_DIR = "~/physics3/release"
REMOTE_ENV = "~/physics3/release/env.sh"
STAGE = "release.json"        # what the build on a server gives back: the rows, the languages and the changes
NICE = 10                     # the nice level of the work on the server, so that the other work there goes first


def git(root: str, *args: str) -> str:
    r = subprocess.run(["git", "-C", root, *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"phb release: git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout.strip()


def stable_name(v, lang: str = "en") -> str:
    """The name of a volume's files without the version: S11-expressions-and-equations, and for another language
    than English the tag after it, S11-expressions-and-equations-vi (docs/languages.md of the handbook)."""
    return f"{v.code}-{v.slug}" + ("" if lang in ("", "en") else f"-{lang}")


def status(v) -> str:
    """complete, or a draft with the count of written chapters, as "draft, 6 of 11 chapters"."""
    if not v.planned:
        return "complete"
    return f"draft, {len(v.chapters)} of {len(v.chapters) + len(v.planned)} chapters"


RELEASED = ("active", "released")      # the states of a language whose whole volumes a release includes


def lang_state(t: dict) -> str:
    """The state of a volume in a language for the notes, from languages.counts and the faults of its check."""
    if t.get("faults"):
        return f"not included: {t['faults']} faults of phb check --lang"
    parts = [f"{t[k]} {k}" for k in ("missing", "stale") if t.get(k)]
    if t.get("behind"):
        parts.append(f"{t['behind']} behind the English text")
    if parts:
        return "not included: " + ", ".join(parts)
    return "draft, not reviewed" if t.get("draft") else "reviewed"


def lang_notes(version: str, langs: list[dict], repo: str) -> list[str]:
    """The section of the notes on the translations: for each language, the state of each volume and its files."""
    if not langs:
        return []
    lines = ["", "## Languages", ""]
    for g in langs:
        if g["state"] not in RELEASED:
            lines.append(f"{g['name']} ({g['tag']}): {g['state']}, not in this release.")
            lines.append("")
            continue
        lines += [f"{g['name']} ({g['tag']}): {g['state']}.", "",
                  "| Volume | State | Translated files | Files |", "| --- | --- | --- | --- |"]
        for r in g["rows"]:
            t = r["translation"]
            done = t.get("current", 0) + t.get("draft", 0) + t.get("stale", 0)
            files = " ".join(f"[{ext.upper()}](https://github.com/{repo}/releases/download/{version}/{r['name']}.{ext})"
                             for ext in ("pdf", "epub") if r.get(ext))
            lines.append(f"| {r['code']} {r['title']} | {lang_state(t)} | {done} of {t.get('total', 0)} | {files} |")
        lines.append("")
    lines.append("A volume is in a language when all its files are translated from the English text of this release. "
                 "A draft translation is one that no reviewer has read yet.")
    return lines


def changelog(root: str, version: str) -> str:
    """The body of the section of CHANGELOG.md for `version` (0.1.2 or v0.1.2), without its heading, or "" when the
    file has no such section. The heading may be `## [0.1.2] - 2026-12-18`, `## v0.1.2` or `## 0.1.2 (2026-12-18)`.
    A heading `### Added` in the section becomes a line in bold, so that the notes keep one level of headings."""
    path = os.path.join(root, "CHANGELOG.md")
    if not os.path.exists(path):
        return ""
    v = re.escape(version.removeprefix("v"))
    head = re.compile(rf"^## \[?v?{v}\]?(?![\w.])")
    out, inside = [], False
    for line in open(path, encoding="utf-8").read().splitlines():
        if line.startswith("## "):
            if inside:
                break
            inside = bool(head.match(line))
            continue
        if inside:
            out.append(f"**{line[4:].strip()}**" if line.startswith("### ") else line)
    return "\n".join(out).strip()


def chapter_list(v) -> str:
    """The written chapters of a volume on one line: 1 Describing motion, 2 Motion in space, ..."""
    return ", ".join(f"{c.num} {c.title}" if hasattr(c, "title") else str(c) for c in v.chapters)


def open_doubts(repo: str) -> list[dict] | None:
    """The open issues of `repo` with the label `doubt`, as {number, title}; None when gh cannot read them."""
    r = gh("issue", "list", "-R", repo, "--label", "doubt", "--state", "open", "--limit", "200",
           "--json", "number,title", check=False)
    if r.returncode != 0:
        return None
    try:
        return sorted(json.loads(r.stdout or "[]"), key=lambda d: d["number"])
    except (ValueError, KeyError):
        return None


def doubt_notes(doubts: list[dict] | None, repo: str) -> list[str]:
    lines = ["", "## Open doubts", ""]
    if doubts is None:
        return lines + ["phb could not read the issues with the label `doubt`."]
    if not doubts:
        return lines + ["No issue with the label `doubt` is open."]
    return lines + [f"- [#{d['number']}](https://github.com/{repo}/issues/{d['number']}) {d['title']}" for d in doubts]


def notes(version: str, commit: str, agent: str, rows: list[dict], repo: str, langs: list[dict] | None = None,
          soft: list | None = None, changes: str = "", doubts: list[dict] | None | bool = False) -> str:
    """The text of the release. `doubts` False leaves out the section of the doubts (a dry run that does not ask
    GitHub); None says that gh could not read them."""
    lines = [f"Physics 3.0, {version}. The PDF and the EPUB of each volume that has written chapters.", ""]
    if changes:
        lines += ["## Changes", "", changes, "", "## Volumes", ""]
    lines += ["| Volume | State | Pages | Figures | Exercises | Files |", "| --- | --- | --- | --- | --- | --- |"]
    for r in rows:
        files = " ".join(f"[{ext.upper()}](https://github.com/{repo}/releases/download/{version}/{r['name']}.{ext})"
                         for ext in ("pdf", "epub") if r.get(ext))
        lines.append(f"| {r['code']} {r['title']} | {r['state']} | {r.get('pages', '')} | {r.get('figures', '')} | "
                     f"{r.get('exercises', '')} | {files} |")
    lines += ["", "A draft volume has only the chapters that are written; the rest come in later releases. The link "
              f"https://github.com/{repo}/releases/latest/download/<file> always gives the newest file."]
    written = [r for r in rows if r.get("chapters")]
    if written:
        lines += ["", "## Chapters", ""] + [f"- {r['code']}: {r['chapters']}." for r in written]
    lines += lang_notes(version, langs or [], repo)
    lines += soft_notes(soft or [])
    if doubts is not False:
        lines += doubt_notes(doubts, repo)
    lines += ["", f"Built from {commit[:12]} with phb {agent}."]
    return "\n".join(lines) + "\n"


def gh(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    r = subprocess.run(["gh", *args], capture_output=True, text=True)
    if check and r.returncode != 0:
        raise SystemExit(f"phb release: gh {' '.join(args[:3])}: {r.stderr.strip()}")
    return r


# The faults of `phb check` that stop a pull request but not a release: the page budgets (B001 of a chapter, B002 of
# a volume). A chapter over its budget is a matter of length, and the books are still right, so a release ships
# them and its notes list them. Every other fault (references, labels, figures, builds, translations) stops it.
SOFT = ("B001", "B002")
# The faults that stop a minor release but not a patch release: S002, a chapter that has no notes, summary or
# problems yet. A volume is written a chapter part at a time, and a patch release ships the draft of the volume in
# progress (docs/releasing.md of the handbook); its notes list each chapter that is not whole.
DRAFT = ("S002",)


def is_patch(tag: str) -> bool:
    """A patch release vX.Y.Z has Z > 0; a minor release vX.Y.0 closes a milestone."""
    from .gitsync import parse
    p = parse(tag if tag.startswith("v") else "v" + tag)
    return bool(p and p[2] > 0)


def faults(book, patch: bool = False, diags=None) -> tuple[list, int, list]:
    """Run `phb check` on the whole handbook (or take `diags`, its result from release_checks). Print each fault, and
    return the faults that stop a release, the count of warnings, and the faults of SOFT (the page budgets), and in a
    patch release of DRAFT, which do not stop it."""
    from .check import check, counts
    if diags is None:
        diags = check(book, None)
    codes = SOFT + (DRAFT if patch else ())
    bad = [d for d in diags if d.level == "fault" and d.code not in codes]
    soft = [d for d in diags if d.level == "fault" and d.code in codes]
    for d in bad + soft:
        print(d, file=sys.stderr)
    nf, nw = counts(diags)
    budgets = sum(1 for d in soft if d.code in SOFT)
    drafts = len(soft) - budgets
    print(f"phb check: {nf} faults, {nw} warnings"
          + (f"; {budgets} of the faults are page budgets, which do not stop a release" if budgets else "")
          + (f"; {drafts} of the faults are chapters in progress (S002), which do not stop a patch release"
             if drafts else ""), file=sys.stderr)
    return bad, nw, soft


def _soft(d) -> tuple[str, str, str]:
    """The code, the path and the message of a soft fault: a Diag, or a dict from the stage file of a server."""
    if isinstance(d, dict):
        return d.get("code", "B001"), d["path"], d["msg"]
    return d.code, d.path, d.msg


def soft_notes(soft: list) -> list[str]:
    """The lines of the notes for the faults of SOFT and DRAFT: each chapter or volume over its page budget, and each
    chapter in progress."""
    rows = [_soft(d) for d in soft]
    out = []
    budgets = [f"- {p}: {m}" for c, p, m in rows if c in SOFT]
    drafts = [f"- {p}: {m}" for c, p, m in rows if c not in SOFT]
    if budgets:
        out += ["", "Over the page budget (`phb check` B001 and B002; a release still ships these volumes):", ""]
        out += budgets
    if drafts:
        out += ["", "Chapters in progress (`phb check` S002; a patch release ships the parts that are written):", ""]
        out += drafts
    return out


def check_plan(root: str, vols: list) -> list[tuple[str, list[str] | None]]:
    """The checks of a release: English on the whole handbook (no list of volumes), and each active or released
    language on the volumes of the release, as translations() checks them."""
    from . import languages
    codes = [v.code for v in vols]
    return [("en", None)] + [(lang.tag, codes) for lang in languages.load(root)
                             if lang.state != "source" and lang.state in RELEASED]


def stored_check_path(commit: str, lang: str, codes: list[str] | None) -> str:
    """The file of a stored release check: <check store>/release/<commit>/<phb version>-<hash of phb>-<language>-<hash
    of the volumes>.json. The hash of phb (check_builder_hash: its files and pandoc) keeps a changed phb with the same
    version from taking an old result."""
    from . import __version__
    from .check import check_builder_hash, check_store
    vols = hashlib.sha256(",".join(codes or ["*"]).encode()).hexdigest()[:8]
    name = f"{__version__}-{check_builder_hash()[:12]}-{lang}-{vols}.json"
    return os.path.join(check_store(), "release", commit, name)


def _diags_json(diags) -> dict:
    return {"diags": [d.json() for d in diags],
            "allowed": [{"path": a.path, "line": a.line, "codes": list(a.codes), "reason": a.reason, "used": a.used}
                        for a in getattr(diags, "allowed", [])]}


def _diags_from(data: dict):
    from .check import Allowance
    from .diag import Diag, Diags
    out = Diags(Diag(**d) for d in data["diags"])
    out.allowed = [Allowance(a["path"], a["line"], tuple(a["codes"]), a["reason"], a["used"])
                   for a in data["allowed"]]
    return out


def _check_job(root: str, lang: str, codes: list[str] | None) -> dict:
    """One check of a release, in a process of its own: the diagnostics as JSON, and the process that ran it."""
    from .book import Book
    from .check import check
    return {**_diags_json(check(Book(root, lang), codes)), "pid": os.getpid()}


def release_checks(root: str, commit: str, plan: list[tuple[str, list[str] | None]], store: bool = True) -> dict:
    """The diagnostics of each check of `plan` by language. A check whose result is in the store (stored_check_path)
    is taken from it. The others run at the same time, each in a process of its own (or here, when one is left or
    no process can start), and go to the store. With store False (a checkout that is not clean, or
    PHB_NO_CHECK_CACHE=1) the store is neither read nor written."""
    import multiprocessing
    from concurrent.futures import ProcessPoolExecutor
    out, todo = {}, []
    for lang, codes in plan:
        f = stored_check_path(commit, lang, codes) if store else ""
        try:
            with open(f, encoding="utf-8") as fh:
                data = json.load(fh)
            if data.get("commit") != commit or data.get("lang") != lang or data.get("codes") != codes:
                raise ValueError(f)
            out[lang] = _diags_from(data)
            print(f"phb release: check --lang {lang}: the stored result of {commit[:12]}", file=sys.stderr)
        except (OSError, ValueError, KeyError, TypeError):
            todo.append((lang, codes))
    if not todo:
        return out
    print(f"phb release: check --lang {', '.join(lang for lang, _ in todo)}"
          + (" at the same time" if len(todo) > 1 else ""), file=sys.stderr)
    results: dict[str, dict] = {}
    if len(todo) > 1:
        try:
            ctx = multiprocessing.get_context("spawn")      # no fork of a parent that may hold threads or locks
            with ProcessPoolExecutor(len(todo), mp_context=ctx) as ex:
                futures = {lang: ex.submit(_check_job, root, lang, codes) for lang, codes in todo}
                for lang, fut in futures.items():
                    try:
                        results[lang] = fut.result()
                    except Exception:       # noqa: BLE001 - the check runs again here, below, where its error shows
                        pass
        except (OSError, RuntimeError):     # no processes on this computer: the checks run here
            pass
    for lang, codes in todo:
        data = results.get(lang) or _check_job(root, lang, codes)
        pid = data.pop("pid", 0)
        out[lang] = _diags_from(data)
        out[lang].pid = pid             # the process that ran the check
        if not store:
            continue
        f = stored_check_path(commit, lang, codes)
        try:
            os.makedirs(os.path.dirname(f), exist_ok=True)
            tmp = f"{f}.{os.getpid()}.tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump({"commit": commit, "lang": lang, "codes": codes, **data}, fh)
            os.replace(tmp, f)
        except OSError:
            pass
    return out


def build_files(book, vols, version: str, out: str, date: str = "", jobs: int = 0) -> tuple[list[dict], list]:
    """Build the English PDF and EPUB of the volumes into `out` with `phb build` (and its cache), and copy each file
    to its stable name in `out`. Return a row for the notes for each volume, and the files. A failed build stops
    with SystemExit. translations() builds the other languages."""
    from .__main__ import main
    os.makedirs(out, exist_ok=True)
    cmd = ["build", "--root", book.root, "--volume", ",".join(v.code for v in vols), "--version", version,
           "--out", out, *(["--date", date] if date else []), *(["--jobs", str(jobs)] if jobs else [])]
    rc = main(cmd)
    rp = os.path.join(out, "report.json")
    report = json.load(open(rp)) if os.path.exists(rp) else {}
    if rc != 0:
        raise SystemExit("phb release: a build failed; see the lines above")
    rows, files = [], []
    for v in vols:
        info = report.get(v.code, {})
        if not info:
            continue
        if not info.get("pages") and info.get("pdf") and os.path.exists(info["pdf"]):
            from .latex import pdf_pages
            info["pages"] = pdf_pages(info["pdf"]) or ""
        row = {"code": v.code, "title": v.title, "name": stable_name(v), "state": status(v),
               "chapters": chapter_list(v), "pages": info.get("pages", ""), "figures": info.get("figures", ""),
               "exercises": info.get("exercises", ""), "cached": bool(info.get("cached"))}
        for ext in ("pdf", "epub"):
            src = info.get(ext)
            if src and os.path.exists(src):
                dst = os.path.join(out, f"{row['name']}.{ext}")
                if os.path.abspath(src) != os.path.abspath(dst):
                    shutil.copy(src, dst)
                files.append(dst)
                row[ext] = dst
        rows.append(row)
    return rows, files


def write_notes(tag: str, commit: str, rows: list[dict], repo: str, out: str, langs: list[dict] | None = None,
                soft: list | None = None, changes: str = "", doubts: list[dict] | None | bool = False,
                agent: str = "") -> str:
    from . import __version__
    nf = os.path.join(out, "NOTES.md")
    open(nf, "w", encoding="utf-8").write(notes(tag, commit, agent or __version__, rows, repo, langs, soft, changes,
                                                doubts))
    return nf


def tag_commit(tag: str, repo: str) -> str:
    """The commit of a tag on GitHub, or "" when the tag does not exist."""
    r = gh("api", f"repos/{repo}/commits/{tag}", "--jq", ".sha", check=False)
    return r.stdout.strip() if r.returncode == 0 else ""


def publish(tag: str, commit: str, files: list[str], notes_file: str, repo: str) -> str:
    """Create the release `tag` on `commit` with the files, or update the files and the notes of a release that is
    on the same commit. A tag on another commit stops with SystemExit: a release always matches its commit."""
    title = f"Physics 3.0 {tag}"
    have = tag_commit(tag, repo)
    if have and have != commit:
        raise SystemExit(f"phb release: the tag {tag} of {repo} is on {have[:12]}, not on {commit[:12]}; "
                         "pick another version")
    if gh("release", "view", tag, "-R", repo, check=False).returncode == 0:
        gh("release", "upload", tag, "-R", repo, "--clobber", *files)
        gh("release", "edit", tag, "-R", repo, "--title", title, "--notes-file", notes_file)
        print(f"phb release {tag}: updated the files and the notes", file=sys.stderr)
    else:
        gh("release", "create", tag, "-R", repo, "--target", commit, "--title", title, "--notes-file", notes_file,
           *files)
        print(f"phb release {tag}: created", file=sys.stderr)
    url = f"https://github.com/{repo}/releases/tag/{tag}"
    print(url, file=sys.stderr)
    return url


def cmd_release(args) -> int:
    tag = args.tag if args.tag.startswith("v") else "v" + args.tag
    if getattr(args, "remote", ""):
        return remote_release(args, tag)
    from .__main__ import load, pick
    version = tag[1:]
    book = load(args)
    root = book.root
    stage = getattr(args, "stage", "") == "build"
    only_check = getattr(args, "stage", "") == "check"
    if git(root, "status", "--porcelain", "--untracked-files=no") and not (args.dry_run or only_check):
        raise SystemExit("phb release: the handbook has changes that are not committed")
    commit = git(root, "rev-parse", "HEAD")
    changes = "" if only_check else changelog(root, tag)
    if not changes and not only_check:
        msg = f"CHANGELOG.md has no section for {tag}: add `## [{version}] - <date>` with the changes"
        if not (args.dry_run or stage):
            raise SystemExit("phb release: " + msg)
        print("phb release: warning: " + msg, file=sys.stderr)

    vols = [v for v in pick(book, args.volume) if v.chapters]
    if not vols:
        raise SystemExit("phb release: no volume has a written chapter")
    print(f"phb release {tag}: check", file=sys.stderr)
    clean = not git(root, "status", "--porcelain")
    keep = clean and os.environ.get("PHB_NO_CHECK_CACHE", "") in ("", "0")
    if not keep:
        print("phb release: the checkout is not clean or PHB_NO_CHECK_CACHE is set, so the checks are not stored",
              file=sys.stderr)
    checked = release_checks(root, commit, check_plan(root, vols), store=keep)
    bad, _, soft = faults(book, patch=is_patch(tag), diags=checked["en"])
    if only_check:
        print(f"phb release {tag}: the checks of {commit[:12]} are "
              + ("stored" if keep else "done, not stored"), file=sys.stderr)
        return 1 if bad else 0
    if bad:
        raise SystemExit("phb release: phb check gives faults; fix them first")

    out = os.path.join(root, ".cache", "release", version)
    shutil.rmtree(out, ignore_errors=True)
    print(f"phb release {tag}: build {', '.join(v.code for v in vols)}", file=sys.stderr)
    rows, files = build_files(book, vols, version, out, jobs=args.jobs)
    langs = translations(root, vols, out, version, files, jobs=args.jobs, checked=checked)
    if stage:
        from . import __version__
        soft_rows = [{"code": d.code, "path": d.path, "msg": d.msg} for d in soft]
        data = {"tag": tag, "commit": commit, "agent": __version__, "rows": rows, "langs": langs, "soft": soft_rows,
                "changes": changes, "files": [os.path.basename(f) for f in files], "out": out}
        json.dump(data, open(os.path.join(out, STAGE), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
        print(f"phb release {tag}: staged in {out}", file=sys.stderr)
        return 0
    doubts = False if args.dry_run else open_doubts(args.repo)
    nf = write_notes(tag, commit, rows, args.repo, out, langs, soft, changes, doubts)
    print(open(nf, encoding="utf-8").read())
    if args.dry_run:
        print(f"phb release {tag}: dry run, files in {out}", file=sys.stderr)
        return 0
    publish(tag, commit, files, nf, args.repo)
    return 0


def target_commit(tag: str, repo: str, ref: str) -> str:
    """The commit to release: the commit of the tag when it exists on GitHub, else the commit of `ref`."""
    have = tag_commit(tag, repo)
    if have:
        return have
    r = gh("api", f"repos/{repo}/commits/{ref}", "--jq", ".sha", check=False)
    sha = r.stdout.strip()
    if r.returncode != 0 or not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise SystemExit(f"phb release: {repo} has no commit {ref}: {r.stderr.strip()}")
    return sha


def remote_command(rdir: str, renv: str, git_url: str, commit: str, tag: str, args) -> str:
    """The shell command that the server runs: fetch the clean clone at `commit`, make the environment of phb with
    the figure library, and stage the release with `phb release --stage build`."""
    from .publish import home_relative
    q = shlex.quote
    rdir = home_relative(rdir)
    home = "" if rdir.startswith("/") else '"$HOME"/'
    base = f"{home}{q(rdir)}"
    env = f"if [ -f {q(home_relative(renv))} ]; then . {q(home_relative(renv))}; fi; " if renv else ""
    hb = f"{base}/handbook"
    fetch = (f"if [ ! -d {hb}/.git ]; then git clone -q {q(git_url)} {hb}; fi && "
             f"git -C {hb} remote set-url origin {q(git_url)} && "
             f"git -C {hb} fetch -q --tags --force origin && "
             f"git -C {hb} checkout -q --force --detach {q(commit)} && "
             f"git -C {hb} clean -q -d -x --force -e .cache && "
             f"test \"$(git -C {hb} rev-parse HEAD)\" = {q(commit)}")
    opts = ["--volume", args.volume, "--repo", args.repo, *(["--jobs", str(args.jobs)] if args.jobs else [])]
    run = (f"cd {base}/agent && uv sync --quiet --locked --extra plots && "
           f"nice -n {int(getattr(args, 'nice', NICE))} uv run --quiet --locked --extra plots phb release {q(tag)} "
           f"--root {hb} --stage build "
           + " ".join(q(a) for a in opts))
    return f"{env}export XDG_CACHE_HOME={base}/cache; {fetch} && {run}"


def remote_release(args, tag: str) -> int:
    """--remote HOST: check and build on HOST from a clean clone at the commit of the release; take back the files;
    write the notes with the doubts and upload them from this computer, where gh is logged in."""
    from .publish import agent_root, home_relative
    version = tag[1:]
    if not -20 <= getattr(args, "nice", NICE) <= 19:
        raise SystemExit(f"phb release: --nice {args.nice}: give a nice level from -20 to 19")
    missing = [t for t in ("ssh", "rsync", "gh") if not shutil.which(t)]
    if missing:
        raise SystemExit(f"phb release: these tools are not on PATH: {', '.join(missing)}")
    commit = target_commit(tag, args.repo, args.ref)
    host, rdir = args.remote, home_relative(args.remote_dir)
    src = agent_root()
    if not os.path.isfile(os.path.join(src, "pyproject.toml")):
        raise SystemExit(f"phb release: {src} is not a copy of physics3-agent, so it cannot go to {host}")
    print(f"phb release {tag}: build {commit[:12]} of {args.repo} on {host}", file=sys.stderr)
    if _ssh(host, f"mkdir -p {shlex.quote(rdir)}/agent").returncode != 0:
        raise SystemExit(f"phb release: ssh {host} fails")
    _rsync("--delete", "--exclude=.venv", "--exclude=.git", "--exclude=__pycache__", "--exclude=build",
           "--exclude=.cache", "--exclude=tests", "--exclude=testdata", f"{src}/", f"{host}:{rdir}/agent/")
    rc = _ssh(host, remote_command(args.remote_dir, args.remote_env, args.handbook_git, commit, tag, args)).returncode
    if rc != 0:
        raise SystemExit(f"phb release: the build on {host} stopped with exit {rc} (its lines are above)")
    stage_dir = f"{rdir}/handbook/.cache/release/{version}"
    r = _ssh(host, f"cat {shlex.quote(stage_dir)}/{STAGE}", capture=True)
    try:
        st = json.loads(r.stdout)
    except ValueError:
        raise SystemExit(f"phb release: no {STAGE} on {host} after the build") from None
    if st["commit"] != commit:
        raise SystemExit(f"phb release: {host} built {st['commit'][:12]}, not {commit[:12]}")
    out = os.path.join(args.out or os.path.join(os.path.expanduser("~"), ".cache", "phb", "release"), version)
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    _rsync(*[f"{host}:{stage_dir}/{f}" for f in st["files"]], out + "/")
    files = [os.path.join(out, f) for f in st["files"]]
    if not st["changes"] and not args.dry_run:
        raise SystemExit(f"phb release: CHANGELOG.md of {commit[:12]} has no section for {tag}")
    doubts = False if args.dry_run else open_doubts(args.repo)
    nf = write_notes(tag, commit, st["rows"], args.repo, out, st["langs"], st["soft"], st["changes"], doubts,
                     agent=st["agent"])
    print(open(nf, encoding="utf-8").read())
    for f in files:
        print(f"{os.path.basename(f)}\t{os.path.getsize(f)} bytes", file=sys.stderr)
    if args.dry_run:
        print(f"phb release {tag}: dry run, files in {out}", file=sys.stderr)
        return 0
    publish(tag, commit, files, nf, args.repo)
    return 0


def _ssh(host: str, command: str, capture: bool = False) -> subprocess.CompletedProcess:
    from .publish import ssh
    return ssh(host, command, capture)


def _rsync(*argv: str) -> None:
    r = subprocess.run(["rsync", "-a", *argv])
    if r.returncode != 0:
        raise SystemExit(f"phb release: rsync {' '.join(argv[-2:])} fails with exit {r.returncode}")


def translations(root: str, vols: list, out: str, version: str, files: list[str],
                 only: set[str] | None = None, jobs: int = 0, checked: dict | None = None) -> list[dict]:
    """Build the volumes that are whole in each active or released language, copy their files to stable names in
    `out` and add them to `files`. The result has one entry per language other than English, for the notes. With
    `only`, a set of tags in lower case, the other languages are left out. `checked` has the result of the check of
    a language by its tag, from release_checks; a language that is not in it is checked here."""
    from . import languages
    from .__main__ import main
    from .book import Book
    from .check import check
    from .diag import FAULT

    out_langs = []
    for lang in languages.load(root):
        if lang.state == "source" or (only is not None and lang.tag.lower() not in only):
            continue
        g = {"tag": lang.tag, "name": lang.name, "state": lang.state, "rows": []}
        out_langs.append(g)
        if lang.state not in RELEASED:
            continue
        book = Book(root, lang.tag)
        if checked is not None and lang.tag in checked:
            diags = checked[lang.tag]
        else:
            print(f"phb release: check --lang {lang.tag}", file=sys.stderr)
            diags = check(book, [v.code for v in vols])
        dirs = tuple(f"i18n/{lang.folder}/{v.dirname}/" for v in book.volumes)
        strings_bad = any(d.level == FAULT and not d.path.startswith(dirs) for d in diags)   # I003 and the like
        ok = []
        for v in vols:
            states = [languages.state(root, lang, rel) for rel in languages.sources(v)]
            t = languages.counts(states)
            prefix = f"i18n/{lang.folder}/{v.dirname}/"
            t["faults"] = sum(1 for d in diags if d.level == FAULT and (d.path.startswith(prefix) or strings_bad))
            g["rows"].append({"code": v.code, "title": book.volume(v.code).title, "translation": t,
                              "name": stable_name(v, lang.tag.lower())})
            if languages.whole(states) and not t["faults"]:
                ok.append(v.code)
        if not ok:
            continue
        d = os.path.join(out, lang.tag.lower())
        print(f"phb release: build {', '.join(ok)} in {lang.tag}", file=sys.stderr)
        rc = main(["build", "--root", root, "--volume", ",".join(ok), "--version", version, "--out", d,
                   "--lang", lang.tag, *(["--jobs", str(jobs)] if jobs else [])])
        if rc != 0:
            raise SystemExit(f"phb release: a build in {lang.tag} failed; see the lines above")
        report = json.load(open(os.path.join(d, "report.json")))
        for row in g["rows"]:
            info = report.get(row["code"], {})
            if info:
                row["cached"] = bool(info.get("cached"))
            for ext in ("pdf", "epub"):
                src = info.get(ext)
                if src and os.path.exists(src):
                    dst = os.path.join(out, f"{row['name']}.{ext}")
                    shutil.copy(src, dst)
                    files.append(dst)
                    row[ext] = dst
    return out_langs


def add_parser(sub, common) -> None:
    r = sub.add_parser("release", parents=[common], help="build the volumes and publish them as a GitHub release")
    r.add_argument("tag", help="the version, as v0.1.0")
    r.add_argument("--volume", default="all", help="the volumes to publish (default all with written chapters)")
    r.add_argument("--repo", default=DEFAULT_REPO, help=f"the GitHub repository (default {DEFAULT_REPO})")
    r.add_argument("--dry-run", action="store_true", help="build and write the notes, but publish nothing")
    r.add_argument("--jobs", type=int, default=0, help="the books built at once (default $PHB_JOBS, else the cores "
                   "less two)")
    r.add_argument("--remote", default=os.environ.get("PHB_RELEASE_REMOTE", ""), metavar="HOST",
                   help="check and build on HOST over ssh from a clean clone, then upload here "
                   "(default $PHB_RELEASE_REMOTE)")
    r.add_argument("--remote-dir", default=REMOTE_DIR, metavar="DIR",
                   help=f"the folder of the release on HOST (default {REMOTE_DIR})")
    r.add_argument("--remote-env", default=REMOTE_ENV, metavar="FILE",
                   help=f"a shell file that HOST sources first, for PATH and the caches (default {REMOTE_ENV})")
    r.add_argument("--ref", default="main", help="with --remote: the branch or commit to release when the tag does "
                   "not exist yet (default main)")
    r.add_argument("--handbook-git", default=HANDBOOK_GIT, help=argparse.SUPPRESS)
    r.add_argument("--out", default="", help="with --remote: the folder for the files here "
                   "(default ~/.cache/phb/release)")
    r.add_argument("--nice", type=int, default=NICE, metavar="N",
                   help=f"with --remote: the nice level of the check and the build on HOST (default {NICE})")
    r.add_argument("--stage", default="", choices=["", "build", "check"],
                   help="check: run and store the checks of the release, and build and publish nothing (for "
                   "scripts/prebuild.sh); build: the stage of --remote on HOST")
