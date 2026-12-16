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


def test_rows_of_ink_no_line_covers_are_found_again():
    from PIL import Image, ImageDraw

    from rtlbook.ocr import Word
    from rtlbook.finders import _rows_joined, missed_rows

    # five lines of "print" 60 high, 100 apart; the layout found all but the third
    img = Image.new("L", (1000, 600), 255)
    draw = ImageDraw.Draw(img)
    for i in range(5):
        draw.rectangle((100, 20 + 100 * i, 900, 80 + 100 * i), fill=0)
    draw.rectangle((500, 290, 510, 300), fill=0)  # a dot under the third line's ink, beside it
    draw.rectangle((40, 0, 50, 600), fill=0)  # a scan's dark edge, outside the text's column
    boxes = [(100, 20 + 100 * i, 900, 80 + 100 * i) for i in (0, 1, 3, 4)]
    assert missed_rows(img, boxes, 60) == [(220, 281)]
    assert missed_rows(img, boxes + [(100, 220, 900, 280)], 60) == []  # every line found: none
    # dots and tails just outside a line's box are its own, not a line missed
    draw.rectangle((300, 82, 320, 92), fill=0)
    assert missed_rows(img, boxes + [(100, 220, 900, 280)], 60) == []

    # on a strip of one line alone, the layout can give its words as lines of their own: one row, right to left
    words = [[Word("", x, x + 80, 220 + k, 280 - k, 0.0)] for k, x in enumerate((100, 700, 400))]
    assert [[w.x0 for w in ln] for ln in _rows_joined(words)] == [[700, 400, 100]]

    # a line read raw (one box) is cut into its words at gaps in its ink: a couplet's halves, apart by a gutter
    from rtlbook.finders import _ink_words

    strip = Image.new("L", (1000, 100), 255)
    sd = ImageDraw.Draw(strip)
    for x0, x1 in ((100, 300), (310, 450), (600, 900)):  # two words close together, then a gutter, then a half-line
        sd.rectangle((x0, 20, x1, 80), fill=0)
    raw = [Word("", 100, 1000, 200, 300, 0.0)]  # on the page, the strip's top at 200: the strip's whole height
    assert [(w.x0, w.x1, w.y0, w.y1) for w in _ink_words(strip, raw, 0, 200, 60)] == [(600, 901, 220, 281),
                                                                                     (100, 451, 220, 281)]


def test_a_line_lost_by_every_layout_mode_is_read_raw():
    from PIL import Image, ImageDraw

    from rtlbook.finders import _with_missed
    from rtlbook.ocr import Word

    img = Image.new("L", (1000, 400), 255)
    draw = ImageDraw.Draw(img)
    for i in range(3):
        draw.rectangle((100, 20 + 100 * i, 900, 80 + 100 * i), fill=0)
    draw.rectangle((0, 0, 40, 400), fill=0)  # a scan's dark edge, outside the text's column
    found = [[Word("", 100, 901, 20 + 100 * i, 81 + 100 * i, 0.0)] for i in (0, 2)]
    seen = []

    def words_of(strip, psm):  # the strip of the lost line (its ink at rows 120-180 of the page)
        seen.append(strip.size)
        if psm == 4:
            return [[Word("", 300, 312, 70, 79, 0.0)]]  # a speck, no line: the next mode is tried
        if psm != 13:
            return []  # no layout mode finds it
        if read:  # the page route reads it: words with text, kept as read (strip coordinates: the column from x 82)
            return [[Word("دو", 438, 818, 18, 79, 90.0), Word("یک", 18, 398, 18, 79, 90.0)]]
        return [[Word("", 0, strip.width, 0, strip.height, 0.0)]]  # a raw line's box: the whole strip

    read = True
    lost = [ln for ln in _with_missed(words_of, img, found) if ln not in found]
    assert [[w.text for w in ln] for ln in lost] == [["دو", "یک"]]
    assert seen[0] == (919 - 82, 199 - 102)  # the strip: the text's column and the row, a little more around them
    read = False
    lost = [ln for ln in _with_missed(words_of, img, found) if ln not in found]
    assert [[(w.x0, w.y0, w.x1, w.y1) for w in ln] for ln in lost] == [[(100, 120, 901, 181)]]  # its ink alone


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
