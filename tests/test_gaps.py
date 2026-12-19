# Words below are everyday Persian words, chosen for these tests (no book text).
from pathlib import Path

import numpy as np
import pytest

from rtlbook import gaps, pipeline, readers
from rtlbook.gaps import WordList, respace

# "باد آمد" (two words) read in display order, left to right: its letters reversed, no space. The gap after د (the
# first word's last letter, non-joining) sits between display letters 2 and 3.
LETTERS = "باد" + "آمد"
DISPLAY = LETTERS[::-1]
GAP = 2


def word_list(tmp_path: Path, text: str) -> WordList:
    f = tmp_path / "words.tsv"
    f.write_text(text, encoding="utf-8")
    return WordList.read(f)


def test_reads_words_and_pairs(tmp_path):
    wl = word_list(tmp_path, "5\tباد\n4\tباد آمد\n\n3\tمی\u200cرفت\n")
    assert wl.words["باد"] == 5 and wl.pairs["باد", "آمد"] == 4
    assert wl.pairs["می", "رفت"] == 3  # a half-space taken as a gap between two
    with pytest.raises(ValueError, match="words.tsv:1"):
        word_list(tmp_path, "many\tباد\n")
    with pytest.raises(ValueError, match="words.tsv:1"):
        word_list(tmp_path, "2\tیک دو سه\n")


def test_the_winner_needs_the_margin():
    wl = WordList()
    wl.pairs["باد", "آمد"] = 10
    assert wl.space("باد", "آمد") is True  # the whole word never seen
    wl.words["بادآمد"] = 5
    assert wl.space("باد", "آمد") is True  # 10 against 5: twice
    wl.words["بادآمد"] = 6
    assert wl.space("باد", "آمد") is None  # not twice: the reader's choice stands
    assert wl.space("کتاب", "خانه") is None  # unknown


def test_only_unsure_gaps_after_a_non_joining_letter_are_decided():
    wl = WordList()
    wl.pairs["باد", "آمد"] = 10
    spaces = [False] * (len(DISPLAY) - 1)
    probs = [0.0] * len(spaces)
    assert respace(DISPLAY, spaces, probs, wl) == spaces  # sure there's no space: kept
    probs[GAP] = 0.4
    assert respace(DISPLAY, spaces, probs, wl)[GAP] is True  # unsure: the list says two words
    assert respace(DISPLAY, spaces, probs, WordList()) == spaces  # a list that doesn't know: kept
    probs[GAP] = 0.97
    assert respace(DISPLAY, spaces, probs, wl) == spaces  # sure enough (above 1 - UNSURE): kept, though no space
    joined = WordList()
    joined.words["بادآمد"] = 9
    assert respace(DISPLAY, [s or k == GAP for k, s in enumerate(spaces)], [0.6] * len(spaces), joined)[GAP] is False


def test_parisaocr_rewrites_the_line_only_where_the_list_decides():
    reader = object.__new__(readers.ParisaOCR)
    chars = list(DISPLAY)
    confs = [0.9] * len(chars)
    spans = [[2 * k, 2 * k] for k in range(len(chars))]  # each letter one frame, a blank frame between
    p = np.zeros((3, 2 * len(chars)))
    p[readers.ParisaOCR.SPACE, 2 * GAP + 1] = 0.4  # unsure of a space between display letters GAP and GAP + 1
    reader.words = WordList()
    assert reader._respace(chars, confs, spans, p) == (chars, confs)  # the list doesn't know: unchanged
    reader.words.pairs["باد", "آمد"] = 3
    new, new_confs = reader._respace(chars, confs, spans, p)
    assert "".join(new) == DISPLAY[:GAP + 1] + " " + DISPLAY[GAP + 1:] and len(new_confs) == len(new)
    words = readers._reading_order_words("".join(new), new_confs, readers.ParisaOCR.PLACEHOLDER)
    assert [w for w, _ in words] == ["باد", "آمد"]


def test_a_word_list_is_in_the_cache_key_only_when_used(tmp_path):
    f = tmp_path / "words.tsv"
    f.write_text("3\tباد آمد\n", encoding="utf-8")
    assert pipeline.words_key(pipeline.OcrSettings(reader="parisaocr")) == {}
    key = pipeline.words_key(pipeline.OcrSettings(reader="parisaocr", words=str(f)))
    assert key == {"words": {"sha256": gaps.digest(f), "rule": gaps.RULE}}
    assert pipeline.words_key(pipeline.OcrSettings(reader=pipeline.PAGE, words=str(f))) == {}  # exported PDFs
    assert pipeline.words_key(pipeline.OcrSettings(reader="tesseract", words=str(f))) == {}
