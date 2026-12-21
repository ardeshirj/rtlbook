# All Persian sentences below are synthetic, written for these tests (no book text).
from rtlbook.model import Line, Page
from rtlbook.model import Paragraph
from rtlbook.text import (
    CommaFix, build_paragraphs, detect_comma_misreads, fix_misread_commas, fix_unopened_guillemets, normalize_text,
)

W = 1000  # page width for synthetic OCR lines


def line(text, x0, conf=90.0):
    return Line(text, (x0, 0, 900, 10), conf)


def page(n, *lines):
    return Page(n, "ocr", width=W, height=1400, lines=list(lines))


def test_normalize_arabic_letters():
    assert normalize_text("مي  گويم كه") == "می گویم که"


def test_wrapped_lines_join_and_dialogue_splits():
    pages = [
        page(1,
             line("امروز صبح زود از خانه بیرون رفتم و تا ایستگاه قطار پیاده رفتم. قطار", 100),  # full width
             line("دیر کرد. هوا سرد", 600),
             line("سارا- بیا زودتر برویم. اگر دیر برسیم باید", 100),
             line("خیلی صبر کنیم", 700),
             line("علی- رسیدیم؟", 750),
             line("سارا با لبخند- نگران شدی؟", 700),
             *[line(f"سطر پر شماره {i} ادامه دارد", 100) for i in range(20)]),
    ]
    paras = build_paragraphs(pages)
    texts = [p.text for p in paras]
    assert texts[0].startswith("امروز صبح") and texts[0].endswith("هوا سرد")
    assert texts[1].startswith("سارا- بیا") and texts[1].endswith("خیلی صبر کنیم")
    assert texts[2] == "علی- رسیدیم؟"
    assert texts[3] == "سارا با لبخند- نگران شدی؟"
    assert paras[0].segments[0] == 1  # page marker before first text
    # each paragraph is named by its first line: page 1, lines 1, 3, 5 and 6
    assert [p.id for p in paras[:4]] == ["p001-01", "p001-03", "p001-05", "p001-06"]


def test_a_paragraph_from_checked_lines_is_named_by_its_set_line():
    first, second = line("امروز صبح زود از خانه بیرون رفتم.", 600), line("هوا سرد بود.", 600)
    first.id, second.id = "p057-16", "p057-17"
    assert [p.id for p in build_paragraphs([page(57, first, second)], ocr_fixes=False)] == ["p057-16", "p057-17"]


def test_paragraph_continues_across_page_break():
    body = [line(f"سطر پر شماره {i} ادامه دارد", 100) for i in range(20)]
    pages = [page(1, *body, line("و او گفت که فردا", 500)), page(2, line("خواهد آمد.", 700))]
    last = build_paragraphs(pages)[-1]
    assert last.text.endswith("و او گفت که فردا خواهد آمد.")
    assert 2 in last.segments


def test_verb_prefix_broken_at_line_end_joins_with_half_space():
    body = [line(f"سطر پر شماره {i} ادامه دارد", 100) for i in range(20)]
    pages = [page(1, *body, line("و هر روز به آنجا می-", 100), line("رفتم و او نمی-", 100)),
             page(2, line("دانست که او آمده است.", 700))]
    last = build_paragraphs(pages)[-1]
    assert last.text.endswith("و هر روز به آنجا می\u200cرفتم و او نمی\u200cدانست که او آمده است.")
    assert 2 in last.segments  # the page break inside the word keeps its marker


def test_debris_lines_dropped():
    pages = [page(1, line("|", 100, 30.0), line("ی", 100, 26.8), line("متن اصلی.", 500))]
    assert [p.text for p in build_paragraphs(pages)] == ["متن اصلی."]


def test_comma_fix_only_when_book_lacks_real_commas():
    misread = [page(1, *[line(f"دخترم{i}» بیا اینجا ببین چه خبر شده دخترمء ببین", 100) for i in range(6)])]
    fix = detect_comma_misreads(misread)
    assert fix == CommaFix(hamza=True)
    assert fix_misread_commas("بیا اینجا دخترمء ببین", fix) == "بیا اینجا دخترم، ببین"
    assert fix_misread_commas("اجزاء بدن", fix) == "اجزاء بدن"

    correct = [page(1, *[line("گفت، «بیا» و رفت، سپس برگشت، و گفت.", 100) for _ in range(6)])]
    assert detect_comma_misreads(correct) == CommaFix()


def test_latin_comma_between_persian_words_is_a_persian_comma():
    fix = CommaFix(latin=True)
    assert fix_misread_commas("تو کوچه, چه سوز بدی", fix) == "تو کوچه، چه سوز بدی"
    assert fix_misread_commas("گفت,«بیا»", fix) == "گفت، «بیا»"
    assert fix_misread_commas("انگار تو کوچه,", fix) == "انگار تو کوچه،"  # at a line's end, the sentence goes on
    assert fix_misread_commas("هزار و ۱,۰۰۰ تومان", fix) == "هزار و ۱,۰۰۰ تومان"  # a number's comma stays
    assert fix_misread_commas("Hello, world و سلام", fix) == "Hello, world و سلام"  # Latin text keeps its own
    assert fix_misread_commas("تو کوچه, چه", CommaFix()) == "تو کوچه, چه"  # off for checked text (--corrections)


def test_no_gap_between_a_mark_and_its_word():
    from rtlbook.text import close_marks

    assert close_marks("گفت : « بیا اینجا » و رفت .") == "گفت: «بیا اینجا» و رفت."
    assert close_marks("چه شده ؟ هیچ !") == "چه شده؟ هیچ!"
    assert close_marks("و رفت ...") == "و رفت..."
    assert close_marks("سال ۱۳۱۱ - تهران") == "سال ۱۳۱۱ - تهران"  # a dash between words keeps its spaces
    # across a line break: a line that starts with a mark, one that ends with «
    pages = [page(1, line("او گفت", 100), line(". بعد گفت «", 100), line("فردا می آیم» و رفت.", 700))]
    assert build_paragraphs(pages)[0].text == "او گفت. بعد گفت «فردا می آیم» و رفت."
    # a comma before a closing mark: the paragraph's comma fix adds no space back where a line had none
    p = Paragraph(["«بیا اینجا،» و رفت،!"])
    fix_unopened_guillemets(p)
    assert p.text == "«بیا اینجا،» و رفت،!"


def test_one_ezafe_form():
    # U+06C0, and heh + ZWNJ + hamza, become heh + hamza above: a book never mixes the two forms
    assert normalize_text("خان\u06c0 من و خانه\u200c\u0654 او و خانه\u0654 ما") == "خانه\u0654 من و خانه\u0654 او و خانه\u0654 ما"


def test_repeated_quote_marks_dropped():
    from rtlbook.text import drop_repeated_quotes

    def run(*segments):
        p = Paragraph(list(segments))
        drop_repeated_quotes(p)
        return p.text

    # verse, « at every line's start, closed on the last line or never: the repeats go, no » is added
    assert run("«باد آمد،", " ", "«باران زد،", " ", 7, "«شب شد.»") == "«باد آمد، باران زد، شب شد.»"
    assert run("«باد آمد،", " ", "«باران زد،", " ", "«شب شد.") == "«باد آمد، باران زد، شب شد."
    # a nested quote on a line doesn't end the run; an annotation's private-use marks at a line's start are skipped
    assert run("«او «تو» گفت،", " ", "\ue000«و\ue001 رفت»") == "«او «تو» گفت، \ue000و\ue001 رفت»"
    # dialogue turns: after a sentence's end a « opens a new quotation (its » misread here)
    assert run("«کجا رفتی؟", " ", "«خانه بودم.»") == "«کجا رفتی؟ «خانه بودم.»"
    # ...and so after a sentence's end followed by a footnote's mark (plane 15's private use area)
    assert run("«کجا رفتی؟\U000f0000", " ", "«خانه بودم.»") == "«کجا رفتی؟\U000f0000 «خانه بودم.»"
    # a closed quotation, then another on the next line
    assert run("«بیا»", " ", "«برو»") == "«بیا» «برو»"
    # two lines with «, then the quotation goes on without: two printed paragraphs joined (a letter's greeting)
    assert run("«دوست من", " ", "«نامه را خواندم،", " ", "و خوشحال شدم.") == "«دوست من «نامه را خواندم، و خوشحال شدم."
    # three or more lines are the habit even where a later line's « was lost (OCR), and the print closes it later
    assert run("«یک،", " ", "«دو،", " ", "«سه،", " ", "چهار.»") == "«یک، دو، سه، چهار.»"
    # a « inside a line, or a line without one in between, is left alone
    assert run("او گفت «بیا،", " ", "«برو»") == "او گفت «بیا، «برو»"


def test_verse_keeps_its_lines():
    # a page of prose, full lines from the right edge (900) to the left (100), with a poem set in, indented and short
    prose = [Line(f"سطر پر شماره {i} ادامه دارد", (100, 40 * i, 900, 40 * i + 30), 90.0) for i in range(4, 12)]
    poem = [Line(t, (400, y, 800, y + 30), 90.0) for t, y in (("باد آمد،", 500), ("باران زد،", 540), ("شب شد.", 580))]
    after = [Line("و ما رفتیم.", (100, 620, 860, 650), 90.0), Line("سطر پر دیگری ادامه دارد", (100, 660, 900, 690), 90.0)]
    paras = build_paragraphs([page(1, *prose, line("او خواند:", 300), *poem, *after)], ocr_fixes=False)
    verse = next(p for p in paras if "باد" in p.text)
    assert verse.text == "باد آمد،\nباران زد،\nشب شد." and verse.verse
    assert not any(p.verse or "\n" in p.text for p in paras if p is not verse)
    # a prose paragraph's first line is inset but the next starts at the right edge: joined as before
    assert any("ادامه دارد سطر" in p.text for p in paras)


def test_verse_across_a_page_and_not_side_by_side():
    def body(top):
        return [Line(f"سطر پر {i}", (100, top + 40 * i, 900, top + 40 * i + 30), 90.0) for i in range(8)]
    # the poem starts at the foot of one page and goes on at the top of the next
    a = Page(1, "ocr", width=W, height=1400, lines=[*body(250), Line("او خواند:", (300, 570, 900, 600), 90.0),
                                                     Line("باد آمد،", (400, 610, 800, 640), 90.0)])
    # the halves of a couplet side by side (one row) stay joined: right half first, as reading order puts them
    b = Page(2, "ocr", width=W, height=1400, lines=[
        Line("باران زد،", (400, 250, 800, 280), 90.0), Line("شب شد،", (540, 290, 860, 320), 90.0),
        Line("نیمه دوم", (140, 290, 460, 320), 90.0), *body(400)])
    paras = build_paragraphs([a, b], ocr_fixes=False)
    assert any(p.text == "باد آمد،\nباران زد،" and p.verse for p in paras)
    # the halves of a couplet side by side (one row) are a couplet: right half first, as reading order puts them
    assert any(p.text == "شب شد،\tنیمه دوم" and p.poem and not p.verse for p in paras)


def _couplet_page(n, top, couplets, title=None, body=0):
    """A page of couplets in two columns: right half-lines 560-900, left 100-440 (a gutter of 120), 40 apart."""
    lines = [Line(f"سطر پر نثر {i} ادامه دارد", (100, 100 + 40 * i, 900, 130 + 40 * i), 90.0) for i in range(body)]
    y = top
    if title:
        lines.append(Line(title, (440, y, 560, y + 30), 90.0))
        y += 60
    for right, left in couplets:
        if right:
            lines.append(Line(right, (560, y, 900, y + 30), 90.0))
        if left:
            lines.append(Line(left, (100, y, 440, y + 30), 90.0))
        y += 40
    return Page(n, "ocr", width=W, height=1400, lines=lines)


def test_couplets_make_a_poem_across_pages():
    from rtlbook.layout import reading_order
    a = _couplet_page(1, 200, [("باد آمد", "باران زد"), ("شب شد", "ما رفتیم"), ("گل رویید", "بهار آمد")])
    b = _couplet_page(2, 200, [("دل خوش شد", "جان خندید"), ("سخن گفتیم", None), ("آب روان", "سبزه دمید"),
                               ("ماه آمد", "شب رفت")])
    b.lines.append(Line(".", (100, 262, 104, 270), 88.0))  # a speck between a couplet and the half-line alone
    for pg in (a, b):
        pg.lines = reading_order(pg.lines)
    [poem] = build_paragraphs([a, b], ocr_fixes=False)
    assert poem.poem and not poem.verse and not poem.heading
    assert poem.text == ("باد آمد\tباران زد\nشب شد\tما رفتیم\nگل رویید\tبهار آمد\n"
                         "دل خوش شد\tجان خندید\nسخن گفتیم\nآب روان\tسبزه دمید\nماه آمد\tشب رفت")  # a half-line alone stays one
    assert [len(c[0]) and len(c[1]) for c in poem.couplets()].count(0) == 1
    assert 2 in poem.couplets()[3][0]  # the second page starts in the fourth couplet


def test_a_title_over_couplets_and_prose_after():
    from rtlbook.layout import reading_order
    pg = _couplet_page(1, 200, [("باد آمد", "باران زد"), ("شب شد", "ما رفتیم"), ("گل رویید", "بهار آمد")],
                       title="حکایت")
    pg.lines += [Line("و ما همه به خانه رفتیم و نشستیم و چای", (100, 400, 900, 430), 90.0),
                 Line("سطر پر دیگری ادامه دارد", (100, 440, 900, 470), 90.0)]
    pg.lines = reading_order(pg.lines)
    paras = build_paragraphs([pg], ocr_fixes=False)
    assert [(p.heading, p.poem) for p in paras] == [(True, False), (False, True), (False, False)]
    assert paras[0].text == "حکایت"


def test_prose_with_a_wide_gap_is_no_couplet():
    # one line of prose read in two pieces (each wider than half the column) stays prose
    lines = [Line(f"سطر پر نثر {i} ادامه دارد", (100, 100 + 40 * i, 900, 130 + 40 * i), 90.0) for i in range(8)]
    lines[3:4] = [Line("نیمی از سطری بلند و پر", (420, 220, 900, 250), 90.0),
                  Line("نیم دیگر", (100, 220, 390, 250), 90.0)]
    assert not any(p.poem for p in build_paragraphs([page(1, *lines)], ocr_fixes=False))


def test_private_use_marks_dont_hide_a_sentence_end():
    body = [line(f"سطر پر شماره {i} ادامه دارد", 100) for i in range(20)]
    pages = [page(1, *body, line("«بیا اینجا.»\ue001", 600), line("«نه.»", 700))]
    texts = [p.text for p in build_paragraphs(pages, ocr_fixes=False)]
    assert "«نه.»" in texts


def test_checked_text_starts_a_dialogue_turn_only_after_a_sentence():
    body = [line(f"سطر پر شماره {i} ادامه دارد", 100) for i in range(20)]
    pages = [page(1, *body, line("او با لکنت زبانش میگفت", 100), line("- بیا اینجا. علی گفت:", 100), line("- نه.", 700))]
    texts = [p.text for p in build_paragraphs(pages, ocr_fixes=False)]
    assert texts[-2].endswith("میگفت - بیا اینجا. علی گفت:") and texts[-1] == "- نه."
    assert [p.text for p in build_paragraphs(pages)][-2] == "- بیا اینجا. علی گفت:"  # OCR'd: as before


def test_checked_text_keeps_a_real_closing_quote():
    lines = [line("او گفت که «بیا", 100), line("اینجا» و رفت.", 700)]
    body = [line(f"سطر پر شماره {i} ادامه دارد", 100) for i in range(20)]
    # a » alone in its paragraph: OCR's misread comma, but in checked text a real one
    pages = [page(1, *body, line("بیا اینجا» و رفت.", 700))]
    assert build_paragraphs(pages)[-1].text.endswith("بیا اینجا، و رفت.")
    assert build_paragraphs(pages, ocr_fixes=False)[-1].text.endswith("بیا اینجا» و رفت.")


def test_hamza_edge_cases_and_parens():
    fix = CommaFix(hamza=True)
    assert fix_misread_commas("نه جانمء‌چه شده", fix) == "نه جانم، چه شده"
    assert fix_misread_commas("خانه ماءفردا می آییم", fix) == "خانه ما، فردا می آییم"
    assert fix_misread_commas("قلم ءکاغذ", fix) == "قلم، کاغذ"
    assert fix_misread_commas("سوء تفاهم و امضاء نامه", fix) == "سوء تفاهم و امضاء نامه"


def test_mirrored_parens_across_lines_and_pages():
    from rtlbook.model import Paragraph
    from rtlbook.text import fix_mirrored_parens

    p = Paragraph(["گفتم (با صدای", " ", 7, "آهسته( و رفتم"])
    fix_mirrored_parens(p)
    assert p.text == "گفتم (با صدای آهسته) و رفتم"
    assert 7 in p.segments
    ok = Paragraph(["(درست) است"])
    fix_mirrored_parens(ok)
    assert ok.text == "(درست) است"


def test_persian_digits_skip_latin_tokens():
    from rtlbook.text import persian_digits

    assert persian_digits("ساعت 20:30 دقیقه") == "ساعت ۲۰:۳۰ دقیقه"
    assert persian_digits("عدد ٤٥ و 7") == "عدد ۴۵ و ۷"
    assert persian_digits("سایت example2024 و A4") == "سایت example2024 و A4"


def test_running_headers_removed_and_fuzzy_headings():
    pages = []
    for n in range(1, 11):
        lines = [Line(f"کتاب نمونه- نشر آزمایشی {n}", (500, 50, 900, 90), 90.0)]
        if n == 3:
            lines.append(Line("نصل دوم", (700, 400, 900, 460), 80.0))
        lines += [Line(f"متن صفحه {n} ادامه دارد.", (100, 600 + i * 70, 900, 650 + i * 70), 90.0) for i in range(3)]
        pages.append(Page(n, "ocr", width=1000, height=1400, lines=lines))
    paras = build_paragraphs(pages)
    texts = [p.text for p in paras]
    assert not any("نشر آزمایشی" in t for t in texts)
    heads = [p.text for p in paras if p.heading]
    assert heads == ["فصل دوم"]


def test_running_heads_that_change_by_section():
    """Golestan's heads: the chapter on even pages, its subject on odd ones, a new pair for every chapter, some
    misread or missing, and below the 15% margin zone on deep-margined pages. A chapter's title in big type on its
    first page, the same words as its head, stays."""
    heads = {"باب اول": ("باب اول", "باب اوّل", "پاب اول"), "در سیرت پادشاهان": ("در سیرت پادشاهان",) * 3,
             "باب دوم": ("باب دوم", "باب دوم", "یاب دوم"), "در اخلاق درویشان": ("در اخلاق درویشان",) * 3}
    words = "سیب انار به گیلاس هلو انگور توت".split()
    body = lambda n: [Line(f"متن {words[n % 7]} و {words[n // 7 % 7]} سطر {words[i]} ادامه دارد",
                           (100, 300 + i * 70, 900, 350 + i * 70), 90.0) for i in range(6)]  # every page its own
    pages, n = [], 1
    for chapter, subject in (("باب اول", "در سیرت پادشاهان"), ("باب دوم", "در اخلاق درویشان")):
        title = [Line(chapter, (300, 100, 700, 220), 95.0)]  # big type, its chapter's first page
        pages.append(Page(n, "ocr", width=1000, height=1400, lines=title + body(n)))
        n += 1
        for k in range(8):
            head = heads[chapter if n % 2 == 0 else subject][k // 3]
            lines = [] if k == 3 else [Line(f"- {n} - {head}", (300, 230, 700, 275), 80.0)]  # one missing
            pages.append(Page(n, "ocr", width=1000, height=1400, lines=lines + body(n)))
            n += 1
    paras = build_paragraphs(pages)
    assert not any(h in s for p in paras if not p.heading for s in p.segments if isinstance(s, str)
                   for h in ("باب", "سیرت", "اخلاق"))
    assert [p.text for p in paras if p.heading] == ["باب اول", "باب دوم"]


def test_a_running_head_beside_the_page_number_is_removed():
    """A head that shares its row with the page number, set a little higher, below the margin zone: the page's top
    row is its edge, not its topmost line alone (Golestan, once the heads Tesseract's layout lost were found)."""
    words = "سیب انار به گیلاس هلو انگور توت".split()
    body = lambda n: [Line(f"متن {words[n % 7]} و {words[n // 7 % 7]} سطر {words[i]} ادامه دارد",
                           (100, 300 + i * 70, 900, 350 + i * 70), 90.0) for i in range(6)]
    pages = [Page(n, "ocr", width=1000, height=1400, lines=[
        Line(f"- {n} -", (450, 222, 550, 262), 80.0),  # the page number, a little higher than the head
        Line("در سیرت پادشاهان" if n % 2 else "باب اول", (600, 230, 900, 275), 80.0), *body(n)]) for n in range(1, 9)]
    paras = build_paragraphs(pages)
    assert not any(h in p.text for p in paras for h in ("سیرت", "باب"))
    assert sum("ادامه دارد" in p.text for p in paras) >= 1  # the text stays


def test_a_storys_title_sunk_on_its_page_stays_though_its_words_head_the_pages_after():
    """A collection of stories: each title in ordinary type, alone in the middle of its own page or sunk at the top of
    the story's first page, then the same words as the running head of every other page of the story, below the margin zone (two pages of a
    short story: with its title, the three a head is known by). The
    title is the page's top row but not at the page's edge (far below where the pages start): it stays, its heads go."""
    words = "سیب انار به گیلاس هلو انگور توت".split()
    body = lambda n, top=300, rows=12: [Line(f"متن {words[n % 7]} و {words[n // 7 % 7]} سطر {words[i % 7]} ادامه دارد",
                                             (100, top + i * 70, 900, top + 50 + i * 70), 90.0) for i in range(rows)]
    pages, n = [], 1
    for title, alone in (("داستان گرداب", True), ("داستان چنگال", False)):
        if alone:  # the title page: one line, mid-page
            pages.append(Page(n, "ocr", width=1000, height=1400, lines=[Line(title, (350, 600, 650, 660), 95.0)]))
        else:  # the story's first page: the title sunk, the text under it
            pages.append(Page(n, "ocr", width=1000, height=1400,
                              lines=[Line(title, (350, 560, 650, 620), 95.0)] + body(n, top=720, rows=6)))
        n += 1
        for k in range(4):  # a short story: its title heads two pages only, the book's name the others
            head = title if k % 2 else "نام کتاب"
            pages.append(Page(n, "ocr", width=1000, height=1400,
                              lines=[Line(f"{head} {n}", (300, 230, 700, 275), 80.0)] + body(n)))
            n += 1
    text = " ".join(p.text for p in build_paragraphs(pages))
    assert text.count("داستان گرداب") == 1 and text.count("داستان چنگال") == 1  # each title once: its heads gone
    assert "نام کتاب" not in text
    assert text.index("داستان چنگال") < text.index("متن", text.index("داستان چنگال"))  # and before its story


def test_screenplay_dialogue_splits():
    pages = [page(1, line("سارا : امروز هوا خیلی خوب است و می خواهم", 100),
                  line("علی : من هم می آیم", 500),
                  *[line(f"سطر پر شماره {i} ادامه دارد", 100) for i in range(20)])]
    texts = [p.text for p in build_paragraphs(pages)]
    assert texts[0].startswith("سارا:") and texts[1].startswith("علی:")  # split, and no gap before the colon


def test_unopened_closing_guillemet_is_a_comma():
    def fixed(*segments):
        p = Paragraph(list(segments))
        fix_unopened_guillemets(p)
        return p.text

    assert fixed("نه» ای دوست» امروز آمد") == "نه، ای دوست، امروز آمد"
    assert fixed("گفت: «نه، تو پیری» و رفت") == "گفت: «نه، تو پیری» و رفت"
    assert fixed("«سلام» گفت و رفت» بعد برگشت") == "«سلام» گفت و رفت، بعد برگشت"
    # a quotation that opens on one line and closes on the next stays a quotation
    assert fixed("گفت: «فردا", " ", 12, "می آیم» و رفت") == "گفت: «فردا می آیم» و رفت"
    # after a sentence's end a » closes a quotation (its « lost), never a comma: ".،" is never right
    assert fixed("فردا می آیم. »") == "فردا می آیم. »"
    assert fixed("کجا رفتی؟» و رفت» بعد") == "کجا رفتی؟» و رفت، بعد"


def _page_of(n, texts, *, conf=90.0, top=200, extra=()):
    from rtlbook.model import Line, Page

    lines = [Line(t, (100, top + 60 * i, 900, top + 60 * i + 40), conf) for i, t in enumerate(texts)]
    return Page(n, "ocr", width=1000, height=1400, lines=lines + list(extra))


def test_title_page_lines_stand_alone_and_dont_join_the_next_page():
    from rtlbook.text import sparse_pages

    body = "این سطری است که تا انتهای خط ادامه دارد و جمله هنوز تمام نشده"
    title = _page_of(1, ["نام کتاب", "نام نویسنده", "تهیه شده برای نشر در وبگاه"])
    pages = [title] + [_page_of(n, [body] * 12) for n in (2, 3, 4)]
    assert sparse_pages(pages) == {1}
    texts = [p.text for p in build_paragraphs(pages)]
    assert texts[:3] == ["نام کتاب", "نام نویسنده", "تهیه شده برای نشر در وبگاه"]
    assert texts[3].startswith(body)  # the credits line didn't swallow the first paragraph


def test_low_confidence_junk_in_the_margin_is_dropped():
    from rtlbook.model import Line

    body = "این سطری است که تا انتهای خط ادامه دارد و جمله هنوز تمام نشده"
    footer = Line("ط0ع .102 معط ناه جیوه", (300, 1330, 700, 1360), 29.0)  # a Latin footer read as Persian
    low_body = Line("سطر کم‌رنگ وسط صفحه", (100, 700, 900, 740), 35.0)  # mid-page: kept
    pages = [_page_of(n, [body] * 10, extra=(footer, low_body)) for n in (1, 2, 3)]
    text = " ".join(p.text for p in build_paragraphs(pages))
    assert "جیوه" not in text and "کم‌رنگ" in text


def test_low_confidence_warning():
    from rtlbook.doctype import confidence_message

    assert confidence_message(84.4) is None and confidence_message(None) is None
    assert "Low OCR confidence (55" in confidence_message(54.6)


def test_numbered_titles():
    from rtlbook.headings import numbered_title

    assert numbered_title("۲ـ غلام") == "۲- غلام"
    assert numbered_title("۲غلام") == "۲- غلام"
    assert numbered_title("ا-مهدی زاغی") == "۱- مهدی زاغی"  # a lone ۱ read as ا
    assert numbered_title("3: طرح یک بیماری") == "۳- طرح یک بیماری"
    assert numbered_title("۲. سپس به خانه رفتیم.") is None  # a list item: a sentence
    assert numbered_title("اسب سفید") is None  # ا without a separator is a letter
    assert numbered_title("۲- ها") is None and numbered_title("۴- ۰ مر ۴ ۰") is None  # OCR junk
    assert numbered_title("۱۲ سال بعد از آن روز که با هم به سفر رفتیم و برگشتیم") is None  # too long


def test_headings_from_layout():
    from rtlbook.model import Line, Page

    body = "این سطری است که تا انتهای خط ادامه دارد و جمله هنوز تمام نشده"

    def page(n, lines):
        return Page(n, "ocr", width=1000, height=1400, lines=lines)

    def row(text, y, *, x0=100, h=40):
        return Line(text, (x0, y, 900, y + h), 90.0)

    pages = [
        page(1, [row("ا-مهدی زاغی", 200, x0=700)] + [row(body, 300 + 60 * i) for i in range(12)]),
        page(2, [row(body, 200 + 60 * i) for i in range(4)] + [row("و تمام شد.", 440, x0=650)]
             + [row("۲ـ غلام", 620, x0=800)]  # space above, short, numbered, after a finished sentence
             + [row(body, 720 + 60 * i) for i in range(6)]),
        page(3, [row("طرح یک", 200, h=100), row("بیماری", 310, h=100)]  # large type, wrapped
             + [row(body, 450 + 60 * i) for i in range(10)]
             + [row("۲ سال بعد از آن روز همه چیز تغییر کرده بود و ما هم دیگر آن آدم‌ها نبودیم", 1060)]
             + [row("دو سطر متن که در یک کادر بلند خوانده شده‌اند و پر از حرف هستند", 1120, h=100)]),
    ]
    heads = [p.text for p in build_paragraphs(pages) if p.heading]
    assert heads == ["۱- مهدی زاغی", "۲- غلام", "طرح یک بیماری"]


def _row(text, y, *, x0=100, h=40, conf=90.0):
    from rtlbook.model import Line

    return Line(text, (x0, y, 900, y + h), conf)


BODY = "این سطری است که تا انتهای خط ادامه دارد و جمله هنوز تمام نشده"


def _book(first_page_lines, body_pages=3, extra=None):
    from rtlbook.model import Page

    pages = [Page(1, "ocr", width=1000, height=1400, lines=first_page_lines)]
    for n in range(2, 2 + body_pages):
        lines = [_row(BODY, 200 + 60 * i) for i in range(12)]
        if extra and n in extra:
            lines = extra[n] + [_row(BODY, 400 + 60 * i) for i in range(12)]
        ending = ("و تمام شد.", "و پایان یافت.", "و به سر رسید.")[n % 3]  # a different one on each page: the same
        lines.append(_row(ending, lines[-1].bbox[3] + 20, x0=650))  # line at every page's foot is a running foot
        pages.append(Page(n, "ocr", width=1000, height=1400, lines=lines))
    return pages


def test_title_and_author_from_the_title_page():
    from rtlbook.frontmatter import guess_title_author

    plain = _book([_row("نام کتاب", 300, h=160), _row("نام نویسنده", 520),
                   _row("تهیه برای نشر الکترونیک توسط یک نفر", 700)])
    assert guess_title_author(plain) == ("نام کتاب", "نام نویسنده")
    marked = _book([_row("«نام کتاب»", 300, h=120), _row("نوشته: نام نویسنده ۱۳۴۷", 900)])
    assert guess_title_author(marked) == ("نام کتاب", "نام نویسنده")
    credits_only = _book([_row("الکترونیک: وب لاگ یک سایت", 600, h=120)])
    assert guess_title_author(credits_only) == (None, None)


def test_contents_page_fixes_garbled_headings_and_finds_plain_ones():
    contents = [_row(f"{n}: {t}", 200 + 70 * i, conf=90.0) for i, (n, t) in
                enumerate([("۱", "شانزده تن"), ("۲", "پیش در آمد"), ("۳", "طرح یک بیماری"), ("۴", "راه شکستن طلسم")])]
    pages = _book(contents, body_pages=3, extra={
        2: [_row("راه شکست. ما", 200, h=120, conf=60.0)],  # large type, garbled
        3: [_row("پیش در آمد", 200, x0=700)],  # not set apart: a plain short line
    })
    heads = [p.text for p in build_paragraphs(pages) if p.heading]
    assert heads == ["راه شکستن طلسم", "پیش در آمد"]


def test_numbered_line_inside_a_sentence_is_not_a_heading():
    from rtlbook.model import Line, Page

    body = "این سطری است که تا انتهای خط ادامه دارد و جمله هنوز تمام نشده"
    lines = [Line(body, (100, 200 + 60 * i, 900, 240 + 60 * i), 90.0) for i in range(10)]
    lines += [Line("صبح‌ها ساعت حدود", (600, 820, 900, 860), 90.0),  # sentence goes on...
              Line("۲ هم به خونه برمی‌گشتم", (650, 1000, 900, 1040), 90.0)]  # ...after a gap: not a title
    pages = [Page(n, "ocr", width=1000, height=1400, lines=list(lines)) for n in (1, 2, 3)]
    assert not any(p.heading for p in build_paragraphs(pages))


def test_running_header_variants_are_removed():
    from rtlbook.model import Line, Page

    body = "این سطری است که تا انتهای خط ادامه دارد و جمله هنوز تمام نشده"
    variants = ["تک سایت رکسانا- کتابخانه مجازی تک سایت"] * 6 + ["رکسانا- کتابخانه مجازی تک سایت", "تک سایت رکسائنا- کتابخانه مجازی تک سایت"]
    pages = [Page(n, "ocr", width=1000, height=1400,
                  lines=[Line(v, (300, 40, 700, 80), 80.0)] + [Line(body, (100, 200 + 60 * i, 900, 240 + 60 * i), 90.0) for i in range(10)])
             for n, v in enumerate(variants, start=1)]
    assert "کتابخانه" not in " ".join(p.text for p in build_paragraphs(pages))


def test_a_storys_own_running_header_is_removed_but_not_its_title():
    body = "این سطری است که تا انتهای خط ادامه دارد و جمله هنوز تمام نشده"
    pages = []
    for n in range(1, 31):  # a story's title over every other page of its 8 (3 of the book's 30 pages: 10%)
        top = [Line("داستان دوم", (400, 40, 600, 80), 90.0, heading=True)] if n == 10 else \
              [Line("داستان دوم", (400, 40, 600, 80), 90.0)] if n in (12, 14, 16) else \
              [Line("سطر بالای صفحه", (300, 40, 700, 80), 90.0)] if n in (3, 15, 28) else []  # repeated, not regularly
        pages.append(Page(n, "ocr", width=1000, height=1400,
                          lines=top + [Line(body, (100, 300 + 60 * i, 900, 340 + 60 * i), 90.0) for i in range(10)]))
    paras = build_paragraphs(pages)
    text = " ".join(p.text for p in paras)
    assert [p.text for p in paras if p.heading] == ["داستان دوم"]  # the title stays, its header goes
    assert text.count("داستان دوم") == 1
    assert text.count("سطر بالای صفحه") == 3  # three pages far apart: text, not a header


def test_a_short_storys_title_over_two_pages_is_removed():
    body = "این سطری است که تا انتهای خط ادامه دارد و جمله هنوز تمام نشده"
    pages = []
    for n in range(1, 31):
        top = [Line("داستان کوتاه", (400, 40, 600, 80), 90.0, heading=n == 10)] if n in (10, 12, 14) else []
        pages.append(Page(n, "ocr", width=1000, height=1400,
                          lines=top + [Line(body, (100, 300 + 60 * i, 900, 340 + 60 * i), 90.0) for i in range(10)]))
    text = " ".join(p.text for p in build_paragraphs(pages))
    assert text.count("داستان کوتاه") == 1  # the title on page 10; its header on 12 and 14 gone


def test_a_line_that_mentions_a_header_is_kept():
    body = "این سطری است که تا انتهای خط ادامه دارد و جمله هنوز تمام نشده"
    pages = []
    for n in range(1, 11):
        lines = [Line("داستان دوم", (400, 40, 600, 80), 90.0)]
        if n == 5:  # a line of the story at the top of the page, naming the story's title among its words
            lines.append(Line("او گفت که داستان دوم را دیروز تا نیمه خوانده بود و باز هم", (100, 120, 900, 160), 90.0))
        lines += [Line(body, (100, 300 + 60 * i, 900, 340 + 60 * i), 90.0) for i in range(10)]
        pages.append(Page(n, "ocr", width=1000, height=1400, lines=lines))
    text = " ".join(p.text for p in build_paragraphs(pages))
    assert "دیروز تا نیمه خوانده" in text and text.count("داستان دوم") == 1


def test_title_page_labels_and_pen_names():
    from rtlbook.frontmatter import guess_title_author

    labelled = _book([_row("نام کتاب : عنوان داستان", 300), _row("نویسنده : م. نام‌خانوادگی", 360),
                      _row("کتابخانه مجازی یک سایت", 450)])
    assert guess_title_author(labelled) == ("عنوان داستان", "م. نام‌خانوادگی")
    above_author = _book([_row("دریا", 200), _row("نویسنده: نام نویسنده", 300), _row("تایپ : یک نفر", 400, h=90)])
    assert guess_title_author(above_author) == ("دریا", "نام نویسنده")
    pen_name_only = _book([_row("م . نام‌خانوادگی", 1200, h=90)])
    assert guess_title_author(pen_name_only) == (None, "م . نام‌خانوادگی")


def test_a_short_running_head_misread_by_one_letter_is_removed_only_beside_its_page_number():
    """A 4-letter head ("تجلی", a story's title) over every page, read once with one letter wrong ("نجلی") next to the
    page number: dropped. The same misread word at the bottom without a number, or as a line of text, stays."""
    body = "این سطری است که تا انتهای خط ادامه دارد و جمله هنوز تمام نشده"
    pages = []
    for n in range(1, 11):
        head = "نجلی۱۱۵" if n == 5 else f"تجلی {n}"
        lines = [Line(head, (400, 40, 600, 80), 90.0)]
        lines += [Line(body, (100, 300 + 60 * i, 900, 340 + 60 * i), 90.0) for i in range(10)]
        if n == 7:
            lines.append(Line("نجلی", (400, 1300, 600, 1340), 90.0))  # the page's bottom line, no number
        if n == 8:
            lines.insert(2, Line("نجلی ۱۲", (400, 345, 600, 385), 90.0))  # among the text, with a number
        pages.append(Page(n, "ocr", width=1000, height=1400, lines=lines))
    text = " ".join(p.text for p in build_paragraphs(pages))
    assert "تجلی" not in text
    assert text.count("نجلی") == 2  # pages 7 and 8 keep theirs; page 5's head is gone


def test_a_short_line_set_against_the_end_side_is_a_paragraph_of_its_own():
    """A poem's place and date, a letter's signature: a short line at the left of a right-to-left page, alone on its
    row, is a paragraph of its own, set at the end side (Paragraph.end), and the text after it starts a new one. A
    paragraph's short last line starts at the right edge, so it is no such line; nor is a centred one."""
    from rtlbook.model import Line, Page

    full = lambda y: Line("این سطر کامل از متن است و تا لبهٔ چپ صفحه ادامه دارد و", (300, y, 1700, y + 50), 95.0)
    lines = [full(100 + 80 * i) for i in range(10)]
    lines.append(Line("و تمام شد.", (1200, 900, 1700, 950), 95.0))  # a paragraph's last line: at the right edge
    lines.append(Line("تهران - مهر ۱۳۳۳", (310, 1000, 750, 1050), 95.0))  # set against the end side
    lines += [full(1100 + 80 * i) for i in range(10)]
    lines.append(Line("پایان", (900, 1950, 1100, 2000), 95.0))  # centred
    paras = build_paragraphs([Page(1, "ocr", 2000, 3000, lines)])
    ends = [p for p in paras if p.end]
    assert [p.text for p in ends] == ["تهران - مهر ۱۳۳۳"]
    after = paras[paras.index(ends[0]) + 1]
    assert after.text.startswith("این سطر کامل") and not after.end  # the text after it: a new paragraph
    assert not any(p.end for p in paras if "پایان" in p.text or "تمام شد" in p.text)
