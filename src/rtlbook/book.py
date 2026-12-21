"""A book from its pages once read: the steps `convert` takes after the OCR, in their order, so that `convert` and the
footnotes' test (bench.py) run the same ones.

1. lay_out: slivers and specks out (layout.drop_slivers), lines in reading order, each page's footnote block out of
   its text (notes.find_notes);
2. fix_words: words run together split (joined.py, scans only), half-spaces (halfspace.py), neither in a checked
   (corrected) line;
3. build: note marks found in the text (notes.mark_refs, after the words are fixed: they need digits), paragraphs and
   headings (text.build_paragraphs), digits, sections.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from rtlbook import halfspace, joined, layout, notes, text, trail
from rtlbook.model import Page, Paragraph, Section
from rtlbook.pipeline import split_sections


def lay_out(pages: list[Page], find_notes: bool = True) -> tuple[int, int | None]:
    """Slivers out, reading order, footnotes out of the text: (slivers dropped, pages with notes or None)."""
    slivers = layout.drop_slivers(pages)  # letters' tails or a frame found as a line
    for p in pages:  # side-by-side lines (two-column verse) read row by row, right to left
        p.lines = layout.reading_order(p.lines)
    return slivers, notes.find_notes(pages) if find_notes else None  # each page's footnote block, out of its text


def fix_words(pages: list[Page], split_joined: bool, half_spaces: bool, unsure: list[dict] | None = None,
              skipped: list[dict] | None = None) -> tuple[int | None, int | None]:
    """Joined words split and half-spaces made, each when asked: (words split, half-spaces made), None when not asked
    (or, for joined words, without the image's word lists). `unsure` gets the comparative endings joined, `skipped`
    the half-spaces a corrected line would have had (halfspace.join_pages)."""
    split = joined.split_pages(pages) if split_joined else None
    trail.step(pages, "split")
    halves = halfspace.join_pages(pages, unsure, skipped) if half_spaces else None
    trail.step(pages, "half_spaces")
    return split, halves


@dataclass
class Book:
    paragraphs: list[Paragraph]
    sections: list[Section]
    notes: list[notes.BookNote]


def build(pages: list[Page], *, drop: str | None = None, min_line_conf: float = 0.0, ocr_fixes: bool = True,
          digit_style: str = "keep", chunk_pages: int = 20, verse: bool = False) -> Book:
    """The book's paragraphs, sections and notes. Checked lines (Line.checked: corrected ones) have no OCR
    misreads to fix; ocr_fixes off takes every line so; digit_style: "fa" or "keep" (text.apply_digits)."""
    book_notes = notes.mark_refs(pages)  # note marks in the text, after the words are fixed (they need digits)
    paras = text.build_paragraphs(pages, re.compile(drop) if drop else None, min_line_conf, ocr_fixes=ocr_fixes,
                                  verse=verse)
    kept = {ord(c) - notes.NOTEREF for p in paras for c in p.text if notes.is_ref(c)}
    for k, n in enumerate(book_notes):  # a mark on a line left out (a lone number read as a line of its own)
        n.referenced = n.referenced and k in kept
    text.apply_digits(paras, digit_style)
    for n in book_notes if digit_style == "fa" else ():
        n.text = text.persian_digits(n.text)
    return Book(paras, split_sections(paras, chunk_pages), book_notes)
