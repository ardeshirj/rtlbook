# rtlbook design

How the engine works today, stage by stage. Each section ends with a link to its full record in
[HISTORY.md](HISTORY.md): every decision, dated, with the measurements behind it, and what was tried and dropped.
Plans are in [ROADMAP.md](ROADMAP.md); options and commands in [USAGE.md](USAGE.md).

## 1. Goal

A PDF of a book in a right-to-left language becomes a clean, reflowable EPUB 3 for reading systems built on Readium
(Thorium). Persian first; Arabic, Urdu and Hebrew later, as configuration where possible. Support grows one kind of
document at a time, each measured before the next:

| Kind | Status |
|---|---|
| **Exported PDF** (a word processor's) | Supported |
| **Scan of modern print** (1970s on) | Converts, read by ParisaOCR |
| **Scan of old letterpress** (1900–1960s) | Converts: 0.3–0.5% of letters wrong where measured (§4.10) |
| Typewritten | Later |
| Handwriting, lithographs | Out of scope |

Every page is OCR'd, exported PDFs too: their stored text rarely copies out right in Persian (wrong character codes,
words in visual order), each PDF tool scrambling it differently. Not goals: the PDF's exact look, tables and math,
multi-column magazines, formats other than EPUB. [History](HISTORY.md#1-goal)

## 2. Output

EPUB 3 only: right-to-left page progression, `dir` and `lang` on every document, the Parastoo font embedded, cover,
chapter TOC, the print's page list, footnotes, couplets. Device formats (Kindle, Kobo) are other tools' job.
[History](HISTORY.md#2-output-formats)

## 3. Pipeline

![How RTLBook makes a book](diagrams/pipeline.svg)

Each page is read once and cached in the work folder (`pages/`), keyed by the OCR settings, `OCR_REVISION` and what
found and read the lines (names and versions); a re-run with other text or EPUB options takes seconds. The book's
steps run in `book.py`, in the order drawn; `conversion.run` is `convert` without its CLI. [History](HISTORY.md#3-pipeline)

## 4. Stages

### 4.1 Inspect
`inspect` and `convert` tell a scan (page images) from an exported PDF, and check the script on up to six pages with
Tesseract's script detection: a book in another script than the OCR language's is reported (`convert` goes on).
[History](HISTORY.md#41-inspect-document-type--built)

### 4.2 Rendering
Pages render at 300 DPI with `pypdfium2`. [History](HISTORY.md#42-rendering--built)

### 4.3 Preprocessing
Grayscale and Otsu binarization; optional edge crop. [History](HISTORY.md#43-image-preprocessing--built)

### 4.4 Layout and reading order
- Lines are found by Tesseract's layout (single column, `--psm 4`); rows of ink it lost are found again alone, and
  so are lines under a page's foot rule. Two-column verse is split at wide gaps that line up down the page.
- Slivers and specks (letters' tails, frame pieces) are dropped; lines side by side read as one row, right to left.
- Running heads and footers, also those that change by chapter, are left out; a row far below where pages start (a
  story's sunk title) is never taken for one.
- Footnotes: a page's foot is its note block when two of three signs agree (a rule, smaller type, a note's number);
  the block is split at its numbers, and the marks in the text are matched to them.

[History](HISTORY.md#44-layout-and-reading-order--built-for-single-column-pages-and-two-column-verse)

### 4.5 Readers
Two slots: a **finder** finds a scan's lines (Tesseract's layout) and a **reader** reads each line cut out alone
(ParisaOCR, run with ONNX Runtime; its confidence put on Tesseract's scale). Exported PDFs are read as whole pages by
Tesseract 5 (`fas`). Pages are read in parallel, on the CPUs the container may use. Other readers (Ketab OCR, Bina)
are compared in their own image, never shipped. [History](HISTORY.md#45-ocr-engines-and-accuracy)

### 4.6 Document model
```
Page:      number, width, height, settings (cache key), lines[], rules[], notes[] (footnote lines)
Line:      text, bbox (pixels), confidence; heading, checked (a person's) and trail (lines.json), never cached
Paragraph: segments (text, page starts), heading, verse, poem ("\t" between half-lines, "\n" between couplets)
Section:   title, paragraphs[] → one XHTML file
```
[History](HISTORY.md#46-document-model--built)

### 4.7 Text clean-up
- Letters: Persian ی and ک, no tatweel, one ezafe form; Persian digits by default.
- OCR's punctuation misreads repaired (a comma read as » or ء or a Latin comma, mirrored parentheses); « repeated at
  each line of a quotation dropped; no space before a closing mark or after «.
- Word breaks, in this order: a word list decides the reader's unsure gaps (`--words`, scans); words run together
  are split (scans only); half-spaces are made before endings and after prefixes (Farsi), تر kept apart after a short
  word, every other -tar join listed in `report.json`. Neither step touches a corrected line (§4.11, the amber
  arrow in §3's diagram).
- Paragraphs from line position, sentence ends, dialogue dashes and gaps, across page breaks; a line ending in a
  broken می- joins the next with a half-space.
- Verse keeps its lines; couplets set in two columns become poems; `--verse` reads a book set flush right as verse.

[History](HISTORY.md#47-text-clean-up--built)

### 4.8 Structure
Headings: فصل with an ordinal, a short line in large type, a short numbered title. Books without headings are cut
into ~20-page sections. Title, credits and contents pages keep their lines apart; the contents page repairs headings.
Title and author come from the title page. [History](HISTORY.md#48-structure--built)

### 4.9 EPUB 3
Written directly (no AGPL libraries): an XHTML file a section, nav with TOC and page list, NCX, the font. Every
paragraph has an id from its first line's page and place (`p057-03`), stable across rebuilds. Footnotes link both
ways; couplets are a grid on wide screens. The package records the engine and readers (`rtlbook:` metadata); a page
can be appended after the text (`--back-matter`, `rtlbook append`). [History](HISTORY.md#49-epub-3-builder--built)

### 4.10 Validation and measuring
- epubcheck on every build; an error fails `convert`.
- `rtlbook eval` and `tests/test_ground_truth.py` score against checked public-domain text.
- `make regress` converts the regression's books (`bench/regress/<book>/`) and shows every paragraph changed;
  snapshot tests run it from their saved pages in `make test`.
- The full regression reads the books with public scans from their PDFs, a CI job each, on every push and release:
  more letters or words wrong fails it; word gaps and slowdowns are noted. Release records: `bench/releases/`.
- `regress --readers` compares readers on the same books (`bench/readers/`).

[History](HISTORY.md#410-validation--built)

### 4.11 A person's corrections
`convert --corrections FILE`: a JSON list of `{page, bbox, text, was}`; each entry replaces the one line its box
matches (empty text drops it; `heading` makes it a heading; `add` puts a line where none was found). A file that
doesn't fit the pages is refused whole. They are applied to the cached reading, so `pages/` stays the engine's.
A corrected line is final: no words split, no half-spaces, no misreads fixed; `report.json` lists the half-spaces it
didn't get. `work/lines.json` follows each line from its reading through each step to its final text and EPUB
paragraph, so a mistake in the book leads to its line. The regression never takes a corrections file.
[History](HISTORY.md#411-a-persons-corrections--built)

## 5. CLI
`inspect`, `convert`, `append`, `eval`, `regress`, `releases`, run in Docker through `./rtlbook`; options in
[USAGE.md](USAGE.md). [History](HISTORY.md#5-cli)

## 6. Review page
A prototype: a crop of each uncertain line, candidate readings as buttons, decisions saved as JSON.
[History](HISTORY.md#6-review-page--prototype)

## 7. Repository layout
`rtlbook` (the wrapper), `Makefile`, `tools/release`, `docker/` (the image), `src/rtlbook/` (a module a stage),
`tests/` (`tests/data/`: public-domain ground truth), `bench/` (regression books, release and reader records),
`docs/` (`diagrams/` drawn by `diagrams.py`); `input/` and `output/` are git-ignored.
[History](HISTORY.md#7-repository-layout)
