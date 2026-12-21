# Words below are made-up Persian lines, chosen for these tests (no book text).
from rtlbook.model import Line, Page
from rtlbook.text import build_paragraphs

W, H = 2000, 3000
EDGE = 1700  # verse set flush right here
LINE = 80  # a line's height
STARTS = (1150, 1250, 1100, 1300)  # ragged starts


def stanza(top: int, words: list[str]) -> list[Line]:
    """Four lines of verse, flush right, ragged at the left, 30 apart."""
    return [Line(w, (STARTS[i % 4], top + i * (LINE + 30), EDGE, top + i * (LINE + 30) + LINE), 95.0)
            for i, w in enumerate(words)]


POEM = ["باد آمد و رفت از اینجا", "باران زد به روی کوه", "شب شد و ما رفتیم", "روز آمد و خورشید"]
MORE = ["دریا آرام و آبی بود", "ماهی کوچک شنا کرد", "موج آمد و رفت", "ساحل خالی ماند"]


def poem_page(n: int = 1) -> Page:
    title = Line("دریای آرام", (1400, 250, EDGE, 250 + LINE + 40), 95.0)
    ornament = Line("ف", (1600, 420, 1640, 450), 0.0)  # a small square under the title, read as a letter
    lines = [title, ornament, *stanza(2000, POEM), *stanza(2000 + 4 * (LINE + 30) + 200, MORE)]
    return Page(n, "ocr", width=W, height=H, lines=lines)


def test_without_the_option_nothing_changes():
    paras = build_paragraphs([poem_page()])
    assert not any(p.verse for p in paras) and not any("\n" in p.text for p in paras)


def test_lines_stanzas_title_and_no_ornament():
    paras = build_paragraphs([poem_page()], verse=True)
    assert [p.heading for p in paras] == [True, False, False]
    assert paras[0].text == "دریای آرام"  # the title, without the ornament under it
    assert paras[1].verse and paras[1].text.split("\n") == POEM
    assert paras[2].verse and paras[2].text.split("\n") == MORE  # a gap taller than a line: a new stanza


def test_a_new_page_starts_a_new_stanza():
    a = Page(1, "ocr", width=W, height=H, lines=stanza(300, POEM))
    b = Page(2, "ocr", width=W, height=H, lines=stanza(300, MORE))
    paras = build_paragraphs([a, b], verse=True)
    assert [p.text.split("\n") for p in paras] == [POEM, MORE]


def test_justified_prose_stays_prose():
    prose = [Line(f"سطر پر شماره {i} ادامه دارد و", (300, 300 + 110 * i, EDGE, 380 + 110 * i), 95.0)
             for i in range(8)] + [Line("پایان شد.", (1200, 1180, EDGE, 1260), 95.0)]
    paras = build_paragraphs([Page(1, "ocr", width=W, height=H, lines=prose)], verse=True)
    assert len(paras) == 1 and not paras[0].verse and "\n" not in paras[0].text


def test_a_long_line_of_verse_and_a_place_under_the_poem():
    lines = stanza(300, POEM)
    lines[2] = Line("شب شد و ما رفتیم تا آن سوی دشت‌های دور و دراز", (400, lines[2].bbox[1], EDGE, lines[2].bbox[3]), 95.0)
    place = Line("تهران - پاییز", (300, 900, 700, 950), 95.0)  # set to the left, under the poem
    paras = build_paragraphs([Page(1, "ocr", width=W, height=H, lines=[*lines, place])], verse=True)
    assert paras[0].verse and len(paras[0].text.split("\n")) == 4  # wider than the others, still a line of verse
    assert paras[-1].text == "تهران - پاییز" and not paras[-1].heading and not paras[-1].verse


def test_a_line_found_in_two_pieces_is_joined_right_first():
    lines = stanza(300, POEM)
    x0, y0, x1, y1 = lines[1].bbox
    left = Line("کوه", (x0, y0, x0 + 150, y1), 95.0)  # the line's end, found first
    right = Line("باران زد به روی", (x0 + 160, y0, x1, y1), 95.0)
    lines[1:2] = [left, right]
    paras = build_paragraphs([Page(1, "ocr", width=W, height=H, lines=lines)], verse=True)
    assert paras[0].text.split("\n")[1] == "باران زد به روی کوه"


def test_a_corrected_line_is_not_joined_to_a_piece_beside_it():
    """A corrected line is final: a piece found beside it on its row isn't joined into it, nor it into the piece
    (the person's text already has, or leaves out, what the piece read)."""
    lines = stanza(300, POEM)
    x0, y0, x1, y1 = lines[1].bbox
    left = Line("کوه", (x0, y0, x0 + 150, y1), 95.0)
    right = Line("باران زد به روی کوه", (x0 + 160, y0, x1, y1), None, checked=True)
    lines[1:2] = [left, right]
    text = "\n".join(p.text for p in build_paragraphs([Page(1, "ocr", width=W, height=H, lines=lines)], verse=True))
    assert "باران زد به روی کوه" in text and "باران زد به روی کوه کوه" not in text
