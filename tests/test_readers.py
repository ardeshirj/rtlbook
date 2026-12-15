# Words below are everyday Persian words, chosen for these tests (no book text).
import os
from pathlib import Path

import pytest
from PIL import Image

from rtlbook.bidi import get_display
from rtlbook.pipeline import OcrSettings, describe as engine
from rtlbook.readers import ParisaOCR, _canonical, _reading_order_words

ZWNJ, PLACEHOLDER = "‌", "¦"


def display(text: str) -> str:
    """A line as a line reader sees it, left to right, with ZWNJ written as the model writes it."""
    return get_display(text.replace(ZWNJ, PLACEHOLDER), base_dir="R")


def test_display_order_back_to_reading_order():
    line = "من به خانه رفتم"
    words = _reading_order_words(display(line), [0.9] * len(line), PLACEHOLDER)
    assert " ".join(w for w, _ in words) == line
    assert all(c == 90.0 for _, c in words)


def test_numbers_latin_and_half_spaces_keep_their_order():
    # a line with more Latin than Persian letters reads left to right (ParisaOCR's rule): here Persian leads
    for line in ("سال ۱۳۱۱ بود", "این کتاب خوب (Hedayat) را دیدم", "می" + ZWNJ + "رفتم"):
        assert " ".join(w for w, _ in _reading_order_words(display(line), [1.0] * len(line), PLACEHOLDER)) == line
    assert _reading_order_words("Page 12", [1.0] * 7, PLACEHOLDER) == [("Page", 100.0), ("12", 100.0)]


def test_word_confidence_is_its_letters_mean():
    line = "از در"
    confs = [0.5, 1.0, 1.0, 1.0, 1.0]  # display order: the last word read first, left to right
    words = _reading_order_words(display(line), confs, PLACEHOLDER)
    assert [w for w, _ in words] == ["از", "در"]
    assert words[1][1] == 75.0


def test_canonical_letters():
    assert _canonical("كتاب علي") == "کتاب علی"  # Arabic kaf and yeh
    assert _canonical("سال ١٣١١") == "سال ۱۳۱۱"  # Arabic-Indic digits
    assert _canonical("  خانه" + ZWNJ + " ") == "خانه"
    assert _canonical("خانۀ من") == _canonical("خانه" + ZWNJ + "\u0654 من") == "خانه\u0654 من"  # the ezafe after heh


def test_confidence_on_tesseracts_scale():
    assert ParisaOCR.tesseract_scale(99.0) == 90.0
    assert ParisaOCR.tesseract_scale(97.0) == 70.0
    assert ParisaOCR.tesseract_scale(80.0) == 0.0


MODEL = Path(os.environ.get("RTLBOOK_MODELS", "/opt/models")) / "parisaocr" / "parisaocr.onnx"


@pytest.mark.skipif(not MODEL.exists(), reason="ParisaOCR's model is in rtlbook's image")
def test_a_blank_line_reads_as_nothing():
    reader = ParisaOCR()
    assert reader.read(Image.new("L", (600, 60), 255)) == ("", None)
    assert reader.read(Image.new("L", (1, 400), 255)) == ("", None)  # too narrow to scale


def describe(reader: str, lang: str) -> dict[str, str]:
    return engine(OcrSettings(lang=lang, reader=reader))


def test_describe_names_what_found_and_read_the_lines():
    d = describe("parisaocr", "fas")
    assert d["read_by"] == ParisaOCR.NAME and d["lines_found_by"].endswith(" fas")
    assert describe("page", "fas") == {"lines_found_by": d["lines_found_by"], "read_by": d["lines_found_by"] + ", whole pages"}
    assert describe("tesseract", "fas") == {"lines_found_by": d["lines_found_by"], "read_by": d["lines_found_by"]}


def test_a_model_is_named_by_its_file(tmp_path):
    assert ParisaOCR.model_name(tmp_path) == ParisaOCR.NAME  # no model there: the stock model's name


@pytest.mark.skipif(not MODEL.exists(), reason="ParisaOCR's model is in rtlbook's image")
def test_the_reader_carries_its_models_name():
    assert ParisaOCR().name == ParisaOCR.model_name()


@pytest.mark.skipif(not (ParisaOCR.folder() / "parisaocr.onnx").exists(), reason="needs ParisaOCR's model (the image)")
def test_the_model_name_is_asked_without_forking_a_threaded_process():
    import warnings

    from rtlbook import readers

    ParisaOCR()  # ONNX Runtime loaded here: its threads stay in this process
    readers._model_name.cache_clear()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        assert ParisaOCR.model_name() == ParisaOCR.NAME
    assert not [w for w in caught if "fork()" in str(w.message)]


def test_describe_asks_parisaocr_only_when_it_reads(monkeypatch):
    def no(*a, **k):
        raise AssertionError("ParisaOCR asked")

    monkeypatch.setattr(ParisaOCR, "model_name", no)
    assert describe("page", "fas")["read_by"].endswith(", whole pages")
    assert describe("tesseract", "fas")["read_by"] == describe("tesseract", "fas")["lines_found_by"]
