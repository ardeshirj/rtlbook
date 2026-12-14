from PIL import Image, ImageDraw

from rtlbook.model import Line, Page
from rtlbook.notes import find_notes
from rtlbook.preprocess import erase, horizontal_rules


def test_a_printed_rule_is_found_and_a_line_of_text_is_not():
    img = Image.new("L", (2000, 1000), 255)
    draw = ImageDraw.Draw(img)
    draw.rectangle((400, 300, 1300, 303), fill=0)  # a rule, with a break in it (worn type)
    draw.rectangle((700, 300, 705, 303), fill=255)
    for x in range(300, 1700, 60):  # "text": joined letters on a baseline, bodies above it, little gaps
        draw.rectangle((x, 560, x + 55, 600), fill=0)
        draw.rectangle((x, 596, x + 56, 600), fill=0)
    assert horizontal_rules(img) == [(400, 300, 1301, 304)]
    assert horizontal_rules(erase(img, horizontal_rules(img))) == []


def _page(n, lines, rules=()):
    return Page(n, "ocr", width=1000, height=1400, lines=lines, rules=list(rules))


def _text(y, text="متن کتاب در این سطر ادامه دارد و جمله تمام نمی شود", h=50):
    return Line(text, (100, y, 900, y + h), 90.0)


def test_the_notes_under_a_rule_leave_the_text():
    body = [_text(200 + 70 * i) for i in range(12)]
    notes = [Line("۱ - نسخه دیگر . ۲ - کلمه دیگر .", (300, 1120, 900, 1160), 80.0),
             Line("مانند آن . ۳ - س : کلمه .", (500, 1175, 900, 1215), 80.0)]
    plain = [_page(n, [_text(200 + 70 * i) for i in range(14)]) for n in (2, 3)]
    pages = [_page(1, body + notes, rules=[(300, 1100, 900, 1104)])] + plain
    assert find_notes(pages) == 1
    assert pages[0].notes == notes and pages[0].lines == body
    assert all(not p.notes for p in plain)


def test_two_signs_of_three():
    def page(last, rules=()):
        return [_page(1, [_text(200 + 70 * i) for i in range(12)] + [last], rules)] + \
            [_page(n, [_text(200 + 70 * i) for i in range(13)]) for n in (2, 3)]

    numbered, small = "۱ - نسخه دیگر .", 38
    pages = page(_text(1120, numbered, h=small))  # no rule: smaller type, and numbered
    assert find_notes(pages) == 1
    pages = page(_text(1120, numbered), rules=[(300, 1100, 900, 1104)])  # a rule, numbered, the text's own size
    assert find_notes(pages) == 1
    pages = page(_text(1120, "پایان فصل"), rules=[(300, 1100, 900, 1104)])  # a rule alone: a section's end
    assert find_notes(pages) == 0
    pages = page(_text(1120, numbered))  # a numbered line alone: a list in the text
    assert find_notes(pages) == 0


def test_a_block_split_into_its_notes():
    from rtlbook.notes import split_notes

    def split(*texts):
        return [(n.number, n.text) for n in split_notes([Line(t, (0, 0, 1, 1), 80.0) for t in texts])]

    # several to a line, one stuck to the word before, one over two lines, a number in a note's own text
    assert split("۱ - نسخه دیگر و۲ - کلمه . ۳ - باب ۲ از کتاب", "آمده است . ۴ - س : کلمه .") == [
        (1, "نسخه دیگر و"), (2, "کلمه ."), (3, "باب ۲ از کتاب آمده است ."), (4, "س : کلمه .")]
    # OCR's misreadings: ۱ with its dash lost, ه for ۵, ۲ again for ۳, ۰ for a dash
    assert [n for n, _ in split("۱ کلمه . ۲ - دیگر . ۲ - سوم . ۴ - چهارم . ه - پنجم . ۶ ۰ ششم .")] == [1, 2, 3, 4, 5, 6]
    # the end of a note from the page before, before the first number
    assert split("ادامه از پیش . ۱ - کلمه .") == [(None, "ادامه از پیش ."), (1, "کلمه .")]
    # a number printed (or read) twice, with a gap before it: the first is the missing one
    assert [n for n, _ in split("۱ - یک . ۲ - دو . ۴ - چهار . ۴ - پنج . ۶ - شش . ۸ - هشت .")] == [1, 2, 3, 4, 6, 8]


def test_note_marks_in_the_text():
    from rtlbook.notes import NOTEREF, mark_refs

    head = Line("- ۲۸ - باب اول ۳", (300, 100, 700, 140), 80.0)  # a running head with its page number
    lines = [head, _text(200, "بهر یک از سایر بندگان ۱حواشی خدمتی متعین۲ است"),
             _text(270, "که در سال ۹ آمد و هندوستان ۳ در فضایل"), _text(340, "۴ آغاز سطر")]
    notes = [Line("۱ - بندگان و . ۲ - معین . ۳ - هند . ۴ - آغاز .", (300, 1120, 900, 1160), 80.0)]
    page = _page(1, lines, rules=[(300, 1100, 900, 1104)])
    page.notes = notes
    book = mark_refs([page])
    ref = lambda n: chr(NOTEREF + n - 1)
    assert [b.number for b in book] == [1, 2, 3, 4] and all(b.referenced for b in book)
    assert page.lines[0] is head  # its ۳ is no mark
    assert page.lines[1].text == f"بهر یک از سایر بندگان{ref(1)} حواشی خدمتی متعین{ref(2)} است"
    assert page.lines[2].text == f"که در سال ۹ آمد و هندوستان{ref(3)} در فضایل"  # no note ۹: a real number
    assert page.lines[3].text == f"{ref(4)}آغاز سطر"


def test_a_footer_repeated_on_every_page_is_no_note():
    """A download site's address stamped at the foot of a scan's pages, read by a reader that reads Latin: neither a
    note itself nor, with a rule above the text's last line, a sign that makes notes of that line."""
    footer = lambda: Line("PDF.example.org", (420, 1330, 580, 1355), 85.0)
    ruled = _page(1, [_text(200 + 70 * i) for i in range(12)] + [_text(1150), footer()], rules=[(300, 1100, 700, 1104)])
    body = [_text(200 + 70 * i) for i in range(12)]
    notes = [Line("۱ - نسخه دیگر . ۲ - کلمه دیگر .", (300, 1220, 900, 1260), 80.0)]
    noted = _page(2, body + notes + [footer()], rules=[(300, 1200, 900, 1204)])
    plain = [_page(n, [_text(200 + 70 * i) for i in range(14)] + [footer()]) for n in range(3, 8)]
    assert find_notes([ruled, noted] + plain) == 1
    assert not ruled.notes and len(ruled.lines) == 14
    assert noted.notes == notes and noted.lines[-1].text == "PDF.example.org"


def test_a_short_note_repeated_on_page_after_page_stays_a_note():
    pages = []
    for n in range(1, 6):
        note = Line("۱ - همان .", (600, 1220, 900, 1260), 80.0)
        pages.append(_page(n, [_text(200 + 70 * i) for i in range(12)] + [note], rules=[(300, 1200, 900, 1204)]))
    assert find_notes(pages) == 5
    assert all(len(p.notes) == 1 for p in pages)
