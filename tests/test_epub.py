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
