"""Line finders: a page's image in, its printed lines out, each a box (and its words' boxes where the finder gives
them), for a line reader (readers.py) to read one by one (`pipeline.read_lines`). `convert --finder` picks one;
Tesseract's layout analysis is the only one yet (DESIGN.md §3)."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Protocol

from PIL import Image

from rtlbook import ocr, preprocess

Box = tuple[int, int, int, int]  # x0, y0, x1, y1 in the page's pixels


@dataclass(frozen=True)
class FoundLine:
    box: Box
    words: tuple[Box, ...] = ()  # its words' boxes, right to left, where the finder gives them


class Finder(Protocol):
    """What finds a page's lines. Optional: `pad`, (above and below, at each end) in pixels at 300 dpi around a line
    cut for reading, for a finder whose boxes are tight or already grown; pipeline.LINE_PAD (Tesseract's) if unset."""

    name: str

    def find(self, image: Image.Image, rule: Box | None, gray: Image.Image | None = None) -> list[FoundLine]:
        """The lines of a binarized page, top to bottom, each split at column gaps (`columns`); `rule`: the rule above
        the page's notes, if it has one (pipeline.foot_rule); `gray`: the page before binarizing, for a finder that
        sees it so (a detector trained on page images)."""
        ...


def columns(rows: list[list[ocr.Word]]) -> list[list[ocr.Word]]:
    """A page's rows of words split at column gaps that line up across it (a couplet's two halves): the step every
    finder takes on its rows (`ocr.split_columns`), each row a list of `ocr.Word`, right to left. A finder giving only
    boxes gives a row's pieces as its words (text "", confidence 0: a detector's segments of a row, broken at gaps)."""
    return ocr.split_columns(rows)


MIN_LINE_H, MAX_LINE_H = 12, 400  # pixels at 300 dpi: a shorter "line" is a speck, a taller one a picture


FOOT_PSMS = (4, 6)  # the strip under the foot rule, cut out alone, read as a column of lines and as one block of text


def _box(words: list[ocr.Word]) -> Box:
    return min(w.x0 for w in words), min(w.y0 for w in words), max(w.x1 for w in words), max(w.y1 for w in words)


def _shift(words: list[ocr.Word], dy: int) -> list[ocr.Word]:
    return _moved(words, 0, dy)


def _moved(words: list[ocr.Word], dx: int, dy: int) -> list[ocr.Word]:
    return [replace(w, x0=w.x0 + dx, x1=w.x1 + dx, y0=w.y0 + dy, y1=w.y1 + dy) for w in words]


def find_words(words_of, img: Image.Image, rule: Box | None) -> list[list[ocr.Word]]:
    """Tesseract's lines on a page, each a list of words right to left: what its layout finds (`words_of(image, psm)`,
    psm None for the page's own: `ocr.layout_words` for the reader slot, `ocr.ocr_words` for whole pages read), the
    lines it lost found again (`_with_missed`), split at column gaps (`columns`: a lost couplet's two halves too),
    those under the foot rule found again (`_with_foot`). The split comes before the foot's: its tries are measured by
    their lines' widths, as split."""
    found = columns(raw_lines(words_of, img))
    return _with_foot(lambda im, psm: columns(words_of(im, psm)), img, rule, found)


def raw_lines(words_of, img: Image.Image) -> list[list[ocr.Word]]:
    """Tesseract's lines on a binarized page as its layout gives them (`words_of(image, None)`) and the lines it lost,
    found again (`_with_missed`), not yet split at column gaps: find_words splits them (`columns`), the line set cutter
    its own way (`lines.split_at_gaps`)."""
    return _with_missed(words_of, img, words_of(img, None))


def _with_foot(find, img, rule, found):
    """`found` (the page's lines), those under the foot rule found again on the strip below it, cut out alone with the
    rule taken out: Tesseract's layout can take a rule and the line just under it together for a picture and lose the
    line (Golestan, 1937: the first line of a page's notes). On so little text neither of its modes finds every line
    on every page, so the page's own lines there and each mode's (`find(image, psm)`) compete: the widest in all wins.
    Only there: taking the page's other rules out too (the one under a running head) changes how it lays out the
    whole page, and loses lines of text."""
    if rule is None:
        return found
    middle = lambda f: (_box(f)[1] + _box(f)[3]) / 2
    strip = preprocess.erase(img, [rule], pad=4).crop((0, rule[1], img.width, img.height))
    tries = [[f for f in found if middle(f) >= rule[3]]] + [[_shift(f, rule[1]) for f in find(strip, psm)] for psm in FOOT_PSMS]
    best = max(tries, key=lambda fs: sum(_box(f)[2] - _box(f)[0] for f in fs))
    return [f for f in found if middle(f) < rule[3]] + best


MISSED_PAD = 0.3  # a found line's box covers its ink this many of the page's usual line heights above and below (the
                  # layout's boxes leave out some dots and tails)
MISSED_MIN_H = 0.5  # a row of ink no line covers is a line missed when it is at least this many usual line heights
MISSED_MAX_H = 2.5  # high, at most this many, and at least one usual line height wide
MISSED_PSMS = (4, 7, 13)  # the strip of a line missed, the rest of the page taken out: as a column of lines, else as
                          # one line, else as one raw line (no layout: on some clean lines every layout mode finds none)


def missed_rows(img, boxes: list[tuple[int, int, int, int]], height: float) -> list[tuple[int, int]]:
    """Rows of ink (y0, y1) on a binarized page that no line's box covers, within the text's column (the found lines'
    left and right ends, so a scan's dark edges don't count): a line Tesseract's layout lost."""
    import numpy as np

    ink = np.asarray(img.convert("L")) < 128
    x0, x1 = min(b[0] for b in boxes), max(b[2] for b in boxes)
    ink = ink[:, x0:x1].copy()
    pad = round(MISSED_PAD * height)
    for bx0, by0, bx1, by1 in boxes:
        ink[max(0, by0 - pad):by1 + pad, max(0, bx0 - x0 - pad):max(0, bx1 - x0 + pad)] = False
    rows = ink.any(axis=1)
    out, start = [], None
    for y, on in enumerate(list(rows) + [False]):
        if on and start is None:
            start = y
        elif not on and start is not None:
            cols = np.flatnonzero(ink[start:y].any(axis=0))
            if MISSED_MIN_H * height <= y - start <= MISSED_MAX_H * height and cols[-1] - cols[0] >= height:
                out.append((start, y))
            start = None
    return out


def _rows_joined(lines: list[list[ocr.Word]]) -> list[list[ocr.Word]]:
    """Lines that share a row (each one's middle within the other's height) joined into one, right to left: on a
    strip of a line alone, Tesseract's layout can give its words as lines of their own."""
    out: list[list[ocr.Word]] = []
    for ln in sorted(lines, key=lambda l: _box(l)[1]):
        y0, y1 = _box(ln)[1], _box(ln)[3]
        for row in out:
            r0, r1 = _box(row)[1], _box(row)[3]
            if r0 <= (y0 + y1) / 2 <= r1 or y0 <= (r0 + r1) / 2 <= y1:
                row[:] = sorted(row + ln, key=lambda w: -w.x1)
                break
        else:
            out.append(list(ln))
    return out


WORD_GAP = 0.3  # a gap in a raw line's ink this many usual line heights wide is one between words


def _ink_words(strip, line: list[ocr.Word], left: int, top: int, height: float) -> list[ocr.Word]:
    """A line read raw (`--psm 13`: one box, which can take in the strip's whole height and a scan's dark edge) as its
    words: the runs of ink in its box apart by WORD_GAP line heights or more, each its ink's own box, right to left, so
    a couplet's two halves are found apart (`columns`) as in the page's other lines; none without ink. `left`, `top`:
    the strip's place on the page."""
    import numpy as np

    x0, y0, x1, y1 = _box(line)
    ink = np.asarray(strip.convert("L"))[y0 - top:y1 - top, x0 - left:x1 - left] < 128
    runs, start, gap = [], None, 0
    for x, on in enumerate(list(ink.any(axis=0)) + [False] * (round(WORD_GAP * height) + 1)):
        if on:
            if start is None:
                start = x
            gap, end = 0, x + 1
        elif start is not None:
            gap += 1
            if gap > WORD_GAP * height:
                runs.append((start, end))
                start = None
    words = []
    for a, b in runs:
        rows = np.flatnonzero(ink[:, a:b].any(axis=1))
        words.append(replace(line[0], x0=x0 + a, x1=x0 + b, y0=y0 + int(rows[0]), y1=y0 + int(rows[-1]) + 1))
    return sorted(words, key=lambda w: -w.x1)


def _a_line(box: Box, y0: int, y1: int, height: float) -> bool:
    """A line found in a missed row (y0, y1): its middle in the row, at least MISSED_MIN_H usual line heights high (not
    a speck) and wider than high (not a scan's edge)."""
    x0, top, x1, bottom = box
    return y0 <= (top + bottom) / 2 <= y1 and bottom - top >= MISSED_MIN_H * height and x1 - x0 >= bottom - top


def _with_missed(words_of, img, found):
    """`found` (the page's lines, as Tesseract's layout gives them) and the lines it lost: on some pages it finds no
    line at all in a row of clean print, a paragraph's short last line or a whole line of text, in every page mode
    (Charand-o Parand, 1962: 26 lines on 12 of 137 pages). A row of ink that no line's box covers (`missed_rows`) is
    cut out alone, within the text's column and with the other lines taken out, and its lines found there
    (`words_of(image, psm)`); on some clean lines every layout mode finds nothing (a story's title, a paragraph's last
    line), and the strip is taken as one raw line. The lines found are put in order by their tops; reading order (a
    row's lines side by side, right to left) is made later, from the boxes (`layout.rows`)."""
    boxes = [_box(f) for f in found]
    heights = sorted(b[3] - b[1] for b in boxes if MIN_LINE_H <= b[3] - b[1] <= MAX_LINE_H)
    if not heights:
        return found
    height = heights[len(heights) // 2]
    pad = round(MISSED_PAD * height)
    left = max(0, min(b[0] for b in boxes) - pad)  # the text's column, as missed_rows sees it, and a little more
    right = min(img.width, max(b[2] for b in boxes) + pad)
    more = []
    rest = None  # the page with its lines taken out, made once
    for y0, y1 in missed_rows(img, boxes, height):
        top = max(0, y0 - pad)
        rest = rest or preprocess.erase(img, boxes, pad=pad)
        strip = rest.crop((left, top, right, min(img.height, y1 + pad)))
        for psm in MISSED_PSMS:
            got = [_moved(f, left, top) for f in words_of(strip, psm)]
            if psm == 13:  # a raw line's one box made its words, clipped to its ink; words read (the page route's) kept
                got = [_ink_words(strip, f, left, top, height) if len(f) == 1 and not f[0].text else f for f in got]
            got = [f for f in (_rows_joined(got) if psm != 13 else got) if f and _a_line(_box(f), y0, y1, height)]
            if got:  # else the next mode: a speck found alone is no line
                more += got
                break
    return sorted(found + more, key=lambda f: _box(f)[1]) if more else found


class Tesseract:
    """Tesseract's layout analysis alone, without reading (`ocr.layout_words`, in the page mode `psm`), with the lines
    it lost found again, split at column gaps and those under the foot rule found again (`find_words`)."""

    def __init__(self, lang: str = "fas", psm: int = 4):
        self.lang, self.psm = lang, psm
        self.name = self.named(lang)

    @staticmethod
    def named(lang: str) -> str:
        return f"{ocr.tesseract_version()} {lang}"  # e.g. "tesseract 5.3.0 fas": another version is another finder

    def find(self, image: Image.Image, rule: Box | None, gray: Image.Image | None = None) -> list[FoundLine]:
        found = find_words(lambda im, psm: ocr.layout_words(im, self.lang, psm or self.psm), image, rule)
        return [FoundLine(_box(words), tuple((w.x0, w.y0, w.x1, w.y1) for w in words)) for words in found]


DEFAULT = "tesseract"
FINDERS = {  # each made for the book's OCR language(s) and Tesseract's page mode (--psm)
    "tesseract": Tesseract,
}


def describe(name: str, lang: str) -> str:
    """The finder's name with its version, for report.json and the OCR cache key: without making it where it can
    name itself (`named`)."""
    if name not in FINDERS:
        raise ValueError(f"unknown line finder {name!r}: one of {', '.join(FINDERS)}")
    named = getattr(FINDERS[name], "named", None)
    return named(lang) if named else get(name, lang).name


def get(name: str, lang: str = "fas", psm: int = 4) -> Finder:
    if name not in FINDERS:
        raise ValueError(f"unknown line finder {name!r}: one of {', '.join(FINDERS)}")
    return FINDERS[name](lang, psm)
