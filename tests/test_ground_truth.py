# Real, public-domain book text: see tests/data/*/README.md. Fails if accuracy gets worse.
import json
import shutil
from pathlib import Path

import pytest

from rtlbook.evaluate import compare
from rtlbook.layout import reading_order
from rtlbook.model import Page

DATA = Path(__file__).parent / "data" / "three-drops"
SCAN = Path(__file__).parents[1] / "input" / "public-domain" / "three-drops-1932.pdf"
# Baseline CER per page (2026-10-01) plus a little slack. Lower these when OCR gets better.
MAX_CER = {76: 0.07, 77: 0.09}


def ocr_text(page: Page) -> str:
    return "\n".join(ln.text for ln in reading_order(page.lines))


@pytest.mark.parametrize("number", sorted(MAX_CER))
def test_saved_ocr_meets_baseline(number):
    page = Page.from_dict(json.loads((DATA / f"p{number}.ocr.json").read_text(encoding="utf-8")))
    r = compare((DATA / f"p{number}.txt").read_text(encoding="utf-8"), ocr_text(page))
    assert r.trimmed is None
    assert r.cer <= MAX_CER[number], f"CER {r.cer:.1%} > {MAX_CER[number]:.0%}"
    assert r.line_order == 1


@pytest.mark.skipif(not SCAN.exists() or not shutil.which("tesseract"), reason="needs the scan in input/ and Tesseract")
@pytest.mark.parametrize("number", sorted(MAX_CER))
def test_fresh_ocr_meets_baseline(number):
    from rtlbook import ocr, pdf, preprocess

    saved = Page.from_dict(json.loads((DATA / f"p{number}.ocr.json").read_text(encoding="utf-8")))
    s = saved.settings
    img = pdf.render(pdf.open_book(SCAN), number - 1, s["dpi"])
    img = preprocess.prepare(img, binarize_=s["binarize"], crop=s["crop"])
    page = Page(number, "ocr", *img.size, lines=ocr.ocr_lines(img, s["lang"], s["psm"]))
    r = compare((DATA / f"p{number}.txt").read_text(encoding="utf-8"), ocr_text(page))
    assert r.cer <= MAX_CER[number], f"CER {r.cer:.1%} > {MAX_CER[number]:.0%}"


TOMORROW = Path(__file__).parent / "data" / "tomorrow"
TOMORROW_MAX_CER = 0.007  # baseline 0.5% (2026-10-02)


def test_exported_pdf_full_pipeline_meets_baseline():
    from rtlbook.text import build_paragraphs

    pages = [Page.from_dict(d) for d in json.loads((TOMORROW / "pages.ocr.json").read_text(encoding="utf-8"))]
    for page in pages:
        page.lines = reading_order(page.lines)
    text = "\n".join(p.text for p in build_paragraphs(pages))
    r = compare((TOMORROW / "reference.txt").read_text(encoding="utf-8"), text)
    assert r.trimmed is None
    assert r.cer <= TOMORROW_MAX_CER, f"CER {r.cer:.2%} > {TOMORROW_MAX_CER:.1%}"
    assert "mihanblog" not in text and "جیوه" not in text  # the site footer, read as junk, is gone


GOLESTAN = Path(__file__).parent / "data" / "golestan"
# Golestan's five marked pages (tests/data/golestan), read from the scan as `convert` does (ParisaOCR, 2026-12-14):
# 28 of 29 notes, none that aren't; 26 of 30 marks after the right word, none after another, none that aren't
NOTES_BASELINE = {"notes_found": 28, "marks_right": 26}
NOTES_AT_MOST = {"notes_extra": 0, "marks_wrong_word": 0, "marks_extra": 0}


def test_footnotes_meet_baseline():
    """Notes found and marks tied to their words, on pages marked by hand: what nothing else measures (the
    snapshot tests hold Golestan's pages 30-60 only). Needs the scan in input/public-domain/ (not in git, nor in CI),
    and reads five pages, about half a minute."""
    from rtlbook import bench

    truth = json.loads((GOLESTAN / "notes.json").read_text(encoding="utf-8"))
    scan = Path(__file__).parents[1] / truth["pdf"]
    if not scan.exists():
        pytest.skip(f"{truth['pdf']} not here")
    got = bench.score_notes(scan, truth["pages"], jobs=2)
    assert (got["notes"], got["marks"]) == (29, 30)
    for k, least in NOTES_BASELINE.items():
        assert got[k] >= least, f"{k}: {got[k]} < {least}"
    for k, most in NOTES_AT_MOST.items():
        assert got[k] <= most, f"{k}: {got[k]} > {most}"
