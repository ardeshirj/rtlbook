# The regression's data: one folder per book

`rtlbook regress` (`make regress`, the snapshot tests, and CI's full regression) reads and writes only the places
below. Everything kept of a public-domain book is in its folder here, `bench/regress/<book>/`; a new kind of data
goes in one of these places, not in a new one.

| In a book's folder | What | Written by | Rule |
|---|---|---|---|
| `book.json` | Its PDF's place (`pdf`), the pages read (`pages`; all without it), its scan's address (`url`, `sha256`; `source`, where it came from, a record never fetched) its checked text (`reference`: a file in the folder, or an address) and its language (`language`, `fa` without it; the readers' comparison groups by it) | hand | The folder's name is the book's name. [Adding a book](#adding-a-book) |
| `baseline.json` | Counts, score and paragraph fingerprints, never the text | `make regress SAVE=1` | Saved only after a person looked at every changed place |
| `reference.txt` | Its checked text, when it has one, with a `README.md` saying what it is and its numbers | hand, from a person's check | In git, never fetched. Public domain only |
| `source.json`, `pages/NNNN.json` | Its saved pages: what `convert` would read from the PDF (name, page count, each page's kind, digest), and each page's OCR result, one text line to a line so a diff reads line by line | `make regress-pages` | For the snapshot tests and wherever there is no PDF. Public domain only, never edited by hand; no scan or PDF is kept here |

| Elsewhere | Path | Written by | Rule |
|---|---|---|---|
| A release's numbers | `bench/releases/vX.Y.Z.json` | CI, on a release | What the next release is compared with. Never by hand |
| The scans | FarsiEPUB's copy, `farsiepub.org/rtlbook/regression/<sha256>.pdf`; here in `input/public-domain/` | FarsiEPUB's repository | PDFs only, named by their SHA-256, so a file there never changes. Too large for git |
| Books that aren't public | `input/regress-books.json`, a list (`name`, `pdf`, `pages`, `reference`, as a `book.json` plus the name); their baselines `output/regress/baseline/<book>.json` | hand; `make regress SAVE=1` | Git-ignored: never committed. No folder here, no saved pages |
| Every baseline's text | `output/regress/baseline/<book>.txt` | `make regress SAVE=1` | Git-ignored: for the report page, old and new side by side |

Beside these, `tests/data/` holds the small checked samples the unit tests and the scorecard read (a few pages, one
short story), each with its README; nothing of the regression's goes there.

## The books

**Public domain only, checked before every commit** that adds or changes a saved page or a checked text (CLAUDE.md,
"Saved pages"). A test checks this table against the folders (`tests/test_regress.py`).

| Folder | Book | Pages | Scan fetched | Checked text | Why public domain |
|---|---|---|---|---|---|
| `tomorrow-2006` | فردا (Tomorrow), Sadegh Hedayat; a 2006 retyping, no editor (an exported PDF, not a scan) | all 11 | — | `tests/data/tomorrow/reference.txt` (since 2026-12-16; [README](tomorrow-2006/README.md)) | author d. 1951 |
| `three-drops-1962` | سه قطره خون (Three Drops of Blood), Hedayat; 6th printing, Tehran 1341 (1962), Amir Kabir | all 177 | yes | — | author d. 1951; a reprint, no editor |
| `blind-owl-1936` | بوف کور (The Blind Owl), Hedayat; first edition, Bombay 1315 (1936), handwritten | 1–40 | yes | — | author d. 1951; no editor |
| `golestan-1937` | گلستان (Golestan), Saadi; Foroughi's edition, Tehran 1316 (1937), Beroukhim | 30–60 | — | — | Saadi; editor Foroughi d. 1942 |
| `buried-alive-1963` | زنده بگور (Buried Alive), Hedayat; 6th printing, Tehran 1342 (1963), Amir Kabir | 9–126 | yes | [`reference.txt`](buried-alive-1963/README.md) | author d. 1951; a reprint, no editor |
| `stray-dog-1963` | سگ ولگرد (Stray Dog), Hedayat; 7th printing, Tehran 1342 (1963), Amir Kabir | 9–167 | yes | — | author d. 1951; a reprint, no editor |

**Scan fetched:** the book has a public scan (`url`), so the full regression reads it from its PDF in CI; the others
are read from their PDFs only here (`make regress`), and from their saved pages in the snapshot tests. A book with a
checked text is also scored, letters and words wrong.

## Adding a book

The books are fixed and kept by hand: nothing adds one. A book joins only when it covers what no book here does (a
layout, a period of print, a feature of the script: long verse in two columns, say), and its row above says which.
What each one costs:

- **Time in CI**, by its pages when it is read from its PDF (about 2 seconds a page on CI's 2 CPUs; the regression
  job stops at 90 minutes).
- **Size in git:** its saved pages are OCR text here (six books: 542 files, 3.7 MB), written again whenever the OCR
  changes (`OCR_REVISION`).
- **Looking:** one more book's changed paragraphs to read whenever the OCR changes.
- **The public-domain check** above, before its pages are committed.

To add one: its folder with a `book.json` (the scan pinned by its SHA-256 and FarsiEPUB's copy of it, put there
first; the pages to read, a later edition's notes or index left out), then `make regress SAVE=1 BOOK=<book>` and
`make regress-pages BOOK=<book>`, its row above, and its record in `input/BOOKS.md`.

## Two rules

- **The regression depends on nothing a library publishes.** A book's checked text is a file in this repository, so
  rtlbook is released without waiting for a published book, and a book is published (with a released rtlbook)
  without touching the regression. The scans are the one thing fetched, and they can't change.
- **A checked text is corrected only with a person's check against the scan**, in the commit that needs it, with the
  errors before and after on the new text written in its folder's `README.md`. Errors counted against two different
  texts aren't comparable: the regression then compares a book with its baseline, not with the last release, and
  says so. It knows the text by its content: each release's numbers record the file's SHA-256
  (`reference_sha256`; before it, only its path).
