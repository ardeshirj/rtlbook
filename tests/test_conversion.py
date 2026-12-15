# Made-up Persian text (no book text).
import json

import pytest

from rtlbook import conversion
from rtlbook.pipeline import OcrSettings, cache_key
from tests.test_regress import _saved_book


def test_a_book_converted_without_the_command(tmp_path):
    _saved_book(tmp_path / "b", cache_key(OcrSettings()))
    events = []
    s = conversion.Settings(tmp_path / "b", tmp_path / "b.epub", tmp_path / "w")
    report = conversion.run(s, lambda kind, **fields: events.append((kind, fields)))
    assert [k for k, _ in events] == ["doctype", "start", "ocr", "page", "page", "ocr_done", "title"]
    assert [f["done"] for k, f in events if k == "page"] == [1, 2]
    assert report == json.loads((tmp_path / "w" / "report.json").read_text("utf-8"))
    assert report["pages"] == 2 and report["pages_from_cache"] == 2 and (tmp_path / "b.epub").exists()


def test_saved_pages_read_otherwise_are_refused(tmp_path):
    _saved_book(tmp_path / "c", {**cache_key(OcrSettings()), "revision": 0})
    with pytest.raises(conversion.ConvertError, match="other OCR settings") as e:
        conversion.run(conversion.Settings(tmp_path / "c", tmp_path / "c.epub", tmp_path / "w"))
    assert e.value.code == 2


def test_what_a_language_turns_on():
    assert conversion.language("fas+ara") == conversion.Language("fa", "fa", True, True)
    assert conversion.language("ara") == conversion.Language("ar", "keep", False, False)
