# Using rtlbook

Every option of `convert`, what it does on its own, and the other commands. The short version is in the
[README](../README.md); `./rtlbook --help` and `./rtlbook convert --help` list everything.

## Folders and options

| Folder | What goes there | In git? |
|---|---|---|
| `input/` | PDFs to convert. Copy them here, because the container can only see the repo folder | No, fully ignored |
| `output/` | Results: `<name>.epub`, plus `<name>.rtlbook/`, the per-book work folder | No, fully ignored |
| `output/<name>.rtlbook/` | For review: the OCR cache (`pages/*.json`), `pages.txt`, `paragraphs.txt` (a note's mark as `[^N]`), `notes.txt`, `lines.json` (below), `report.json`, `epubcheck.txt` | No |

`./rtlbook init` creates both folders (`convert` also creates `output/` if it's missing). Books can be
copyrighted or private, so the folders and everything in them are git-ignored and never committed.
`convert` writes to `output/<pdf name>.epub` unless you pass `-o`. It reuses the OCR cache in
`output/<name>.rtlbook/`, so re-running with different text or EPUB options takes seconds.

Useful `convert` options:

| Option | Purpose |
|---|---|
| `--digits keep` | Keep digits as printed (default `auto`: Persian ۰–۹ for `fas`) |
| `--pages 1-120` | Convert part of a book |
| `--lang fas+ara` | Tesseract's language(s) (default `fas`; the image has `fas` and `ara`): `fas+ara` for a Persian book with Arabic passages. Tesseract reads with them, and the script check expects them; ParisaOCR reads Persian whatever this says |
| `-j 8` | Pages OCR'd in parallel (default: the CPUs it may use, a container's `--cpus` limit included) |
| `--progress json` | Progress as JSON lines on stderr (`start`, one `page` per page, `done`), for other programs |
| `--crop 0.075` | Cut page frames/borders before OCR |
| `--drop-lines REGEX` | Remove watermark or banner lines |
| `--min-line-conf 40` | Drop OCR lines below this confidence |
| `--reader tesseract` | Read every PDF's lines with Tesseract: five times faster on a scan, many more letters wrong (default `auto`: a scan's lines by ParisaOCR, an exported PDF's whole pages by Tesseract; `page`: whole pages always) |
| `--scan-reader tesseract` | With `--reader auto`: Tesseract for a scan's lines only |
| `--finder tesseract` | What finds a scan's lines for the reader (so far the only one: Tesseract's layout analysis) |
| `--no-split-joined` | Keep words run together as read (scans only; see below) |
| `--verse` | A book of verse set flush right, one half-line a line: lines, stanzas and poem titles kept (see below) |
| `--words FILE` | A word list that decides the gaps ParisaOCR is unsure of (scans only; see below) |
| `--cover IMAGE` | The cover, a PNG or JPEG (default: the largest image on page 1) |
| `--no-cover` | No cover image |
| `--corrections FILE` | A person's corrections of lines the engine read (see below) |
| `--no-half-spaces` | Keep the spaces before endings and after prefixes as read (see below) |
| `-o PATH` | Output EPUB (default `output/<pdf name>.epub`) |
| `--work DIR` | Work/cache folder (default `output/<name>.rtlbook/`). Re-runs reuse per-page OCR results |

Also `--title`/`--author` (otherwise read from the title page), `--back-matter` (below), `--chunk-pages` (section
size for a book without chapters), `--no-embed-font`, `--no-check-script`, and the OCR's `--dpi`, `--psm`,
`--binarize`.

What `convert` does:
- **OCRs every page**, exported PDFs too: the text stored in Persian PDFs is rarely usable (wrong character codes,
  words in reversed order). A scan's lines are read by ParisaOCR's model (Tesseract finds them); an exported PDF's
  pages by Tesseract.
- **Cleans up the text:** Persian letters and digits, commas misread as `»`/`ء`/`,`, mirrored parentheses, stray
  marks, running heads and watermarks.
- **Splits words run together** in scans (`ورفتم` → `و رفتم`), using word lists (`joined_words_split` in
  `report.json`). With `--words FILE` (UTF-8, `COUNT<TAB>WORD` or `COUNT<TAB>WORD WORD` a line), the gaps
  ParisaOCR is unsure of (5–95%) after a letter that never joins the next are decided by the list; RTLBook ships none.
- **Puts in half-spaces** before the plural `ها`, `تر`/`ترین` and a few endings, and after `می`/`نمی`/`بی`
  (`می رفت` → `می‌رفت`; `half_spaces_made`). `تر` is also the word "wet": never joined after a short word (`و`,
  `را`, `از`, …) or in `تر و تازه`/`تر و خشک`; every other `تر`/`تری`/`ترین` joined is listed
  (`half_spaces_unsure`: page, line box, words around it) to skim once a book and fix with a correction.
- **Rebuilds paragraphs** (dialogue lines too) across page breaks, **finds chapters** even when OCR misreads the
  heading (`نصل دو از دهم` → `فصل دوازدهم`; a book without them gets ~20-page sections), links **footnotes**, lays
  out **couplets**. `--verse` keeps a book of verse set flush right as verse: lines, stanzas, poem titles. A short
  line set against the end side, after a text's end (a poem's place and date, a letter's signature or closing), is a
  paragraph of its own set there (`class="end"`, `text-align: end`; `end_lines` in `report.json`).
- **Builds a valid EPUB 3** (epubcheck): right-to-left, the Parastoo font, cover, page list, and in its metadata and
  `report.json` (`engine`) RTLBook's version and the readers used.

### A person's corrections (`--corrections FILE`)

A JSON list of entries, the PDF's page and the line's box as in the work folder (`lines.json` or `pages/NNNN.json`):

```json
[{"page": 72, "bbox": [362, 2869, 1707, 2941], "text": "the right text", "was": "what the engine read"}]
```

| Key | Meaning |
|---|---|
| `text` | Replaces the text of the one line the box matches; `""` leaves the line out |
| `was` | Optional: the engine's reading, counted when it differs (another engine version) |
| `heading: true` | The line is a chapter heading |
| `add: true` | A new line where none was found (its box may not touch a found line's) |
| `paragraph` | `"start"`: the line starts a paragraph; `"continue"`: it continues the one before. Final: no rule moves the break (not with `heading`'s `"continue"`, nor with `""` text) |

A file with an entry that fits no line, or two entries for one line, is refused whole. A corrected line is final:
no words split, no half-spaces made, no misreads fixed, never dropped as a running head or debris (only letter forms, spaces before closing marks, the joins
between lines and digits). So write its half-spaces in: copy `text` from `lines.json`, which has them.
`report.json` lists the half-spaces a corrected line didn't get (`half_spaces_skipped`) and counts the corrections
applied (`corrections`). Without `paragraph`, a corrected line's break follows its text like any line's (how the
line before ends, a dialogue dash), so a correction that changes a mark can move it. `"spacing"` was removed in 0.26.0 and is refused. In short: [DESIGN.md](DESIGN.md) §4.11.

### Each line's way into the book (`lines.json`)

The work folder's `lines.json` has every line of the book, one a line of the file, in page and reading order:

| Key | Meaning |
|---|---|
| `page`, `bbox` | Where the line is, as a correction takes them |
| `read` | The engine's reading (`null` for a line a correction added) |
| `corrected`, `split`, `half_spaces` | The text after that step, only where it changed it |
| `text` | Its final text, its share of the paragraph (punctuation repaired, a broken `می-` joined, digits, a note's mark as `[^N]`) |
| `paragraph`, `heading`, `end` | The paragraph's id in the EPUB (`p057-03`), whether it is a heading, and whether it is a line set against the end side |
| `note` | A footnote's line |
| `dropped` | Why it was left out (a correction, a sliver, debris, a running head, `--drop-lines`, `--min-line-conf`); `text` is then `null` |

So a mistake seen in the EPUB leads to its line's box and the step that made it. The space or break between lines
is the paragraph's (`paragraphs.txt`); a heading taken from the contents page gives its first line the whole heading
(`contents`).

### Examples

A run with site credits on the title pages and extra front pages:

```bash
./rtlbook convert input/Gandom.pdf --title "گندم" --author "م. مودب‌پور" \
  --drop-lines 'کتابخانه مجازی|تهیه و تنظیم' --pages 2-557
```

A page after the text, such as an "About this book" page (an XHTML document, or only what goes in its body, with
its own CSS if it has one), in the table of contents under its first heading:

```bash
./rtlbook convert input/book.pdf --back-matter input/about.xhtml --back-matter-css input/about.css
./rtlbook append output/book.epub input/about.xhtml --css input/about.css   # a finished EPUB, without converting it again
```

`append` changes nothing else in the book (its text, page list, a narrated edition's media overlays) and replaces a
page appended before under the same file name.

## Measuring a book of your own

`eval` on a book of your own, against a correct text of the same pages:

```bash
./rtlbook eval output/book.rtlbook output/ref.txt --pages 24 --diff output/diff.txt
```

It also reports how many of the reference's words appear anywhere in the output, and the letters wrong with each
reference line matched to its closest line. When those two are much better than the plain figures, the words were
read right but in the wrong order: a layout problem (two-column verse, say), not misread letters.

What the figures mean, and how the engine itself is measured from release to release: [bench/README.md](../bench/README.md).

## The published image

What the image carries, each with its license beside it: rtlbook (Apache-2.0, `/app`), Tesseract's `tessdata_best`
models (Apache-2.0, `/opt/tessdata`), ParisaOCR's model (Apache-2.0, `/opt/models/parisaocr`), Lilak's word list
(Apache-2.0, `/opt/words`), the Parastoo font (SIL OFL 1.1, `/opt/fonts`), epubcheck and its libraries (BSD-3-Clause,
MIT, MPL-2.0, W3C; `/opt/epubcheck/licenses`), Python packages (MIT, BSD, Apache-2.0, ISC), and Debian 12 packages
(Tesseract, Leptonica, OpenJDK and the base system: Apache-2.0, BSD, GPL-2.0 with the Classpath exception, GPL and
others; `/usr/share/doc/*/copyright`, their sources in Debian's archive).

A fork's first release makes the image a private package on GitHub: set it to public once, in the package's settings.
