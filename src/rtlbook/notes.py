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
from dataclasses import dataclass, replace

from rtlbook.chars import TO_LATIN_DIGITS
from rtlbook.furniture import _in_margin, _is_running_header, _margin_key, running_headers
from rtlbook.model import Line, Page, usual_line_height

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


def foot(page: Page, line_h: float, pitch: float | None, furniture: frozenset[int] = frozenset()) -> list[Line]:
    """The page's footnote block, or nothing. Its top is the lowest rule with lines below it (below the running
    head's); without one, the topmost numbered line of the run of small lines at the page's foot. Lines in
    `furniture` (ids: a footer repeated on many pages) are no part of it, and no sign of one."""
    lines = sorted((ln for ln in page.lines if id(ln) not in furniture), key=_middle)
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


def _footer(ln: Line, page: Page, headers: set[str]) -> bool:
    """A line repeated in the margins of many pages (furniture.running_headers), such as a download site's address
    stamped at the foot of a scan's pages, which a reader that reads Latin reads: left out of the footnotes (its small
    type and a rule above the text's last line made notes of both). A line that starts like a note stays a candidate
    ("۱ - همان", the same short note on page after page)."""
    return (_in_margin(ln, page) and not NOTE_START.search(ln.text)
            and _is_running_header(_margin_key(ln.text), headers))


def find_notes(pages: list[Page]) -> int:
    """Move each page's footnote block from its lines to its notes (in reading order); the number of pages with
    notes. The text's line height and spacing are the book's medians, over every page. A footer repeated on many pages
    stays in the page's lines, where build_paragraphs leaves it out as furniture."""
    from rtlbook.text import _line_pitch

    line_h = usual_line_height(pages)
    if line_h is None:
        return 0
    pitch = _line_pitch(pages)
    headers = running_headers(pages)
    found = 0
    for page in pages:
        block = foot(page, line_h, pitch, frozenset(id(ln) for ln in page.lines if _footer(ln, page, headers)))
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


# A note's number and what follows it: a dash; or, OCR misreading them, a comma, stop, colon or zero for the dash, or
# nothing; a lone ه for ۵ and ا for ۱, with a dash
NOTE_MARK = re.compile(r"(?<![0-9۰-۹٠-٩])([0-9۰-۹٠-٩]{1,2})\s*(?:([-–—ـ])|([،.:])(?![0-9۰-۹٠-٩])|۰(?=\s)|(?=\s))"
                       r"|(?<![\u0600-\u06FF])([هاٱ])\s*([-–—ـ])")
LETTER_DIGIT = {"ه": 5, "ا": 1, "ٱ": 1}
MAX_SKIP = 2  # a note's number may skip this many (a note OCR lost) when its dash is a dash


def split_notes(lines: list[Line]) -> list[Note]:
    """A page's notes block, its lines in reading order, as notes: the joined text cut where each note's number
    starts it. The numbers run on from one to the next (Golestan starts at 1 on each page), so a number in a note's
    text is no new note: a number is the next one, or with a dash (or ، . : for it) a little further on (a note
    lost); with a dash, the one before again (the next misread: ۲ for ۳). OCR's other readings (no dash, ۰ for it,
    ه for ۵, ا for ۱) count only as the very next number. A page with as many notes as its highest number has them all:
    they are numbered 1, 2, 3... in order, whatever was read."""
    from rtlbook.text import normalize_text

    text = normalize_text(" ".join(ln.text for ln in lines))
    starts: list[tuple[int, int, int]] = []  # (number, where its mark starts, where its text starts)
    for m in NOTE_MARK.finditer(text):
        last = starts[-1][0] if starts else 0
        if m.group(4):  # a letter for a digit
            n, mark = LETTER_DIGIT[m.group(4)], 1
        else:
            n, mark = int(m.group(1).translate(TO_LATIN_DIGITS)), 2 if m.group(2) else 1 if m.group(3) else 0
        if n == last + 1 or mark and last + 1 < n <= last + 1 + MAX_SKIP or mark == 2 and last and n == last:
            starts.append((n, m.start(), m.end()))
    numbers = [n for n, _, _ in starts]
    if starts and len(starts) == max(numbers):  # every note found, some numbers misread: they are 1, 2, 3...
        numbers = list(range(1, len(starts) + 1))
    else:  # a number read again: the first fills a gap just before it (۶، ۸، ۸: a misprint or misread ۷), or the
        for k in range(1, len(numbers)):  # second is the next one misread
            if numbers[k] == numbers[k - 1] and numbers[k - 1] - (numbers[k - 2] if k > 1 else 0) > 1:
                numbers[k - 1] -= 1
            numbers[k] = max(numbers[k], numbers[k - 1] + 1)
    starts = [(n, a, b) for n, (_, a, b) in zip(numbers, starts)]
    notes = []
    if not starts or text[:starts[0][1]].strip(" .،"):
        head = text[:starts[0][1]] if starts else text
        if head.strip(" .،"):
            notes.append(Note(None, head.strip()))
    for k, (n, _, at) in enumerate(starts):
        end = starts[k + 1][1] if k + 1 < len(starts) else len(text)
        notes.append(Note(n, text[at:end].strip()))
    return notes


NOTEREF = 0xF0000  # a note's mark in the text: one character of plane 15's private use area, NOTEREF + its index in
                   # the book's notes (marks a caller puts in the text, an annotation's spans, are in the BMP's area)
_REF_DIGITS = re.compile(r"(?<![-–—ـ0-9۰-۹٠-٩])[0-9۰-۹٠-٩]{1,2}(?![-–—ـ0-9۰-۹٠-٩])")
_WORD_CHAR = re.compile(r"[\u0600-\u06FF\u200c]")
HEAD_WORDS = 6  # a page's top line this short may be its running head, with its page number


@dataclass
class BookNote:
    page: int
    number: int | None
    text: str
    referenced: bool = False  # its mark was found in the text


def is_ref(ch: str) -> bool:
    return NOTEREF <= ord(ch) < NOTEREF + 0x10000


def mark_refs(pages: list[Page]) -> list[BookNote]:
    """The book's notes (each page's notes block split), and their marks in the text: a small raised number stuck to
    a word, read as digits after it, before the next word, or on their own. Digits are a note's mark only when their
    page has a note with that number, each mark once, in rising order (a page's marks come in its notes' order); a
    number by a dash is never one (a page number in a running head). The digits become one character, NOTEREF + the
    note's index in the list returned, joined to the end of the word before (or, at a line's start, the next)."""
    book: list[BookNote] = []
    for page in pages:
        index = {}
        for note in split_notes(page.notes) if page.notes else []:
            if note.number is not None and note.number not in index:
                index[note.number] = len(book)
            book.append(BookNote(page.number, note.number, note.text))
        top = min(page.lines, key=lambda l: l.bbox[1], default=None)
        cands = [(k, m, int(m.group().translate(TO_LATIN_DIGITS))) for k, ln in enumerate(page.lines)
                 if not (ln is top and len(ln.text.split()) <= HEAD_WORDS)  # a running head's page number
                 for m in _REF_DIGITS.finditer(ln.text)]
        cands = _rising([c for c in cands if c[2] in index])
        for k in sorted({c[0] for c in cands}):
            ln, out, at = page.lines[k], [], 0
            for _, m, n in (c for c in cands if c[0] == k):
                book[index[n]].referenced = True
                before = ln.text[at:m.start()]
                mark = chr(NOTEREF + index[n])
                if _WORD_CHAR.search(before):  # after the word before, wherever OCR put the digits
                    out.append(before.rstrip() + mark + (" " if ln.text[m.end():m.end() + 1] not in ("", " ") else ""))
                else:  # at the line's start: joined to its first word
                    out.append(before + mark)
                at = m.end()
                if at < len(ln.text) and ln.text[at] == " " and (out[-1].endswith(" ") or not _WORD_CHAR.search(before)):
                    at += 1
            page.lines[k] = replace(ln, text="".join(out) + ln.text[at:])
    return book


def _rising(cands: list[tuple]) -> list[tuple]:
    """The longest run of candidates (in reading order) whose numbers rise: one misread number (a page number taken
    for a mark) doesn't stop the marks after it."""
    best: list[list[tuple]] = []  # best[i]: the longest rising run ending at cands[i]
    for i, c in enumerate(cands):
        prev = max((best[j] for j in range(i) if cands[j][2] < c[2]), key=len, default=[])
        best.append(prev + [c])
    return max(best, key=len, default=[])
