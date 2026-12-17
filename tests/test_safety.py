"""Tests of the safety check of the labs (phb/safety.py, H001 to H003), in English and in Vietnamese.

    uv run pytest tests/test_safety.py
"""

from __future__ import annotations

import textwrap

import pytest
from conftest import BASE
from test_blocks import FALL, FALL_TEXT, PHYS, VI_FALL, vietnamese

from phb import safety
from phb.book import Book
from phb.check import check

LAB = 27        # the line of the lab in FALL
SAFETY = 30     # the line of its safety block
GOOD = "{kind=home kit=phone adult=true}"


def lab(body: str = "Film a ball on a ramp with the phone.", attrs: str = GOOD,
        warning: str | None = "Keep the ramp low.") -> str:
    """FALL with this lab: its text, its attributes and the text of its safety block (None: no safety block)."""
    text = FALL_TEXT.replace("Film a ball on a ramp with the phone.", body).replace(GOOD, attrs)
    if warning is None:
        return text.replace("    ::: safety\n    Keep the ramp low.\n    :::\n", "")
    return text.replace("Keep the ramp low.", warning)


def h(root: str, lang: str = "en") -> list[tuple[str, str, int, str]]:
    """The H diagnostics as (code, path, line, message)."""
    book = Book(root, lang) if lang != "en" else Book(root)
    return sorted((d.code, d.path, d.line, d.msg) for d in check(book) if d.code.startswith("H"))


def test_a_lab_with_its_safety_block_and_an_adult_is_clean(handbook):
    assert h(handbook(PHYS)) == []


def test_h001_a_home_lab_needs_a_safety_block(handbook):
    assert h(handbook({**PHYS, FALL: lab(warning=None)})) == [
        ("H001", FALL, LAB, "the lab lab:ramp is a home lab with no safety block")]


@pytest.mark.parametrize("kind", ["activity", "data", "reproduction"])
def test_h001_the_other_labs_need_none(handbook, kind):
    assert h(handbook({**PHYS, FALL: lab(attrs=f"{{kind={kind} adult=true}}", warning=None)})) == []


@pytest.mark.parametrize("kind", ["home", "activity"])
def test_h001_an_empty_safety_block(handbook, kind):
    root = handbook({**PHYS, FALL: lab(attrs=f"{{kind={kind} adult=true}}", warning="$x$ [@euclid300]")})
    assert h(root) == [("H001", FALL, SAFETY, "the safety block of the lab lab:ramp is empty")]


@pytest.mark.parametrize("body, why", [
    ("Roll a marble down the ramp.", "'marble' (small parts)"),
    ("Cut the card with scissors.", "'scissors' (sharp tool)"),
    ("Warm the ramp with hot water.", "'hot water' (heat)"),
    ("Light a candle beside the ramp.", "'candle' (heat)"),
    ("Put a battery near a bowl of water.", "'water' and 'battery' (water and electricity)"),
    ("Put an LED in the water.", "'water' and 'LED' (water and electricity)"),
])
def test_h002_with_an_adult(handbook, body, why):
    root = handbook({**PHYS, FALL: lab(body, "{kind=home kit=phone}")})
    assert h(root) == [("H002", FALL, LAB, f"the lab lab:ramp in an elementary volume names {why}, so the reader "
                                            "does it with an adult")]
    root = handbook({**PHYS, FALL: lab(body, "{kind=home kit=phone adult=true}")})
    assert h(root) == []


def test_h002_a_word_in_the_safety_block(handbook):
    root = handbook({**PHYS, FALL: lab(attrs="{kind=home}", warning="Do not use a knife.")})
    assert [x[:3] for x in h(root)] == [("H002", FALL, LAB)]


def test_h002_words_that_are_not_a_hazard(handbook):
    """A whole word only, LED only in capitals, and no word in the mathematics or in a reference."""
    for body in ("The water led the ball down.", "The marbled card is wet.", "Water: $marble$ [@euclid300]."):
        assert h(handbook({**PHYS, FALL: lab(body, "{kind=home}")})) == [], body


@pytest.mark.parametrize("level, kind, n", [
    ("middle", "home", 1), ("high", "home", 0), ("research", "home", 0), ("elementary", "data", 0),
    ("elementary", "reproduction", 0), ("elementary", "activity", 1)])
def test_h002_only_in_young_volumes_and_hands_on_labs(handbook, level, kind, n):
    vol = BASE["content/Y1-counting/volume.yaml"].replace("level: elementary", f"level: {level}")
    root = handbook({**PHYS, "content/Y1-counting/volume.yaml": vol,
                     FALL: lab("Roll a marble down the ramp.", f"{{kind={kind} kit=phone}}")})
    assert [x[0] for x in h(root)] == ["H002"] * n


@pytest.mark.parametrize("body, word, thing", [
    ("Plug the lamp into the wall socket.", "wall socket", "mains electricity"),
    ("Clean the ramp with caustic soda.", "caustic soda", "a strong acid or base"),
    ("Heat the ball with a blowtorch.", "blowtorch", "a flame beyond a candle"),
    ("Time the steam of a pressure cooker.", "pressure cooker", "a pressure vessel"),
    ("Use the americium of a detector.", "americium", "a radioactive source"),
    ("Then look at the Sun.", "look at the Sun", "the Sun through optics or with the eye"),
])
def test_h003_what_a_lab_never_uses(handbook, body, word, thing):
    root = handbook({**PHYS, FALL: lab(body)})
    assert h(root) == [("H003", FALL, LAB, f"the lab lab:ramp uses '{word}': a lab never uses {thing}")]


def test_h003_a_warning_in_the_safety_block_and_a_data_lab(handbook):
    assert h(handbook({**PHYS, FALL: lab(warning="Never use the wall socket.")})) == []
    root = handbook({**PHYS, FALL: lab("Read the log of the wall socket.", "{kind=data data=grid}", warning=None)})
    assert h(root) == []


def test_the_words_of_the_handbook(handbook):
    root = handbook({**PHYS, FALL: lab("Spin a yo-yo on the ramp."),
                     "safety/en.yaml": "never:\n  a toy that flies: [yo-yo]\n"})
    assert h(root) == [("H003", FALL, LAB, "the lab lab:ramp uses 'yo-yo': a lab never uses a toy that flies")]


def test_the_words_of_phb_in_each_language():
    for lang in ("en", "vi"):
        w = safety.words(lang, "/nonexistent")
        assert set(w.adult) == {"heat", "sharp tool", "small parts"}
        assert w.water and w.electricity
        assert set(w.never) == set(safety.words("en", "/nonexistent").never)


def test_a_translation_takes_its_own_words(handbook):
    """phb check --lang vi checks the Vietnamese labs with the Vietnamese words."""
    body = textwrap.dedent(FALL_TEXT).split("---\n", 2)[2]
    body = body.replace("Balls roll down a slope", "Bi lăn xuống dốc")
    root = vietnamese(handbook(PHYS), body)
    assert h(root, "vi") == []
    vi_lab = LAB + 4
    root = vietnamese(root, body.replace("adult=true", "").replace("Film a ball on a ramp with the phone.",
                                                                   "Thả một viên bi lăn trên dốc."))
    assert [x[:3] for x in h(root, "vi")] == [("H002", VI_FALL, vi_lab)]
    root = vietnamese(root, body.replace("Film a ball on a ramp with the phone.", "Cắm đèn vào ổ cắm điện."))
    assert h(root, "vi") == [("H003", VI_FALL, vi_lab, "the lab lab:ramp uses 'ổ cắm điện': a lab never uses "
                                                       "mains electricity")]
    # an English word in the Vietnamese text is not a Vietnamese word
    root = vietnamese(root, body.replace("adult=true", "").replace("Film a ball on a ramp with the phone.",
                                                                   "Roll a marble."))
    assert h(root, "vi") == []
