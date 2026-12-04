"""Footnotes in a book's pages: the block of notes at a page's foot, taken out of its text.

A scanned book sets its notes at the page's foot under a short rule, in smaller type, each "N - text" (several to a
line in Golestan, 1937). A page's foot is a footnote block when two of three signs agree: a printed rule above it,
type smaller than the text's (its lines' height, or the distance between them), and a note's start, a number and a
dash (at a line's start, or after another note on the line: a misread dash doesn't hide a block). Its lines move
from the page's lines to its notes.
"""

from __future__ import annotations

import re
import statistics
from dataclasses import dataclass

from rtlbook.model import Line, Page

NOTE_TYPE = 0.88  # a note's lines are at most this share of the text's height, or this share of its line spacing
NOTES_BELOW = 0.25  # a rule above notes is below this share of the page's height (a page whose text ends early has
                    # its notes, and their rule, above the middle); the rules above are a running head's
NUMBERED = re.compile(r"^\s*[0-9۰-۹٠-٩]{1,3}\s*[-–—ـ]")  # "۳ - ..." starts a note
NOTE_START = re.compile(r"(?:^|(?<=[\s.،؛]))[0-9۰-۹٠-٩]{1,3}\s*[-–—ـ]")  # ...at a line's start or after another


def _middle(ln: Line) -> float:
    return (ln.bbox[1] + ln.bbox[3]) / 2


def _small(lines: list[Line], line_h: float, pitch: float | None) -> bool:
    """Smaller type than the text's: shorter lines, or (two lines or more) closer together."""
    if statistics.median(ln.bbox[3] - ln.bbox[1] for ln in lines) <= NOTE_TYPE * line_h:
        return True
    tops = sorted(ln.bbox[1] for ln in lines)
    steps = [b - a for a, b in zip(tops, tops[1:]) if b - a > 0.3 * line_h]  # not two halves of one row
    return bool(pitch and steps) and statistics.median(steps) <= NOTE_TYPE * pitch


def foot(page: Page, line_h: float, pitch: float | None) -> list[Line]:
    """The page's footnote block, or nothing. Its top is the lowest rule with lines below it (below the running
    head's); without one, the topmost numbered line of the run of small lines at the page's foot."""
    lines = sorted(page.lines, key=_middle)
    rules = [r for r in page.rules if r[1] > NOTES_BELOW * page.height and any(_middle(ln) > r[3] for ln in lines)]
    if rules:
        rule = max(rules, key=lambda r: r[1])
        block = [ln for ln in lines if _middle(ln) > rule[3]]
    else:
        run = []
        for ln in reversed(lines):
            if ln.bbox[3] - ln.bbox[1] > NOTE_TYPE * line_h:
                break
            run.insert(0, ln)
        numbered = [i for i, ln in enumerate(run) if NUMBERED.match(ln.text)]
        block = run[numbered[0]:] if numbered else []
    if not block or len(block) == len(lines):
        return []
    signs = bool(rules) + _small(block, line_h, pitch) + any(NOTE_START.search(ln.text) for ln in block)
    return block if signs >= 2 else []


def find_notes(pages: list[Page]) -> int:
    """Move each page's footnote block from its lines to its notes (in reading order); the number of pages with
    notes. The text's line height and spacing are the book's medians, over every page."""
    from rtlbook.text import _line_pitch

    heights = [ln.bbox[3] - ln.bbox[1] for p in pages for ln in p.lines]
    if not heights:
        return 0
    line_h, pitch = statistics.median(heights), _line_pitch(pages)
    found = 0
    for page in pages:
        block = foot(page, line_h, pitch)
        if block:
            ids = {id(ln) for ln in block}
            page.notes = [ln for ln in page.lines if id(ln) in ids]
            page.lines = [ln for ln in page.lines if id(ln) not in ids]
            found += 1
    return found


@dataclass
class Note:
    number: int | None  # None: the block's text before its first number (a note carried over from the page before)
    text: str


_FA = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
# A note's number and what follows it: a dash; or, OCR misreading them, a comma, stop, colon or zero for the dash, or
# nothing; a lone ه for ۵ and ا for ۱, with a dash
NOTE_MARK = re.compile(r"(?<![0-9۰-۹٠-٩])([0-9۰-۹٠-٩]{1,2})\s*(?:([-–—ـ])|[،.:۰](?=\s)|(?=\s))"
                       r"|(?<![\u0600-\u06FF])([هاٱ])\s*([-–—ـ])")
LETTER_DIGIT = {"ه": 5, "ا": 1, "ٱ": 1}
MAX_SKIP = 2  # a note's number may skip this many (a note OCR lost) when its dash is a dash


def split_notes(lines: list[Line]) -> list[Note]:
    """A page's notes block, its lines in reading order, as notes: the joined text cut where each note's number
    starts it. The numbers run on from one to the next (Golestan starts at 1 on each page), so a number in a note's
    text is no new note. With a dash, a number is the next one or a little further on (a note lost), or the one just
    before again (the next misread: ۲ for ۳); anything OCR made of a number or its dash (no dash, ، . : or ۰ for it,
    ه for ۵, ا for ۱) counts only as the very next number."""
    from rtlbook.text import normalize_text

    text = normalize_text(" ".join(ln.text for ln in lines))
    starts: list[tuple[int, int, int]] = []  # (number, where its mark starts, where its text starts)
    for m in NOTE_MARK.finditer(text):
        last = starts[-1][0] if starts else 0
        if m.group(3):  # a letter for a digit
            n, sure = LETTER_DIGIT[m.group(3)], False
        else:
            n, sure = int(m.group(1).translate(_FA)), m.group(2) is not None
        if n == last + 1 or sure and last and (last + 1 < n <= last + 1 + MAX_SKIP or n == last):
            starts.append((max(n, last + 1), m.start(), m.end()))
    notes = []
    if not starts or text[:starts[0][1]].strip(" .،"):
        head = text[:starts[0][1]] if starts else text
        if head.strip(" .،"):
            notes.append(Note(None, head.strip()))
    for k, (n, _, at) in enumerate(starts):
        end = starts[k + 1][1] if k + 1 < len(starts) else len(text)
        notes.append(Note(n, text[at:end].strip()))
    return notes
