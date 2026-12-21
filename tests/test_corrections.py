# Made-up Persian text (no book text).
import hashlib
import json
import zipfile

import pytest

from rtlbook import conversion, corrections, regress as rg
from rtlbook.model import Line, Page
from rtlbook.pipeline import OcrSettings, cache_key, reader_for
from rtlbook.text import build_paragraphs

# What OCR misreads, in one line: two words run together (after a letter that never joins the next), a comma read as
# a Latin one, and as a » nothing opened
MISREAD = "من آن کتاب رادیدم, هوا» سرد بود و"
REPAIRED = "من آن کتاب را دیدم، هوا، سرد بود و"
BOX = [300, 480, 1700, 540]  # the second line of page 1


def _scan(folder, second="روز بعد همه به باغ رفتند و تا عصر آنجا ماندند و"):
    """A scan's two saved pages (as bench/regress/<book>/ keeps them), the first line of each misread by OCR."""
    settings = cache_key(OcrSettings(reader=reader_for("auto", "scan")))
    # دیدم, آفتاب: among the book's frequent words, so pieces a joined word is split into (joined.py)
    texts = [MISREAD, second, "دیدم که باران آمد و دیدم که کسی در کوچه نبود تا",
             "صبح شد و آفتاب درآمد و آفتاب گرم بود."]
    (folder / "pages").mkdir(parents=True)
    for n in (1, 2):
        page = Page(n, "ocr", 2000, 3000, [Line(t, (300, 400 + 80 * i, 1700, 460 + 80 * i), 95.0)
                                           for i, t in enumerate(texts)], settings=settings)
        (folder / "pages" / f"{n:04d}.json").write_text(rg._page_json(page.to_dict()), "utf-8")
    (folder / "source.json").write_text(json.dumps({
        "name": "b", "pdf": "b.pdf", "pages": None, "page_count": 2, "digest": "0" * 64,
        "kinds": [{"number": n, "kind": "scan", "dpi": 300} for n in (1, 2)]}), "utf-8")
    return folder


def _file(tmp_path, entries):
    f = tmp_path / "corrections.json"
    f.write_text(json.dumps(entries, ensure_ascii=False), "utf-8")
    return f


def _convert(tmp_path, name, **options):
    work = tmp_path / f"{name}.work"
    report = conversion.run(conversion.Settings(options.pop("source"), tmp_path / f"{name}.epub", work, **options))
    with zipfile.ZipFile(tmp_path / f"{name}.epub") as z:
        epub = "\n".join(z.read(n).decode("utf-8") for n in z.namelist() if n.endswith(".xhtml"))
    return report, (work / "paragraphs.txt").read_text("utf-8"), epub


def test_a_corrected_line_keeps_its_text_beside_lines_still_repaired(tmp_path):
    """A corrected line, with everything the OCR repairs would change in it, reaches the EPUB as the person wrote it
    (only the steps every checked line gets), while the uncorrected lines around it are repaired as ever."""
    checked = "او رفت وآفتاب را ندید, شب» شد که آن‌را"  # a person's text: its joined word, Latin comma and » are the book's
    scan = _scan(tmp_path / "scan")
    fixes = _file(tmp_path, [{"page": 1, "bbox": BOX, "text": checked}])
    report, text, epub = _convert(tmp_path, "fixed", source=scan, corrections=fixes)
    for kept in ("او رفت وآفتاب را ندید, شب» شد", "وآفتاب"):  # none of the repairs
        assert kept in text and kept in epub
    assert text.count(REPAIRED) == 2 and epub.count(REPAIRED) == 2  # the misread lines beside it, repaired
    assert MISREAD not in text and "رادیدم" not in text
    assert report["corrections"] == {"sha256": hashlib.sha256(fixes.read_bytes()).hexdigest(), "applied": 1,
                                     "differ_from_was": 0, "dropped": 0, "headings": 0, "added": 0,
                                     "paragraph_breaks": 0}
    assert report["joined_words_split"] == 2

    read = _scan(tmp_path / "read", second=checked)  # the same text as the engine's own reading: repaired
    plain, text, _ = _convert(tmp_path, "plain", source=read)
    assert plain["corrections"] is None and plain["joined_words_split"] == 4  # on both pages
    assert plain["stage_seconds_per_page"]["pages_timed"] == 0  # read from saved pages: no step timed
    assert "وآفتاب" not in text and "شب، شد" in text and text.count(REPAIRED) == 2


def test_a_line_dropped_and_a_reading_that_changed_since(tmp_path):
    scan = _scan(tmp_path / "scan", second="خط دوم صفحه که باید برود و")
    fixes = _file(tmp_path, [
        {"page": 1, "bbox": BOX, "text": "", "was": "خط دوم صفحه که باید برود و"},  # dropped
        {"page": 2, "bbox": [305, 478, 1690, 545], "text": "خط دوم درست شد و", "was": "خط دیگری بود"},  # read otherwise now
        {"page": 2, "bbox": [300, 560, 1700, 620], "text": "باران آمد و همه رفته بودند تا"}])  # no `was`
    before = (scan / "pages" / "0001.json").read_text("utf-8")
    report, text, _ = _convert(tmp_path, "fixed", source=scan, corrections=fixes)
    assert report["corrections"]["applied"] == 3 and report["corrections"]["dropped"] == 1
    assert report["corrections"]["differ_from_was"] == 1  # still applied
    assert text.count("باید برود") == 0 and "خط دوم درست شد" in text and "همه رفته بودند" in text
    assert (scan / "pages" / "0001.json").read_text("utf-8") == before  # the pages stay the engine's reading


def _pages():
    return [Page(1, "ocr", 2000, 3000, [Line("خط یک", (300, 400, 1700, 460), 95.0),
                                        Line("خط دو", (300, 480, 1700, 540), 95.0),
                                        Line("خط دو", (310, 484, 1700, 540), 60.0)])]  # found twice


def test_a_file_that_does_not_fit_the_pages_is_refused_whole():
    pages = _pages()
    entries = [{"page": 1, "bbox": [300, 400, 1700, 460], "text": "خط اول"},
               {"page": 1, "bbox": [300, 2000, 1700, 2060], "text": "هیچ"},  # no line there
               {"page": 1, "bbox": [302, 401, 1699, 461], "text": "باز خط اول"},  # the first line again
               {"page": 1, "bbox": [300, 480, 1700, 540], "text": "خط دوم"},  # two lines there
               {"page": 7, "bbox": [300, 400, 1700, 460], "text": "صفحهٔ دیگر"}]  # not a page of this run
    with pytest.raises(corrections.CorrectionError) as e:
        corrections.apply(pages, entries)
    message = str(e.value)
    assert "4 of 5" in message and "page 1, box [300, 2000, 1700, 2060]: matches no line" in message
    assert "a second correction of the line at [300, 400, 1700, 460]" in message and "matches 2 lines" in message
    assert "page 7, box [300, 400, 1700, 460]" in message
    assert [ln.text for ln in pages[0].lines] == ["خط یک", "خط دو", "خط دو"]  # nothing changed


def test_an_entry_matching_no_line_stops_the_conversion(tmp_path):
    scan = _scan(tmp_path / "scan")
    fixes = _file(tmp_path, [{"page": 2, "bbox": [300, 1000, 1700, 1060], "text": "هیچ"}])
    with pytest.raises(conversion.ConvertError, match=r"page 2, box \[300, 1000, 1700, 1060\]: matches no line") as e:
        conversion.run(conversion.Settings(scan, tmp_path / "b.epub", tmp_path / "w", corrections=fixes))
    assert e.value.code == 2 and not (tmp_path / "b.epub").exists()


def test_a_file_of_another_shape_is_refused_before_the_ocr(tmp_path):
    scan = _scan(tmp_path / "scan")
    for bad in ({"page": 1}, [{"page": 1, "bbox": [1, 2, 3], "text": "x"}], [{"page": "1", "bbox": [1, 2, 3, 4], "text": "x"}],
                [{"page": 1, "bbox": [1, 2, 3, 4], "text": "x", "wsa": "y"}], [{"page": 1, "bbox": [1, 2, 3, 4]}],
                [{"page": 1, "bbox": [1, 2, 3, 4], "text": "x", "heading": "yes"}],  # true or false only
                [{"page": 1, "bbox": [1, 2, 3, 4], "text": " ", "heading": True}],  # a heading without text
                [{"page": 1, "bbox": [1, 2, 3, 4], "text": "x", "add": 1}],
                [{"page": 1, "bbox": [1, 2, 3, 4], "text": "", "add": True}],  # a line added needs text
                [{"page": 1, "bbox": [1, 2, 3, 4], "text": "x", "was": "y", "add": True}],  # and had no reading
                [{"page": 1, "bbox": [1, 2, 3, 4], "text": "x", "spacing": "as-is"}]):  # gone in 0.26.0
        with pytest.raises(conversion.ConvertError, match="--corrections"):
            conversion.run(conversion.Settings(scan, tmp_path / "b.epub", tmp_path / "w", corrections=_file(tmp_path, bad)))
    (tmp_path / "corrections.json").write_text("not json", "utf-8")
    with pytest.raises(conversion.ConvertError, match="not JSON"):
        conversion.run(conversion.Settings(scan, tmp_path / "b.epub", tmp_path / "w",
                                           corrections=tmp_path / "corrections.json"))


def test_a_corrected_line_is_sure_and_checked():
    """No confidence: junk read in the margin with little confidence goes, the same line corrected stays. Only its
    own marks are trusted: in one paragraph, a » nothing opened stays in the corrected line and becomes a comma in
    the line OCR read."""
    body = [Line(f"این سطر شمارهٔ {i} از متن است که ادامه دارد و تمام نمی‌شود تا", (300, 600 + 80 * i, 1700, 660 + 80 * i), 95.0)
            for i in range(20)]
    junk = lambda: Line("نشان کتابخانه", (300, 100, 900, 160), 20.0)
    page = lambda *top: [Page(1, "ocr", 2000, 3000, [*top, *body])]
    assert "نشان" not in " ".join(p.text for p in build_paragraphs(page(junk())))
    pages = page(junk())
    done = corrections.apply(pages, [{"page": 1, "bbox": [300, 100, 900, 160], "text": "نشانِ کتابخانه"}])
    assert done == {"applied": 1, "differ_from_was": 0, "dropped": 0, "headings": 0, "added": 0,
                    "paragraph_breaks": 0}
    assert pages[0].lines[0].conf is None and pages[0].lines[0].checked
    assert "نشانِ کتابخانه" in " ".join(p.text for p in build_paragraphs(pages))

    pages = [Page(1, "ocr", 2000, 3000, [Line("او آمد» و نشست و", (300, 600, 1700, 660), 95.0),
                                         Line("گفت» که می‌رود و", (300, 680, 1700, 740), 95.0), *body[2:]])]
    corrections.apply(pages, [{"page": 1, "bbox": [300, 680, 1700, 740], "text": "گفت» که می‌رود و"}])
    text = build_paragraphs(pages)[0].text
    assert text.startswith("او آمد، و نشست و گفت» که می‌رود و")


def test_an_entry_makes_its_line_a_heading_that_starts_a_section(tmp_path):
    """Two stories, each title in ordinary type, sunk on its story's first page, the text right under it: read as it
    is, a title joins its story's first paragraph. Marked as headings (the text the engine's own, the same as
    `was`), each is a paragraph of its own and starts a section of the EPUB."""
    settings = cache_key(OcrSettings(reader=reader_for("auto", "scan")))
    body = lambda n: [Line(f"این سطر شمارهٔ {i} از داستان {n} است که ادامه دارد و تمام نمی‌شود تا",
                           (300, 1100 + 80 * i, 1700, 1160 + 80 * i), 95.0) for i in range(12)]
    scan, titles = tmp_path / "scan", {1: "داستان باران", 2: "داستان آفتاب"}
    (scan / "pages").mkdir(parents=True)
    for n, title in titles.items():
        page = Page(n, "ocr", 2000, 3000, [Line(title, (800, 1000, 1200, 1060), 95.0), *body(n)], settings=settings)
        (scan / "pages" / f"{n:04d}.json").write_text(rg._page_json(page.to_dict()), "utf-8")
    (scan / "source.json").write_text(json.dumps({
        "name": "b", "pdf": "b.pdf", "pages": None, "page_count": 2, "digest": "0" * 64,
        "kinds": [{"number": n, "kind": "scan", "dpi": 300} for n in titles]}), "utf-8")

    plain, text, _ = _convert(tmp_path, "plain", source=scan)
    assert plain["headings"] == 0 and "داستان باران این سطر" in text  # the title, glued to the story

    fixes = _file(tmp_path, [{"page": n, "bbox": [800, 1000, 1200, 1060], "text": t, "was": t, "heading": True}
                             for n, t in titles.items()])
    report, text, epub = _convert(tmp_path, "fixed", source=scan, corrections=fixes)
    assert report["corrections"]["headings"] == 2 and report["corrections"]["differ_from_was"] == 0
    assert report["headings"] == 2 and report["sections"] == 2
    assert "## داستان باران\n\n" in text and "## داستان آفتاب\n\n" in text
    assert epub.count("<h2") == 2  # each title a heading in the EPUB


def test_a_line_is_added_where_none_was_found(tmp_path):
    """A story's title alone on its page, which the engine found no line on, and a heading the print doesn't have
    above a page's first line: each added by an entry with its box, in its place by reading order. Without `add`
    the same entry matches no line; over a found line it is refused, the line named."""
    settings = cache_key(OcrSettings(reader=reader_for("auto", "scan")))
    body = lambda n: [Line(f"این سطر شمارهٔ {i} از داستان {n} است که ادامه دارد و تمام نمی‌شود تا",
                           (300, 400 + 80 * i, 1700, 460 + 80 * i), 95.0) for i in range(12)]
    scan = tmp_path / "scan"
    (scan / "pages").mkdir(parents=True)
    for n, lines in ((1, body(1)), (2, []), (3, body(3))):  # page 2: nothing found on it
        page = Page(n, "ocr", 2000, 3000, lines, settings=settings)
        (scan / "pages" / f"{n:04d}.json").write_text(rg._page_json(page.to_dict()), "utf-8")
    (scan / "source.json").write_text(json.dumps({
        "name": "b", "pdf": "b.pdf", "pages": None, "page_count": 3, "digest": "0" * 64,
        "kinds": [{"number": n, "kind": "scan", "dpi": 300} for n in (1, 2, 3)]}), "utf-8")
    saved = (scan / "pages" / "0002.json").read_text("utf-8")
    entries = [{"page": 3, "bbox": [800, 1500, 1200, 1560], "text": "پایان", "add": True},  # after page 3's text
               {"page": 2, "bbox": [800, 1400, 1200, 1460], "text": "داستان دوم", "heading": True, "add": True},
               {"page": 1, "bbox": [800, 200, 1200, 260], "text": "داستان اول", "heading": True, "add": True}]
    report, text, epub = _convert(tmp_path, "added", source=scan, corrections=_file(tmp_path, entries))
    assert report["corrections"]["added"] == 3 and report["corrections"]["applied"] == 3
    assert report["corrections"]["headings"] == 2 and report["headings"] == 2 and report["sections"] == 2
    paras = [p for p in text.split("\n\n") if p]
    assert paras[0] == "## داستان اول" and "داستان ۱" in paras[1]  # above the page's first line
    assert paras.index("## داستان دوم") == max(i for i, p in enumerate(paras) if "داستان ۱" in p) + 1
    assert paras[-1].endswith("پایان") and epub.count("<h2") == 2
    assert (scan / "pages" / "0002.json").read_text("utf-8") == saved  # the saved page is still the engine's

    pages = [Page(1, "ocr", 2000, 3000, body(1)), Page(2, "ocr", 2000, 3000, [])]
    with pytest.raises(corrections.CorrectionError) as e:
        corrections.apply(pages, [
            {"page": 2, "bbox": [800, 1400, 1200, 1460], "text": "داستان دوم"},  # no `add`: there is no line
            {"page": 1, "bbox": [800, 455, 1200, 475], "text": "روی خط", "add": True},  # touches the first line
            {"page": 2, "bbox": [800, 1400, 1200, 1460], "text": "داستان دوم", "add": True},
            {"page": 2, "bbox": [900, 1450, 1300, 1500], "text": "باز همان‌جا", "add": True},  # over the one added
            {"page": 9, "bbox": [800, 1400, 1200, 1460], "text": "صفحهٔ دیگر", "add": True}])
    message = str(e.value)
    assert "4 of 5" in message and "page 2, box [800, 1400, 1200, 1460]: matches no line" in message
    assert "adds a line over the found line at [300, 400, 1700, 460]" in message
    assert "adds a line over the one added at [800, 1400, 1200, 1460]" in message and "page 9" in message
    assert len(pages[0].lines) == 12 and pages[1].lines == []  # nothing changed


def test_a_page_is_cached_and_saved_without_the_mark():
    line = Line("خط", (0, 0, 10, 10), None, checked=True)
    saved = json.dumps(Page(1, "ocr", lines=[line], notes=[line]).to_dict())
    assert "checked" not in saved


def test_the_spacing_key_is_refused_with_what_to_do(tmp_path):
    path = _file(tmp_path, [{"page": 1, "bbox": [1, 2, 3, 4], "text": "x", "spacing": "as-is"}])
    with pytest.raises(corrections.CorrectionError, match="removed in 0.26.0.*leave the key out"):
        corrections.load(path)


def test_a_corrected_line_keeps_its_spaces_and_the_half_spaces_skipped_are_listed():
    """A correction is final: تر after a name is a word of its own ("wet"), and a corrected line keeps it apart, as
    every space the person gave (a line found or added). Each half-space the rules would have made in it is listed;
    the other lines still get theirs."""
    from rtlbook import halfspace

    wet = "چشمهای مینا تر بود و"
    pages = [Page(1, "ocr", 2000, 3000, [Line(wet, (300, 600, 1700, 660), 95.0),
                                         Line("خانه ها بزرگ تر بود", (300, 680, 1700, 740), 95.0)])]
    corrections.apply(pages, [{"page": 1, "bbox": [300, 600, 1700, 660], "text": wet},
                              {"page": 1, "bbox": [300, 800, 1700, 860], "text": "می رود", "add": True}])
    skipped: list[dict] = []
    assert halfspace.join_pages(pages, skipped=skipped) == 2
    assert [ln.text for ln in pages[0].lines] == [wet, "خانه\u200cها بزرگ\u200cتر بود", "می رود"]
    assert skipped == [{"page": 1, "bbox": [300, 600, 1700, 660], "words": "چشمهای مینا\u200cتر بود و"},
                       {"page": 1, "bbox": [300, 800, 1700, 860], "words": "می\u200cرود"}]


def test_the_regression_and_bench_never_take_a_corrections_file(tmp_path, monkeypatch):
    """Baselines, release records and the readers' records are the engine's own output: `rtlbook regress` (and the
    snapshot tests, which convert through it, and its readers' comparison) builds its `convert` command without
    --corrections, and neither it nor bench.py (its measures) knows of corrections at all."""
    from pathlib import Path

    from rtlbook import bench

    seen = []

    def run(cmd, **kwargs):
        seen.append(cmd)
        raise RuntimeError("stopped")

    monkeypatch.setattr(rg.subprocess, "run", run)
    for measure in (None, {}):
        with pytest.raises(RuntimeError, match="stopped"):
            rg.convert(rg.Book("b", Path("input/public-domain/b.pdf"), "1-3"), 2, source=tmp_path, work=tmp_path,
                       measure=measure)
    # the readers' comparison: the same command, with its reader
    monkeypatch.setattr(rg, "fetch", lambda book: None)
    pdf = tmp_path / "b.pdf"
    pdf.write_bytes(b"%PDF")
    monkeypatch.setattr(rg, "reader_books", lambda only=None: [rg.Book("b", pdf, "1-3")])
    monkeypatch.setattr(rg, "READER_WORK", tmp_path / "readers")
    monkeypatch.setattr(rg, "cpu_model", lambda: "X")  # platform.processor() may run a program
    assert rg.compare_readers(["ketab"], jobs=2, say=lambda s: None) == 1  # stopped
    assert len(seen) == 3 and seen[2][seen[2].index("--scan-reader") + 1] == "ketab"
    assert all("convert" in cmd and not any("corrections" in str(a) for a in cmd) for cmd in seen)
    for module in (rg, bench):
        assert "corrections" not in Path(module.__file__).read_text("utf-8")


def test_a_corrected_line_is_never_dropped_as_furniture_or_debris():
    """A line a correction gives text to is text: never taken for a running head or page number, nor dropped as
    debris (a numeral alone); only empty text drops it, or the user's own --drop-lines."""
    import re

    head, body = "سرگذشت یک شهر", "روز بعد همه به باغ رفتند و تا عصر آنجا ماندند."
    pages = [Page(n, "ocr", 2000, 3000, [Line(head, (700, 150, 1300, 210), 95.0)]
                  + [Line(body, (300, 600 + 80 * i, 1700, 660 + 80 * i), 95.0) for i in range(8)]) for n in range(1, 7)]
    pages[2].lines.append(Line("۲", (980, 1400, 1020, 1460), 95.0))  # a chapter's numeral alone
    text = lambda: "\n".join(p.text for p in build_paragraphs(pages))
    assert head not in text() and "۲" not in text()  # a running head on every page; a line with no letters
    corrections.apply(pages, [{"page": 3, "bbox": [700, 150, 1300, 210], "text": head},
                              {"page": 3, "bbox": [980, 1400, 1020, 1460], "text": "۲"}])
    assert text().count(head) == 1 and "۲" in text()  # kept, on page 3 only
    assert head not in "\n".join(p.text for p in build_paragraphs(pages, re.compile("سرگذشت")))  # --drop-lines still


def test_an_entry_settles_its_lines_paragraph_break(tmp_path):
    """"paragraph": "start" starts a paragraph where the text gave no break (the line before runs on), "continue"
    joins one where it did (the line before ends a sentence short of the margin): final, as the text is. A file that
    sets the break of a line it leaves out, or makes a heading continue a paragraph, is refused."""
    run_on = lambda i: Line(f"این سطر شمارهٔ {i} از متن است که ادامه دارد و تمام نمی‌شود تا", (300, 600 + 80 * i, 1700, 660 + 80 * i), 95.0)
    pages = lambda: [Page(1, "ocr", 2000, 3000, [run_on(0), run_on(1), run_on(2),
                                                 Line("و رفت.", (1300, 840, 1700, 900), 95.0),
                                                 run_on(4), *[run_on(i) for i in range(5, 20)]])]
    plain = build_paragraphs(pages())
    assert len(plain) == 2 and plain[0].text.endswith("و رفت.") and plain[1].text.startswith("این سطر شمارهٔ 4")
    box = lambda i: [300, 600 + 80 * i, 1700, 660 + 80 * i]
    fixed = pages()
    done = corrections.apply(fixed, [{"page": 1, "bbox": box(1), "text": fixed[0].lines[1].text, "paragraph": "start"},
                                     {"page": 1, "bbox": box(4), "text": fixed[0].lines[4].text, "paragraph": "continue"}])
    assert done["paragraph_breaks"] == 2
    paras = build_paragraphs(fixed)
    assert len(paras) == 2 and "شمارهٔ 1" not in paras[0].text and paras[1].text.startswith("این سطر شمارهٔ 1")
    assert "و رفت. این سطر شمارهٔ 4" in paras[1].text

    for entry, why in (({"text": "", "paragraph": "start"}, "leaves out"),
                       ({"text": "فصل یک", "heading": True, "paragraph": "continue"}, "heading that continues"),
                       ({"text": "سطر", "paragraph": "end"}, "isn't")):
        with pytest.raises(corrections.CorrectionError, match=why):
            corrections.load(_file(tmp_path, [{"page": 1, "bbox": box(1), **entry}]))
