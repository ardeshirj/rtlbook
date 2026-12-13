"""Verse on a page (DESIGN.md §4.7): lines set apart from the text column (verse in prose keeps its lines), and
couplets set as two half-lines side by side."""

from __future__ import annotations

import re
import statistics

from rtlbook.chars import LETTERS
from rtlbook.furniture import _in_margin
from rtlbook.layout import rows
from rtlbook.model import Line, Page

VERSE_SHORT = 0.06  # a verse line starts this share of the column's width or more from its left edge...
VERSE_INSET = 0.04  # ...and ends this share or more before its right edge (prose lines after a paragraph's first start there)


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
