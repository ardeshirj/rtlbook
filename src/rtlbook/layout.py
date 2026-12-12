"""Reading order of OCR lines on a page.

Tesseract reads a page block by block, so two-column verse (the two half-lines of each couplet side
by side) comes out column by column: all right half-lines, then all left ones. Here lines that sit
side by side are grouped into one row; rows are read top to bottom, and each row right to left.
Single-column prose keeps its order.

Not handled: two-column prose (newspaper style), where text flows down each column.
"""

from __future__ import annotations

import re
import statistics

from rtlbook.model import Line, Page

MIN_V_OVERLAP = 0.5  # side by side: vertical overlap of at least half the shorter line's height


def _side_by_side(a: Line, b: Line) -> bool:
    ax0, ay0, ax1, ay1 = a.bbox
    bx0, by0, bx1, by1 = b.bbox
    v = min(ay1, by1) - max(ay0, by0)
    h = min(ax1, bx1) - max(ax0, bx0)
    return v >= MIN_V_OVERLAP * min(ay1 - ay0, by1 - by0) and h <= 0


def rows(lines: list[Line]) -> list[list[Line]]:
    """Lines grouped into rows, top to bottom; each row right to left."""
    if len(lines) < 2:
        return [[ln] for ln in lines]
    out: list[list[Line]] = []
    for ln in sorted(lines, key=lambda l: (l.bbox[1], -l.bbox[2])):
        for row in reversed(out[-3:]):  # only rows close above can share a line's height
            if all(_side_by_side(ln, other) for other in row):
                row.append(ln)
                break
        else:
            out.append([ln])
    for row in out:
        row.sort(key=lambda l: -l.bbox[2])
    out.sort(key=lambda r: min(l.bbox[1] for l in r))
    return out


SLIVER_H = 0.4  # a "line" under this share of the book's usual line height (a sliver: letters' tails cut from the
                # line above) or narrower than that height (a speck: a bit of an ornamental frame, a smudge)...
SLIVER_CONF = 30  # ...read with less confidence than this is no line...
ROW_MIDDLE = 0.3  # ...or sits in a row of text (_in_a_row)
LINE_START = 0.01  # ...or starts where the column's lines do (its right edge, within this share of its width): a
                   # paragraph's short last line whose box Tesseract's layout cut short is read badly, but it ends the
                   # paragraph
_DIGIT = re.compile(r"\d")  # ...unless it has digits: a page number is short (digits have no tails) and often read badly


def _in_a_row(ln: Line, others: list[Line]) -> bool:
    """Another line beside it (not around it) sits at its height, their middles within ROW_MIDDLE of that line's
    height: a piece of a line of text, such as a word of handwriting Tesseract cut from its line. The tails of a
    line's letters hang below its middle; a piece inside a line's span is that line's own words found twice."""
    mid = (ln.bbox[1] + ln.bbox[3]) / 2
    return any(o is not ln and (o.bbox[2] <= ln.bbox[0] or o.bbox[0] >= ln.bbox[2])
               and abs((o.bbox[1] + o.bbox[3]) / 2 - mid) < ROW_MIDDLE * (o.bbox[3] - o.bbox[1]) for o in others)


def _inside(ln: Line, others: list[Line]) -> bool:
    """Within another line's box, over half its own height: letters that line has, found a second time."""
    h = ln.bbox[3] - ln.bbox[1]
    return any(o is not ln and min(o.bbox[2], ln.bbox[2]) > max(o.bbox[0], ln.bbox[0])
               and min(o.bbox[3], ln.bbox[3]) - max(o.bbox[1], ln.bbox[1]) > 0.5 * h for o in others)


def drop_slivers(pages: list[Page]) -> int:
    """Take slivers and specks out of the pages' lines; how many. Tesseract's layout sometimes finds the tails of a
    line's letters, a dotted rule, the pieces of a page's ornamental frame or a smudge as lines of their own, and the
    reader makes words of them. Such a line is small and read with little confidence, and lies between the rows of
    text, outside the text column (a frame beside it) or within another line's box (letters it has, found twice); one
    alone in a row of text, inside the column, is a piece of that row's line and stays, and so does one starting at
    the column's right edge, where lines start."""
    heights = [ln.bbox[3] - ln.bbox[1] for p in pages for ln in p.lines]
    if not heights:
        return 0
    usual = statistics.median(heights)
    dropped = 0
    for p in pages:
        big = [ln for ln in p.lines if ln.bbox[2] - ln.bbox[0] >= usual]
        column = ((statistics.quantiles([b.bbox[0] for b in big], n=10)[0],
                   statistics.quantiles([b.bbox[2] for b in big], n=10)[-1]) if len(big) >= 6 else None)
        outside = lambda ln: column is not None and (ln.bbox[2] <= column[0] or ln.bbox[0] >= column[1])
        starts_a_line = lambda ln: column is not None and abs(ln.bbox[2] - column[1]) < LINE_START * (column[1] - column[0])
        kept = [ln for ln in p.lines if not (
            (ln.bbox[3] - ln.bbox[1] < SLIVER_H * usual or ln.bbox[2] - ln.bbox[0] < usual)
            and ln.conf is not None and ln.conf < SLIVER_CONF and not _DIGIT.search(ln.text) and not starts_a_line(ln)
            and (outside(ln) or _inside(ln, p.lines) or not _in_a_row(ln, p.lines)))]
        dropped += len(p.lines) - len(kept)
        p.lines = kept
    return dropped


def reading_order(lines: list[Line]) -> list[Line]:
    return [ln for row in rows(lines) for ln in row]
