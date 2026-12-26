"""Contents pages found by their layout, and the titles they name (contents.py). All text is made up."""

from rtlbook.contents import contents_pages, locate
from rtlbook.model import Line, Page
from rtlbook.text import build_paragraphs

BODY = "این سطری است که تا انتهای خط ادامه دارد و جمله هنوز تمام نشده"
TITLES = ["باغ انار", "سفر دریا", "خواب زمستان", "کوچهٔ بن‌بست", "چراغ کهنه", "مرغ سپید", "پل چوبی", "نان گندم",
          "شهر خاموش", "آسیاب بادی", "قفل زنگ‌زده", "فانوس قرمز", "میهمان ناخوانده", "ساعت دیواری", "گلدان شکسته",
          "برف تابستان", "پنجرهٔ رو به حیاط", "صندوق مادربزرگ", "کلاغ لنگ", "جادهٔ خاکی"]
SHIFT = 3  # the PDF's page less the print's


def _line(text, y, x0=100, x1=900, conf=90.0, h=40):
    return Line(text, (x0, y, x1, y + h), conf)


def _contents(titles=TITLES, numbers=None, names=(), n=1, head=None):
    """A contents page as line finding gives it: a title at the right, its number far left, a line each."""
    numbers = numbers or [10 + 2 * i for i in range(len(titles))]
    lines = [_line(head[0], 60, 700), _line(str(head[1]), 60, 100, 130)] if head else []
    for i, (t, k) in enumerate(zip(titles, numbers)):
        y = 260 + 55 * i
        lines.append(_line(t, y, 600))
        if i in names:
            lines.append(_line("نام نویسنده", y, 300, 450))
        lines.append(_line(str(k), y, 100, 150))
    return Page(n, "ocr", width=1000, height=1500, lines=lines)


def _body(titles=TITLES, first=10, shift=SHIFT, wrapped=()):
    """Two pages a title: its opening page (the title no bigger than the text, nor numbered), then one of text."""
    pages = []
    for i, t in enumerate(titles):
        n = first + 2 * i + shift
        a, _, b = t.partition(" ")
        top = [_line(a, 260, 420, 580), _line(b, 380, 420, 580)] if i in wrapped else [_line(t, 300, 420, 580)]
        for k, extra in ((n, top), (n + 1, [])):
            lines = extra + [_line(BODY, 440 + 55 * j) for j in range(14)] + [_line(f"پایان {TITLES[(k * 7) % 20][:3]}.", 1230, 700)]
            pages.append(Page(k, "ocr", width=1000, height=1500, lines=lines))
    return pages


def _headings(pages):
    return [p.text for p in build_paragraphs(pages) if p.heading]


def test_a_long_contents_page_with_its_numbers_apart_gives_the_books_headings():
    pages = [_contents()] + _body()
    assert [len(e) for e in contents_pages(pages).values()] == [20]
    assert _headings(pages) == TITLES


def test_each_entry_stays_on_its_own_line_with_its_name_and_number():
    paras = build_paragraphs([_contents(names={1, 4})] + _body(titles=["متن دیگر"] * 20))  # no title found
    first = [p.text for p in paras if p.id.startswith("p001")]
    assert len(first) == 20 and first[0] == "باغ انار 10" and first[1] == "سفر دریا نام نویسنده 12"
    assert not any(p.heading or p.poem or p.end for p in paras if p.id.startswith("p001"))


def _entry_paras(pages):
    return [p for p in build_paragraphs(pages) if p.id.startswith("p001")]


def test_a_found_title_is_linked_without_its_page_number(tmp_path):
    import zipfile

    from rtlbook.epub import BookMeta, write_epub
    from rtlbook.pipeline import split_sections

    body = _body()
    body[4].lines[0] = _line("چیز دیگری", 300, 420, 580)  # the third title isn't in the text
    paras = build_paragraphs([_contents(names={1})] + body)
    first = [p for p in paras if p.id.startswith("p001")]
    assert [p.text for p in first[:4]] == ["باغ انار", "سفر دریا نام نویسنده", "خواب زمستان 14", "کوچهٔ بن‌بست"]
    ids = {p.id: p.text for p in paras if p.heading}
    assert first[2].link is None and [ids[p.link[0]] for p in first if p.link] == TITLES[:2] + TITLES[3:]
    write_epub(tmp_path / "a.epub", BookMeta("کتاب", "نویسنده"), split_sections(paras))
    with zipfile.ZipFile(tmp_path / "a.epub") as z:
        files = {n.rsplit("/", 1)[1]: z.read(n).decode() for n in z.namelist() if "/sec" in n}
    page = files["sec001.xhtml"]
    target, at = first[1].link[0], next(n for n, t in files.items() if f'<h2 id="{first[1].link[0]}">' in t)
    assert f'<a href="{at}#{target}">سفر دریا</a> نام نویسنده</p>' in page and page.count("<a href") == 19


def test_leaders_go_with_the_number_and_a_corrected_line_keeps_its_text():
    page = Page(1, "ocr", width=1000, height=1500, lines=[
        _line(f"{t} ........ {10 + 2 * i}", 260 + 55 * i) for i, t in enumerate(TITLES)])
    page.lines[2].checked = True
    first = _entry_paras([page] + _body())
    assert [p.text for p in first[:4]] == ["باغ انار", "سفر دریا", "خواب زمستان........ 14", "کوچهٔ بن‌بست"]
    assert all(p.link for p in first)


def test_a_misread_number_is_placed_between_its_neighbours():
    numbers = [10 + 2 * i for i in range(20)]
    numbers[5], numbers[11] = 2320, 3
    assert _headings([_contents(numbers=numbers)] + _body()) == TITLES


def test_a_title_over_two_lines_is_one_heading():
    assert _headings([_contents()] + _body(wrapped={2, 7})) == TITLES


def test_a_contents_pages_running_head_and_number_are_left_out():
    page = _contents(n=8, head=("سیاههٔ کتاب", 8 - SHIFT))
    paras = build_paragraphs([page] + _body())
    assert "سیاههٔ" not in " ".join(p.text for p in paras) and len([p for p in paras if p.id.startswith("p008")]) == 20


def test_a_titles_words_elsewhere_are_the_texts():
    pages = [_contents()] + _body()
    pages[9].lines.insert(3, _line("باغ انار", 470, 700))  # pages after its story: a short line of the text
    assert _headings(pages) == TITLES


def test_a_corrected_title_keeps_its_text():
    pages = [_contents()] + _body()
    pages[1].lines[0] = Line("باغ انارها", (420, 300, 580, 340), None, checked=True)
    assert _headings(pages)[0] == "باغ انارها"


def test_an_entry_in_one_line_needs_its_leaders():
    page = lambda sep: Page(1, "ocr", width=1000, height=1500, lines=[
        _line(f"{t}{sep}{10 + 2 * i}", 260 + 55 * i) for i, t in enumerate(TITLES)])
    assert _headings([page(" ........ ")] + _body()) == TITLES
    assert contents_pages([page(" ")]) == {}  # lines of text that end in numbers


def test_pages_that_only_look_a_little_like_contents_are_not():
    couplets = [ln for i in range(10) for ln in (_line("نیمهٔ نخست بیت", 260 + 55 * i, 550), _line("نیمهٔ دوم بیت", 260 + 55 * i, 100, 450))]
    prose = [_line(BODY + (" 13" if i % 5 == 0 else ""), 260 + 55 * i) for i in range(18)]
    shuffled = _contents(TITLES[:8], [90, 14, 70, 12, 50, 8, 30, 5])
    for page in (Page(1, "ocr", width=1000, height=1500, lines=couplets),
                 Page(1, "ocr", width=1000, height=1500, lines=prose), shuffled, _contents(TITLES[:3])):
        assert contents_pages([page]) == {}


def test_titles_not_in_the_text_change_nothing_and_no_page_is_changed():
    pages = [_contents()] + _body(titles=["متن دیگر"] * 20)
    assert locate(pages, contents_pages(pages)) is pages
    book = [_contents()] + _body()
    build_paragraphs(book)
    assert not any(ln.heading for p in book for ln in p.lines)  # cached pages stay the engine's reading
