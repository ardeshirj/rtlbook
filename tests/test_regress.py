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


def _saved_book(folder, settings):
    """Two made-up pages saved as bench/regress/pages keeps them: source.json and pages/."""
    from rtlbook.model import Line, Page

    words = ["باد آمد و باران زد و ما در خانه ماندیم تا شب شد و", "همه خوابیدند و کسی چیزی نگفت."]
    (folder / "pages").mkdir(parents=True)
    for n in (1, 2):
        page = Page(n, "ocr", 2000, 3000, [Line(w, (300, 400 + 80 * i, 1700, 460 + 80 * i), 95.0)
                                           for i, w in enumerate(words)], settings=settings)
        (folder / "pages" / f"{n:04d}.json").write_text(rg._page_json(page.to_dict()), "utf-8")
    (folder / "source.json").write_text(json.dumps({
        "name": "b", "pdf": "b.pdf", "pages": None, "page_count": 2, "digest": "0" * 64,
        "kinds": [{"number": n, "kind": "exported", "dpi": None} for n in (1, 2)]}), "utf-8")


def test_a_book_converted_from_its_saved_pages(tmp_path):
    from typer.testing import CliRunner

    from rtlbook.cli import app
    from rtlbook.pipeline import OcrSettings, cache_key

    _saved_book(tmp_path / "b", cache_key(OcrSettings()))
    saved = (tmp_path / "b" / "pages" / "0001.json").read_text("utf-8")
    assert saved.count("\n") > 10 and '"seconds": 0' in saved  # a text line to a line, for diffs
    out = tmp_path / "out"
    r = CliRunner().invoke(app, ["convert", str(tmp_path / "b"), "-o", str(out / "b.epub"), "--work", str(out / "w")])
    assert r.exit_code == 0, r.output
    assert "ما در خانه ماندیم" in (out / "w" / "paragraphs.txt").read_text("utf-8") and (out / "b.epub").exists()
    assert (out / "w" / "notes.txt").read_text("utf-8") == ""  # no notes in it

    _saved_book(tmp_path / "c", {**cache_key(OcrSettings()), "revision": 0})  # the OCR changed since
    r = CliRunner().invoke(app, ["convert", str(tmp_path / "c"), "-o", str(out / "c.epub"), "--work", str(out / "c")])
    assert r.exit_code == 2 and "other OCR settings" in r.output


def test_a_change_to_a_note_is_a_change(tmp_path, monkeypatch):
    monkeypatch.setattr(rg, "SAVED", tmp_path / "saved")
    monkeypatch.setattr(rg, "WORK", tmp_path / "work")
    book = rg.Book("کتاب", rg.Path("input/public-domain/a.pdf"))
    paras = ["باد آمد[^1] و باران زد.", rg.NOTES, "[page 1] 1 - یادداشتی کوتاه"]
    rg.save(book, {"notes": 1}, paras)
    assert rg.compare(book, {"notes": 1}, paras).same
    [c] = rg.compare(book, {"notes": 1}, paras[:2] + ["[page 1] 1 - یادداشتی بلند"]).changes  # same count, new text
    assert c.at == 3
    [c] = rg.compare(book, {"notes": 1}, ["باد آمد و باران[^1] زد."] + paras[1:]).changes  # the mark moved
    assert c.at == 1
    assert rg.text_only(paras) == paras[:1] and rg.text_only(paras[:1]) == paras[:1]


def test_note_marks_are_not_scored():
    from rtlbook import evaluate

    assert evaluate.read_text("## فصل[^2]\nباد آمد[^12] و رفت.") == "فصل\nباد آمد و رفت."


def test_a_book_s_pdf_fetched_from_its_public_address(tmp_path, monkeypatch):
    import hashlib
    import io

    data = b"%PDF-1.4 a made-up scan"
    monkeypatch.setattr(rg.urllib.request, "urlopen", lambda req, timeout: io.BytesIO(data))
    book = rg.Book("a", tmp_path / "public-domain" / "a.pdf", url="https://example.org/a.pdf",
                   sha256=hashlib.sha256(data).hexdigest())
    rg.fetch(book)
    assert book.pdf.read_bytes() == data
    wrong = rg.Book("b", tmp_path / "b.pdf", url="https://example.org/b.pdf", sha256="0" * 64)
    try:
        rg.fetch(wrong)
        raise AssertionError("a file with another SHA-256 was kept")
    except RuntimeError:
        assert not wrong.pdf.exists()


def test_the_full_regression_fails_on_more_letters_or_words_wrong_only(tmp_path, monkeypatch):
    monkeypatch.setattr(rg, "SAVED", tmp_path / "saved")
    rec = lambda c, w, s=2.0, mb=600: {"pdf": "input/public-domain/a.pdf", "seconds_a_page": s, "peak_mb": mb,
                                        "score": {"char_errors": c, "word_errors": w}}
    last = {"version": "0.17.1", "books": {"a": rec(400, 2000)}}
    assert rg.check({"books": {"a": rec(400, 2000)}}, last) == ([], [])
    assert rg.check({"books": {"a": rec(390, 1990)}}, last) == ([], [])  # better
    failures, _ = rg.check({"books": {"a": rec(401, 2000)}}, last)
    assert failures == ["a: more letters wrong, 400 -> 401"]
    failures, warnings = rg.check({"books": {"a": rec(400, 2000, s=3.0, mb=900)}}, last)  # slower, bigger: warned
    assert not failures and len(warnings) == 2
    # no last release's numbers: the book's baseline score
    (tmp_path / "saved").mkdir()
    (tmp_path / "saved" / "a.json").write_text(json.dumps({"score": {"char_errors": 400, "word_errors": 2000}}))
    assert rg.check({"books": {"a": rec(400, 2001)}}, None)[0] == ["a: more words wrong, 2000 -> 2001"]
