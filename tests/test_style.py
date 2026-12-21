from phb.style import check_text


def codes(text, markdown=True):
    return [(f.line, f.code) for f in check_text(text, markdown)]


def test_clean_text():
    assert codes("---\ntitle: A\n---\n\nOne line.\n\nAnother line.\n") == []


def test_dashes_and_ellipsis():
    assert codes("A \u2014 b.\nC \u2013 d\u2026\n", markdown=False) == [(1, "W001"), (2, "W001"), (2, "W001")]


def test_paragraph_on_two_lines():
    assert codes("One sentence\ncontinues here.\n") == [(1, "S005")]


def test_blocks_are_not_paragraphs():
    text = "Text.\n- item\n- item\n\n| a | b |\n| --- | --- |\n\n```text\nline\nline\n```\n"
    assert codes(text) == []


def test_tab_trailing_space_and_final_newline():
    assert codes("a\tb\nc \nd", markdown=False) == [(3, "S005"), (1, "S005"), (2, "S005")]


def test_page_break():
    assert codes("Text \\newpage more.\n") == [(1, "S004")]


def test_yaml_lines_may_follow_each_other():
    assert codes("a: 1\nb: 2\n", markdown=False) == []


def test_a_bare_subscript_in_a_box_title_is_a_warning():
    """W008: S_4 in a box title prints its underscore in the PDF; $S_4$, `le_of_lt` and a subscript in the text of
    the box pass."""
    from phb import prose
    text = ("# Groups\n\n::: example exm:s4 (The group S_4 and GL_{2})\nThe group S_4 is here.\n:::\n\n"
            "::: lemma lem:x (The group $S_4$ and `le_of_lt`)\n:::\n\n```\n::: lemma lem:y (F_p)\n```\n")
    found = prose.box_subscripts(text)
    assert [(f.line, f.code) for f in found] == [(3, "W008"), (3, "W008")]
    assert "S_4" in found[0].message and "GL_{2}" in found[1].message
    assert "W008" in __import__("phb.check", fromlist=["WARNINGS"]).WARNINGS


def mangle(text: str, enc: str = "cp1252") -> str:
    """The text as an editor shows UTF-8 that it reads as cp1252 (or Latin-1) and writes as UTF-8 again."""
    return text.encode("utf-8").decode(enc)


def test_double_encoded_utf8_is_a_fault_with_the_text_to_write():
    # the case of tamnd/physics3-handbook#597: "micrÃ´tesla" for "micrôtesla"
    assert mangle("micrôtesla") == "micrÃ´tesla"
    text = f"Một từ trường 5 {mangle('micrôtesla')}.\n"
    [f] = check_text(text, True)
    assert (f.line, f.col, f.code, f.hint) == (1, text.index("Ã") + 1, "S014", "write “ô”")
    assert f.message == "“Ã´” is UTF-8 that was read as cp1252 and encoded again"
    # a run of a Vietnamese word, a quote mark of three bytes, and a byte that cp1252 has no character for (Latin-1)
    line = f"{mangle('những')} {mangle('it’s')} {mangle('Ý', 'latin-1')} điều"
    assert [(f.col, f.hint) for f in check_text(line + "\n", False)] == [
        (line.index("á»") + 1, "write “ữ”"), (line.index("â€") + 1, "write “’”"), (line.rindex("Ã") + 1, "write “Ý”")]
    # in a YAML value of a sidecar, and a real letter right before the mangled one
    assert [(f.line, f.hint) for f in check_text(f'"left over": "{mangle("còn thừa")}"\nb: "đ{mangle("ô")}"\n',
                                                  False)] == [(1, "write “ò”"), (1, "write “ừ”"), (2, "write “ô”")]


def test_real_text_is_no_double_encoded_utf8():
    # Ã is a Vietnamese capital letter (ĐÃ); pairs of real signs that happen to be UTF-8 of other scripts
    for text in ("ĐÃ ĐỌC, NGÃ BA, Ã.", "Những điều đã nói ở chương trước.", "1 Å³ và 2 Å²", "10×² m, 5 °C, ±0,5 µm",
                 "naïve café, “quoted”, ’", "Ö·, ÿ", "à ¢"):
        assert [f for f in check_text(text + "\n", False) if f.code == "S014"] == [], text
