"""Tests of pandoc on the parts of a volume: the parts join to the LaTeX of one run on the whole volume, and the
store of the parts runs pandoc only for a part that changed.

    uv run pytest tests/test_latex_parts.py
"""

from __future__ import annotations

import os
import shutil
import subprocess

import pytest

from phb import codestyle, latex
from phb.paths import asset

VOLUME = """# Preface {#sec:preface}

Words before the chapters, with $x_i$ and a list:

1. one
2. two

# Motion {#ch:motion num="1"}

::: {.theorem latex-env="phbtheorem"}
A box with a heading of level 1 inside it, which is no cut:

# Inside {#sec:inside}
:::

```python
# a comment that looks like a heading
x = 1
```

~~~
# again
~~~

## Speed {#sec:speed num="1.1"}

Text with a note.^[A note in the chapter.]

| a | b |
|---|---|
| 1 | 2 |

# Forces {#ch:forces num="2"}

Text of chapter 2, *in italic*, with `code` and a [link](#sec:speed).
"""


RUN = subprocess.run          # the tests below count the runs of subprocess.run in phb.latex


def whole(md: str) -> str:
    """The LaTeX of one run of pandoc on all of `md`, as phb 0.1.0 made it."""
    cmd = ["pandoc", *latex.PANDOC_LATEX, "--lua-filter", asset("filters", "phb.lua"),
           "--syntax-highlighting=" + codestyle.theme()]
    return RUN(cmd, input=md, capture_output=True, text=True, check=True).stdout


def test_the_parts_join_to_the_volume():
    parts = latex.chapter_parts(VOLUME)
    assert "".join(parts) == VOLUME
    assert [p.split("\n", 1)[0] for p in parts] == ["# Preface {#sec:preface}", '# Motion {#ch:motion num="1"}',
                                                    '# Forces {#ch:forces num="2"}']
    assert latex.chapter_parts("") == [] and latex.chapter_parts("text\n") == ["text\n"]


@pytest.mark.parametrize("extra", ["\n[home]: https://physics3.tamnd.com\n", "\nA note.[^n]\n\n[^n]: The note.\n",
                                   "\n(@) An example.\n", "\nSee [Forces].\n", "\nSee [forces][].\n",
                                   "\nSee [the next chapter][Forces].\n", "\nSee [FORCES]\n"])
def test_what_pandoc_reads_across_the_volume_keeps_it_whole(extra):
    assert latex.chapter_parts(VOLUME + extra) == [VOLUME + extra]


@pytest.mark.parametrize("extra", ["\nSee [Forces](#ch:forces).\n", "\nSee [Forces]{.smallcaps}.\n"])
def test_a_link_with_its_target_does_not_keep_the_volume_whole(extra):
    assert len(latex.chapter_parts(VOLUME + extra)) == 3


@pytest.mark.skipif(not shutil.which("pandoc"), reason="needs pandoc")
def test_the_latex_of_the_parts_is_the_latex_of_the_volume(monkeypatch):
    """The same bytes as one run on the whole volume, from the store too; the store runs pandoc for a changed part
    only."""
    runs: list[str] = []

    def count(cmd, **k):
        if "pandoc" in cmd and "input" in k:          # not pandoc --version
            runs.append(k.get("input", "").split("\n", 1)[0])
        return RUN(cmd, **k)

    monkeypatch.setattr(latex.subprocess, "run", count)
    want = whole(VOLUME)
    assert latex.pandoc_latex(VOLUME) == want
    assert sorted(runs) == sorted(p.split("\n", 1)[0] for p in latex.chapter_parts(VOLUME))
    runs.clear()
    assert latex.pandoc_latex(VOLUME) == want and runs == []                # all from the store
    changed = VOLUME.replace("Text of chapter 2", "The text of chapter 2")
    assert latex.pandoc_latex(changed) == whole(changed)
    assert runs == ['# Forces {#ch:forces num="2"}']
    assert latex.pandoc_latex("") == whole("")


@pytest.mark.skipif(not shutil.which("pandoc"), reason="needs pandoc")
def test_the_warnings_of_pandoc_come_from_the_store_too(monkeypatch):
    md = "# One {#a}\n\nText.\n\n# Two {#b}\n\n## Twice {#c}\n\n## Twice again {#c}\n"
    want = whole(md)
    first: list[str] = []
    assert latex.pandoc_latex(md, first) == want
    assert first and "Duplicate identifier" in first[0]
    again: list[str] = []
    monkeypatch.setattr(latex.subprocess, "run", lambda *a, **k: pytest.fail("pandoc ran"))
    assert latex.pandoc_latex(md, again) == want and again == first


def test_the_runs_at_once_follow_phb_pandoc_jobs(monkeypatch):
    monkeypatch.delenv("PHB_PANDOC_JOBS", raising=False)
    monkeypatch.delenv("PHB_JOBS", raising=False)
    assert latex.pandoc_jobs() == max(1, os.cpu_count() or 1)
    monkeypatch.setenv("PHB_JOBS", "3")
    assert latex.pandoc_jobs() == 3
    monkeypatch.setenv("PHB_PANDOC_JOBS", "2")
    assert latex.pandoc_jobs() == 2
