# Using rtlbook

Every option of `convert`, what it does on its own, and the other commands. The short version is in the [README](../README.md); `./rtlbook --help` and `./rtlbook convert --help` list everything.

## Folders and options

| Folder | What goes there | In git? |
|---|---|---|
| `input/` | PDFs to convert. Copy them here, because the container can only see the repo folder | No, fully ignored |
| `output/` | Results: `<name>.epub`, plus `<name>.rtlbook/`, the per-book work folder | No, fully ignored |
| `output/<name>.rtlbook/` | For review: the OCR cache (`pages/*.json`, each line with its box and confidence), `pages.txt`, `paragraphs.txt` (a note's mark as `[^N]`), `notes.txt`, `lines.json` (each line's way to its paragraph, below), `report.json`, `epubcheck.txt` | No |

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

What `convert` does automatically:
- **OCRs every page:** the text stored inside Persian PDFs is rarely usable (wrong character codes, words in reversed order, missing spaces), and on an exported story OCR gets over 99% of letters right.
- **Cleans up OCR:** Persian letters and digits, commas read as `»`/`ء`, mirrored parentheses, stray marks, and **running headers/watermarks** repeated on many pages.
- **Reads a scan's lines with ParisaOCR's model** (Tesseract finds the lines); an exported PDF's pages with Tesseract.
- **Splits words run together** in scans of old type, where the gap after a letter that doesn't join the next is a hair wide (`ورفتم` → `و رفتم`), using word lists; `report.json` counts them (`joined_words_split`).
- **Puts half-spaces where today's spelling has them**, before the plural `ها`, `تر`/`ترین` and a few endings, and after the prefixes `می`/`نمی` and `بی` (`می رفت` → `می‌رفت`), so the word doesn't break across lines and search finds it; `report.json` counts them (`half_spaces_made`). `تر` is also the word "wet": it's never joined after a short word (`و`, `را`, `با`, `از`, …) nor in `تر و تازه` / `تر و خشک`, and every `تر`/`تری`/`ترین` still joined is listed in `report.json` (`half_spaces_unsure`: the page, the line's box, the words around it), with their number printed at the end, to skim once a book: one that is "wet" is kept apart with a correction of its line. No half-spaces are made in a corrected line (below).
- **Keeps a book of verse as verse, when told it is one** (`--verse`): for a collection of poems set flush right like prose, one half-line a line, which the automatic rules can't tell from ragged prose. On a page whose lines end flush right with ragged starts, each line stays a line; a gap taller than a line, or a new page, starts a new stanza; a short line set apart above a poem becomes its title (a heading, a section in the table of contents), even when its large type was misread; a small ornament under a title is dropped. A page of justified prose (a preface) stays prose, and a line set apart to the left (a place and date, a refrain) is a paragraph of its own. Couplets set side by side are kept as couplets.
- **Decides unsure word gaps with a word list, when given one** (`--words FILE`, scans read by ParisaOCR): at a gap after a letter that never joins the next, where ParisaOCR is less than 95% sure whether there is a space, the list decides between one word and two, by how often it has the whole word against the two side by side (the winner at least twice the other); a pair it doesn't know keeps the reader's choice. The file: UTF-8, a line an entry, `COUNT<TAB>WORD` or `COUNT<TAB>WORD WORD`. RTLBook ships no list (FarsiEPUB makes its own from proofread books); `report.json`'s `ocr_settings.words` names the list by its SHA-256. An exported PDF is never changed by it.
- **Takes a person's corrections** (`--corrections FILE`): a JSON list of entries such as `{"page": 72, "bbox": [362, 2869, 1707, 2941], "text": "…", "was": "…"}`, the PDF's page and the line's box as in the work folder's `pages/NNNN.json`. Each replaces the text of the one line its box matches; empty text leaves the line out, `"heading": true` makes it a chapter heading, and `"add": true` puts a line where none was found. An entry that fits no line stops the run. A corrected line is final, left as written: no joined words split, no half-spaces made, no punctuation repaired; only its letters' forms, the spaces before closing marks, the joins between lines and the book's digits are made as in every line. So write a correction's half-spaces in: copy the line's `text` from `lines.json`, which has them, rather than its reading from `pages/`; where the rules would have made one in a corrected line, `report.json` lists it (`half_spaces_skipped`: the page, the line's box, the words around it), with their number printed at the end. (`"spacing": "as-is"`, which did this for one line until 0.26.0, is refused now: leave it out.) The rules in full: [HISTORY.md](HISTORY.md) §4.11.
- **Writes each line's way into the book** to the work folder's `lines.json`: a JSON list, a line of the file per line of the book in page and reading order, each with its `page` and `bbox` (as a correction takes them), `read` (the engine's reading; `null` for a line a correction added), then only where that step changed its words `corrected`, `split` (words run together split) and `half_spaces`, and `text`, its final text: its share of the paragraph once every step is done (punctuation repaired, a `می-` broken at the line's end joined to the next line, the book's digits, a note's mark as `[^N]`). `paragraph` is the paragraph's id in the EPUB (`p057-03`, its first line's page and place), `heading` true in a heading; a footnote's line has `note` true, and a line left out has `text` null and `dropped` saying why (a correction, a sliver or speck, debris, a running head or page number, `--drop-lines`, `--min-line-conf`). So a mistake seen in the EPUB leads to its line's box and the step that made it. What lies between lines (the space joining them) is the paragraph's: `paragraphs.txt`. A heading whose text was taken from the contents page gives its first line the whole heading, its other lines `""` (`contents` true).
- **Records how the book was made** in the EPUB's metadata and `report.json` (`engine`): RTLBook's version, scan or exported, and which readers found and read the lines.
- **Rebuilds paragraphs**, including dialogue lines (`سارا- …`, `علی : …`), and joins them across page breaks.
- **Detects chapters** even when OCR misreads the heading (`نصل دو از دهم` → `فصل دوازدهم`). Books without chapters get ~20-page sections.
- **Builds a valid EPUB 3** (epubcheck) with RTL page direction, the Parastoo font, cover, and print page list.

Typical real-world run (site credits on the title pages, extra front pages):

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
