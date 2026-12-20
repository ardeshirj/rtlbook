"""Measures shared by the regression and the tests: word gaps (spacing, spacing_long: the readers' comparison,
regress.compare_readers) and footnotes on a scan's pages marked by hand (score_notes: tests/test_ground_truth.py,
Golestan's five pages). Letters and words wrong are evaluate.compare's.

Until 0.22.0 this was the scorecard (`rtlbook bench`, `make bench SET=`): readers on 109 checked lines of a 1932
printing, whole pages, an exported PDF and the footnotes, kept in bench/results.jsonl. The readers' comparison on the
regression's own books replaced it (docs/DESIGN.md 4.10); its figures that explain a decision are in DESIGN.md 4.5.
"""

from __future__ import annotations

import difflib
import tempfile
from collections import Counter
from pathlib import Path

from rtlbook import book, evaluate, pdf, pipeline
from rtlbook.chars import ZWNJ
from rtlbook.doctype import document_type, page_kind


def _gapped(text: str) -> tuple[str, list[str]]:
    """The text's letters (evaluate's normalization) and what follows each: "" (joined), "half" or "space"."""
    letters, gaps = "", []
    for word in text.split():
        first = True
        for part in word.split(ZWNJ):
            if not (ls := "".join(evaluate.words(part))):
                continue
            if gaps:
                gaps[-1] = "space" if first else "half"
            letters += ls
            gaps += [""] * len(ls)
            first = False
    return letters, gaps


def gap_errors(reference: str, text: str) -> Counter:
    """Where the letters line up, each place where one text has a space, a half-space or nothing and the other
    something else: counted by (the reference's, the text's), e.g. ("space", "half"): a half-space for a space."""
    rl, rg = _gapped(reference)
    hl, hg = _gapped(text)
    return Counter((rg[a + k], hg[b + k])
                   for a, b, size in difflib.SequenceMatcher(None, rl, hl, autojunk=False).get_matching_blocks()
                   for k in range(size - 1) if rg[a + k] != hg[b + k])


def spacing(reference: str, text: str) -> tuple[int, int]:
    """(spacing errors, gaps between words in the reference): where the letters line up, each place where one text
    has a space, a half-space or nothing and the other something else counts once."""
    return sum(gap_errors(reference, text).values()), sum(bool(g) for g in _gapped(reference)[1][:-1])


def gap_errors_long(reference: str, text: str) -> Counter:
    """gap_errors() for a whole book: the words lined up first (as evaluate.compare does), then gap_errors() on each
    stretch where they differ. Letters alone line up badly over a book (some 32 of them, each seen thousands of times)
    and slowly. Between two words that match, the gap is a space in both: never an error."""
    ref, hyp = reference.split(), text.split()
    errors = Counter()
    for tag, a1, a2, b1, b2 in difflib.SequenceMatcher(None, ref, hyp, autojunk=False).get_opcodes():
        if tag != "equal":
            errors += gap_errors(" ".join(ref[a1:a2]), " ".join(hyp[b1:b2]))
    return errors


def spacing_long(reference: str, text: str) -> tuple[int, int]:
    """spacing() for a whole book (gap_errors_long): (spacing errors, gaps between words in the reference)."""
    return sum(gap_errors_long(reference, text).values()), sum(bool(g) for g in _gapped(reference)[1][:-1])


def breaks(errors: Counter) -> dict[str, int]:
    """Word breaks of the wrong kind, each way: a half-space where the reference has a space (half_for_space: a word
    joined that is two, as a half-space rule can), a space where it has a half-space (space_for_half)."""
    return {"half_for_space": errors[("space", "half")], "space_for_half": errors[("half", "space")]}


def _document(pdf_path: Path, numbers: list[int]) -> str:
    doc = pdf.open_book(pdf_path)
    return document_type([page_kind(pdf.page_info(doc, n - 1)) for n in numbers]).kind


def _read(pdf_path: Path, numbers: list[int], jobs: int, find_notes: bool = False) -> tuple[list, str, int | None]:
    """The pages as `convert` reads them (its reader chosen by document type) and takes them on (book.lay_out,
    book.fix_words: joined words split in a scan only, no half-spaces); that reader; the words split."""
    document = _document(pdf_path, numbers)
    reader = pipeline.reader_for("auto", document)
    with tempfile.TemporaryDirectory() as cache:
        pages = pipeline.extract_pages(pdf_path, numbers, Path(cache), pipeline.OcrSettings(reader=reader), jobs)
    book.lay_out(pages, find_notes)
    split, _ = book.fix_words(pages, split_joined=document == "scan", half_spaces=False)
    return pages, reader, split


def score_notes(pdf_path: Path, truth: dict, jobs: int) -> dict:
    """Footnotes on pages marked by hand (tests/data/golestan): the pages through `convert`'s own reading, notes
    found and split, marks found in the text. A mark is right when it is the note's and follows the word marked (its
    letters, allowing for a misread one); a note with two marks counts both."""
    from rtlbook.notes import NOTEREF, is_ref, mark_refs

    pages, reader, _ = _read(pdf_path, sorted(int(n) for n in truth), jobs, find_notes=True)
    marked = mark_refs(pages)
    found = {}  # page: [(note number, the word before its mark)]
    for page in pages:
        for ln in page.lines:
            words = ln.text.split(" ")
            for i, w in enumerate(words):
                for at, ch in enumerate(w):
                    if is_ref(ch):
                        before = w[:at] or (words[i - 1] if i else "")
                        found.setdefault(page.number, []).append((marked[ord(ch) - NOTEREF].number, before))
    letters = lambda w: "".join(evaluate.words(w))
    same = lambda a, b: letters(a).endswith(letters(b)) or \
        difflib.SequenceMatcher(None, letters(a)[-len(letters(b)) - 2:], letters(b)).ratio() >= 0.75
    score = dict.fromkeys(("notes", "notes_found", "notes_extra", "marks", "marks_right", "marks_wrong_word",
                           "marks_extra"), 0)
    for n, want in truth.items():
        n = int(n)
        numbers = {b.number for b in marked if b.page == n and b.number is not None}
        score["notes"] += len(want["notes"])
        score["notes_found"] += len(numbers & set(want["notes"]))
        score["notes_extra"] += len(numbers - set(want["notes"]))
        left = list(found.get(n, []))
        score["marks"] += len(want["marks"])
        for number, word in want["marks"]:
            hit = next((f for f in left if f[0] == number and same(f[1], word)), None) or \
                next((f for f in left if f[0] == number), None)
            if hit:
                left.remove(hit)
                score["marks_right" if same(hit[1], word) else "marks_wrong_word"] += 1
        score["marks_extra"] += len(left)
    return {"pdf": pdf_path.name, "pages": sorted(int(n) for n in truth), "reader": reader, **score}
