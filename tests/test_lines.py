import json
import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from rtlbook import __version__, lines
from rtlbook.cli import app
from rtlbook.ocr import Word

TOMORROW = Path(__file__).parents[1] / "input" / "public-domain" / "tomorrow-2006.pdf"  # not committed


def test_page_numbers():
    assert lines.page_numbers("3,7-9,12") == [3, 7, 8, 9, 12]


def test_split_at_gaps_parts_a_running_title_from_the_page_number():
    w = lambda x0, x1: Word("…", x0, x1, 0, 40, 90)  # noqa: E731
    words = [w(900, 1000), w(800, 890), w(100, 140)]  # right to left; the last one far away
    assert [len(p) for p in lines.split_at_gaps(words)] == [2, 1]


def test_a_word_read_as_nothing_does_not_split_its_line():
    """A wide gap between two read words is a split only as far as the page is blank there: with the ink of a word
    that was found but read as nothing in it, the line stays one (Buried Alive 1963, a page's last line found again);
    a speck in a blank gap doesn't join a running title to its page number."""
    import numpy as np

    w = lambda x0, x1: Word("…", x0, x1, 10, 50, 90)  # noqa: E731
    words = [w(900, 1000), w(800, 890), w(300, 400), w(200, 290)]  # a 400 px gap in the middle
    blank = np.zeros((60, 1100), bool)
    assert [len(p) for p in lines.split_at_gaps(words, blank)] == [2, 2]
    unread = blank.copy()
    unread[20:45, 420:560] = unread[20:45, 590:780] = True  # two words' ink in the gap
    assert [len(p) for p in lines.split_at_gaps(words, unread)] == [4]
    speck = blank.copy()
    speck[30:33, 600:603] = True
    assert [len(p) for p in lines.split_at_gaps(words, speck)] == [2, 2]


def test_prefill_picks_the_closest_checked_line():
    checked = ["سلام دنیا", "روز خوبی بود"]
    assert lines.prefill(checked, "روز خوبي بود") == "روز خوبی بود"
    assert lines.prefill(checked, "چیزی دیگر") is None


def test_options_are_checked(tmp_path):
    words = tmp_path / "words.txt"
    words.write_text("سلام\n", encoding="utf-8")
    pdf = tmp_path / "book.pdf"
    pdf.write_bytes(b"%PDF-1.4")
    result = CliRunner().invoke(app, ["lines", str(pdf), "--pages", "1", "--split", "both", "--out",
                                      str(tmp_path / "set"), "--common", str(words)])
    assert result.exit_code == 2


@pytest.mark.skipif(not TOMORROW.exists() or not shutil.which("tesseract"), reason="needs the PDF in input/ and Tesseract")
def test_lines_cuts_a_page_and_records_the_engine(tmp_path):
    words = tmp_path / "words.txt"
    words.write_text("و\nکه\nاز\n", encoding="utf-8")
    out = tmp_path / "set"
    result = CliRunner().invoke(app, ["lines", str(TOMORROW), "--pages", "3", "--split", "test", "--out", str(out),
                                      "--common", str(words), "--source", "2006", "--public-domain", "no"])
    assert result.exit_code == 0, result.output
    index = json.loads((out / "lines.json").read_text(encoding="utf-8"))
    assert index["engine"] == __version__ and index["public_domain"] is False and index["source"] == "2006"
    assert index["lines"] and all(ln["split"] == "test" and ln["rules"] == lines.RULES for ln in index["lines"])
    assert all((out / f"{ln['id']}.png").exists() for ln in index["lines"])


def test_a_line_tesseracts_layout_lost_is_cut_too(tmp_path, monkeypatch):
    """The set cutter finds lines as convert does (finders.raw_lines): a row of print the layout lost comes back."""
    from PIL import Image, ImageDraw

    from rtlbook import ocr

    page = Image.new("L", (1000, 400), 255)  # a 300 dpi page of three printed lines, 60 high, 100 apart
    draw = ImageDraw.Draw(page)
    for i in range(3):
        draw.rectangle((100, 20 + 100 * i, 900, 80 + 100 * i), fill=0)
    pdf = tmp_path / "book.pdf"
    page.save(pdf, resolution=300)

    def ocr_words(image, lang, psm):
        if image.height > 300:  # the page: the layout gives the first and the last line, and loses the middle one
            return [[Word("سطر", 100, 901, 20 + 100 * i, 81 + 100 * i, 90.0)] for i in (0, 2)]
        if psm != 13:
            return []  # its strip alone: no layout mode finds it either
        return [[Word("میانه", 18, 818, 18, 79, 90.0)]]  # read as one raw line (strip coordinates)

    monkeypatch.setattr(ocr, "ocr_words", ocr_words)
    words = tmp_path / "words.txt"
    words.write_text("سطر\n", encoding="utf-8")
    out = tmp_path / "set"
    lines.prepare(pdf, "1", "train", out, words, log=lambda *a: None)
    index = json.loads((out / "lines.json").read_text(encoding="utf-8"))
    assert [ln["ocr"] for ln in index["lines"]] == ["سطر", "میانه", "سطر"]
