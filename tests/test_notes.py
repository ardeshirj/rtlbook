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
