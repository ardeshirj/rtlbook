"""Snapshot tests: each public-domain book of bench/regress/ (a folder each), converted from its saved pages (the
OCR results as last read from its PDF: pages/ and source.json), gives its committed baseline (baseline.json) paragraph
for paragraph, and the same counts. So everything after the OCR is checked on every push, in seconds, without a PDF.

A change fails until a person accepts it: `make regress` (from the PDFs, with the report page of what changed, old and
new side by side), then `make regress SAVE=1`, and after a change to the OCR `make regress-pages` too (CLAUDE.md). The
OCR itself is checked by the full regression before each release (docs/DESIGN.md §4.12).
"""

import pytest

from rtlbook import regress as rg

BOOKS = [b for b in rg.books() if b.public and (b.saved / "source.json").exists()]


@pytest.mark.parametrize("book", BOOKS, ids=lambda b: b.name)
def test_a_book_from_its_saved_pages_gives_its_baseline(book, tmp_path):
    counts, paras = rg.convert(book, 2, source=book.saved, work=tmp_path)
    r = rg.compare(book, counts, paras)
    changed = [f"{c.kind} at paragraph {c.at} ({max(len(c.old), len(c.new))})" for c in r.changes]
    assert r.same, (f"{book.name} differs from its baseline: {r.missing or ''}counts {r.counts}, paragraphs "
                    f"{'; '.join(changed[:10])}{' …' if len(changed) > 10 else ''}. See what changed with make regress "
                    f"(output/regress/report.html); accept it with make regress SAVE=1.")


def test_every_public_domain_book_has_its_saved_pages():
    assert {b.name for b in rg.books() if b.public} == {b.name for b in BOOKS}
