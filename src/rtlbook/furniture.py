"""Page furniture (DESIGN.md §4.4): running headers, footers and watermarks repeated at pages' edges, and running heads
that change by section, found so that build_paragraphs leaves them out."""

from __future__ import annotations

import difflib
import re
import statistics

from rtlbook.model import Line, Page

MARGIN_ZONE = 0.15  # top/bottom fraction of the page where running headers/footers live
MARGIN_MIN_CONF = 50  # margin lines OCR'd below this are page furniture read as junk (e.g. a footer in Latin)
BIG_TYPE = 1.6  # a short line this many times the book's usual line height is a heading (text._layout_heading)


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


SUNK = 4  # usual line heights: a page's top row set this far below where the book's pages start (its bottom row this
          # far above where they end) isn't at the page's edge. A story's title on its opening page is sunk 6 to 14
          # (Hedayat's collections, 1962-63); a running head sits within 1 of the usual top (Golestan, 1937)


def usual_edges(pages: list[Page]) -> tuple[float, float] | None:
    """Where the book's pages start and end: the usual top of a page's top row and bottom of its bottom row (medians,
    in pixels, over the pages with two rows or more); None for fewer than three such pages."""
    from rtlbook.layout import rows

    tops, bottoms = [], []
    for p in pages:
        found = rows([ln for ln in p.lines if not ln.heading])
        if len(found) >= 2:
            tops.append(min(ln.bbox[1] for ln in found[0]))
            bottoms.append(max(ln.bbox[3] for ln in found[-1]))
    return (statistics.median(tops), statistics.median(bottoms)) if len(tops) >= 3 else None


def _outermost(page: Page, edges: tuple[float, float] | None = None, line_h: float = 0) -> list[Line]:
    """The lines of the page's top and bottom rows (not headings): where its running head and foot are, however deep
    its margins (a scan's text block sits lower on some pages than _in_margin's zone allows). A row: a head can share
    it with the page number and the chapter's name (Golestan, 1937), set a little higher. A row far from where the
    book's pages start and end (`edges`, usual_edges; SUNK usual line heights `line_h`) is no edge: a story's title
    sunk on its opening page, or alone on a page, is the text's, though its words head the pages after it; so is the
    last line of a page that ends short."""
    from rtlbook.layout import rows

    found = rows([ln for ln in page.lines if not ln.heading])
    if not found:
        return []
    top, bottom = found[0], found[-1]
    at_top = at_bottom = True
    if edges and line_h:
        at_top = min(ln.bbox[1] for ln in top) <= edges[0] + SUNK * line_h
        at_bottom = max(ln.bbox[3] for ln in bottom) >= edges[1] - SUNK * line_h
    if top is bottom:
        return top if at_top or at_bottom else []
    return (top if at_top else []) + (bottom if at_bottom else [])


def running_headers(pages: list[Page], min_share: float = 0.2) -> set[str]:
    """Keys of lines repeated in the top/bottom zone of many pages (site banners, book titles), or regularly on a
    stretch of them: a story's title over every other page of that story, in a collection of stories, is on far fewer
    than min_share of the book's pages; on two pages, for a short story, when it is a chapter's title. A heading (a
    chapter's title, said so by a correction) isn't counted itself."""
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
    Golestan), among the lines of a page's top or bottom row (_outermost, wherever the row is: a story's title sunk on
    its opening page is counted with the heads that repeat it, on two pages only in a short story), short and not in
    big type (a chapter's title on its first page, which its head repeats): OCR's readings of one head are counted together
    (_is_running_header), and a head is one that repeats within a stretch of pages (_in_stretch), however few pages
    its section has."""
    edge: dict[str, set[int]] = {}
    for p in pages:
        for ln in _outermost(p):  # a title sunk on its page too: it stays (is_furniture), and counts with its heads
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


def is_furniture(ln: Line, page: Page, outer: list[Line], headers: set[str], heads: set[str], line_h: float) -> bool:
    """A line to leave out of the text: in the top or bottom zone, a running header (running_headers) or read as junk;
    or there or at the page's very top or bottom (`outer`, _outermost), a section's running head (section_heads), unless
    in big type (a chapter's title, the same words as its head). A corrected line (Line.checked: a person gave its
    text, so it is text) never is, nor a heading said so by a correction."""
    if ln.heading or ln.checked:
        return False
    key = _margin_key(ln.text)
    margin = _in_margin(ln, page)
    edge = any(ln is o for o in outer)
    numbered_edge = edge and bool(PAGE_NUMBER.search(ln.text))
    return (margin and (_is_running_header(key, headers, numbered_edge)
                        or (ln.conf is not None and ln.conf < MARGIN_MIN_CONF))
            or (margin or edge) and not _big_type(ln, line_h) and _is_running_header(key, heads, numbered_edge))
