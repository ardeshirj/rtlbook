import json
import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from rtlbook.cli import app

TOMORROW = Path(__file__).parents[1] / "input" / "public-domain" / "tomorrow-2006.pdf"  # not committed


@pytest.mark.skipif(not TOMORROW.exists() or not shutil.which("tesseract"), reason="needs the PDF in input/ and Tesseract")
def test_convert_reports_progress_as_json_lines(tmp_path):
    result = CliRunner().invoke(app, ["convert", str(TOMORROW), "--pages", "2-3", "--progress", "json",
                                      "-o", str(tmp_path / "book.epub"), "-j", "2"])
    events = [json.loads(line) for line in result.stderr.splitlines() if line.startswith("{")]
    assert events[0] == {"event": "start", "pages": 2, "document": "exported",
                         "script": "Arabic", "script_expected": "Arabic"}
    pages = [e for e in events if e["event"] == "page"]
    assert [e["done"] for e in pages] == [1, 2] and {e["page"] for e in pages} == {2, 3}
    assert all(e["total"] == 2 for e in pages)
    assert events[-1]["event"] == "done" and events[-1]["ok"] is True
    assert Path(events[-1]["epub"]).exists()


def test_init_creates_input_and_output(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "output").mkdir()
    result = CliRunner().invoke(app, ["init"])
    assert result.exit_code == 0
    assert (tmp_path / "input").is_dir() and (tmp_path / "output").is_dir()
    assert "input/ created" in result.stdout and "output/ exists" in result.stdout


def test_convert_reads_again_the_pages_of_another_pdf(tmp_path, monkeypatch):
    """Two PDFs under one work folder (one file name, a scan replaced): the second's pages are its own, not the first's
    cached ones (pipeline.claim_cache, called by convert before the pages are read)."""
    import pypdfium2 as pdfium

    import rtlbook.pipeline as pl
    from rtlbook.model import Line, Page
    from tests.test_pipeline import Inline

    def fake(number, settings):  # the OCR, made up: one line of text
        return Page(number, "ocr", 2000, 3000, [Line("ما در خانه ماندیم و باران آمد.", (300, 400, 1700, 460), 95.0)],
                    settings=settings).to_dict()

    monkeypatch.setattr(pl, "_process_page", fake)
    monkeypatch.setattr(pl, "ProcessPoolExecutor", Inline)
    work = tmp_path / "work"

    def convert(width=None):
        if width:  # a new PDF (each one made has bytes of its own)
            doc = pdfium.PdfDocument.new()
            doc.new_page(width, 540)
            doc.save(str(tmp_path / "book.pdf"))
        r = CliRunner().invoke(app, ["convert", str(tmp_path / "book.pdf"), "-o", str(tmp_path / "book.epub"),
                                     "--work", str(work), "--reader", "page"])
        assert r.exit_code == 0, r.output
        return json.loads((work / "report.json").read_text("utf-8"))["pages_from_cache"]

    assert convert(360) == 0
    assert convert() == 1  # the same PDF: its page reused
    assert convert(360) == 0  # another PDF under the same name: read again


def test_a_cover_of_another_type_is_refused_before_the_ocr(tmp_path):
    (tmp_path / "cover.webp").write_bytes(b"RIFF")
    (tmp_path / "book.pdf").write_bytes(b"not read")
    r = CliRunner().invoke(app, ["convert", str(tmp_path / "book.pdf"), "--cover", str(tmp_path / "cover.webp"),
                                 "-o", str(tmp_path / "book.epub")])
    assert r.exit_code == 2 and "PNG or JPEG" in r.output  # the PDF isn't even opened


@pytest.mark.parametrize("option", ["--reader", "--scan-reader", "--finder"])
def test_an_unknown_reader_or_finder_is_refused_before_the_ocr(tmp_path, option):
    (tmp_path / "book.pdf").write_bytes(b"not read")
    r = CliRunner().invoke(app, ["convert", str(tmp_path / "book.pdf"), option, "nosuch",
                                 "-o", str(tmp_path / "book.epub")])
    assert r.exit_code == 2 and f"{option} nosuch: one of" in r.output  # the PDF isn't even opened
    assert "tesseract" in r.output
