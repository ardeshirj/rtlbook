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
