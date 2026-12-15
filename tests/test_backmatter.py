# Made-up Persian text (no book text).
import json
import os
import zipfile
from pathlib import Path

import pytest
from typer.testing import CliRunner

from rtlbook.backmatter import BackMatterError, BackPage, append
from rtlbook.cli import app
from rtlbook.epub import BookMeta, write_epub
from rtlbook.model import Paragraph, Section
from rtlbook.validate import epubcheck

ABOUT = """<section class="about" dir="rtl" lang="fa">
<h2>دربارهٔ این کتاب</h2>
<p>این کتاب را ما ساختیم.</p>
</section>
"""
ABOUT_CSS = "section.about { color: black; background: white; }\n"
CHECK = pytest.mark.skipif(not os.environ.get("EPUBCHECK_JAR"), reason="needs epubcheck (rtlbook:dev)")


def book(path, pages=True):
    """A small book; with pages, its paragraphs carry printed page numbers (a page list)."""
    first = [7, "من به خانه رفتم."] if pages else ["من به خانه رفتم."]
    sections = [Section("فصل یک", [Paragraph(["فصل یک"], heading=True, id="p007-01"),
                                   Paragraph(first, id="p007-02")]),
                Section("فصل دو", [Paragraph(["باران آمد و ما ماندیم."], id="p008-01")])]
    write_epub(path, BookMeta("کتاب", "نویسنده"), sections)
    return path


def entries(path):
    with zipfile.ZipFile(path) as z:
        return {n: z.read(n) for n in z.namelist()}


def page(tmp_path, text=ABOUT, css=ABOUT_CSS, name="about"):
    (tmp_path / f"{name}.xhtml").write_text(text, encoding="utf-8")
    if css is not None:
        (tmp_path / f"{name}.css").write_text(css, encoding="utf-8")
    return BackPage.read(tmp_path / f"{name}.xhtml", tmp_path / f"{name}.css" if css is not None else None)


def assert_valid(path):
    if os.environ.get("EPUBCHECK_JAR"):
        ok, report = epubcheck(path)
        assert ok, report


@pytest.mark.parametrize("pages", [True, False])
def test_a_page_goes_after_the_text(tmp_path, pages):
    epub = book(tmp_path / "a.epub", pages)
    before = entries(epub)
    append(epub, [page(tmp_path)])
    after = entries(epub)
    opf, nav, ncx = (after[f"OEBPS/{n}"].decode() for n in ("content.opf", "nav.xhtml", "toc.ncx"))
    assert '<item id="back-about" href="back/about.xhtml" media-type="application/xhtml+xml"/>' in opf
    assert '<item id="back-about-css" href="back/about.css" media-type="text/css"/>' in opf
    spine = opf[opf.index("<spine"):opf.index("</spine>")]
    assert spine.rstrip().endswith('<itemref idref="back-about"/>')  # last
    assert '<li id="toc-back-about"><a href="back/about.xhtml">دربارهٔ این کتاب</a></li>\n</ol></nav>' in nav
    assert 'playOrder="3"><navLabel><text>دربارهٔ این کتاب</text></navLabel><content src="back/about.xhtml"/>' in ncx
    doc = after["OEBPS/back/about.xhtml"].decode()
    assert '<link rel="stylesheet" type="text/css" href="../css/book.css"/>' in doc
    assert '<link rel="stylesheet" type="text/css" href="about.css"/>' in doc and '<section class="about"' in doc
    assert after["OEBPS/back/about.css"].decode() == ABOUT_CSS
    assert "about.css" not in after["OEBPS/css/book.css"].decode()  # linked from that page only
    assert ('epub:type="page-list"' in nav) == pages  # no empty page list in a book without pages
    unchanged = set(before) - {"OEBPS/content.opf", "OEBPS/nav.xhtml", "OEBPS/toc.ncx"}
    assert all(after[n] == before[n] for n in unchanged)  # the text untouched
    assert list(after)[0] == "mimetype"
    assert_valid(epub)


def test_a_book_without_pages_has_no_page_list(tmp_path):
    epub = book(tmp_path / "a.epub", pages=False)
    assert 'epub:type="page-list"' not in entries(epub)["OEBPS/nav.xhtml"].decode()
    assert_valid(epub)
    assert 'epub:type="page-list"' in entries(book(tmp_path / "b.epub"))["OEBPS/nav.xhtml"].decode()


def test_appended_again_it_replaces_the_page(tmp_path):
    epub = book(tmp_path / "a.epub")
    append(epub, [page(tmp_path)])
    append(epub, [page(tmp_path, ABOUT.replace("ساختیم", "نوشتیم"), css=None)])
    after = entries(epub)
    opf, nav, ncx = (after[f"OEBPS/{n}"].decode() for n in ("content.opf", "nav.xhtml", "toc.ncx"))
    assert opf.count('id="back-about"') == 1 and opf.count('idref="back-about"') == 1
    assert nav.count("back/about.xhtml") == 1 and ncx.count("back/about.xhtml") == 1
    assert "نوشتیم" in after["OEBPS/back/about.xhtml"].decode()
    assert "OEBPS/back/about.css" not in after and "back-about-css" not in opf  # its CSS gone with it
    assert sum(n == "OEBPS/back/about.xhtml" for n in after) == 1
    assert_valid(epub)


def test_a_whole_document_keeps_its_own_head(tmp_path):
    doc = f"""<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" lang="fa" xml:lang="fa" dir="rtl">
<head><meta charset="utf-8"/><title>دربارهٔ کتاب</title></head>
<body dir="rtl">{ABOUT}</body>
</html>
"""
    epub = book(tmp_path / "a.epub")
    append(epub, [page(tmp_path, doc)])
    text = entries(epub)["OEBPS/back/about.xhtml"].decode()
    assert "book.css" not in text and '<link rel="stylesheet" type="text/css" href="about.css"/>\n</head>' in text
    assert "<title>دربارهٔ کتاب</title>" in text
    assert '<a href="back/about.xhtml">دربارهٔ این کتاب</a>' in entries(epub)["OEBPS/nav.xhtml"].decode()  # its heading
    assert_valid(epub)


def test_a_page_must_be_well_formed(tmp_path):
    with pytest.raises(BackMatterError, match="well-formed"):
        page(tmp_path, "<section><p>باز</section>").label()
    (tmp_path / "about us.xhtml").write_text(ABOUT, encoding="utf-8")
    with pytest.raises(BackMatterError, match="a name of letters"):
        BackPage.read(tmp_path / "about us.xhtml")


def narrated(path):
    """A book with a media overlay: its first chapter read aloud (made-up audio bytes)."""
    book(path)
    files = entries(path)
    opf = files["OEBPS/content.opf"].decode()
    opf = opf.replace('<item id="sec001" href="text/sec001.xhtml" media-type="application/xhtml+xml"/>',
                      '<item id="sec001" href="text/sec001.xhtml" media-type="application/xhtml+xml" '
                      'media-overlay="mo1"/>\n<item id="mo1" href="smil/sec001.smil" media-type="application/smil+xml"/>'
                      '\n<item id="audio1" href="audio/sec001.mp3" media-type="audio/mpeg"/>')
    opf = opf.replace("</metadata>", '<meta property="media:duration">0:00:02.000</meta>\n'
                      '<meta property="media:duration" refines="#mo1">0:00:02.000</meta>\n</metadata>')
    files["OEBPS/content.opf"] = opf.encode()
    files["OEBPS/smil/sec001.smil"] = b"""<?xml version="1.0" encoding="utf-8"?>
<smil xmlns="http://www.w3.org/ns/SMIL" xmlns:epub="http://www.idpf.org/2007/ops" version="3.0">
<body><seq id="s1" epub:textref="../text/sec001.xhtml">
<par id="par1"><text src="../text/sec001.xhtml#p007-02"/><audio src="../audio/sec001.mp3" clipBegin="0s" clipEnd="2s"/></par>
</seq></body>
</smil>
"""
    files["OEBPS/audio/sec001.mp3"] = b"\xff\xfb\x90\x00" + bytes(413)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(zipfile.ZipInfo("mimetype"), "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        for n, data in files.items():
            if n != "mimetype":
                z.writestr(n, data, compress_type=zipfile.ZIP_DEFLATED)
    return path


def test_a_narrated_book_keeps_its_media_overlays(tmp_path):
    epub = narrated(tmp_path / "a.epub")
    assert_valid(epub)
    before = entries(epub)
    append(epub, [page(tmp_path)], tmp_path / "b.epub")
    after = entries(tmp_path / "b.epub")
    assert entries(epub) == before  # -o: the original as it was
    for n in ("OEBPS/smil/sec001.smil", "OEBPS/audio/sec001.mp3", "OEBPS/text/sec001.xhtml"):
        assert after[n] == before[n]
    opf = after["OEBPS/content.opf"].decode()
    assert 'media-overlay="mo1"' in opf and opf.count('property="media:duration"') == 2
    assert_valid(tmp_path / "b.epub")


@CHECK
def test_append_command(tmp_path):
    epub = book(tmp_path / "a.epub", pages=False)
    page(tmp_path)
    r = CliRunner().invoke(app, ["append", str(epub), str(tmp_path / "about.xhtml"), "--css",
                                 str(tmp_path / "about.css")])
    assert r.exit_code == 0, r.output
    assert "epubcheck: valid" in r.output and "OEBPS/back/about.xhtml" in entries(epub)


def test_convert_adds_the_back_matter(tmp_path, monkeypatch):
    import pypdfium2 as pdfium

    import rtlbook.pipeline as pl
    from rtlbook.model import Line, Page
    from tests.test_pipeline import Inline

    def fake(number, settings):  # the OCR, made up: one line of text
        return Page(number, "ocr", 2000, 3000, [Line("ما در خانه ماندیم و باران آمد.", (300, 400, 1700, 460), 95.0)],
                    settings=settings).to_dict()

    monkeypatch.setattr(pl, "_process_page", fake)
    monkeypatch.setattr(pl, "ProcessPoolExecutor", Inline)
    doc = pdfium.PdfDocument.new()
    doc.new_page(360, 540)
    doc.save(str(tmp_path / "book.pdf"))
    page(tmp_path)
    r = CliRunner().invoke(app, ["convert", str(tmp_path / "book.pdf"), "-o", str(tmp_path / "book.epub"),
                                 "--work", str(tmp_path / "work"), "--reader", "page",
                                 "--back-matter", str(tmp_path / "about.xhtml"),
                                 "--back-matter-css", str(tmp_path / "about.css")])
    assert r.exit_code == 0, r.output
    files = entries(tmp_path / "book.epub")
    assert "OEBPS/back/about.xhtml" in files and "OEBPS/back/about.css" in files
    assert json.loads((tmp_path / "work" / "report.json").read_text("utf-8"))["epubcheck_ok"] is True


def test_back_matter_css_needs_its_page(tmp_path):
    (tmp_path / "book.pdf").write_bytes(b"not read")
    (tmp_path / "about.css").write_text(ABOUT_CSS)
    r = CliRunner().invoke(app, ["convert", str(tmp_path / "book.pdf"), "--back-matter-css",
                                 str(tmp_path / "about.css"), "-o", str(tmp_path / "book.epub")])
    assert r.exit_code == 2 and "goes with --back-matter" in r.output


def test_a_broken_page_is_refused_before_the_ocr(tmp_path):
    (tmp_path / "book.pdf").write_bytes(b"not read")
    (tmp_path / "about.xhtml").write_text("<p>باز", encoding="utf-8")
    r = CliRunner().invoke(app, ["convert", str(tmp_path / "book.pdf"), "--back-matter", str(tmp_path / "about.xhtml"),
                                 "-o", str(tmp_path / "book.epub")])
    assert r.exit_code == 2 and "well-formed" in r.output

