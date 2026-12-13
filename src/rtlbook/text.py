"""Persian text normalization and paragraph reconstruction."""

from __future__ import annotations

import difflib
import re
import statistics
from dataclasses import dataclass, replace

from rtlbook.headings import match_heading, numbered_title
from rtlbook.layout import rows
from rtlbook.model import Line, Page, Paragraph

_LETTER_MAP = str.maketrans({
    "ي": "ی",  # Arabic yeh -> Persian yeh
    "ى": "ی",  # alef maksura -> Persian yeh
    "ك": "ک",  # Arabic kaf -> keheh
    "ـ": None,  # tatweel
    "ۀ": "هٔ",  # the ezafe after heh: heh + hamza above, as typed (TRAINING-DATA.md, rule 3) and in every font
})
_HEH_ZWNJ_HAMZA = re.compile("ه‌+ٔ")

TERMINAL = tuple(".!?؟:…»\"'")
# Dialogue line: "سارا- ..." / "من-..." / "سارا با لبخند- ..." / "- ..." / screenplay "علی : ..."
DIALOGUE = re.compile(r"^(?:[-–—ـ]|[\u0600-\u06FF\u200c]+(?: [\u0600-\u06FF\u200c]+){0,2}\s?(?:[-–—ـ]|:\s))")
LETTERS = re.compile(r"[^\W\d_]")
# Real words ending in a bare hamza; other word-final "ء" in a comma-misread book is a comma
HAMZA_WORDS = frozenset(
    "جزء شیء سوء بطیء کفء اجزاء اعضاء انشاء املاء ابتداء انتهاء علماء فقهاء شعراء اولیاء"
    " انبیاء اشیاء احیاء امضاء استثناء اقتضاء اطباء ادباء حکماء خلفاء رؤساء وزراء اغنیاء"
    " فقراء سماء هواء دعاء بناء".split()
)
# A verb's prefix می / نمی with a dash at the line's end: the word goes on on the next line (a break, never punctuation)
BROKEN_PREFIX = re.compile(r"(?<![\u0600-\u06FF\u200c])(ن?می)\s*[-–—ـ]$")
FINAL_HAMZA = re.compile(r"([\u0600-\u06FF]*)ء(?=\s|[\u0600-\u06FF\u200c]|$)")


_TO_PERSIAN_DIGITS = str.maketrans("0123456789٠١٢٣٤٥٦٧٨٩", "۰۱۲۳۴۵۶۷۸۹" * 2)
LATIN_LETTER = re.compile(r"[A-Za-z]")


def persian_digits(s: str) -> str:
    """Latin and Arabic-Indic digits -> Persian digits, except in tokens with Latin letters
    (URLs, model names like "A4", English words)."""
    return "".join(
        tok if LATIN_LETTER.search(tok) else tok.translate(_TO_PERSIAN_DIGITS)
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
    s = re.sub(r"[ \t ]+", " ", s)
    return s.strip()


@dataclass(frozen=True)
class CommaFix:
    hamza: bool = False  # word-final "ء" -> "،" ("»" is handled per paragraph: fix_unopened_guillemets)
    latin: bool = False  # "," between Persian words -> "،" (any OCR'd book: Persian text has no Latin commas)


def detect_comma_misreads(pages: list[Page]) -> CommaFix:
    """Tesseract (fas) reads the Arabic comma in some fonts (e.g. Arial) as "»" or "ء". Only
    correct when the book has almost no real "،", so correctly OCR'd books are untouched."""
    text = normalize_letters("\n".join(ln.text for p in pages for ln in p.lines))
    closing = text.count("»")
    hamzas = sum(1 for m in FINAL_HAMZA.finditer(text) if m.group(1) + "ء" not in HAMZA_WORDS)
    suspects = closing + hamzas
    if suspects < 5 or text.count("،") >= 0.1 * suspects:
        return CommaFix()
    return CommaFix(hamza=hamzas >= 3)


# A Latin comma with Persian on both sides, or Persian before it at a line's end (marks and spaces between allowed). OCR reads "،" as "," in some typed
# books; Persian text never uses ",", so it's always a misread there. Digits on both sides ("۱,۰۰۰") are left alone.
_LATIN_COMMA = re.compile(r"(?<=[\u0600-\u06FF\u200c»)\]])(\s*),(?=\s*[\u0600-\u06FF«(\[]|\s*$)")
_DIGIT = "0123456789۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩"


def _latin_to_persian_commas(s: str) -> str:
    def swap(m: re.Match) -> str:
        before, after = s[m.start() - 1], s[m.end():].lstrip()[:1]
        return m.group(0) if before in _DIGIT and after in _DIGIT else "،"
    return _LATIN_COMMA.sub(swap, s)


def fix_misread_commas(s: str, fix: CommaFix) -> str:
    if fix.latin:
        s = _latin_to_persian_commas(s)
    if fix.hamza:
        s = FINAL_HAMZA.sub(lambda m: m.group(0) if m.group(1) + "ء" in HAMZA_WORDS else m.group(1) + "، ", s)
    s = re.sub(r"\s*،[\s\u200c]*", "، ", s)  # no space before a comma, one after
    s = re.sub(r"،(?:\s*،)+", "،", s)
    return re.sub(r" {2,}", " ", s).strip()


# A gap between a mark and its word is the typesetter's, not the text's (old type often sets one before ". ؟ ! :"):
# none before a closing mark, none after «. Commas are fix_misread_commas's. The training rules type it the same way
# (docs/TRAINING-DATA.md, rule 3).
_GAP_BEFORE_MARK = re.compile(r"[ \t\u200c]+(?=[.؛:؟!»?;])")
_GAP_AFTER_QUOTE = re.compile(r"«[ \t\u200c]+")
_CLOSING = tuple(".؛:؟!»?;،")


def close_marks(s: str) -> str:
    """No space before a closing mark, none after «."""
    return _GAP_AFTER_QUOTE.sub("«", _GAP_BEFORE_MARK.sub("", s))


def close_marks_across_lines(p: Paragraph) -> None:
    """The same where a line break falls in the gap: a line that starts with a closing mark, or a line that ends with
    «, loses the space (or kept verse break) that joins it to its neighbour (page markers between them stay)."""
    for i, seg in enumerate(p.segments):
        if seg not in (" ", "\n") or p.poem:  # a poem's breaks part its couplets
            continue
        before = next((x for x in reversed(p.segments[:i]) if isinstance(x, str) and x.strip()), "")
        after = next((x for x in p.segments[i + 1:] if isinstance(x, str) and x.strip()), "")
        if after.startswith(_CLOSING) or before.endswith("«"):
            p.segments[i] = ""


def pair_quotes(p: Paragraph) -> None:
    """Quotes only where they pair: a « kept with the » that closes it in the same paragraph (nested ones too), any
    other « or » left out. An edition's choice (convert --edition, "quotes": "paired"), for old typesetting that
    repeats « at the start of every line of a long quotation and often never closes it."""
    marks = [(si, ci, ch) for si, seg in enumerate(p.segments) if isinstance(seg, str)
             for ci, ch in enumerate(seg) if ch in "«»"]
    opened, keep = [], set()
    for si, ci, ch in marks:
        if ch == "«":
            opened.append((si, ci))
        elif opened:
            keep.update({opened.pop(), (si, ci)})
    gone = {(si, ci) for si, ci, _ in marks} - keep
    if not gone:
        return
    first = next((i for i, s in enumerate(p.segments) if isinstance(s, str) and s.strip()), None)
    for si, seg in enumerate(p.segments):
        if not isinstance(seg, str) or not any(g[0] == si for g in gone):
            continue
        seg = re.sub(r" {2,}", " ", "".join(ch for ci, ch in enumerate(seg) if (si, ci) not in gone))
        p.segments[si] = seg.lstrip() if si == first else seg


_SENTENCE_END = tuple(".!?؟…")
MIN_QUOTE_RUN = 3  # lines starting with « that are the repeating habit even where the quotation goes on without it
_PRIVATE_USE = "\ue000-\uf8ff\U000f0000-\U000fffff"  # marks a caller put in the text (an annotation's spans) and
                                                    # note marks (notes.NOTEREF): not the text's own
_LINE_EDGE = " \t\u200c" + _PRIVATE_USE  # spaces, half-spaces, and private-use marks (a caller's, note marks)


def _bare(line: str) -> str:
    return re.sub(f"^[{_LINE_EDGE}]+|[{_LINE_EDGE}]+$", "", line)


def drop_repeated_quotes(p: Paragraph) -> None:
    """Old type repeats « at the start of every line of verse or a long quotation, and closes it once. Such a « is
    dropped: one at a line's start when the line before also started with «, the quotation that opened there is
    still open at that line's end, and that line doesn't end a sentence (after one, a « can open a new quotation, such
    as the next turn of a dialogue). A run of such lines counts only if it looks like the habit throughout: it goes on
    until its quotation closes or the paragraph ends, or it has at least MIN_QUOTE_RUN lines. Two lines that start
    with « followed by more of the same quotation without one are two printed paragraphs the paragraphs joined, such
    as a letter's greeting and its first paragraph, each opening with « as a quotation over several paragraphs does.
    No » is added: the print's own close the quotation, and one over several paragraphs closes only in its last."""
    lines = [i for i, seg in enumerate(p.segments) if isinstance(seg, str) and seg.strip()]
    depth = 0  # quotations open
    level = None  # in a run of lines that start with «: the depth of the quotation they repeat
    run: list[int] = []  # the run's lines whose « would go (segment indexes)
    prev = ""  # the line before, without its edges

    def settle(closed: bool) -> None:
        nonlocal depth
        if run and not closed and len(run) + 1 < MIN_QUOTE_RUN:
            depth += len(run)  # not the habit: the « stay, each opening a quotation
        else:
            for i in run:
                at = p.segments[i].index("«")
                p.segments[i] = p.segments[i][:at] + p.segments[i][at + 1:].lstrip(" ")
        run.clear()

    for n, i in enumerate(lines):
        seg = p.segments[i]
        bare = _bare(seg)
        start = seg.index("«") if bare.startswith("«") else None
        if start is not None and level is not None and depth >= level and not prev.rstrip("»>").endswith(_SENTENCE_END):
            run.append(i)  # a repeat: the run goes on; its « is left out of the count
            skip = start
        else:
            if level is not None:
                settle(closed=depth < level)
            level = depth + 1 if start is not None else None  # a « opening a line: a run may start here
            skip = None
        for j, ch in enumerate(seg):
            if j == skip:
                continue
            if ch == "«":
                depth += 1
            elif ch == "»" and depth:
                depth -= 1
                if level is not None and depth < level and (skip is not None or j > start):  # after the opening «
                    settle(closed=True)
                    level = None  # the quotation closed on this line
        prev = bare
    settle(closed=True)  # the paragraph's end ends the run


def fix_unopened_guillemets(p: Paragraph) -> None:
    """Tesseract often reads the Persian comma "،" as "»". A "»" with no open "«" before it in the
    paragraph can't be a closing quotation mark, so it's a comma. Works per paragraph, because a
    quotation can open on one line and close on the next."""
    open_ = 0
    for i, seg in enumerate(p.segments):
        if not isinstance(seg, str) or not ("»" in seg or "«" in seg):
            continue
        out = []
        for ch in seg:
            if ch == "«":
                open_ += 1
            elif ch == "»":
                if open_:
                    open_ -= 1
                else:
                    ch = "،"
            out.append(ch)
        seg = re.sub(r"[ \t]+،", "،", "".join(out))  # no space before a comma...
        p.segments[i] = re.sub(r"،[ \t\u200c]*(?=[^\s.؛:؟!»?;])", "، ", seg)  # ...one after, unless a closing mark follows


def fix_mirrored_parens(p: Paragraph) -> None:
    """RTL OCR often emits the closing parenthesis as "(" (its visual shape), and
    parentheticals often span lines: "(با صدای آهسته(" -> "(با صدای آهسته)".
    Only paragraphs with more "(" than ")" are touched."""
    text = p.text
    if text.count("(") <= text.count(")"):
        return
    open_ = False
    for i, seg in enumerate(p.segments):
        if not isinstance(seg, str):
            continue
        chars = list(seg)
        for j, ch in enumerate(chars):
            if ch == "(":
                if open_:
                    chars[j] = ")"
                open_ = not open_
            elif ch == ")":
                open_ = False
        p.segments[i] = "".join(chars)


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


MARGIN_ZONE = 0.15  # top/bottom fraction of the page where running headers/footers live
MARGIN_MIN_CONF = 50  # margin lines OCR'd below this are page furniture read as junk (e.g. a footer in Latin)
SPARSE_PAGE = 0.25  # a page with less than this share of the book's typical word count: title, credits, contents
BIG_TYPE = 1.6  # a short line this many times the book's usual line height is a heading...
BIG_TYPE_DENSITY = 1.6  # ...if its letters are big too: few letters per line-height of width (body text ~2.5;
                        # two body lines merged into one tall box keep the body density)
HEADING_MIN_CONF = 60  # large-type headings read below this are usually OCR of an illustration
NUMBERED_MIN_CONF = 40


PAGE_NUMBER = re.compile(r"\d{1,4}")  # a running head's page number (\d: Latin, Persian and Arabic digits)


def _margin_key(text: str) -> str:
    """Compare header/footer lines ignoring page numbers, spacing and punctuation."""
    return re.sub(r"[\d۰-۹٠-٩\W_]+", "", text).lower()


def _in_margin(ln: Line, page: Page) -> bool:
    if not page.height:
        return False
    y = (ln.bbox[1] + ln.bbox[3]) / 2 / page.height
    return y < MARGIN_ZONE or y > 1 - MARGIN_ZONE


def _one_letter_apart(a: str, b: str) -> bool:
    """One letter changed, added or left out."""
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    short, long_ = sorted((a, b), key=len)
    return any(long_[:i] + long_[i + 1:] == short for i in range(len(long_)))


def _is_running_header(key: str, headers: set[str], numbered_edge: bool = False) -> bool:
    """A margin line that is a running header, allowing for OCR variants: the same text read slightly
    differently ("رکسائنا"), or only part of it ("رکسانا- کتابخانه مجازی" of "تک سایت رکسانا- …"). A line that only
    mentions a header among words of its own (a story's title in its text) isn't one: the shorter must be at least half
    the longer. A short head (3–5 letters, "تجلی") is too short for that: one letter misread ("نجلی") is allowed
    only on the page's outermost line next to a page number (numbered_edge), where text can't be mistaken for it."""
    if not headers or len(key) < 3:
        return False
    if key in headers:
        return True
    if len(key) < 6:
        return numbered_edge and any(len(h) < 6 and _one_letter_apart(key, h) for h in headers)
    close = lambda a, b: a in b and len(a) * 2 >= len(b)
    return any(
        close(key, h) or close(h, key) or difflib.SequenceMatcher(None, key, h, autojunk=False).ratio() >= 0.8
        for h in headers
    )


STRETCH_GAP = 4  # pages: a running head over one section of the book repeats at least this often (every other page,
                 # some of them misread or missing)
STRETCH_WORDS = 6  # a running head is a few words: a longer line repeated at a page's edge is the text's (a refrain)


def _big_type(ln: Line, line_h: float) -> bool:
    return bool(line_h) and ln.bbox[3] - ln.bbox[1] >= BIG_TYPE * line_h


def _in_stretch(nums: set[int]) -> bool:
    """Three pages or more, each within STRETCH_GAP pages of the one before."""
    n = sorted(nums)
    return any(b - a <= STRETCH_GAP and c - b <= STRETCH_GAP for a, b, c in zip(n, n[1:], n[2:]))


def _outermost(page: Page) -> list[Line]:
    """The page's top and bottom lines (not headings): where its running head and foot are, however deep its
    margins (a scan's text block sits lower on some pages than _in_margin's zone allows)."""
    lines = [ln for ln in page.lines if not ln.heading]
    if not lines:
        return []
    top, bottom = min(lines, key=lambda l: l.bbox[1]), max(lines, key=lambda l: l.bbox[3])
    return [top] if top is bottom else [top, bottom]


def running_headers(pages: list[Page], min_share: float = 0.2) -> set[str]:
    """Keys of lines repeated in the top/bottom zone of many pages (site banners, book titles), or regularly on a
    stretch of them: a story's title over every other page of that story, in a collection of stories, is on far fewer
    than min_share of the book's pages; on two pages, for a short story, when it is a chapter's title. A heading (a
    chapter's title, said so by an edition) isn't counted itself."""
    seen: dict[str, set[int]] = {}
    titles = {_margin_key(ln.text) for p in pages for ln in p.lines if ln.heading}
    for p in pages:
        for ln in p.lines:
            if not ln.heading and _in_margin(ln, p) and len(k := _margin_key(ln.text)) >= 3:
                seen.setdefault(k, set()).add(p.number)
    need = max(3, min_share * len(pages))
    # at least every few pages, on 3 pages or more, or 2 for a chapter's own title
    regular = lambda k, nums: len(nums) >= (2 if k in titles else 3) and max(nums) - min(nums) <= 2.5 * (len(nums) - 1)
    return {k for k, nums in seen.items() if len(nums) >= need or regular(k, nums)}


def section_heads(pages: list[Page], line_h: float) -> set[str]:
    """Keys of running heads that change with the book's sections (the chapter's name over its pages, as in
    Golestan), among the lines at a page's very top or bottom (_outermost), short and not in big type (a chapter's
    title on its first page, which its head repeats): OCR's readings of one head are counted together
    (_is_running_header), and a head is one that repeats within a stretch of pages (_in_stretch), however few pages
    its section has."""
    edge: dict[str, set[int]] = {}
    for p in pages:
        for ln in _outermost(p):
            if not _big_type(ln, line_h) and len(ln.text.split()) <= STRETCH_WORDS and len(k := _margin_key(ln.text)) >= 3:
                edge.setdefault(k, set()).add(p.number)
    groups: list[tuple[set[str], set[int]]] = []  # one head's readings, and the pages they're on
    for k, nums in sorted(edge.items(), key=lambda kv: -len(kv[1])):
        if group := next((g for g in groups if _is_running_header(k, g[0])), None):
            group[0].add(k)
            group[1].update(nums)
        else:
            groups.append(({k}, set(nums)))
    return {k for keys, nums in groups if _in_stretch(nums) for k in keys}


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


VERSE_SHORT = 0.06  # a verse line starts this share of the column's width or more from its left edge...
VERSE_INSET = 0.04  # ...and ends this share or more before its right edge (prose lines after a paragraph's first start there)


def _ends_sentence(text: str) -> bool:
    return re.sub(f"[{_PRIVATE_USE}\\s]+$", "", text).endswith(TERMINAL)


def _page_edges(page: Page) -> tuple[float, float] | None:
    """The text column's left and right edges on this page, in pixels: most lines start at the right edge, the full
    ones reach the left. Running headers and footers are left out (one can be wider than the text)."""
    boxes = [ln.bbox for ln in page.lines if not _in_margin(ln, page)]
    if len(boxes) < 6:
        return None
    return statistics.quantiles([b[0] for b in boxes], n=10)[0], statistics.quantiles([b[2] for b in boxes], n=10)[-1]


def _set_apart(ln: Line, edges: tuple[float, float] | None) -> bool:
    """A line short at the left and inset at the right, as verse is set, indented or centred."""
    if not edges:
        return False
    left, right = edges
    width = right - left
    return ln.bbox[0] - left > VERSE_SHORT * width and right - ln.bbox[2] > VERSE_INSET * width


COUPLET_HALF = (0.15, 0.5)  # each half-line of a couplet is this share of the text column's width
COUPLET_EVEN = 2.0  # the wider half at most this many times the other...
COUPLET_EVEN_ALONE = 1.5  # ...and for a couplet with none next to it, this, both halves read with this confidence:
COUPLET_CONF = 60
COUPLET_MIDDLE = 0.12  # the gap between the halves: its middle this near the column's middle (a share of its width)
TITLE_WIDTH = 0.35  # a title over couplets: narrower than this share of the column...
TITLE_CENTRE = 0.05  # ...its middle this near the column's middle...
TITLE_CHARS = 40  # ...and short
_NUMBER_ONLY = re.compile(r"^[\s0-9۰-۹/.\-–—ـ()]*$")  # a page or couplet number


def couplet_roles(page: Page, edges: tuple[float, float] | None) -> dict[int, str]:
    """The page's couplets, set as two half-lines side by side: for each of their lines (by id), "m1" (the right
    half-line, read first) or "m2". Two lines side by side make one when each is between a sixth and half of the text
    column wide, they are about as wide as each other and the gap between them is in the column's middle; one with no
    other couplet next to it, more alike, read with confidence (a prose line Tesseract cut in two is none). With three
    couplets or more on the page their columns are known, and a line alone in one of them, next to a couplet, is a
    half-line too (the other half lost); a short line centred over them is a "title" (a حکایت)."""
    if not edges:  # too few lines to measure the column by: their own extent
        if len(page.lines) < 2:
            return {}
        edges = min(ln.bbox[0] for ln in page.lines), max(ln.bbox[2] for ln in page.lines)
    left, right = edges
    width = right - left
    middle = (left + right) / 2
    wide = lambda ln: ln.bbox[2] - ln.bbox[0]
    narrow = lambda ln: (COUPLET_HALF[0] * width < wide(ln) < COUPLET_HALF[1] * width
                         and not _NUMBER_ONLY.match(ln.text) and len(LETTERS.findall(ln.text)) >= 2)

    def couplet(r: list[Line], ratio: float) -> bool:
        return (len(r) == 2 and narrow(r[0]) and narrow(r[1])
                and max(wide(r[0]), wide(r[1])) <= ratio * min(wide(r[0]), wide(r[1]))
                and abs((r[0].bbox[0] + r[1].bbox[2]) / 2 - middle) < COUPLET_MIDDLE * width)

    rs = rows([ln for ln in page.lines if len(LETTERS.findall(ln.text)) >= 2])  # specks don't part neighbours
    loose = [couplet(r, COUPLET_EVEN) for r in rs]
    sure = lambda r: couplet(r, COUPLET_EVEN_ALONE) and all(ln.conf is None or ln.conf >= COUPLET_CONF for ln in r)
    pairs = [r for i, r in enumerate(rs) if loose[i] and (
        (i > 0 and loose[i - 1]) or (i + 1 < len(rs) and loose[i + 1]) or sure(r))]
    roles = {id(ln): m for r in pairs for ln, m in zip(r, ("m1", "m2"))}
    if len(pairs) < 3:
        return roles
    med = statistics.median
    r0, r1 = med(r[0].bbox[0] for r in pairs), med(r[0].bbox[2] for r in pairs)
    l0, l1 = med(r[1].bbox[0] for r in pairs), med(r[1].bbox[2] for r in pairs)
    gutter, half = (l1 + r0) / 2, (r1 - l0) / 2
    for i, r in enumerate(rs):
        if len(r) != 1:
            continue
        ln = r[0]
        x0, x1 = ln.bbox[0], ln.bbox[2]
        by_couplet = any(0 <= j < len(rs) and id(rs[j][0]) in roles for j in (i - 1, i + 1))
        if by_couplet and narrow(ln) and x0 >= gutter - 0.1 * half and x1 <= r1 + 0.15 * half:
            roles[id(ln)] = "m1"
        elif by_couplet and narrow(ln) and x1 <= gutter + 0.1 * half and x0 >= l0 - 0.15 * half:
            roles[id(ln)] = "m2"
        elif (x1 - x0 < TITLE_WIDTH * width and abs((x0 + x1) / 2 - (left + right) / 2) < TITLE_CENTRE * width
              and len(ln.text.strip()) < TITLE_CHARS and LETTERS.search(ln.text)):
            roles[id(ln)] = "title"
    return roles


def _same_row(a: tuple, b: tuple) -> bool:
    """Side by side (the two halves of a couplet set in two columns): they overlap by half a line's height."""
    return min(a[3], b[3]) - max(a[1], b[1]) > 0.5 * min(a[3] - a[1], b[3] - b[1])


def build_paragraphs(
    pages: list[Page], drop: re.Pattern | None = None, min_conf: float = 0.0, ocr_fixes: bool = True
) -> list[Paragraph]:
    """Join visual lines into paragraphs, across page breaks.

    A line continues the previous one unless it starts a dialogue turn or a heading, or the
    previous line ended a sentence without running to the left margin (RTL line end), or
    there is an unusually large vertical gap (blank line) before it. Lines on sparse pages
    (title, credits, contents) stand alone.

    Headings: "فصل" + ordinal, a short line in large type, or a short numbered title ("۲ـ غلام")
    with space above it. A large-type title that wraps stays one heading.

    ocr_fixes: the fixes for what OCR misreads (a comma read as » or ء, mirrored parentheses); off for checked text
    (convert --lines), where a » with no « before it is a real one. Its marks can be trusted too, so there a dialogue
    line starts a paragraph only after a sentence's end or a colon (a turn opened mid-sentence, at a line break, stays).

    Verse keeps its lines: where a line joins the next and both are set apart (short at the left, inset at the right,
    against their own page's text column), the break stays ("\\n", a <br/> in the EPUB); a paragraph whose every
    line is kept so is verse. Prose lines after a paragraph's first start at the column's right edge, so two in a row
    are never set apart. Two lines side by side (a couplet in two columns) stay joined as before.

    A line ending in می- or نمی- (the print breaking a verb after its prefix) joins the next without the dash, with a
    half-space: the word made whole, as the prefix is written inside a line.
    """
    margins = _margins(pages)
    sparse = sparse_pages(pages)
    prev_sparse = False
    comma_fix = replace(detect_comma_misreads(pages), latin=True) if ocr_fixes else CommaFix()
    pitch = _line_pitch(pages)
    headers = running_headers(pages)
    heights = [ln.bbox[3] - ln.bbox[1] for p in pages for ln in p.lines]
    line_h = statistics.median(heights) if heights else 0
    heads = section_heads(pages, line_h)
    paras: list[Paragraph] = []
    cur: Paragraph | None = None
    prev_full = False
    prev_text = ""
    pending_pages: list[int] = []
    prev_apart = False  # the line before was set apart (on its own page)
    prev_box = None  # ...and its box, while on this page
    prev_role = None  # the line before was a couplet's "m1" or "m2"

    for page in pages:
        pending_pages.append(page.number)
        prev_top = prev_bottom = None
        edges = _page_edges(page)
        roles = couplet_roles(page, edges)
        outer = _outermost(page)
        prev_box = None
        page_sparse = page.number in sparse
        first_on_page = True
        for number, ln in enumerate(page.lines, 1):
            text = close_marks(fix_misread_commas(normalize_text(ln.text), comma_fix))
            if is_debris(ln, text) or (drop and drop.search(text)) or (ln.conf is not None and ln.conf < min_conf):
                continue
            numbered_edge = any(ln is o for o in outer) and bool(PAGE_NUMBER.search(ln.text))
            if not ln.heading and (
                _in_margin(ln, page) and (_is_running_header(_margin_key(ln.text), headers, numbered_edge)
                                          or (ln.conf is not None and ln.conf < MARGIN_MIN_CONF))
                or (_in_margin(ln, page) or any(ln is o for o in outer)) and not _big_type(ln, line_h)
                and _is_running_header(_margin_key(ln.text), heads, numbered_edge)  # a chapter's title in big type stays
            ):
                continue
            role = roles.get(id(ln))
            in_poem = role in ("m1", "m2")
            gap = ln.bbox[1] - prev_bottom if prev_bottom is not None else None
            after_break = cur is None or cur.heading or prev_sparse and first_on_page or _ends_sentence(prev_text)
            heading = (text if ln.heading or role == "title" else None) or match_heading(text) or (
                None if page_sparse else _layout_heading(ln, text, gap, line_h, page, margins, after_break))
            is_heading = heading is not None
            if heading:
                text = heading
            continues_heading = (
                is_heading and cur is not None and cur.heading and gap is not None and gap < 1.5 * line_h
            )
            starts_new = not continues_heading and not (in_poem and cur is not None and cur.poem and not is_heading) and (
                cur is None
                or cur.poem != in_poem  # a poem starts or ends
                or page_sparse
                or (first_on_page and prev_sparse)
                or cur.heading
                or is_heading
                or (DIALOGUE.match(re.sub(f"^[{_PRIVATE_USE}]+", "", text)) and (ocr_fixes or _ends_sentence(prev_text)))
                or (not prev_full and _ends_sentence(prev_text))
                or (pitch and prev_top is not None and ln.bbox[1] - prev_top > 2.2 * pitch)
            )
            if starts_new:
                cur = Paragraph(heading=is_heading, sparse=page_sparse, poem=in_poem and not is_heading,
                                id=ln.id or f"p{page.number:03d}-{number:02d}")
                paras.append(cur)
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
                elif prev_apart and _set_apart(ln, edges) and not (prev_box and _same_row(prev_box, ln.bbox)):
                    cur.segments.append("\n")  # verse: the line stays a line
                else:
                    cur.segments.append(" ")
            cur.segments.extend(pending_pages)
            pending_pages = []
            cur.segments.append(text)
            if ln.conf is not None:
                cur.confs.append(ln.conf)

            prev_text = text
            prev_role = role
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
        if ocr_fixes:
            fix_mirrored_parens(p)
            fix_unopened_guillemets(p)
        close_marks_across_lines(p)
        lines = sum(1 for seg in p.segments if isinstance(seg, str) and seg.strip())
        p.verse = not p.poem and 0 < p.segments.count("\n") == lines - 1
    apply_contents(paras)
    return paras


CONTENTS_ENTRY = re.compile(r"^\s*(?:[۰-۹0-9]{1,3}|ا)?\s*[-–—ـ:.)]?\s*(.*?)[\s.…_ـ]*[۰-۹0-9]*\s*$")


def _letters(text: str) -> str:
    return "".join(re.findall(r"[\u0621-\u064A\u067E-\u06D3]", normalize_letters(text)))


def contents_entries(paras: list[Paragraph]) -> list[tuple[str, float]]:
    """(entry, confidence) from the book's contents page: a sparse page (title, credits, contents) with
    at least 4 numbered lines. Numbers and page numbers are stripped."""
    entries = []
    for p in paras:
        if not p.sparse or p.heading:
            continue
        numbered = bool(re.match(r"^\s*(?:[۰-۹0-9]{1,3}|ا)\s*[-–—ـ:.)]?\s*\S", p.text)) or bool(re.search(r"[۰-۹0-9]+\s*$", p.text))
        m = CONTENTS_ENTRY.match(p.text)
        entry = m.group(1).strip(" :.") if m else ""
        if numbered and len(_letters(entry)) >= 3 and len(entry.split()) <= 10:
            entries.append((entry, p.conf or 0.0))
    return entries if len(entries) >= 4 else []


def apply_contents(paras: list[Paragraph], fix_ratio: float = 0.6, promote_ratio: float = 0.85) -> None:
    """Use the book's contents page: a chapter heading OCR'd worse than its contents entry takes the entry's
    text ("راه شکست. ما" -> "راه شکستن طلسم"), and a short standalone line in the text that matches an
    entry becomes a heading (titles that aren't set apart by size or numbering)."""
    entries = contents_entries(paras)
    if not entries:
        return
    keyed = [(e, c, _letters(e)) for e, c in entries]

    def best(text: str) -> tuple[float, str, float]:
        k = _letters(text)
        return max(((difflib.SequenceMatcher(None, k, ek, autojunk=False).ratio(), e, c) for e, c, ek in keyed),
                   default=(0.0, "", 0.0))

    for p in paras:
        if p.sparse:
            continue
        if p.heading:
            ratio, entry, conf = best(p.text)
            if ratio >= fix_ratio and conf > (p.conf or 0):
                p.segments = [s for s in p.segments if isinstance(s, int)] + [entry]
        elif len(p.text.split()) <= 10 and best(p.text)[0] >= promote_ratio:
            p.heading = True
