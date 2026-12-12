# Made-up Persian text (no book text).
import json

from rtlbook import regress as rg


def test_a_book_against_its_baseline(tmp_path, monkeypatch):
    monkeypatch.setattr(rg, "SAVED", tmp_path / "saved")
    monkeypatch.setattr(rg, "WORK", tmp_path / "work")
    book = rg.Book("کتاب", rg.Path("input/public-domain/a.pdf"), "1-3")
    assert book.public and book.baseline.parent == tmp_path / "saved"
    assert not rg.Book("b", rg.Path("input/test/b.pdf")).public  # not public domain: its baseline stays local

    paras = ["## فصل یک", "باد آمد و باران زد.", "شب شد\tما رفتیم"]
    rg.save(book, {"paragraphs": 3, "poems": None}, paras)
    saved = json.loads(book.baseline.read_text("utf-8"))
    assert "باد" not in json.dumps(saved, ensure_ascii=False)  # fingerprints only, never the text
    assert rg.compare(book, {"paragraphs": 3, "poems": 0}, paras).same  # a count it didn't have, now 0: the same

    r = rg.compare(book, {"paragraphs": 4, "poems": 1}, ["## فصل یک", "باد آمد.", "و باران زد.", "شب شد\tما رفتیم"])
    assert r.counts == {"paragraphs": (3, 4), "poems": (None, 1)}
    [c] = r.changes
    assert (c.kind, c.at, c.old, c.new) == ("replace", 2, ["باد آمد و باران زد."], ["باد آمد.", "و باران زد."])

    rg.write_page([r, rg.compare(rg.Book("دیگر", rg.Path("input/test/x.pdf")), {}, [])], tmp_path / "r.html")
    page = (tmp_path / "r.html").read_text("utf-8")
    assert "و باران زد." in page and "no baseline" in page


def test_a_book_against_its_checked_text(tmp_path, monkeypatch):
    import zipfile

    monkeypatch.setattr(rg, "SAVED", tmp_path / "saved")
    monkeypatch.setattr(rg, "WORK", tmp_path / "work")
    epub = tmp_path / "checked.epub"
    with zipfile.ZipFile(epub, "w") as z:
        z.writestr("META-INF/container.xml", '<rootfile full-path="OEBPS/content.opf"/>')
        z.writestr("OEBPS/content.opf", '<manifest><item id="c1" href="one.xhtml"/><item id="c2" href="two.xhtml"/>'
                   '</manifest><spine><itemref idref="c2"/><itemref idref="c1"/></spine>')
        z.writestr("OEBPS/two.xhtml", '<html><body><h1>فصل یک</h1><p>باد آمد و <b>باران</b> زد.'
                   '<span epub:type="pagebreak" id="p2" title="2"/></p></body></html>')
        z.writestr("OEBPS/one.xhtml", "<html><body><p>شب شد و ما رفتیم.</p></body></html>")
    assert rg.epub_text(epub.read_bytes()) == "فصل یک\n\nباد آمد و باران زد.\n\nشب شد و ما رفتیم."  # spine order

    book = rg.Book("کتاب", rg.Path("input/public-domain/a.pdf"), reference=str(epub))
    right = ["## فصل یک", "باد آمد و باران زد.", "شب شد و ما رفتیم."]
    rg.save(book, {"paragraphs": 3}, right)
    assert rg.compare(book, {"paragraphs": 3}, right).score is None  # the same text: not scored again
    r = rg.compare(book, {"paragraphs": 3}, ["## فصل یک", "باد امد و باران زد.", "شب شد و ما رفتیم."])
    was, now = r.score
    assert was["char_errors"] == 0 and now["char_errors"] == 1 and r.worse
    assert "باد" not in rg.json.dumps(rg.json.loads(book.baseline.read_text("utf-8")), ensure_ascii=False)
