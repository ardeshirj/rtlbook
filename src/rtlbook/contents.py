"""The book's contents pages, found by their layout, and the titles they name found on their own pages (DESIGN.md
§4.8).

A contents page sets an entry a row: the title at the right, its page number at the left, sometimes a name (the
piece's author) between them. Line finding gives a row as one line, or as two or three far apart. Such a page is known
by its rows, most of them entries whose numbers rise down the page, not by its number of words: a long list has many.

The entries' numbers are the print's; the PDF's pages are a fixed count away (covers, unnumbered leaves). That count is
the one most titles agree on, each found on the page it names. A number out of order with the others was misread: its
title is looked for between the entries before and after it."""

from __future__ import annotations

import difflib
import re
from bisect import bisect_right
from collections import Counter
from dataclasses import dataclass, field, replace

from rtlbook.chars import ARABIC_LETTERS, LETTERS, TO_LATIN_DIGITS
from rtlbook.furniture import _in_margin
from rtlbook.layout import rows
from rtlbook.model import Line, Page

MIN_ENTRIES = 4  # a contents page has this many entries or more...
ENTRY_ROWS = 0.6  # ...they are this share of its rows with text (the others: a heading, a title's second line)...
RISING = 0.55  # ...and this share of their numbers rise down the page (the others were misread)
NUMBER_SIDE = 0.35  # a number alone in its line ends within this share of the page from its left edge...
TITLE_SIDE = 0.6  # ...and its row's title ends past this share of it: at the right
SAME_TITLE = 0.85  # a line of the text is the entry's title when their letters are this much alike
TITLE_LEADING = 2.5  # a title's second line is at most this many of its line heights below the first
MIN_VOTES = 3  # titles that agree on how far the PDF's pages are from the print's

_NUMBER = re.compile(r"^[\s.…]*([0-9۰-۹٠-٩][0-9۰-۹٠-٩ ]{0,4})[\s.…]*$")
# In one line, only with the print's leaders between them: text can end in a number too
_TITLE_NUMBER = re.compile(r"^(.*?[^\W\d_].*?)\s*(?:…|[._ـ]\s*[._ـ])[\s.…_ـ]*([0-9۰-۹٠-٩]{1,4})\s*$")
_LEADING = re.compile(r"^\s*(?:[0-9۰-۹٠-٩]{1,3}\s*[-–—ـ:.)]?|ا\s*[-–—ـ:.)])\s*")  # the entry's own number


@dataclass
class Entry:
    title: str
    name: str  # what stands between the title and the number, "" when nothing does
    number: int  # the print's page, as read
    page: int  # the contents page it is on (the PDF's)
    lines: list[Line] = field(repr=False)
    span: tuple[int, int] | None = None  # the PDF's pages its title can be on, once known (locate)
    heading: Line | None = None  # its title's (first) line in the text, once found (locate)

    @property
    def conf(self) -> float:
        return self.lines[0].conf or 0.0


def letters(text: str) -> str:
    from rtlbook.text import normalize_letters

    return "".join(re.findall(f"[{ARABIC_LETTERS}]", normalize_letters(text)))


def likeness(a: str, b: str, least: float) -> float:
    """How alike two titles' letters are (0 to 1), or 0 when under `least` (cheap for most pairs)."""
    m = difflib.SequenceMatcher(None, a, b, autojunk=False)
    if not a or not b or m.real_quick_ratio() < least or m.quick_ratio() < least:
        return 0.0
    ratio = m.ratio()
    return ratio if ratio >= least else 0.0


def _rising(numbers: list[int]) -> set[int]:
    """The places of a longest run of numbers that never fall (two pieces can start on one page)."""
    ends: list[int] = []  # the place each length's smallest last number is at
    before: list[int | None] = []
    for i, n in enumerate(numbers):
        k = bisect_right([numbers[j] for j in ends], n)
        before.append(ends[k - 1] if k else None)
        ends[k:k + 1] = [i]
    out, i = set(), ends[-1] if ends else None
    while i is not None:
        out.add(i)
        i = before[i]
    return out


def _entries(page: Page) -> tuple[list[Entry], int]:
    """The page's rows that read as entries, and how many of its rows have text."""
    out, with_text = [], 0
    for row in rows(page.lines):
        text = [ln for ln in row if len(LETTERS.findall(ln.text)) >= 2]
        if not text:
            continue
        with_text += 1
        last = row[-1]
        if (len(row) > 1 and (m := _NUMBER.match(last.text)) and last.bbox[2] < NUMBER_SIDE * page.width
                and text[0].bbox[2] > TITLE_SIDE * page.width):
            title, name, read = text[0].text, " ".join(ln.text for ln in text[1:]), m[1]
        elif len(text) == 1 and (m := _TITLE_NUMBER.match(text[0].text)):  # one line: title …… number
            title, name, read = m[1], "", m[2]
        else:
            continue
        number = int(read.replace(" ", "").translate(TO_LATIN_DIGITS))
        out.append(Entry(_LEADING.sub("", title).strip(" .…:"), name, number, page.number, [text[0]] + [
            ln for ln in row if ln is not text[0]]))
    return out, with_text


def without_number(text: str) -> str:
    """An entry's line without its page number, and the leaders before it."""
    if _NUMBER.match(text):
        return ""
    m = _TITLE_NUMBER.match(text)
    return m[1].rstrip(" .…_ـ") if m else text


def contents_pages(pages: list[Page]) -> dict[int, list[Entry]]:
    """The book's contents pages, by number, each with its entries from the top."""
    found = {}
    for p in pages:
        if not p.width:
            continue
        entries, with_text = _entries(p)
        if len(entries) < MIN_ENTRIES or len(entries) < ENTRY_ROWS * with_text:
            continue
        numbers = [e.number for e in entries]
        rising = _rising(numbers)
        if len({numbers[i] for i in rising}) >= MIN_ENTRIES and len(rising) >= RISING * len(entries):
            found[p.number] = entries
    return found


def _offset(entries: list[Entry], pages: list[Page]) -> int | None:
    """The PDF's page less the print's, as most titles found in the text have it; None when too few agree. Lines at
    a page's edge are left out: a running head repeats its title on the pages after it."""
    titles = [(letters(e.title), e.number) for e in entries]
    votes: Counter[int] = Counter()
    for p in pages:
        on_page = {letters(ln.text) for ln in p.lines if not _in_margin(ln, p)}
        votes.update({p.number - n for t, n in titles if len(t) >= 3
                      for text in on_page if likeness(t, text, SAME_TITLE)})
    best = votes.most_common(2)
    if not best or best[0][1] < MIN_VOTES or len(best) > 1 and best[1][1] == best[0][1]:
        return None
    return best[0][0]


def _title_lines(entry: Entry, page: Page, margin: bool) -> list[Line]:
    """The line of the page that is the entry's title (with its name, or without), or the two lines next to each other
    it runs over; `margin`: one at the page's edge too, where it may be a running head, when no other is."""
    wanted = [k for k in (letters(entry.title), letters(entry.title + entry.name)) if len(k) >= 3]
    alike = lambda text: max((likeness(k, text, SAME_TITLE) for k in wanted), default=0.0)
    read = [(ln, letters(ln.text)) for ln in page.lines]
    for edge in (False, True) if margin else (False,):
        there = [(ln, t) for ln, t in read if _in_margin(ln, page) == edge]
        like = [(alike(t), -i, [ln]) for i, (ln, t) in enumerate(there)]
        like += [(alike(t + u), -i, [ln, nx]) for i, ((ln, t), (nx, u)) in enumerate(zip(there, there[1:]))
                 if t and u and nx.bbox[1] - ln.bbox[3] < TITLE_LEADING * (ln.bbox[3] - ln.bbox[1])]
        if like and (best := max(like, key=lambda x: x[:2]))[0]:
            return best[2]
    return []


def locate(pages: list[Page], found: dict[int, list[Entry]]) -> list[Page]:
    """The pages with each entry's title, found on the page the contents gives, made a heading (its line replaced,
    never changed: pages are cached), and each entry's `span`. A title not found there is looked for a page either side.
    Entries that name their own page are its running head and page number, not entries: taken out of `found`. Nothing
    is done when the titles don't agree on where the print's pages are."""
    body = [p for p in pages if p.number not in found]
    offset = _offset([e for es in found.values() for e in es], body)
    if offset is None:
        return pages
    for n, entries in found.items():
        found[n] = [e for e in entries if e.number + offset != n]
    entries = [e for n in sorted(found) for e in found[n]]
    rising = _rising([e.number for e in entries])
    by_number = {p.number: p for p in body}
    last = max(by_number, default=0)
    titles: dict[int, Line] = {}  # the titles' lines (by their id()s) as headings, a second line continuing the first
    for i, e in enumerate(entries):
        if i in rising:
            at = e.number + offset
            e.span = (at - 1, at + 1)
            order = [at, at - 1, at + 1]
        else:
            at = None
            lo = next((entries[j].number + offset for j in range(i - 1, -1, -1) if j in rising), 1)
            hi = next((entries[j].number + offset for j in range(i + 1, len(entries)) if j in rising), last)
            e.span = (lo, hi)
            order = range(lo, hi + 1)
        for n in order:
            if n in by_number and (lines := _title_lines(e, by_number[n], margin=n == at)):
                for k, ln in enumerate(lines):
                    titles.setdefault(id(ln), replace(ln, heading=True, paragraph=ln.paragraph or ("continue" if k else None)))
                e.heading = titles[id(lines[0])]
                break
    return [replace(p, lines=[titles.get(id(ln), ln) for ln in p.lines])
            if any(id(ln) in titles for ln in p.lines) else p for p in pages]
