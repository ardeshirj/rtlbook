"""Persian text normalization and paragraph reconstruction: letters and digits, debris, headings by layout, sparse
pages, paragraphs, the contents page. Its parts live beside it: punctuation.py (commas, marks, quotes, parentheses),
furniture.py (running heads and footers), verse.py (verse lines and couplets); the punctuation fixes are imported
from here too, as before."""

from __future__ import annotations

import difflib
import re
import statistics
from dataclasses import replace

from rtlbook.chars import ARABIC_LETTERS, LETTERS, PRIVATE_USE, TO_PERSIAN_DIGITS
from rtlbook.contents import Entry, contents_pages, locate, without_number
from rtlbook.furniture import (BIG_TYPE, _margin_key, _outermost, is_furniture, running_headers, section_heads,
                               usual_edges)
from rtlbook.headings import match_heading, numbered_title
from rtlbook.model import Line, Page, Paragraph, usual_line_height
# The punctuation fixes, here too for callers that import them from text
from rtlbook.punctuation import (CommaFix, close_marks, close_marks_across_lines, detect_comma_misreads,  # noqa: F401
                                 drop_repeated_quotes, fix_misread_commas, fix_mirrored_parens,
                                 fix_unopened_guillemets)
from rtlbook.verse import VERSE_INSET, _page_edges, _same_row, _set_apart, couplet_roles

_LETTER_MAP = str.maketrans({
    "ي": "ی",  # Arabic yeh -> Persian yeh
    "ى": "ی",  # alef maksura -> Persian yeh
    "ك": "ک",  # Arabic kaf -> keheh
    "ـ": None,  # tatweel
    "ۀ": "هٔ",  # the ezafe after heh: heh + hamza above, as typed and in every font
})
_HEH_ZWNJ_HAMZA = re.compile("ه\u200c+\u0654")

TERMINAL = tuple(".!?؟:…»\"'")
# Dialogue line: "سارا- ..." / "من-..." / "سارا با لبخند- ..." / "- ..." / screenplay "علی : ..."
DIALOGUE = re.compile(r"^(?:[-–—ـ]|[\u0600-\u06FF\u200c]+(?: [\u0600-\u06FF\u200c]+){0,2}\s?(?:[-–—ـ]|:\s))")
# A verb's prefix می / نمی with a dash at the line's end: the word goes on on the next line (a break, never punctuation)
BROKEN_PREFIX = re.compile(r"(?<![\u0600-\u06FF\u200c])(ن?می)\s*[-–—ـ]$")


LATIN_LETTER = re.compile(r"[A-Za-z]")


def persian_digits(s: str) -> str:
    """Latin and Arabic-Indic digits -> Persian digits, except in tokens with Latin letters
    (URLs, model names like "A4", English words)."""
    return "".join(
        tok if LATIN_LETTER.search(tok) else tok.translate(TO_PERSIAN_DIGITS)
        for tok in re.split(r"(\s+)", s)
    )


def apply_digits(paras: list[Paragraph], style: str) -> None:
    """style: "fa" (Persian digits) or "keep" (as printed)."""
    if style != "fa":
        return
    for p in paras:
        p.segments = [persian_digits(seg) if isinstance(seg, str) else seg for seg in p.segments]


def normalize_letters(s: str) -> str:
    """Persian letters for Arabic ones, no tatweel, and one form of the ezafe after heh: heh + hamza above (U+0647
    U+0654), never U+06C0, so a book whose lines come from different readers doesn't mix the two (a font without
    U+06C0, as some readers fall back to, draws only the first)."""
    return _HEH_ZWNJ_HAMZA.sub("هٔ", s.translate(_LETTER_MAP))


def normalize_text(s: str) -> str:
    s = normalize_letters(s)
    s = re.sub(r"[ \t\u00a0]+", " ", s)
    return s.strip()


def is_debris(ln: Line, text: str) -> bool:
    """Page-border fragments and stray marks: no letters, or a lone low-confidence letter."""
    n = len(LETTERS.findall(text))
    return n == 0 or (n <= 1 and (ln.conf or 100) < 50)


def _margins(pages: list[Page]) -> tuple[float, float] | None:
    """Left margin and text width, as fractions of page width, over all OCR lines."""
    x0s, x1s = [], []
    for p in pages:
        for ln in p.lines:
            if p.width:
                x0s.append(ln.bbox[0] / p.width)
                x1s.append(ln.bbox[2] / p.width)
    if len(x0s) < 20:
        return None
    q0 = statistics.quantiles(x0s, n=20)[0]  # 5th percentile
    q1 = statistics.quantiles(x1s, n=20)[-1]  # 95th percentile
    return q0, q1 - q0


SPARSE_PAGE = 0.25  # a page with less than this share of the book's typical word count: title, credits, contents
BIG_TYPE_DENSITY = 1.6  # a big-type heading's letters are big too (furniture.BIG_TYPE): few letters per line-height of width (body text ~2.5;
                        # two body lines merged into one tall box keep the body density)
HEADING_MIN_CONF = 60  # large-type headings read below this are usually OCR of an illustration
NUMBERED_MIN_CONF = 40


def _layout_heading(ln: Line, text: str, gap: float | None, line_h: float, page: Page,
                    margins: tuple[float, float] | None, after_break: bool = True) -> str | None:
    """A heading recognised by layout: large type, or a short numbered title with space above it that
    follows a finished sentence (a title never interrupts one)."""
    if not line_h:
        return None
    width = max(1, ln.bbox[2] - ln.bbox[0])
    conf = ln.conf if ln.conf is not None else 100
    if (ln.bbox[3] - ln.bbox[1] >= BIG_TYPE * line_h and len(text.split()) <= 12
            and len(text) * line_h / width < BIG_TYPE_DENSITY and conf >= HEADING_MIN_CONF):
        return text
    short = margins is None or not page.width or width / page.width < 0.6 * margins[1]
    if short and after_break and (gap is None or gap >= 2 * line_h) and conf >= NUMBERED_MIN_CONF:
        return numbered_title(text)
    return None


def sparse_pages(pages: list[Page]) -> set[int]:
    """Pages with far fewer words than the book's typical page: title, credits, contents, chapter
    title pages. Their lines aren't joined into paragraphs, nor into the next page's text."""
    counts = {p.number: sum(len(ln.text.split()) for ln in p.lines) for p in pages}
    full = sorted(c for c in counts.values() if c)
    if len(full) < 3:
        return set()
    typical = full[len(full) // 2]
    return {n for n, c in counts.items() if c < SPARSE_PAGE * typical}


def _line_pitch(pages: list[Page]) -> float | None:
    """Median distance between tops of consecutive OCR lines on a page."""
    gaps = [
        b.bbox[1] - a.bbox[1]
        for p in pages
        for a, b in zip(p.lines, p.lines[1:])
        if a.bbox and b.bbox and b.bbox[1] > a.bbox[1]
    ]
    return statistics.median(gaps) if len(gaps) >= 20 else None


def _ends_sentence(text: str) -> bool:
    return re.sub(f"[{PRIVATE_USE}\\s]+$", "", text).endswith(TERMINAL)


VERSE_WIDTH = 0.48  # with --verse, a line narrower than this share of its page's width, ...
VERSE_EDGE = 0.05  # ...ending within this share of it of the page's verse lines' right edge, is a line of verse
ORNAMENT_H = 0.6  # with --verse, a line lower than this share of the usual line, two letters at most: an ornament


END_EDGE = 0.08  # a line starting within this share of its text column's width of the column's end side (the left, in
END_REACH = 0.5  # a right-to-left book) and reaching no further than this share across it, alone on its row: a line set
                 # against the end side, as a poem's place and date, a letter's signature or a preface's date are set
PROSE_ALIGNED = 0.6  # with --verse, a page whose lines mostly start at one left edge (justified) and are wide is prose
ROW_GAP = 0.015  # ...and two pieces of one printed line side by side, at most this share of the page apart, are joined


def _verse_lines(page: Page) -> tuple[set[int], float | None]:
    """With --verse: a page's lines of verse (their id()s) and their right edge; none on a page of prose. Verse is
    set flush right with ragged starts; prose is justified, most of its lines starting at one left edge, and wide. On
    a page of verse, a line ending well left of the others (a place and date under a poem) is not one of them."""
    W = page.width
    lines = [ln for ln in page.lines if len(LETTERS.findall(ln.text)) >= 3]
    if not W or len(lines) < 2:
        return set(), None
    starts = sorted(ln.bbox[0] for ln in lines)
    left = starts[1] if len(starts) >= 5 else starts[0]  # past one line reaching out further
    aligned = sum(1 for x in starts if x - left <= 0.02 * W)
    narrow = statistics.median(ln.bbox[2] - ln.bbox[0] for ln in lines) < VERSE_WIDTH * W
    if aligned >= PROSE_ALIGNED * len(lines) and not narrow:
        return set(), None
    edge = statistics.median(ln.bbox[2] for ln in lines)
    return {id(ln) for ln in lines if abs(ln.bbox[2] - edge) <= VERSE_EDGE * W}, edge


def _join_rows(page: Page) -> Page:
    """With --verse: pieces of one printed line found apart, side by side on its row with (almost) no gap between them,
    joined into one line, the right-hand piece first; a couplet's two halves, a gutter apart, are left alone. A
    corrected line (Line.checked) is final: nothing is joined into it, nor it into another."""
    out: list[Line] = []
    for ln in page.lines:
        prev = out[-1] if out else None
        if prev and page.width and not (prev.checked or ln.checked) and _same_row(prev.bbox, ln.bbox):
            right, left = (prev, ln) if prev.bbox[2] >= ln.bbox[2] else (ln, prev)
            if left.bbox[2] >= right.bbox[0] - ROW_GAP * page.width:
                box = (min(prev.bbox[0], ln.bbox[0]), min(prev.bbox[1], ln.bbox[1]),
                       max(prev.bbox[2], ln.bbox[2]), max(prev.bbox[3], ln.bbox[3]))
                confs = [c for c in (prev.conf, ln.conf) if c is not None]
                _trail(ln, dropped="joined to the line beside it (--verse)")
                out[-1] = replace(prev, text=f"{right.text} {left.text}", bbox=box,
                                  conf=min(confs) if confs else None, heading=prev.heading or ln.heading)
                continue
        out.append(ln)
    return replace(page, lines=out) if len(out) < len(page.lines) else page


def _at_end(ln: Line, page: Page, edges: tuple[float, float] | None, margins: tuple[float, float] | None) -> bool:
    """A short line set against the end side of its text column (END_EDGE, END_REACH): the left, the book being
    right to left. Measured from the column's right edge on its page (where every line starts: edges, else the book's
    margins) across the book's usual column width (_margins): a page's left edge is ragged in verse, and moves with
    few lines. A paragraph's lines start at the right edge, so a prose line never sits so; a couplet's left half
    does, and is the caller's to leave out, as is a line sharing its row (a line read in two pieces). Not a line
    starting outside the column (a speck or a picture's edge read as text), nor one of fewer than two letters."""
    if not margins or not page.width:
        return False
    width = margins[1] * page.width
    right = edges[1] if edges else (margins[0] + margins[1]) * page.width
    return (width > 0 and (1 - END_EDGE) * width < right - ln.bbox[0] < (1 + END_EDGE) * width  # not outside it
            and right - ln.bbox[2] > (1 - END_REACH) * width and len(LETTERS.findall(ln.text)) >= 2)


def _inset(box, page: Page, edges: tuple[float, float] | None, margins: tuple[float, float] | None) -> bool:
    """A line (its box) that starts short of the column's right edge, as _at_end measures it: a poem's last line
    set in the middle, an indented one; not a prose line, which starts at the edge."""
    if box is None or not margins or not page.width:
        return False
    right = edges[1] if edges else (margins[0] + margins[1]) * page.width
    return right - box[2] > VERSE_INSET * margins[1] * page.width


def _ornament(ln: Line, line_h: float) -> bool:
    """With --verse: a small mark under a poem's title (a square, read as a letter or two), not a line of text."""
    return bool(line_h) and ln.bbox[3] - ln.bbox[1] < ORNAMENT_H * line_h and len(LETTERS.findall(ln.text)) <= 2


def _verse_title(ln: Line, page: Page, verse: set[int], edge: float | None, gap: float | None, line_h: float) -> bool:
    """With --verse: a poem's title, a short line flush right with the verse, set apart above (or first on its page)
    and below, a line of verse next on its page (past an ornament). A line under a poem (a place, a refrain) has no
    verse after it; a stanza's first line has the next close below it."""
    if not line_h or edge is None or not page.width or len(ln.text.split()) > 6 or not LETTERS.search(ln.text):
        return False
    if abs(ln.bbox[2] - edge) > VERSE_EDGE * page.width or (gap is not None and gap <= line_h):
        return False
    after = [n for n in page.lines[page.lines.index(ln) + 1:]
             if not _ornament(n, line_h) and len(LETTERS.findall(n.text)) >= 3]
    return bool(after) and id(after[0]) in verse and after[0].bbox[1] - ln.bbox[3] > line_h


def _trail(ln: Line, **marks) -> None:
    """Put what became of a line in its record, when it has one (work/lines.json, trail.py)."""
    if ln.trail is not None:
        ln.trail.update(marks)


def build_paragraphs(
    pages: list[Page], drop: re.Pattern | None = None, min_conf: float = 0.0, ocr_fixes: bool = True,
    verse: bool = False,
) -> list[Paragraph]:
    """Join visual lines into paragraphs, across page breaks.

    A line continues the previous one unless it starts a dialogue turn or a heading, or the
    previous line ended a sentence without running to the left margin (RTL line end), or
    there is an unusually large vertical gap (blank line) before it. Lines on sparse pages
    (title, credits, contents) stand alone.

    Headings: "فصل" + ordinal, a short line in large type, or a short numbered title ("۲ـ غلام")
    with space above it. A large-type title that wraps stays one heading.

    The fixes for what OCR misreads (a comma read as » or ء, mirrored parentheses) leave checked lines alone (corrected
    ones, with --corrections: Line.checked), where a » with no « before it is a real
    one. Their marks can be trusted too, so such a dialogue line starts a paragraph only after a sentence's end or a
    colon (a turn opened mid-sentence, at a line break, stays). ocr_fixes off: every line is taken as checked.

    Verse keeps its lines: where a line joins the next and both are set apart (short at the left, inset at the right,
    against their own page's text column), the break stays ("\\n", a <br/> in the EPUB); a paragraph whose every
    line is kept so is verse. Prose lines after a paragraph's first start at the column's right edge, so two in a row
    are never set apart. Two lines side by side (a couplet in two columns) stay joined as before.

    A line ending in می- or نمی- (the print breaking a verb after its prefix) joins the next without the dash, with a
    half-space: the word made whole, as the prefix is written inside a line.

    verse (convert --verse, a book of verse set flush right): each line of verse (_verse_lines) stays a line, a stanza
    a paragraph, ended by a gap taller than a line or a page's end (stanzas aren't split across pages); a short line
    set apart above a poem is its title, a heading (_verse_title). Wider lines (a preface) are prose as always.
    """
    contents = contents_pages(pages)
    own_heads = {id(ln) for es in contents.values() for e in es for ln in e.lines}
    if contents:
        pages = locate(pages, contents)
    entry_lines = {id(ln): e for es in contents.values() for e in es for ln in e.lines}
    own_heads -= entry_lines.keys()  # a contents page's running head, beside its page number
    margins = _margins(pages)
    sparse = sparse_pages(pages) | contents.keys()
    prev_sparse = False
    comma_fix = replace(detect_comma_misreads(pages), latin=True) if ocr_fixes else CommaFix()
    pitch = _line_pitch(pages)
    headers = running_headers(pages)
    line_h = usual_line_height(pages) or 0
    heads = section_heads(pages, line_h)
    page_edges = usual_edges(pages)  # where the book's pages start and end
    paras: list[Paragraph] = []
    cur: Paragraph | None = None
    prev_full = False
    prev_text = ""
    pending_pages: list[int] = []
    trusted: dict[int, set[int]] = {}  # by paragraph (its id()): the segments that are checked lines
    on_page: dict[int, int] = {}  # by paragraph (its id()): the page it starts on
    placed: dict[int, tuple[Paragraph, int]] = {}  # by line (its id()), of contents entries and the titles they name:
    #                                                its paragraph, and which of its segments it is
    prev_apart = False  # the line before was set apart (on its own page)
    prev_box = None  # ...and its box, while on this page
    prev_role = None  # the line before was a couplet's "m1" or "m2"
    stanza = False  # with --verse: the paragraph being built is a stanza

    for page in pages:
        if verse and page.number not in contents:
            page = _join_rows(page)
        pending_pages.append(page.number)
        prev_top = prev_bottom = None
        edges = _page_edges(page)
        roles = couplet_roles(page, edges) if page.number not in contents else {}  # a title and a name are no couplet
        verse_ids, verse_edge = _verse_lines(page) if verse and page.number not in contents else (set(), None)
        outer = _outermost(page, page_edges, line_h)
        prev_box = None
        page_sparse = page.number in sparse
        first_on_page = True
        prev_entry: Entry | None = None  # on a contents page: the entry the line before is a piece of
        for number, ln in enumerate(page.lines, 1):
            checked = ln.checked or not ocr_fixes
            text = close_marks(fix_misread_commas(normalize_text(ln.text), CommaFix() if checked else comma_fix))
            entry = entry_lines.get(id(ln))
            # a corrected line is text, letters or not (a numeral), and so is a contents entry's page number
            debris = is_debris(ln, text) and not ln.checked and entry is None
            if debris or (drop and drop.search(text)) or (ln.conf is not None and ln.conf < min_conf):
                _trail(ln, dropped="debris" if debris else "--drop-lines" if drop and drop.search(text)
                       else "--min-line-conf")
                continue
            gap = ln.bbox[1] - prev_bottom if prev_bottom is not None else None
            verse_title = bool(verse_ids) and _verse_title(ln, page, verse_ids, verse_edge, gap, line_h)
            if verse and _ornament(ln, line_h) and not ln.checked:
                _trail(ln, dropped="an ornament (--verse)")
                continue
            if id(ln) in own_heads and not ln.checked or entry is None and is_furniture(
                    ln, page, outer, headers, heads, line_h) and not (  # verse or a title, misread in the margin
                    (verse_title or id(ln) in verse_ids) and _margin_key(ln.text) not in headers | heads):
                _trail(ln, dropped="a running head or page number")
                continue
            role = roles.get(id(ln))
            in_poem = role in ("m1", "m2")
            after_break = cur is None or cur.heading or prev_sparse and first_on_page or _ends_sentence(prev_text)
            heading = (text if ln.heading or role == "title" else None) or (
                None if entry else match_heading(text)) or (
                None if page_sparse else _layout_heading(ln, text, gap, line_h, page, margins, after_break)) or (
                text if verse_title and not in_poem else None)
            is_heading = heading is not None
            is_verse = id(ln) in verse_ids and not in_poem and not is_heading
            at_end = (entry is None and not is_heading and not is_verse and role is None
                      and not (prev_box and _same_row(prev_box, ln.bbox))
                      and not (gap is not None and gap < -line_h / 2)  # beside the line before: a half-line
                      and (after_break or stanza or cur.poem or cur.end or _inset(prev_box, page, edges, margins))
                      and _at_end(ln, page, edges, margins))
            if heading:
                text = heading
            continues_heading = (
                is_heading and cur is not None and cur.heading and gap is not None and gap < 1.5 * line_h
            )
            if is_verse:  # a line of verse: a stanza goes on, unless a gap taller than a line or a new page ends it
                starts_new = (cur is None or not stanza or first_on_page or gap is None or gap > line_h)
            elif stanza and not continues_heading:
                starts_new = True
            else:
                starts_new = None
            starts_new = starts_new if starts_new is not None else not continues_heading and not (
                in_poem and cur is not None and cur.poem and not is_heading) and (
                cur is None
                or cur.poem != in_poem  # a poem starts or ends
                or page_sparse
                or (first_on_page and prev_sparse)
                or cur.heading
                or is_heading
                or at_end or cur.end  # a line set against the end side: a paragraph of its own
                or (DIALOGUE.match(re.sub(f"^[{PRIVATE_USE}]+", "", text)) and (not checked or _ends_sentence(prev_text)))
                or (not prev_full and _ends_sentence(prev_text))
                or (pitch and prev_top is not None and ln.bbox[1] - prev_top > 2.2 * pitch)
            )
            if entry is not None and entry is prev_entry:  # a contents entry's name and page number, on its title's row
                starts_new = False
            if ln.paragraph:  # a correction settled it: final (corrections.py)
                starts_new = ln.paragraph == "start" or cur is None
            if starts_new:
                cur = Paragraph(heading=is_heading, sparse=page_sparse, poem=in_poem and not is_heading, end=at_end,
                                id=ln.id or f"p{page.number:03d}-{number:02d}")
                paras.append(cur)
                on_page[id(cur)] = page.number
                stanza = is_verse
            elif stanza:
                cur.segments.append("\n")
                if cur.poem and role == "m2":  # a couplet's first half lost
                    cur.segments.append("\t")
            elif cur.poem:
                cur.segments.append("\t" if role == "m2" and prev_role == "m1" else "\n")
                if role == "m2" and prev_role != "m1":
                    cur.segments.append("\t")
            elif cur.segments:
                last = max(i for i, s in enumerate(cur.segments) if isinstance(s, str))  # the previous line's text
                if m := BROKEN_PREFIX.search(cur.segments[last]):
                    cur.segments[last] = cur.segments[last][:m.end(1)] + "\u200c"
                elif (not (cur.heading and ln.heading) and prev_apart and _set_apart(ln, edges)
                      and not (prev_box and _same_row(prev_box, ln.bbox))):
                    cur.segments.append("\n")  # verse: the line stays a line
                else:
                    cur.segments.append(" ")
            cur.segments.extend(pending_pages)
            pending_pages = []
            cur.segments.append(text)
            _trail(ln, at=(cur, len(cur.segments) - 1))  # its paragraph and segment: their final text (trail.write)
            if entry is not None or ln.heading:
                placed[id(ln)] = cur, len(cur.segments) - 1
            if checked:
                trusted.setdefault(id(cur), set()).add(len(cur.segments) - 1)
            if ln.conf is not None:
                cur.confs.append(ln.conf)

            prev_text = text
            prev_role = role
            prev_entry = entry
            first_on_page = False
            prev_top, prev_bottom = ln.bbox[1], ln.bbox[3]
            prev_box, prev_apart = ln.bbox, _set_apart(ln, edges)
            prev_full = False
            if margins and page.width:
                left, width = margins
                prev_full = (ln.bbox[0] / page.width - left) < 0.06 * width
        if not first_on_page:  # the page had text
            prev_sparse = page_sparse
    if pending_pages and paras:
        paras[-1].segments.extend(pending_pages)
    for p in paras:
        drop_repeated_quotes(p)  # a typesetting habit, in checked text too
        fix_mirrored_parens(p, trusted.get(id(p), set()))
        fix_unopened_guillemets(p, trusted.get(id(p), set()))
        close_marks_across_lines(p)
        lines = sum(1 for seg in p.segments if isinstance(seg, str) and seg.strip())
        p.verse = not p.poem and 0 < p.segments.count("\n") == lines - 1
    entries = [e for es in contents.values() for e in es]
    apply_contents(paras, entries, on_page)
    link_contents(entries, placed)
    return paras


def link_contents(entries: list[Entry], placed: dict[int, tuple[Paragraph, int]]) -> None:
    """A contents page's entries whose titles were found (Entry.heading) point at them (Paragraph.link), without their
    page numbers: the print's mean nothing in an EPUB. The others keep theirs, as does a corrected line. `placed`:
    where each line went (build_paragraphs)."""
    for e in entries:
        title, target = placed.get(id(e.lines[0])), placed.get(id(e.heading))
        if not title or not target or not target[0].heading:
            continue
        para, at = title
        para.link = target[0].id, at
        for ln in e.lines:
            if ln.checked or id(ln) not in placed:
                continue
            k = placed[id(ln)][1]
            para.segments[k] = without_number(para.segments[k])
            if not para.segments[k] and k and para.segments[k - 1] == " ":
                para.segments[k - 1] = ""  # emptied, not taken out: lines.json keeps segments by their place


CONTENTS_ENTRY = re.compile(r"^\s*(?:[۰-۹0-9]{1,3}|ا)?\s*[-–—ـ:.)]?\s*(.*?)[\s.…_ـ]*[۰-۹0-9]*\s*$")


def _letters(text: str) -> str:
    return "".join(re.findall(f"[{ARABIC_LETTERS}]", normalize_letters(text)))


def contents_entries(paras: list[Paragraph], skip: set[int] = frozenset()) -> list[tuple[str, float]]:
    """(entry, confidence) from the book's contents page: a sparse page (title, credits, contents) with
    at least 4 numbered lines. Numbers and page numbers are stripped. `skip`: paragraphs (their id()s) of the
    contents pages found by their layout (contents.py), whose entries are known."""
    entries = []
    for p in paras:
        if not p.sparse or p.heading or id(p) in skip:
            continue
        numbered = bool(re.match(r"^\s*(?:[۰-۹0-9]{1,3}|ا)\s*[-–—ـ:.)]?\s*\S", p.text)) or bool(re.search(r"[۰-۹0-9]+\s*$", p.text))
        m = CONTENTS_ENTRY.match(p.text)
        entry = m.group(1).strip(" :.") if m else ""
        if numbered and len(_letters(entry)) >= 3 and len(entry.split()) <= 10:
            entries.append((entry, p.conf or 0.0))
    return entries if len(entries) >= 4 else []


def apply_contents(paras: list[Paragraph], found: list[Entry] = (), on_page: dict[int, int] | None = None,
                   fix_ratio: float = 0.6, promote_ratio: float = 0.85) -> None:
    """Use the book's contents page: a chapter heading OCR'd worse than its contents entry takes the entry's
    text ("راه شکست. ما" -> "راه شکستن طلسم"), and a short standalone line in the text that matches an
    entry becomes a heading (titles that aren't set apart by size or numbering). `found`: the entries of contents
    pages found by their layout (contents.py); one whose pages are known (Entry.span) counts only there (`on_page`:
    the page each paragraph starts on, by its id()): the same words elsewhere are the text's. A corrected heading (no confidence: a person's) keeps its text."""
    on_page = on_page or {}
    pages = {e.page for e in found}
    entries = contents_entries(paras, {k for k, n in on_page.items() if n in pages})
    keyed = [(e, c, _letters(e), None) for e, c in entries] + [
        (e.title, e.conf, _letters(e.title), e.span) for e in found if len(_letters(e.title)) >= 3]
    if not keyed:
        return

    def best(p: Paragraph) -> tuple[float, str, float]:
        k, n = _letters(p.text), on_page.get(id(p), 0)
        return max(((difflib.SequenceMatcher(None, k, ek, autojunk=False).ratio(), e, c) for e, c, ek, span in keyed
                    if span is None or span[0] <= n <= span[1]), default=(0.0, "", 0.0))

    for p in paras:
        if p.sparse:
            continue
        if p.heading:
            ratio, entry, conf = best(p)
            if ratio >= fix_ratio and p.conf is not None and conf > p.conf:
                p.segments = [s for s in p.segments if isinstance(s, int)] + [entry]
                p.from_contents = True
        elif len(p.text.split()) <= 10 and best(p)[0] >= promote_ratio:
            p.heading = True
