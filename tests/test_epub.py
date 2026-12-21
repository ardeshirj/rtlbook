# Made-up Persian text (no book text).
import zipfile

from rtlbook.epub import ENGINE_VOCAB, BookMeta, write_epub
from rtlbook.model import Paragraph, Section


def opf(path):
    with zipfile.ZipFile(path) as z:
        return z.read("OEBPS/content.opf").decode("utf-8")


def test_the_package_says_how_the_book_was_made(tmp_path):
    sections = [Section("فصل یک", [Paragraph(["من به خانه رفتم."])])]
    engine = {"version": "0.7.0", "document": "scan", "lines_found_by": "tesseract 5.3.0 fas",
              "read_by": "parisaocr fa-0.1 onnx"}
    write_epub(tmp_path / "a.epub", BookMeta("کتاب", "نویسنده", engine=engine), sections)
    text = opf(tmp_path / "a.epub")
    assert f'prefix="rtlbook: {ENGINE_VOCAB}"' in text
    assert '<meta property="rtlbook:read-by">parisaocr fa-0.1 onnx</meta>' in text
    assert '<meta property="rtlbook:lines-found-by">tesseract 5.3.0 fas</meta>' in text

    write_epub(tmp_path / "b.epub", BookMeta("کتاب", "نویسنده"), sections)
    assert "rtlbook:" not in opf(tmp_path / "b.epub")  # nothing said, no prefix declared


def test_paragraphs_carry_their_ids(tmp_path):
    sections = [Section("فصل یک", [Paragraph(["فصل یک"], heading=True, id="p009-01"), Paragraph(["من به خانه رفتم."], id="p009-02"),
                                   Paragraph(["بدون نام."])])]
    write_epub(tmp_path / "a.epub", BookMeta("کتاب", "نویسنده"), sections)
    with zipfile.ZipFile(tmp_path / "a.epub") as z:
        text = next(z.read(n).decode() for n in z.namelist() if "p009-02" in z.read(n).decode())
    assert '<h2 id="p009-01">' in text and '<p id="p009-02">' in text and "<p>بدون نام.</p>" in text


def test_verse_keeps_its_lines(tmp_path):
    sections = [Section("فصل یک", [Paragraph(["باد آمد،", "\n", "باران زد."], verse=True, id="p012-07"),
                                   Paragraph(["دوست من", "\n", "نامه را خواندم", " ", "و رفتم."], id="p065-18")])]
    write_epub(tmp_path / "a.epub", BookMeta("کتاب", "نویسنده"), sections)
    with zipfile.ZipFile(tmp_path / "a.epub") as z:
        text = next(z.read(n).decode() for n in z.namelist() if "p012-07" in z.read(n).decode())
        css = z.read("OEBPS/css/book.css").decode()
    assert '<p id="p012-07" class="verse">باد آمد،<br/>باران زد.</p>' in text
    assert '<p id="p065-18">دوست من<br/>نامه را خواندم و رفتم.</p>' in text
    assert "p.verse" in css


def test_a_line_set_against_the_end_side_is_set_there(tmp_path):
    sections = [Section("فصل یک", [Paragraph(["باد آمد."], id="p012-07"),
                                   Paragraph(["تهران - مهر ۱۳۳۳"], end=True, id="p012-08")])]
    write_epub(tmp_path / "a.epub", BookMeta("کتاب", "نویسنده"), sections)
    with zipfile.ZipFile(tmp_path / "a.epub") as z:
        text = next(z.read(n).decode() for n in z.namelist() if "p012-08" in z.read(n).decode())
        css = z.read("OEBPS/css/book.css").decode()
    assert '<p id="p012-08" class="end">' in text and "p.end { text-align: end;" in css


def test_a_poem_is_couplets(tmp_path):
    poem = Paragraph(["باد آمد", "\t", "باران زد", "\n", "شب شد", "\t", 13, "ما رفتیم", "\n", "\t", "گل رویید"],
                     poem=True, id="p012-03")
    write_epub(tmp_path / "a.epub", BookMeta("کتاب", "نویسنده"), [Section("فصل یک", [poem])])
    with zipfile.ZipFile(tmp_path / "a.epub") as z:
        text = next(z.read(n).decode() for n in z.namelist() if "p012-03" in z.read(n).decode())
        css = z.read("OEBPS/css/book.css").decode()
    assert ('<div id="p012-03" class="poem"><p class="b"><span class="m1">باد آمد</span> '
            '<span class="m2">باران زد</span></p>') in text
    assert '<span class="m2"><span epub:type="pagebreak" role="doc-pagebreak" id="page13" aria-label="13"></span>' \
           "ما رفتیم</span>" in text
    assert '<p class="b"><span class="m2">گل رویید</span></p></div>' in text  # a second half alone keeps its column
    assert "div.poem" in css and "grid-column: 2" in css and "@media (max-width: 36em)" in css


def test_footnotes_at_the_chapter_end_linked_both_ways(tmp_path):
    from rtlbook.notes import NOTEREF, BookNote

    notes = [BookNote(3, 1, "نسخه دیگر .", True), BookNote(3, 2, "کلمه .", False), BookNote(9, 1, "دیگری .", True)]
    sections = [Section("فصل یک", [Paragraph([3, f"من به خانه{chr(NOTEREF)} رفتم."])]),
                Section("فصل دو", [Paragraph([9, f"و برگشتم{chr(NOTEREF + 2)}."])])]
    write_epub(tmp_path / "a.epub", BookMeta("کتاب", "نویسنده"), sections, notes)
    with zipfile.ZipFile(tmp_path / "a.epub") as z:
        one, two = (z.read(f"OEBPS/text/sec00{i}.xhtml").decode() for i in (1, 2))
    assert ('خانه<a epub:type="noteref" role="doc-noteref" id="ref1" href="#note1">۱</a> رفتم.' in one)
    assert ('<aside epub:type="footnote" role="doc-footnote" id="note1" class="footnote"><p>'
            '<a href="#ref1" role="doc-backlink">۱</a> - نسخه دیگر .</p></aside>') in one
    assert 'id="note2"' in one and 'href="#ref2"' not in one  # no mark found: on its page's chapter, no link back
    assert 'id="note3"' in two and 'id="note3"' not in one


def test_the_cover_is_the_cover_image_with_no_cover_page(tmp_path):
    import io

    from PIL import Image

    jpg = io.BytesIO()
    Image.new("RGB", (60, 90), "blue").save(jpg, "JPEG")
    sections = [Section("فصل یک", [Paragraph(["من به خانه رفتم."])])]
    write_epub(tmp_path / "a.epub", BookMeta("کتاب", "نویسنده", cover=(jpg.getvalue(), "image/jpeg")), sections)
    with zipfile.ZipFile(tmp_path / "a.epub") as z:
        names, text = z.namelist(), opf(tmp_path / "a.epub")
        nav, ncx = z.read("OEBPS/nav.xhtml").decode(), z.read("OEBPS/toc.ncx").decode()
    assert "OEBPS/images/cover.jpg" in names and "OEBPS/cover.xhtml" not in names
    assert 'properties="cover-image"' in text and '<meta name="cover" content="cover-image"/>' in text
    spine = text[text.index("<spine"):]
    assert "cover" not in spine and spine.index('idref="titlepage"') < spine.index('idref="sec001"')
    assert "cover" not in nav and "cover" not in ncx
