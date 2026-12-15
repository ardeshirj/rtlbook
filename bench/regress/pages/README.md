# Saved pages of public-domain books

What `rtlbook regress` converts from where there are no PDFs (CI): each book's OCR results, as the engine read them
from its scan, so everything after the OCR (reading order, paragraphs, headings, couplets, footnotes, junk lines) is
checked on every push. Each folder: `source.json` (the PDF's name, page count, each page's kind and digest: what
`convert` would read from the PDF) and `pages/NNNN.json` (each page's OCR result, one text line to a line, so a diff
reads line by line). Written by `make regress-pages` only, never by hand; no scan or PDF is kept here.

**Public domain only, checked before every commit** (CLAUDE.md, "Saved pages"). The books and why:

| Folder | Book | Pages | Why public domain |
|---|---|---|---|
| `tomorrow-2006` | فردا (Tomorrow), Sadegh Hedayat; a 2006 retyping, no editor (an exported PDF, not a scan) | all 11 | author d. 1951 |
| `three-drops-1962` | سه قطره خون (Three Drops of Blood), Hedayat; 6th printing, Tehran 1341 (1962), Amir Kabir | all 177 | author d. 1951; a reprint, no editor |
| `blind-owl-1936` | بوف کور (The Blind Owl), Hedayat; first edition, Bombay 1315 (1936), handwritten | 1–40 | author d. 1951; no editor |
| `golestan-1937` | گلستان (Golestan), Saadi; Foroughi's edition, Tehran 1316 (1937), Beroukhim | 30–60 | Saadi; editor Foroughi d. 1942 |
| `buried-alive-1963` | زنده بگور (Buried Alive), Hedayat; 6th printing, Tehran 1342 (1963), Amir Kabir | 9–126 | author d. 1951; a reprint, no editor |
| `stray-dog-1963` | سگ ولگرد (Stray Dog), Hedayat; 7th printing, Tehran 1342 (1963), Amir Kabir | 9–167 | author d. 1951; a reprint, no editor |

## Adding a book

The list (`bench/regress-books.json`) is fixed and kept by hand: nothing adds to it. A book joins only when it covers
what no book here does (a layout, a period of print, a feature of the script: long verse in two columns, say), and
its row above says which. What each one costs:

- **Time in CI**, by its pages when it is read from its PDF (about 2 seconds a page on CI's 2 CPUs; the regression
  job stops at 90 minutes).
- **Size in git:** its saved pages are OCR text here (six books: 542 files, 3.7 MB), written again whenever the OCR
  changes (`OCR_REVISION`).
- **Looking:** one more book's changed paragraphs to read whenever the OCR changes.
- **The public-domain check** above, before its pages are committed.

Its scan is pinned by its SHA-256 in `bench/regress-books.json`, with the pages to read (a later edition's notes or
index left out), and recorded in `input/BOOKS.md`.
