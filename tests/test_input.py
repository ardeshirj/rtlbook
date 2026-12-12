from rtlbook import pdf
from rtlbook.doctype import document_type, page_kind


def test_column_gaps_split_only_where_they_line_up():
    from rtlbook.ocr import Word, split_columns

    def line(y, *spans):  # spans right to left (reading order): (x0, x1)
        return [Word(f"w{k}", x0, x1, y, y + 40, 90.0) for k, (x0, x1) in enumerate(spans)]

    verse = [line(100 * n, (900, 1000), (780, 880), (300, 400), (180, 280)) for n in range(4)]
    assert [len(part) for part in split_columns(verse)] == [2] * 8  # each couplet -> two half-lines
    prose = [line(100 * n, (900, 1000), (780, 880), (660, 760), (540, 640)) for n in range(4)]
    prose[1] = line(100, (900, 1000), (650, 880), (300, 620), (180, 280))  # one loose line
    assert [len(part) for part in split_columns(prose)] == [4] * 4
    # Tesseract's layout gives each half-line as one word: one gap a line, 1.3 line heights wide
    halves = [line(100 * n, (550, 1000), (0, 500)) for n in range(4)]
    assert [len(part) for part in split_columns(halves)] == [1] * 8
    prose = [line(100 * n, (430, 1000), (0, 400)) for n in range(4)]  # a gap under the line's height: no column
    assert [len(part) for part in split_columns(prose)] == [2] * 4


def test_slivers_are_dropped():
    from rtlbook.layout import drop_slivers
    from rtlbook.model import Line, Page

    # lines of text 100-900 wide, 60 high, 100 apart; the column's lines start at its right edge (900)
    body = [Line("سطر", (100, 100 * i, 900, 100 * i + 60), 90.0) for i in range(10)]
    tails = Line("نسب", (300, 1065, 450, 1080), 0.0)  # letters' tails under a line, between the rows
    twice = Line("خبلی", (400, 315, 450, 345), 0.0)  # within a line's box: letters that line has, found twice
    frame = Line("ا", (960, 300, 990, 360), 0.0)  # a piece of an ornamental frame beside the column
    small = Line("۱ - یادداشت", (100, 1100, 900, 1120), 85.0)  # small type, read with confidence
    number = Line("- ۷۴ -", (400, 1130, 600, 1150), 0.0)  # a page number: digits are short, and often read badly
    last = Line("نشست", (750, 1185, 900, 1200), 0.0)  # a paragraph's last word, its box cut short: where lines start
    pg = Page(1, "ocr", lines=[*body, tails, twice, frame, small, number, last])
    assert drop_slivers([pg]) == 3
    assert not {id(tails), id(twice), id(frame)} & {id(ln) for ln in pg.lines}
    assert all(ln in pg.lines for ln in (small, number, last))

    # a word of handwriting cut from its line, read with no confidence, beside the rest of the row: stays
    row = [Line("پاره دیگر", (100, 2000, 500, 2060), 10.0), Line("گهر", (520, 2005, 560, 2055), 0.0),
           Line("پاره اول", (580, 2000, 900, 2060), 10.0)]
    pg = Page(2, "ocr", lines=[*body, *row])
    assert drop_slivers([pg]) == 0


def test_document_type_follows_most_pages():
    exported = pdf.PageInfo(1, image_area=0.05, script_chars=1500)
    scanned = pdf.PageInfo(2, image_area=1.0, image_dpi=150)
    dt = document_type([page_kind(exported)] * 3 + [page_kind(scanned)])
    assert dt.kind == "exported" and dt.supported
    dt = document_type([page_kind(exported)] + [page_kind(scanned)] * 9)
    assert dt.kind == "scan" and not dt.supported and dt.dpi == 150
    assert "150 dpi" in dt.message() and "Below 200 dpi" in dt.message()
    strips = pdf.PageInfo(3, image_area=0.45)  # scanned strips pasted into a Word page
    illustrated = pdf.PageInfo(4, image_area=0.45, script_chars=1100)  # exported, with a picture
    english_header = pdf.PageInfo(5, image_area=0.3, script_chars=0)  # Persian only in the images
    assert page_kind(strips).kind == "scan" and page_kind(english_header).kind == "scan"
    assert page_kind(illustrated).kind == "exported"
