# RTL PDF → E-book Converter: Design

**Status:** rtlbook 0.17 (2026-12-14). Exported Persian PDFs and scans convert end to end to EPUB 3, scans read by
ParisaOCR. · **Updated:** 2026-12-14

> Each section says what is **built** and what was **dropped**, with the date and the measurement behind it; what's
> planned is in [ROADMAP.md](ROADMAP.md). The first prototype's decisions: §8.

## 1. Goal

Take a PDF of a book written in a right-to-left (RTL) language and produce a clean, reflowable EPUB 3 that reads
correctly in reading systems built on Readium, such as Thorium Reader. Persian first; Arabic, Urdu and Hebrew later, as configuration where possible.

Support grows **one document type at a time**. Each type is finished, with measured accuracy, before the next:

| Type | What it is | Status |
|---|---|---|
| **Exported PDF** | Made by a word processor or layout tool: the PDF draws the text | **Supported** (phase 1) |
| **Scan of modern print** | Page images of a 1970s+ book | Converts, read by ParisaOCR; preprocessing to come (phase 3) |
| **Scan of old letterpress** | Page images of a 1900–1960s book | Converts, read by ParisaOCR: 0.3–0.4% of letters wrong where measured (§4.5, §4.10) |
| **Typewritten** | Uneven ink, broken letters | Later |
| Handwriting, lithographs (چاپ سنگی) | Calligraphy, not type | Out of scope |

The phases are in [ROADMAP.md](ROADMAP.md).

Content types follow the same idea: prose first, then verse (couplets), mixed prose and verse, heavy footnotes.

**Why OCR even for exported PDFs:** their stored text looks right on screen but rarely copies out right in
Persian: wrong character codes, words in reversed (visual) order, missing spaces, each PDF tool scrambling
differently. rtlbook therefore OCRs every page (§4.1, §8).

### Non-goals (for now)
- Keeping the exact visual layout (that's what the PDF is for). The output is reflowable text.
- Handwriting recognition.
- Complex tables, math, and multi-column magazine layouts.
- Formats other than EPUB, and converting the EPUB for a device (Kindle, Kobo): other tools do that (§8).

---

## 2. Output formats

| Format | Status | Notes |
|---|---|---|
| **EPUB 3** | **Built** | `page-progression-direction="rtl"`, `dir`/`lang` on every document, embedded Parastoo font, cover, chapter TOC and print page list. Made for Readium-based reading systems (Thorium). The only output. |
| KFX, AZW3 (Kindle) | Dropped | KFX built 2026-09-24 – 10-08; device formats are out of scope (§8). |

---

## 3. Pipeline

```mermaid
flowchart TD
    A[PDF] --> B[Inspect<br/>type · script]
    B --> P
    subgraph P [Each page · parallel · cached]
        direction LR
        C[Render<br/>300 DPI] --> D[Preprocess<br/>binarize] --> E1[Find lines<br/>finder slot] --> E2[Read lines<br/>reader slot]
    end
    P --> T
    subgraph T [Text]
        direction LR
        F[Reading order<br/>rows, right to left] --> G[Title, author] --> H[Clean-up<br/>letters · headers]
    end
    T --> K
    subgraph K [Book]
        direction LR
        I[Structure<br/>paragraphs · headings] --> J[EPUB 3<br/>TOC · page list] --> V[epubcheck] --> R[report.json]
    end
```

In a scan a line finder, the finder slot (`finders.py`; Tesseract's layout analysis, the only one yet), finds the
lines, and each line is then cut from the page and read alone by a line reader, the reader slot (`readers.py`;
ParisaOCR's model by default); in an exported PDF finding and reading stay one Tesseract call (§4.5). The
readers' comparison (§4.10) measures the readers on the regression's books.

Each page's OCR result is cached in the book's work folder (`output/<name>.rtlbook/pages/`), keyed by the OCR
settings, the engine's `OCR_REVISION` and what found and read the lines, by name and version (Tesseract's version
and a digest of its language models, which the image takes from a branch head; the reader's model; 2026-12-12). A
change to what a page's OCR finds or reads raises `OCR_REVISION` (one integer in `pipeline.py`, where each such change
used to add a constant of its own, and those that didn't add one reused old pages); a new Tesseract, new language
models or a new reader model change the key by themselves (a ParisaOCR fine-tuned again is exported under a new name:
its name is what the key holds). Either reads every cached page again once, and the saved
regression pages are saved again (`make regress-pages`). Re-running with other text or EPUB options takes seconds. Pages are OCR'd in parallel. The folder knows
its PDF by a digest of its bytes (`pages/.pdf-digest`, 2026-12-12): pages read from another PDF under the same
folder are dropped, not reused. Each page is written whole (to a temporary file, then renamed), and a page that
can't be read (a run stopped mid-write) is read again.

---

## 4. Stage details

### 4.1 Inspect: document type — built
`inspect` reports whether a PDF is an **exported PDF** (supported) or a **scan** (page images; converts, not
supported yet), with the scan resolution. A page counts as a scan if images cover most of it, or a good part of it
while the text layer holds almost no Persian letters (scanned strips pasted into Word, or a scan with an English
header). `convert` prints the same verdict and warns on scans. Correct on all 10 test PDFs.

**Script check — built.** Before OCR, Tesseract's orientation and script detection (OSD, `--psm 0`, the `osd`
model) looks at up to six pages picked at random from the body of the book (not the first or last tenth; the same
book always gets the same pages) until three answer, and takes the majority (`script.py`). If the book is in another
script than the OCR language's (Latin for `fas`), `convert` says so, in the `start` event too (`script`,
`script_expected`), and goes on; a program running it can stop it there. OSD reads the page images, so it works on
scans and garbled text layers alike, in about 0.5 s a page. It names scripts, not languages: Persian, Arabic and
Urdu are all Arabic. Its confidence number varies too much to use (2 to 260 on clean pages), so only the names
count. Correct on all 18 Persian test PDFs (7 of them scans) and on test pages in 11 scripts (Latin, Cyrillic,
Arabic in three styles including Nastaliq, Hebrew, Han, Devanagari, Thai; sideways and upside-down pages too).

*Dropped:* a text-layer route that read the PDF's own text when quality checks passed (presentation forms,
visual-order detection, garbage ratio, common-word score). None of 11 exported Persian PDFs had a text layer
usable as is; rebuilding it needed rules per PDF tool, while OCR misread about 0.5% of letters (§8).

### 4.2 Rendering — built
- Pages render at **300 DPI** with `pypdfium2` (permissive license). 400 DPI was slower with no gain (§8).
- *Dropped (2026-10-06), to keep the input simple:* a folder of page images instead of a PDF (PNG, JPEG, TIFF,
  JP2, e.g. an unpacked Internet Archive JP2 ZIP). Scans still convert when they come as a PDF. Worth bringing back
  for scans ([ROADMAP.md](ROADMAP.md)).

### 4.3 Image preprocessing — built
Grayscale and **Otsu binarization** (essential for tinted page backgrounds), optional edge crop for framed pages.

### 4.4 Layout and reading order — built for single-column pages and two-column verse
- Tesseract runs in **single-column mode (`--psm 4`)**. Its automatic layout (`--psm 3`) silently dropped lines set
  in larger type.
- In that mode two-column verse comes back as one line. Lines are **split at wide word gaps that line up across
  the page** (wide spaces in prose fall at random places, so prose is left alone). A gap is wide when it is 2.5 times
  the line's usual word gap, or wider than the line is high (2026-12-11): Tesseract's layout often gives a whole
  half-line of verse as one word, so a line has one or two gaps and no usual spacing, and printed gutters are 1.2–1.5
  line heights (the rule had been twice the height). Masnavi, 8 pages: 59 lines split before, 164 now; Bustan 112, now
  164; three prose scans and two typed books, about 3,000 lines: no split before or after. The footnotes' score is
  unchanged but for one more mark after its word (26 of 30), whole pages and the exported PDF the same.
- **Lines Tesseract's layout lost** (2026-12-15, `finders._with_missed`): on some pages its layout finds no line at all
  in a row of clean print, in every page mode (3, 4, 6 and 11, with or without binarizing or a resolution given), and
  cropped otherwise the page gives the line back: a paragraph's short last line, a whole line, a story's title, a
  running head, a couplet. Every row of ink on the binarized page that no found line's box covers (each box taken 0.3 of
  the page's usual line height further above and below, for the dots and tails it leaves out; only between the found
  lines' left and right ends, so a scan's dark edge doesn't count), 0.5 to 2.5 line heights high and at least one wide,
  is cut out alone, within the text's column and with the other lines taken out, and its lines are found there: as a
  column of lines, else as one line, else (`--psm 13`) as one raw line with no layout (on some clean lines every layout
  mode finds nothing, even alone with a wide margin), its box clipped to its ink and cut into words where the ink has
  gaps of 0.3 line heights. A line found there is at least 0.5 line heights high (a speck found alone is none: the next
  mode is tried) and wider than high (not a scan's edge). Pieces of one row are joined into one line; the column split
  comes after (a lost couplet's halves found apart as its neighbours'). Both routes, a scan's lines for the reader and
  an exported PDF's whole pages (and, until 0.22.0, the line set cutter, §4.11). A cost of 0.01–0.02 s a page, and the reading of the lines found. Charand-o Parand (1962), pages 5–141 against
  Wikisource's proofread text: runs of 4 words or more missing 26 → 8 (225 → 37 words; 6 of the 8 are words joined or
  split, not lost), letters wrong 2.41% → 1.81%. The regression books, every change looked at: 262 lines found again in
  all nine (Bustan 175, its couplets' halves; Golestan its heads, headings and couplets; Buried Alive a chapter's last
  line and a story's title), 4 of them not print, all in the handwritten Blind Owl (its drawn title page; the tops of a
  line whose box Tesseract cut short). Buried Alive's checked text lacked six of those lines, lost in the output it was
  checked from; with them added (§4.10) it scores 0.59% → 0.46% of letters wrong.
- **Slivers and specks** (2026-12-11, `layout.drop_slivers`): a "line" under 40% of the book's usual line height
  (the tails of a line's letters, found as a line of their own) or narrower than that height (a piece of an
  ornamental frame, a smudge), read with confidence under 30, is dropped where it lies between the rows of text (no
  line beside it with its middle within 30% of that line's height), outside the text column, or within another line's
  box (that line's own letters found twice). It stays when it has digits (a page number is short, digits having no
  tails, and often read with confidence 0), when it starts at the column's right edge, where lines start (a
  paragraph's one-word last line whose box Tesseract cut short ends the paragraph even read as nonsense), and when it
  sits in a row of text (a word of handwriting cut from its line). The first rule (0.15.0) had none of these
  conditions but the digits: compared with 0.14.1 on four whole books, a paragraph ran into the next (Three Drops 1962,
  p. 142). Bustan: 4 on 41 pages; a framed Golestan: 83 on 16; Blind Owl 1936, handwritten: 32 on 40, all nonsense or
  duplicated letters; typed novels: 0–9 a book, each inside a line's box.

- Lines that sit **side by side are read as one row**, rows top to bottom, each row right to left, so a couplet's
  two half-lines stay together.
- **Running headers, footers and watermarks** repeated in the top/bottom 15% of many pages are removed, including
  OCR variants of them (a misread letter, or only part of the header). Also a header that recurs regularly on a
  stretch of pages (2026-10-21): in a collection, each story's title over every other page of that story, on 3 pages or
  more, or 2 when it is the chapter's own title; a heading is never removed, and a line that only mentions a header
  among words of its own (a story's title in its text) is kept. In one collection of stories, 32 such headers had been
  left in the text, in the middle of paragraphs.
- **Printed rules** (2026-12-03) are found on each page image, as long, thin, solid runs of dark pixels in a band of a
  few rows (a rule set askew is in each row in part), clear of text above and below, and kept in the page (`rules`).
  Under the lowest rule in the page's lower half (the one above the notes, if any), the lines are found again on that
  strip cut out alone, the rule taken out, as a column of lines and as one block (psm 4 and 6): the page's own lines
  there and each of those compete, the widest in all winning. Tesseract's layout took the rule and the line under it
  for a picture and lost the line (on Golestan, the first line of several pages' notes); taking every rule out of the
  page instead changed how Tesseract laid out whole pages and lost lines of text, and psm 4 alone on the strip found
  nothing on some pages. Golestan: 5% more letters read under the rule, the text above it unchanged on every page;
  no rule found through a line of text on six other books. Pages read before are read again (the cache key changed).
- **Footnotes** (2026-12-03, `notes.py`): a page's foot is its footnote block when two of three signs agree: a rule
  above it (below the top quarter: a page whose text ends early has its notes above the middle), type smaller than
  the text's (its lines' height, or the distance between them, at most 0.88 of the book's), and a note's start (a
  number and a dash, at a line's start or after another note). Without a rule, the block starts at the topmost
  numbered line of the run of small lines at the foot. Its lines leave the page's text for its notes. Golestan: notes
  found on 202 of 207 pages (the other 5 have none), lines that start like a note left in the text from 277 to 3 (all
  running heads, removed later); a typed novel: none found (a site banner under a rule has no note's start).
  A line repeated in the margins of many pages (`furniture.running_headers`), unless it starts like a note, is no
  part of a block and no sign of one (2026-12-14): a download site's Latin address stamped at the foot of a scan's
  pages, which Tesseract skips and ParisaOCR reads, had made notes of itself and, with a rule low on the page, of the
  text's last lines (its small type the second sign); it stays on the page, removed later as furniture. Golestan with
  an address stamped on 25 of 31 pages: 24 notes held it, none now, the notes otherwise the same; the regression
  books: the same but for Masnavi, whose footer on every other page had been added to two notes and read as a
  couplet's half.
  A block is split into its notes where each one's number starts it (`split_notes`): the numbers run on from one to
  the next (Golestan starts at 1 on each page), so a number inside a note is no new one; a number with a dash may skip
  ahead (a note lost; so may one with ، . : for its dash) or repeat the one before (the next misread), and OCR's
  other readings (no dash, ۰ for it, ه for ۵, ا for ۱) count only as the very next number (with dashes alone, 73
  numbers were missing from pages' runs); text before a block's first number (a note carried over
  from the page before) is kept as a note without a number. A page with as many notes as its highest number has
  them all, numbered 1, 2, 3... in order whatever was read (۲ for ۱, then ۲): Golestan, 1,057 notes, 34 numbers missing.
- **Note marks in the text** (2026-12-03, `mark_refs`): the small raised numbers stuck to words come out of OCR as
  digits after the word, before the next one, or on their own. After reading, digits (one or two, never by a dash: a
  running head's page number) are a note's mark only when their page has a note with that number; a page's marks
  rise in order, so the longest rising run of them is taken (a page number misread in a running head doesn't stop
  the rest). The digits become one character of plane 15's private use area (the note's index in the book's notes)
  joined to the end of the word before; marks a caller puts in the text are in the BMP's area. Golestan: 866 of
  1,057 numbered notes have their mark; of the rest, most marks were not read at all (no digits left there), so
  cutting the marks out of the image before reading remains an option. 63 digits are left in the text, some of
  them real numbers.
- **Running heads that change by section** (2026-12-03): Golestan (1937) heads its pages with the chapter's name on
  one side and its subject on the other, a new pair every chapter, so no head is on many pages; some are misread or
  missing, and on many pages the head sits just below the 15% zone. Among each page's top and bottom lines (whatever
  their depth), short ones not in big type, OCR's readings of one head are counted together, and a head is one on 3
  pages or more each within 4 pages of the one before. Such a line is removed at a page's top or bottom or in the
  margin zone; a chapter's title in big type on its first page, the same words as its head, stays. Golestan: 67 heads
  left in the text before, 3 now (two short chapters' heads, read on 2 pages each); typed novels and the
  ground-truth books unchanged, except a site banner removed once more in two of them. A page's top and bottom are its whole top and bottom rows
  (`furniture._outermost`, 2026-12-15): the head shares its row with the page number and the chapter's name, set a
  little higher, and once Tesseract's lost lines were found again (above) the head was no longer the topmost line and
  stayed in the text; Golestan: 2 heads left in the text, 4 before.
  **A row far from where pages start is no edge** (2026-12-16): the top row of a story's first page is its title,
  sunk 6 to 14 line heights below where the book's pages start (Hedayat's collections, 1962–63), or alone in the
  middle of its own page; in ordinary type, with the same words heading the pages after it, it was taken for the head
  and left out. A page's top row counts as its edge only within 4 usual line heights of the usual top of the pages'
  top rows (`furniture.usual_edges`, `SUNK`; the bottom row likewise from the usual bottom); running heads sit within
  1 (Golestan). The sunk title is still counted with the heads that repeat it, which a short story has on two pages
  only. Titles back in the text: Three Drops (1962) 8, Stray Dog (1963) 7, Buried Alive (1963) 6; no other word
  changed in the six regression books, Golestan's heads removed as before. In Stray Dog and Buried Alive the title
  joins the paragraph beside it: making it a heading is not built.

### 4.5 OCR engines and accuracy
- **Built:** Tesseract 5 with `tessdata_best` (`fas`). About 1–2 s per page per core for an exported PDF.
- **The reader slot** (2026-10-15, `--reader`, default `auto`): in a scan, Tesseract's layout analysis finds the
  lines on the binarized page without reading them (0.16 s a page, a sixth of a whole-page reading), and each line is
  cut from the unbinarized page (8 pixels above and below, 12 at the ends, at 300 dpi) and read alone as a raw line
  (`--psm 13`, binarized on its own). Both go through Tesseract's C API (`ocr.layout_words`, `ocr.read_line`, ctypes,
  nothing added to the image): the model loads once per process, and a line reads in 25 ms instead of 43 by the
  command line, with the same text. On the 1932 book's checked pages 8.7% → 5.8% letters wrong, word gaps 9.5% →
  8.9%, 1.0 s a page instead of 1.2; the whole book keeps 2% more letters. The padding was chosen on 531 checked
  training lines (6–8 pixels best for layout boxes, which leave out some marks above and below; padding in proportion
  to each line's height was worse, it gives tall lines too much); the 68 lines of the test pages alone would have
  chosen differently on every try. "Lines" under 12 pixels (specks) or over 400 (pictures) are skipped, and so is a
  line read as nothing. An exported PDF gains nothing from cut lines (0.52% either way), so `auto` reads its whole
  pages in one call (`--reader page`). The reader joins the cache key.
- **The finder slot** (2026-12-15, `--finder`, default `tesseract`): what finds the lines a line reader reads is
  pluggable as the reader is. A finder (`finders.Finder`) gives a binarized page's lines (it gets the page before
  binarizing too, for a detector trained on page images), each a box and, where it has them, its words' boxes, split
  at column gaps (`finders.columns`, `ocr.split_columns`: a finder giving only boxes gives a row's pieces as its
  words); its `pad` is the margin cut around a line for reading (Tesseract's: `LINE_PAD`); `finders.FINDERS`
  registers them. Tesseract's is the layout analysis above with its own repairs (`finders.find_words`, also an
  exported PDF's whole-page route): the lines it lost found again (`_with_missed`), the split, and the lines under a
  page's foot rule found again (`_with_foot`, §4.4). Each reader and finder names itself with its version, without loading a model
  (`named`), for report.json's `lines_found_by` and `read_by` and the cache key. A pure refactor: the same lines and
  text, so `OCR_REVISION` stayed; the cache key names the finder only when it isn't the default one, so the pages
  cached and saved before it (`bench/regress/<book>/pages/`) still match. `--reader page` uses no finder (Tesseract finds
  and reads in one call), so its key never names one.
- **ParisaOCR reads a scan's lines** (2026-10-16, `--reader auto`; `--scan-reader tesseract` for Tesseract on scans
  only, exported PDFs keeping the whole-page call; `--reader tesseract` cuts every PDF's lines): ParisaOCR's
  recognizer (Apache-2.0, ParisaOCR 0.7.2: PaddleOCR's PP-OCRv6 design trained with Kraken on Persian print, 3.0M
  weights, lines 96 pixels high). On the 1932 book's checked pages 5.8% → 0.32% letters wrong, word gaps 8.9% → 4.0%,
  no line lost (2 before); about 5.6 s a page on one thread instead of 1.0 (the whole book on 8 cores: 3.6 minutes
  instead of half a minute). Exported PDFs keep Tesseract: ParisaOCR reads them barely better (0.44% against 0.52%)
  at six times the time. Old and modern type alike: on two pages each of a 1963 printing and three modern editions
  (2002, 2004 and a Masnavi), where the two readers disagreed a person judged the lines blind, and ParisaOCR was
  right or closer on 71 of the 73 they could decide.
  - *No PyTorch:* a build stage exports the model to ONNX (`docker/parisaocr_onnx.py`); the image runs it with ONNX
    Runtime and numpy (image 550 → 675 MB, a 12 MB model). `readers.ParisaOCR` redoes Kraken's steps for a line
    (grey to colour, 96 high, 16 white columns at each end, inverted, greedy CTC decoding) and ParisaOCR's (its
    placeholder for ZWNJ, display order to reading order with Kraken's bidi algorithm, copied as `rtlbook.bidi`, a
    line with more Latin than Arabic-script letters left to right, its clean-up of each word). The same text as
    ParisaOCR's own reader on all 118 test lines, and the same confidences.
  - *Its name* (2026-10-21) is in the ONNX file's metadata, written by the export, so a fine-tuned model
    exported the same way (`parisaocr_onnx.py OUT_DIR MODEL NAME`, read from `RTLBOOK_MODELS`) is named as itself in
    every result, `rtlbook:read-by` included, and keeps it wherever the file goes; a file without one is the stock
    model, `parisaocr fa-0.1 onnx`.
  - *The padding, computed once:* the model was trained on lines padded on the right to 2560 columns, and its five
    squeeze-and-excitation blocks average each channel over that whole width; with less padding it reads badly
    (2048 columns: 0.68% → 18% letters wrong on 531 checked training lines). Lines are 1000–1500 columns wide at 96
    pixels, so the padding was most of the time. Deep in the padding every column is the same, so the exported model
    runs the line with a margin of 128 white columns and adds the rest of the padding to each average by
    calculation: the same characters on all 531 lines (64 columns of margin were too few), 2.2 times faster. Quantized
    to 8 bits it would be 1.8 times faster again, but with 0.91% letters wrong instead of 0.71%: not used (and on
    whole 1960s books, 2026-12-14: 0.44% → 0.76% letters wrong on Buried Alive, many more pages below 80, only 1.2–1.5
    times faster).
  - *Pages side by side on the CPUs it has* (2026-12-14): `-j` defaults to the CPUs the process may use, its
    container's quota included (`pipeline.cpus`: cgroup v2's `cpu.max`, then the affinity), not `os.cpu_count()`,
    which counts the machine's inside `docker --cpus 2` too; each page worker's ONNX Runtime gets its share of them
    (`RTLBOOK_READER_THREADS`, the CPUs over the workers; Tesseract stays on one thread). Buried Alive 1963, pp.
    9–126, `--cpus 2` on an 8-CPU machine: 730 s → 322 s (8 workers had crowded 2 CPUs), the text and every line's
    confidence the same on all nine regression books. Reading a page's lines in batches (one ONNX call for 8 lines
    of like width, the export's SE averages made per line) gave the same text but was 15% slower: a batch pads its
    lines to its widest, and those columns are computed. Not used.
  - *One confidence scale:* ParisaOCR's confidence (its letters' probabilities, averaged by word, then by line)
    crowds near 100: on the training lines, its lines below 96 have 12% or more letters wrong, as Tesseract's do below
    70, and from 98 up almost none. `convert`'s thresholds are tuned to Tesseract (the low-confidence warning, pages
    below 80, headings at 60, stray marks, `--min-line-conf`), so the reader puts its confidence on Tesseract's scale:
    100 − 10 × (100 − c), so 95 → 50, 97 → 70, 99 → 90. The 1932 book then averages 86: no low-confidence warning,
    rightly (with Tesseract, 64).
- **Measured and not used** (on the scorecard, retired in 0.22.0, §4.10; from the roadmap, 2026-12-16). Tesseract's `fas`
  capped scans at 6–14% letters wrong: it shrinks a line to 48 pixels, where the dots are a pixel or two, and was
  trained on rendered text. Parts under AGPL or with restricted weights (YOLO-based layout models, Surya) and readers
  without Persian (TrOCR, Donut) were not tried. Buried Alive's figures below are against its checked text as it was
  on 2026-12-14, before six lines were added to it (ParisaOCR 0.44% letters, 8.8% words wrong):
  - WeightedAI's Persian_OCR (trained only on rendered lines) and Hezar's CRNN: 13.18% and 36.77% letters wrong on
    the 109 checked lines of the 1932 printing, where ParisaOCR has 0.60%.
  - `fas_print` (an unreviewed pull request to tessdata_contrib, on a branch that can change; 4.75% against `fas`'s
    6.38% on the first 54 lines; back if it's merged).
  - Kraken's OpenITI Persian model (10.5281/zenodo.7051644): gibberish under Kraken 7 (its 1.9% in the table below
    came from an older Kraken).
  - Ketab OCR's reader (2026-12-14, 1.8.1 v10; Apache-2.0, a 5.6M CTC reader in ONNX): 3 times faster than
    ParisaOCR and as good at letters on 1960s type (Buried Alive: 0.39% against 0.44%), a little worse on 1932 type
    (0.80% against 0.60%, letters alone; 1.81% counting joined words: it joins 149 word gaps where ParisaOCR joins
    38), but it joins words (words wrong on Buried Alive 10.0% against 8.8%; word gaps on pages 30, 54, 76 9.6%
    against 3.9%) and misreads note numbers and marks (Golestan's five marked pages: 18 of 29 notes, 11 of 30 marks,
    against 28 and 25); its v7 and v8 do no better. Revisit if fine-tuned on checked text. Nor its layout model and
    couplet pairing: 2–6 s a page, no better than rtlbook's rules. Its line finder, measured apart: ROADMAP.md.
  - Bina 0.4 Microscopy (2026-12-14, an 8M CTC line reader in ONNX): its weights are CC BY-NC 4.0, so it can never
    ship in rtlbook; measured in the readers image only. Weaker besides: 4.84% on the 109 lines (3.89% letters
    alone); pages 30, 54, 76 3.20% in the reader slot (2.55% with its own line finder) against 0.32%; Buried Alive
    0.76% letters and 11.1% words wrong (its own pipeline 1.68% and 14.0%) against 0.44% and 8.8%; fast, 1.0 s a
    page in the slot.
  - ParisaOCR's model quantized to 8 bits (2026-12-14): the same text on pages 30, 54, 76 and 2 times faster
    there, but on whole 1960s books its confidence drops (pages below 80: 50 of 177 and 76 of 159 where the full
    model has 1 and 0), letters wrong on Buried Alive go 0.44% → 0.76%, and it is only 1.2–1.5 times faster.
  The other readers run in their own image (`make readers`, `docker/Dockerfile.readers`), not rtlbook's: Ketab OCR
  and Bina, both ONNX. Hezar's and WeightedAI's were taken out on 2026-12-16 (far behind, and the only readers that
  needed PyTorch, which they loaded in every page worker), and with them, on disk in the 2.63 GB image, PyTorch
  (0.65 GB), WeightedAI's weights (0.38 GB) and Hezar with its model; their figures above stay as measured.
- **Measured** with `rtlbook eval` (character and word error rates against a checked text; spelling conventions
  such as ي/ی, digits, half-spaces and vowel marks count as equal):

| Material | Tesseract | Kraken (OpenITI Persian) | AI vision |
|---|---|---|---|
| Exported PDF (a 1946 story) | **0.8%** letters wrong (~0.5% real misreads) | — | — |
| 1932 letterpress | 6–8% | **1.9%** | — |
| 1960s poetry print | **6–12%** | 20–30% | — |
| Two-column verse, narrow gutter | ~46% of words found | ~77% | **~89%**, layout handled |

Measured before the scorecard. ParisaOCR (on the line above, 0.32% on the 1932 book's checked pages) is in the
pipeline for scans; the Kraken model and AI vision in this table were only measured in experiments.

### 4.6 Document model — built
```
Page:      number, width, height, settings (OCR cache key), lines[], rules[] (printed rules), notes[] (footnote lines)
Line:      text, bbox (pixels on the rendered page), confidence
Paragraph: segments (text, plus markers where a printed page starts), heading flag, verse and poem flags;
           a poem's segments: "\t" between a couplet's halves, "\n" between couplets (Paragraph.couplets())
Section:   title, paragraphs[]  → one XHTML file in the EPUB
```

### 4.7 Text clean-up — built
- A warning when a book's mean OCR confidence is below 70 (exported PDFs score 80–87; a decorative
  font scored ~55), in `report.json` and the `done` event.
- Arabic `ي`/`ك` → Persian `ی`/`ک`; tatweel removed; Persian digits by default (`--digits`); the Persian
  comma misread as `»` (a `»` with no open `«` in its paragraph), as a word-final `ء`, or as a Latin `,` (2026-11-14:
  any `,` with Persian before it and Persian or the line's end after; digits on both sides keep theirs; on an exported
  story, 51 of 85 commas were Latin, 2 after, both after a full stop); mirrored parentheses;
  OCR debris lines; dropping lines by regex (`--drop-lines`) or below a confidence (`--min-line-conf`).
- **One ezafe form** (2026-12-02, `text.normalize_letters`): the ezafe after heh is always heh + hamza above (U+0647
  U+0654), never U+06C0, for OCR and checked text alike. ParisaOCR writes U+06C0 and checked or Wikisource text the
  other, so a book built from a set mixed the two (Three Drops 1962: 241 and 238). Fonts drawn with HarfBuzz
  (Parastoo, Noto Naskh and Noto Sans Arabic, FreeSerif) show the two the same, but some have no U+06C0 at all
  (DejaVu Sans): heh and a combining hamza are in every Arabic font. A readers' comparison uses it too.
- **« repeated at every line's start** (2026-12-02, `text.drop_repeated_quotes`, OCR and checked text): old type sets
  « at the start of each line of verse or a long quotation and closes it once. Inside a paragraph, a line's « is
  dropped when the line before also started with «, that quotation is still open at its end, and it doesn't end a
  sentence (after one, a « opens the next turn of a dialogue, whose » OCR often misreads). A run counts only if it
  goes on until its quotation closes or the paragraph ends, or has three lines or more: two lines with « followed by
  more of the quotation without one are two printed paragraphs joined (a letter's greeting and its first
  paragraph). No » is added: a quotation over several paragraphs opens each and closes only in its last, as printed,
  and is kept so. Three Drops 1962: 19 of 453 « dropped, in its six verse and song passages (and one line whose »
  the set lost), nothing else; the exported story's text and score unchanged.
- **Marks against their words** (2026-10-19, `text.close_marks`): no space before `. ؛ : ؟ ! »`, none after `«`,
  within a line and across a line break. Old type often sets a gap before a mark, and OCR (and readers) copy it; in an
  EPUB it reads as a stray space, and a reading system can break the line there, leaving the mark alone at the start
  of the next.
- **Joined words** (Farsi scans, `joined.py`; `--no-split-joined` turns it off): in old type the gap after a letter
  that never joins the next (ا د ذ ر ز ژ و) can be a hair wide, and Tesseract reads two words as one. A word no word
  list knows is split, only after such a letter, into the fewest known pieces: three letters or more from the
  everyday list or the book's own words seen three times or more, or one of a few short words (و از در با را…); an
  ending (ها، ترین، شان…) never stands alone, and a word in the large list is never split. The lists are built into
  the image: Tesseract's own Farsi word list (13,892 words, unpacked from `fas.traineddata`) and Lilak's (85,838
  words, Apache-2.0, a pinned commit). On the 1932 book's whole test pages, word gaps wrong 11.5% → 9.5%, letters
  untouched (24 splits: 15 right, none wrong, the rest inside words already misread); 815 words split in the book, in
  0.1 s. A word of the book's own seen three times or more, but in no list, is kept whole unless the book gives it
  away as a misreading (2026-12-18): it cuts, after such a letter, into two pieces the book writes apart at least as
  often as it writes the word. A reader that misses a gap often misses it every time (a name and the verb after it, 48
  times in one children's book), and the count alone had kept those whole. Measured: on that book (Crows, 1977, 70
  pages, against Wikisource) 46 more splits, word gaps wrong 1,325 → 1,285 and words wrong 2,962 → 2,897; *Buried
  Alive* 8 more splits, gaps 1,101 → 1,099, words 2,087 → 2,085, letters the same; Blind Owl 7, Stray Dog 5, Three
  Drops 1962 15, every change a gap only; *Tomorrow* and the other books unchanged. Exported
  PDFs are left alone: there a missing space after such a letter barely shows, while a wrong split visibly breaks a
  word. On the exported story, whose typist often left those spaces out, about 27 of 37 splits were right by the
  spacing rule, and about 10 broke words the lists lack (colloquial forms, a compound, a name).
- **Word gaps decided with a word list** (2026-12-18; scans read by ParisaOCR, only with `--words FILE`; `gaps.py`):
  ParisaOCR writes the spaces itself, and on tight old print a gap after a letter that never joins the next is often
  not there at all, or as wide inside a word as between words. At each such gap the model's own probability of a
  space (the highest over the frames between the two letters, not only its best guess) says how sure it is: from
  0.05 to 0.95 a word list decides between the whole word and the two pieces side by side, the winner needing twice
  the other's count; a pair the list doesn't know (a name) keeps the model's choice. Space or no space only;
  half-spaces stay the rule below's. The engine ships no list (FarsiEPUB makes its own from proofread books, under
  their licence); the list's SHA-256 and the rule are in the page cache key, only when a list is given, so pages read
  without one (and the saved pages) keep their keys. An exported PDF, read by Tesseract's whole page, is never
  changed (*Tomorrow*: the same text with a list). Measured (each book's list from the other proofread books, never
  itself, nor *Buried Alive*'s or Three Drops' texts), word gaps wrong before → after, letters and words wrong never
  rising: Crows (1977, against Wikisource) 1,285 → 911, words 2,897 → 2,177; Talking Doll 1,253 → 1,027; *Buried
  Alive* 1,099 → 1,056; Stray Dog 1,226 → 1,171. Of the gaps it changed, judged by the proofread text, 500 of 515 right
  and 4 wrong on Crows, 94 right and 10 wrong on Stray Dog; a list from children's books errs more on adult novels.
  Tried and left: a threshold of 0.01 (more gains on Crows, letters wrong rising on *Buried Alive*); 0.02 (more wrong
  choices on *Buried Alive*); no margin (8 more gaps right on Crows, 1-2 more wrong on each adult novel). Its limit:
  most of *Buried Alive*'s gap errors are where the model is over 99% sure (280 of 538), out of the list's reach.
- **Half-spaces** (Farsi, every document; `halfspace.py`, `--no-half-spaces` turns it off), after joined words are
  split: readers mostly write a full space where today's spelling has a half-space (ZWNJ), and older type often
  sets one there with a visible gap. In an EPUB that space lets a line break inside the word and breaks search,
  look-up and read-aloud, so five patterns get a half-space: the plural ها and its forms, تر/ترین, the endings
  ام/ای/اش/ایم/اید/اند after a silent ه, and the prefixes می/نمی and بی (a prefix only as a word on its own, so
  بی‌بی خانم stays two words). An editing choice, not a reading fix: it follows today's spelling over the print,
  so it isn't scored against checked lines, which keep the printed gaps (the scorecard leaves it out; on the 1932
  test pages it made 15, all where the type has a gap). On a 1963 printing read by ParisaOCR, against a proofread transcription: 258 half-spaces, 238 as
  the transcription has them; lines agreeing 55.9% → 61.7%, 2 lines made worse. Compound words are left alone
  (about 750 more pairs there: which compounds take a half-space is word knowledge, and spellings differ; a large
  word list joined 583 pairs, 261 of them wrongly). On the exported story, 11 in the whole book.
  **تر is also a word, "wet"** (2026-12-20): a reader found it joined to a name before it, and FarsiEPUB found 16 such joins
  in six books. The comparative endings are now never joined to a short word (و را با از به در که …, `joined.SHORT`:
  nothing compares them) nor in تر و تازه / تر و خشک, which keeps 9 of those 16 apart (by its count). A noun before "wet" looks like
  any comparative (a rule can't tell "wet wood" from "harder wood"), so every -tar join still made is listed in
  `report.json` (`half_spaces_unsure`: page, the line's box, three words each side) and `convert` says how many, for a
  person to skim once a book and keep apart with a correction of the line (§4.11); the plural, the other
  endings and the prefixes aren't listed. The regression's books: *Buried Alive* 2 fewer joins, both apart in its
  checked text; *Stray Dog* 3 (one "fresh and wet", two OCR splits of a longer word, wrong either way); *Three
  Drops* 2, both "fresh and wet"; nothing else changed. *Buried Alive*'s half-spaces where its checked text has a
  space, 19 → 14.
- **Paragraphs:** rebuilt from line position (does the line reach the left margin?), sentence-final punctuation,
  dialogue markers (`Name- …`) and vertical gaps, and joined across page breaks. Lines join with a space, except a
  verb broken after its prefix (a line ending in `می-` or `نمی-`): the dash goes and a half-space joins the two, as
  the prefix is written inside a line.
- **Verse keeps its lines** (2026-12-02, `build_paragraphs`, OCR and checked text): where a line joins the next and
  both are set apart from the text column, short at its left edge (6% of the column's width or more) and inset from
  its right (4% or more), the break stays: a `"\n"` segment, `<br/>` in the EPUB, the paragraph keeping its one id. A
  paragraph made only of such lines is verse, `<p class="verse">` (indented at the start, aligned to it, not
  justified). The column is measured per page (the 10th percentile of line starts, the 90th of line ends, leaving
  out running headers and footers, which can be wider than the text), and each line against its own page, so verse
  goes on across a page break. Prose lines after a paragraph's first start at the right edge, so two in a row are
  never set apart. Two lines side by side (a couplet in two columns) stay joined. Tried first: a short line alone
  (hundreds of false breaks in typed novels with ragged lines) and the book-wide margins (the 1932 scan's facing
  pages sit apart; every line looked short). Three Drops 1962: 32 paragraphs keep 52 breaks, 28 of them verse;
  27 verse passages, the rest short lines the print also sets apart (a call, a story's title); typed novels 0 of
  about 37,000 paragraphs but one with a poem-filled diary (17, about 11 verse); the ground-truth books 0.
- **A book of verse, when told it is one** (2026-12-20, `convert --verse`, `build_paragraphs(verse=True)`): a
  collection of poems set flush right like prose, one half-line a line, no indent or centring (Forough Farrokhzad's
  *Asir*, 1970: mostly chaharpareh, four-line stanzas). Found without an option it can't be: a page rule (6+ lines,
  narrow, flush right, ragged left) took 418 of 557 pages of one typed novel, and hundreds in others, for verse, their
  unjustified lines looking the same. With it, a page is verse unless most of its lines start at one left edge and are
  wide (justified prose: the preface stays prose); there each line ending flush right (within 5% of the page's width)
  is a line of verse, however long. A gap taller than a line, or a new page, starts a new stanza (in *Asir* no stanza
  runs across a page); a line flush right, set apart above and below, with verse next on its page, is a poem's title,
  a heading; a line under 60% of a line's height with two letters at most (the square under each title) is dropped;
  a line set apart to the left (a place and date, a refrain) is a paragraph of its own; a printed line found in two
  pieces on its row, almost touching, is joined right piece first; a line of verse or a title read with low confidence
  at a page's edge is kept (a title's large type is often misread), unless it repeats as a running head. Couplets in
  two columns stay couplets. Measured on *Asir*'s 154 proofread Wikisource pages (lines and stanzas by its `<poem>`,
  titles by its title template), without → with `--verse`: line breaks found 290 → 1,384 (3 missed, 3 extra), stanza
  breaks 215 → 391 (1 missed, 9 extra: a damaged page, a poem's refrains set to the left), titles 8 → 42 of 44 (3
  extra); letters wrong on the verse pages 329 → 285 (1.11% → 0.96%), the lines kept at the page's edge. Tried first:
  a line narrower than 48% of the page as verse (a long-line poem, up to two thirds of the page, came out as prose),
  and a title narrower than the verse (*Asir*'s titles are large, as wide).
- **Couplets** (2026-12-11, `couplet_roles`, OCR and checked text): a couplet set in two columns, its right half, a
  gutter, its left half, comes out of reading order as two lines side by side in one row. Such a row is a couplet
  when each line is between 15% and 50% of the page's text column wide, the wider at most twice the other, the gap
  between them in the column's middle (within 12% of its width), and has letters, not only a number; a row with no
  couplet next to it must be more even (1.5 times) and both halves read with confidence 60 or more, so that a prose
  line Tesseract cut in two isn't one. Couplets in a row make a poem paragraph (`poem`), across pages and page
  breaks; prose or a heading ends it. With three couplets or more on a page, the verse columns are known (the
  couplets' median edges): a line alone in one of them, next to a couplet, is a half-line whose other half wasn't
  found (kept in its column), and a short line (under 35% of the column, 40 characters) centred within 5% is a title:
  verse has no sentence ends, so a heading over it, which must come after one, was never found (Bustan's حکایت).
  Specks are passed over when looking for a couplet's neighbours. A page with too few lines to measure its column
  by uses its lines' extent. Bustan (a 2004 typesetting, 41 pages): 695 couplets in 34 poems, 31 titles, 1 half-line
  alone (its other half not found by Tesseract). Typed novels, about 37,000 paragraphs: 1 couplet, a prose line cut in
  two; a 1932 prose scan (an old cache): 3, one a quatrain. Tried first: any two narrow lines side by side (dozens in
  the novels, a short word and the rest of its line). Not yet: couplets stacked and stepped in prose (Golestan), a
  couplet's number in the margin (read into its half-line), two book pages on one PDF page (four columns).
- Private-use characters (a caller's marks, such as an annotation copy's spans) at a line's edges are passed over
  when looking for a sentence's end, a dialogue dash or a repeated «.
- Text is stored in logical order; the reader's bidi algorithm handles display. No RLM/LRM sprinkling.

### 4.8 Structure — built
- Chapter headings of three kinds: `فصل` + ordinal, tolerant of OCR errors (edit distance); a short
  line in **large type** (≥ 1.6× the book's line height, with big letters rather than two merged lines, and OCR
  confidence ≥ 60); a short **numbered title** with space above it (`۲ـ غلام`; a lone `۱` misread as `ا` is
  fixed). A wrapped large-type title stays one heading. Books without headings are split into ~20-page sections; cover from the first page image; EPUB page list from the PDF pages.
- Title, credits and contents pages (far fewer words than a typical page) keep each line separate
  and don't run into the text.
- Title and author from the title page: a `نام کتاب :` / `نویسنده :` label, else the line right above
  the author line, else the topmost large-type line (a pen name such as `م. مودب‌پور` is the author, not the title);
  credit lines (typist, converter, website, publisher) are skipped and PDF metadata is ignored (usually wrong). `convert`
  reports what it found and where from.
- The book's contents page (a sparse page with 4+ numbered lines) corrects chapter headings OCR'd
  worse than their entry, and turns a short standalone line matching an entry into a heading.

### 4.9 EPUB 3 builder — built
Written directly (a ZIP of XHTML, CSS and an OPF manifest), keeping full control of RTL details and avoiding
AGPL dependencies. One XHTML file per section, `nav.xhtml` with TOC and page list plus `toc.ncx`, the
Parastoo font (OFL, a book typeface) embedded by default (`--no-embed-font` to leave it to the reader).
The package says how the book was made (2026-10-16), the same facts as `report.json`'s `engine`, under a declared
`rtlbook:` prefix: `rtlbook:version`, `rtlbook:document` (scan or exported), `rtlbook:lines-found-by` and
`rtlbook:read-by`, readers' names with their versions. A copy that comes back to its maker, separated from its
records, still tells which engine and readers made it. Reading apps don't show these; epubcheck accepts them.
Every paragraph and heading has an id (2026-10-21), its first line's page and its line on that page (`p057-03`;
until 0.22.0 a book from checked lines took the set's line id, §4.11). The same lines give the same ids on every rebuild, so a link, a reported mistake or a narration's
timings can point at a paragraph and still find it after the text is corrected.
Footnotes (2026-12-03): a note's mark in the text is `<a epub:type="noteref" role="doc-noteref">`, its number raised,
linking to the note, an `<aside epub:type="footnote" role="doc-footnote">` among its chapter's notes at the chapter's
end, which links back (`doc-backlink`); reading systems built on Readium show the note on the mark. A note whose mark
wasn't found stays with the chapter its page starts in, without a link. Golestan (1937): 1,078 notes, 864 linked
both ways; epubcheck valid.
Couplets (2026-12-11): a poem is `<div class="poem">` (the paragraph's id), each couplet `<p class="b">` with its
half-lines `<span class="m1">` and `<span class="m2">`, Ganjoor's names, a space between them. On a wide screen a CSS
grid sets one couplet to a line: two columns as wide as the poem's longest half-line (`fit-content(48%)`), 3em apart,
centred, each half justified to fill its column as printed (`text-align-last: justify`); browsers can only widen the
spaces, not lengthen letters with kashida as print does, and a kashida added to the text would change its words
(search, copying, read-aloud), so a half much shorter than the longest gets wider gaps. Below 36em the halves are
stacked, without the indent some editions give the second (its intent isn't clear to many readers), a wider gap
between couplets. A reader without grid shows each couplet on one line. Chosen from a preview of both: halves from
the right of their columns, natural spacing, left the edges ragged; stretched over half the screen each, the gaps
were too wide.
Footnotes are measured (`bench.score_notes`) on five Golestan pages whose notes and marks were marked by hand
(`tests/data/golestan`, chosen for their differences): 28 of 29 notes found, none that aren't; 25 of 30 marks after
the right word, none after another or that aren't (2026-12-03, ParisaOCR; 26 since 2026-12-14). On the scorecard
until 0.22.0; since then `tests/test_ground_truth.py` holds them as a baseline, run where the scan is (not in CI).

Back matter (2026-12-15): a page after the text, such as FarsiEPUB's "About this book" (its content is the
library's), added by `convert --back-matter` or to a finished EPUB by `rtlbook append` (`backmatter.py`), one way
for both: `convert` writes the book, then appends the page. It goes in `back/<name>.xhtml` beside the package
document, its own CSS in `back/<name>.css` linked from that page only (`book.css` is left alone, so a page's styles
can't reach the text), last in the spine, and into the nav's table of contents and the NCX under its first heading.
A body-only page is wrapped in the book's language and direction and also links `book.css` (its font); a whole
document keeps its head. `append` edits the package, nav and NCX as text, at their closing tags, and copies every
other zip entry as it was, so a narrated edition's SMIL files and audio, the text's ids and the page list are
untouched; the page's ids (`back-<name>`) let it be replaced on the next append rather than added twice. A book
without printed pages has no page-list nav (an empty one fails epubcheck).

### 4.10 Validation — built
- **epubcheck** on every build; any error fails `convert`.
- **Accuracy:** `rtlbook eval` against checked text, and `tests/test_ground_truth.py`, which fails if accuracy on
  the public-domain pages in `tests/data/` drops below the baseline.
- **Scorecard** (2026-10-14, retired in 0.22.0): `rtlbook bench` (`make bench SET=<a training set's folder>`)
  scored a line reader on a set's checked test lines read one by one (109 lines of the 1932 printing, kept outside
  the repository), whole pages through `convert`'s OCR, an exported PDF and Golestan's footnotes, with word gaps
  counted apart from letters, speed and memory, each run added to `bench/results.jsonl`. Replaced by the readers'
  comparison on the regression's books (below): a whole book through `convert`, rerun by anyone from what git
  holds, scored like the releases. What it measured that explains a decision is in §4.5; on the 109 lines, besides
  those: Tesseract `fas` 8.06% letters wrong (12.1% word gaps), ParisaOCR 5.2% word gaps wrong, Ketab OCR 13.5%,
  Bina 12.8%. Its whole pages are covered in part by `tests/test_ground_truth.py` (pages 76 and 77 of the 1932
  book, where it read 30, 54 and 76), its exported PDF by that test and *Tomorrow*'s score in the regression, its
  footnotes by a test of their own (§4.8). Git keeps its records and its page.
- **Regression check** (2026-12-11): `rtlbook regress` (`make regress`)
  shows what a change does to whole books of every kind, so a feature for one (couplets) is seen to leave the others
  as they were. It converts a fixed set of books, each in its own work folder under `output/regress/` (OCR cached, so a
  change after OCR reruns in under a minute), and compares each with its baseline: `report.json`'s counts
  (paragraphs, headings, poems, couplets, notes, slivers…) and a fingerprint (hash) of each paragraph's text, then each
  footnote's, matched in order; a note's mark stays in its paragraph's text (`[^N]`), so a moved mark is a change. It
  fails while anything differs; `output/regress/report.html` shows each changed paragraph beside the baseline's (whose
  text stays in `output/regress/baseline/`, never in git), and `make regress SAVE=1` accepts the run. Books:
  public-domain ones a folder each, `bench/regress/<book>/` (2026-12-15; before, a list, `bench/regress-books.json`,
  and a folder for each kind of data): `book.json` (its PDF, pages, scan and checked text), `baseline.json` (counts
  and fingerprints only), its saved pages, and `reference.txt` when it has a checked text, so all that is kept of a
  book is read, added and removed in one place (`bench/regress/README.md`); modern ones listed in
  `input/regress-books.json`, baselines local; a book whose PDF isn't here is skipped. A book with a
  person-checked text (`reference`: the file in its folder, or an EPUB's address, fetched once into
  `input/references/`) is also scored, letters and words wrong, when its paragraphs change, and fails if either gets
  worse: *Buried Alive* 1963 pp. 9–126, 0.46% and 8.8% (mostly spacing and the edition's own titles); since
  2026-12-16 *Tomorrow* 2006 too, an exported PDF, against `tests/data/tomorrow/reference.txt` (named in its
  `book.json`, kept once), 0.59% and 3.3%. Its first run, on
  0.14.1's output, found the couplet work's side effects on all seven books, which led to 0.16.0's fixes. Its checked
  text (2026-12-15) is kept here, not fetched, so the regression depends on no published book: FarsiEPUB's checked
  edition with six body lines added that it lacked (Tesseract's layout had lost them in the output it was checked
  from; each checked against the scan by a person). On it 0.19.0 has 0.59% of letters wrong, not the 0.44% it had on
  the edition without them, where its lost lines were in neither text.
- **Snapshot tests** (2026-12-14, `tests/test_snapshots.py`, in `make test` and CI, about 25 s): the public-domain
  books' pages as read from their PDFs are kept in their folders, `bench/regress/<book>/pages/` (536 pages of six books, 3.7 MB of JSON, a
  text line to a line so a diff reads line by line; public domain only, CLAUDE.md), with each PDF's page count, kinds
  and digest (`source.json`). `convert` takes such a folder in place of the PDF (refusing pages read with other OCR
  settings) and each book must give its baseline, so nothing unaccepted is pushed; from the saved pages they give
  exactly the baselines made from the PDFs. After an OCR change, `make regress-pages` saves the pages again in the
  same commit as the baselines. Kept in this repository (a repository of their own was tried for a day): small text,
  and an engine change, its pages and baselines are one commit; one folder to move out later.
- **The full regression, in each release** (2026-12-14): the OCR itself, which the snapshot tests can't see, read as
  a server would, line finding and cutting included, which the saved pages hold already done: on every book with a
  scan to fetch (its address and checksum in its `book.json`): *Buried Alive* 1963, *The Blind Owl* 1936
  and, since 2026-12-15, *Stray Dog* 1963 and *Three Drops of Blood* 1962. **Fetched from a copy of our own**
  (2026-12-15): the baselines are fingerprints of these exact files, so one deleted, moved or overwritten at its
  source would end every comparison with the past. Each book's `url` is FarsiEPUB's copy,
  `farsiepub.org/rtlbook/regression/<sha256>.pdf`, named by its content, so it can't change; the file must match the
  SHA-256, and the run stops with the book's name when it is missing or differs. `source` records where the file
  came from (Wikimedia Commons, the Internet Archive; the same bytes when it was copied) and is never fetched. Until
  then the scans came from Commons itself, with a search of a file's history there for the version pinned (removed:
  one address, one check). A book with a checked text
  is scored (Buried Alive); the others are measured; a person judges what changed in their text with `make regress` (until 0.21.0 the
  record also counted paragraphs changed from the baseline, always 0 in a release, so dropped). Each book is decided
  alone, and the scored ones reported as one total (errors summed) for reading only: a total can hide one book's
  loss behind another's gain. No speed, memory or low-confidence totals (dropped after 0.21.0): they move whenever a
  book joins. `regress --bench FILE --fetch` downloads each book's scan (its `book.json` gives
  its address and SHA-256; *Buried Alive* 1963, 17.6 MB), checks a checked text fetched from an address against its
  pinned SHA-256 (`reference_sha256`: a corrected text would shift the counts, so it stops the run until
  re-baselined; one in the repository needs no pin), reads it in a fresh work folder and writes `ocr-bench.json`: letters and words wrong, seconds a page,
  peak memory, the lines and words read (from `report.json`, since 0.22.0), pages below 80, the
  processor, and (since 0.22.0) seconds a page by step, `report.json`'s `stage_seconds_per_page`, so a slowdown can
  be placed: prepare (rendering, cropping, rules), find (the line finder, its lost lines found again included) and
  read (the reader; with Tesseract's whole page its finding too, find then None), each the page worker's wall time
  summed over the pages read in that run and divided by them (with several workers more than the wall clock's), and
  after_ocr, the main process's wall clock from the end of the OCR to the end of epubcheck, divided by every page.
  A page keeps its steps' times beside its `seconds` in the work folder's cache, outside the cache key, so timing
  never makes a page stale; only pages read in the run count (`pages_timed`: a cached page was timed in another run,
  a saved one never, its times left out of `bench/regress/<book>/pages/`). `make bench-page` draws them as a stacked
  bar per release and book, processor named on each, and old records without them are left out. Not the mean confidence (dropped after 0.21.0): each reader has its own scale, and ParisaOCR's, put on
  Tesseract's for `convert`'s thresholds, reads 0 for anything under 90% sure, so it said nothing (*Blind Owl* 1936:
  1.9). `--previous bench/releases` compares it with the
  releases' results kept in the repository (`vX.Y.Z.json`; before the first, the book's baseline; and the baseline
  when the last release scored the book against another checked text, which a note says: like for like; another
  text is another file by its SHA-256, `reference_sha256` in each record since 2026-12-15, so one corrected in place
  is seen and one only moved is not; against an older record, another path). More letters
  or words wrong (counts, the pages and checked text being the same) fails it. Word gaps wrong (spaces and
  half-spaces, `spacing_wrong`, counted as the readers' comparison counts them, `bench.spacing_long`) are kept in
  each record since 2026-12-17 and charted, and more of them than the last release, on the same checked text, is a
  note, never a failure: a missing or extra space already changes the words, and a checked text's gaps are less sure
  than its letters (*Buried Alive*'s was corrected from Tesseract's output, its gaps checked less surely; one from
  Wikisource has breaks typed by meaning and today's half-spaces, not the print's). Of them, word breaks of the wrong
  kind are kept each way since 2026-12-20 (`bench.breaks`): `half_for_space`, a half-space where the checked text has
  a space (a word joined that is two, what a half-space rule gets wrong: *Buried Alive* 14), and `space_for_half`,
  the reverse (mostly compounds left alone on purpose: 435 there); more of either than the last release is a note of
  its own, never a failure, and `half_for_space` is charted. A page 30% slower, or 30% more memory,
  than the last release, or 50% more than the drift reference (the first release measured, or the last whose
  slowdown was accepted), is reported, only on the same processor: GitHub's runners differ (in one day four models,
  1.27 to 3.08 s a page for the same code) and vary by 10–20% on one. On another processor speed isn't compared,
  and a note says so. Releases gated on a slowdown from 0.18.1 to 0.18.2, after a second reading and unless
  `--accept-slower "why"`; since 0.18.3 a release only reports it (`--speed-reported`, as a push), until speed can be
  compared reliably (the last release's image read on the same machine, or a machine of our own). A release is a pushed version tag (`make tag`, on a commit CI passed on main) running CI's pipeline: build, then the
  tests and this regression side by side on the tagged commit; only if both pass, the image and the Release, its notes
  with the numbers, then the numbers committed to main as `bench/releases/vx.y.z.json`. Since 0.18.4 the version is
  only the tag, written into the image (`RTLBOOK_VERSION`), with no version commit. From 0.18.1 to 0.18.2 a release was started with a
  version instead and CI made the tag only after the checks (one atomic push); aligned with the other projects'
  `make tag` in 0.18.3, keeping the regression as the gate. CI runs the same regression on every push (a job beside the
  tests, `tools/release regression ci`, about 15 minutes): more errors fail it there too, while a slowdown is only
  reported (`--speed-reported`: runners differ, and a push isn't a release), so a change to line finding or reading
  shows on the push that makes it, not at the next release. Until 0.18.0 (2026-12-14) the laptop drove it (`make tag`), the numbers came from the last Release's file, and
  a slowdown only warned.
- **One job a book, and run once a code** (2026-12-20): CI reads each book in its own job, side by side, then merges
  their records into one `ocr-bench.json` (`regress --merge`, `tools/release merge`): the wait drops from the books' sum
  (16–28 minutes) to the slowest book's. Each book keeps the processor it was read on, which decides whether its speed
  is compared (the run's names each when they differ). A book that passed on the same code (every file but `docs/` and
  the `.md` files, `bench/releases/` included) isn't read again: its record is kept in GitHub's cache, which a branch
  and a tag find from main, so a docs-only push, and a tag on a commit main passed, wait only for the build and the
  tests; a cache emptied (7 days unused) only reads it again.
- **Readers on the same books** (2026-12-16, 0.22.0): `rtlbook regress --readers R1,R2` (`make compare-readers
  READERS=…`) compares scan readers on the regression's own books, those with a checked text and a scan to fetch
  (*Buried Alive* 1963), where the scorecard compared them on lines kept outside the repository. Each reader
  converts the fetched PDF as `convert --scan-reader R` in its own work folder, `output/readers/<reader>/`, emptied
  first so it is measured without a cached page; the regression's work folders, baselines, saved pages (the
  default reader's) and release records are never touched, and no `--corrections` is passed. `make compare-readers`
  runs a container a reader: Tesseract and ParisaOCR in rtlbook's image, the others in `rtlbook:readers`, whose
  size is recorded. The record, `bench/readers/<reader>.json` (the latest run; git keeps the others), is shaped like
  a release's, so the releases page reads it the same way: the reader, its model and version (`read_by`), its
  weights' licence (None where not checked: Hezar's and WeightedAI's), the image it is in, its language (`fa`), the
  commit, processor, jobs and image size, and per book the release record's figures plus its language (a
  `book.json`'s `language`, `fa` without it) and word gaps wrong (`spacing_wrong`). Word gaps are counted as the
  scorecard counts them (`bench.spacing`), after lining up the words first (`bench.spacing_long`): letters alone
  line up badly over a whole book (some 32 letters, each seen thousands of times) and took 3 minutes where this
  takes half a second. The record says that a checked text made from one reader's output, then checked by a
  person, can lean toward that reader in word gaps: its letters were checked against the page, its gaps less
  surely. A run on a named book (`BOOK=…`, any book; scored only if it has a checked text) writes its record to
  `output/readers/<reader>.json` instead, as does a run that failed on a book, so `bench/readers/` holds only
  complete runs on the same books (and no book that isn't public). **First run** (2026-12-17, *Buried Alive* 1963
  pp. 9–126, two pages at a time on an Apple laptop's 8 CPUs in Docker; ParisaOCR gave 0.21.0's figures exactly,
  389 letters and 2,087 words wrong):

  | Reader | Letters wrong | Words wrong | Word gaps wrong | s a page | Peak MB | Prepare / find / read / after, s a page |
  |---|---|---|---|---|---|---|
  | ParisaOCR fa-0.1 ONNX (default) | 389 (0.43%) | 2,087 (8.8%) | 1,101 (4.5%) | 5.02 | 340 | 0.25 / 0.34 / 9.24 / 0.06 |
  | Ketab OCR 1.8.1 v10 | 335 (0.37%) | 2,376 (10.1%) | 1,283 (5.2%) | 1.27 | 389 | 0.15 / 0.25 / 1.94 / 0.06 |
  | Bina 0.4 Microscopy | 667 (0.73%) | 2,621 (11.1%) | 1,241 (5.1%) | 1.07 | 322 | 0.23 / 0.36 / 1.33 / 0.06 |
  | Tesseract 5.3.0 `fas` | 1,292 (1.42%) | 3,238 (13.7%) | 1,318 (5.4%) | 0.64 | 269 | 0.12 / 0.20 / 0.83 / 0.04 |

  On words the order is the scorecard's (ParisaOCR, Ketab OCR, Bina, Tesseract); on word gaps ParisaOCR leads and
  the other three are within 0.3 points (Bina 5.1%, Ketab OCR 5.2%); on letters Ketab OCR is a little ahead of ParisaOCR, as §4.5 found on this book (it joins
  words where ParisaOCR doesn't, which letters alone don't count). Reading is most of the time for every reader;
  ParisaOCR reads about five times slower than Ketab OCR. Its word gaps may be helped by the checked text, which was
  made from engine output (the leaning note above). The readers image's whole container peaked at 539 MiB with
  Ketab OCR. `make bench-page` shows them after the
  releases, as "Readers on the same books": a section a language that has records (Farsi first; none drawn empty,
  so readers for another right-to-left language, Arabic first, are a section of their own when they come), each
  with the note above, the processors they were read on (seconds and memory compare only on one), and per book the
  book, its pages and checked text, and a bar a reader for letters, words and word gaps wrong, seconds a page and
  peak memory, in the same order in each (fewest letters wrong first), the default reader in colour (the others grey) and named
  "(default)". Each complete run also writes the Farsi letters wrong and seconds a page as SVG files beside the
  records (`bench/readers/charts/fa-*.svg`, `releases.chart`): letters, words and word gaps wrong and seconds a page,
  the default reader in colour and named, each captioned with its book and checked text, speeds with their machine;
  their text follows the viewer's light or dark scheme. From the records there only: none until a reader has run.
  README shows the letters-wrong chart; `bench/README.md`, an index of `bench/`, all four.

---

### 4.11 A person's corrections — built
- **The set route, dropped** (`rtlbook lines` 2026-10-12, `convert --lines` 2026-10-17; removed in 0.22.0): `rtlbook lines` cut a book's
  pages into line images with their OCR, a person checked each line (a training set's format, its test lines kept
  apart for measuring), and `convert --lines SET` built the book from the checked lines instead of OCR, each keeping
  its box on the page, with an edition file (`--edition`: chapter lines, lines dropped, text replaced, the title and
  author, `"quotes": "paired"`). A 153-page 1932 letterpress built in about 4 s; the 1932 book's test lines were the
  scorecard's (§4.10). Dropped because checking every line didn't scale, and no reader is trained any more: a
  proofread text of the same printing, compared with the engine's output, and a corrections file for the lines that
  differ replaced it (FarsiEPUB's pipeline). What it left the engine: checked text is trusted line by line (below),
  the heading mark (`Line.heading`), and the box-matching rule corrections use (MATCH). `Line.id` stays in every
  page, always empty, so saved and cached pages keep their shape.
- **Checked text is trusted** (2026-10-19; line by line since 2026-12-16, `Line.checked`): the fixes for what OCR
  misreads are off for a checked line (a » with no « before it in its paragraph is a real one, not a comma read
  wrong; no mirrored parentheses to turn), and a dialogue line starts a paragraph only after a sentence's end or a
  colon, so a turn opened mid-sentence at a line break stays in it.
- **A person's corrections** (2026-12-16, `convert --corrections FILE`, `corrections.py`): a JSON list of `{page,
  bbox, text, was}`, the PDF's page and the line's box as in `work/pages`. Each entry replaces the text of the one
  line whose box it matches (intersection over union of 0.5 or more, the rule a set's checked lines were carried
  over by); empty text leaves the line out. The file is refused whole, every problem named by page and box, when an entry
  matches no line or more than one, when two entries match one line, or when its page isn't among those converted:
  a correction that silently did nothing would leave the error in a published book. `was`, the reading that was
  corrected, is optional: a line read differently now (another engine version) is still corrected, and counted.
  `"heading": true` (optional; not with empty text, which is refused) makes the line a heading (`Line.heading`): a paragraph of its own that starts a section and is never taken
  for a running head; its text may be the engine's own. It is how a story's title in ordinary type becomes a chapter:
  layout doesn't find it, and it joined the paragraph beside it (§4.4).
  `"add": true` (2026-12-16; first ruled out, then needed: a story's title alone on a page where the layout found
  no line, a first story the printing gives no title) puts a new checked line at the entry's box, where the engine
  found none; it takes its place by reading order like any line. It needs text and takes no `was`. Its box may not
  touch a found line's, nor another added line's, at all, and the line it touches is named: the person draws the box
  in the blank it fills, so any overlap means the line is there already, to be corrected, and the half-overlap that
  matches an entry to its line would let a found line be set twice. An entry without `add` still fails where there
  is no line.
  **A correction is final** (0.26.0, 2026-12-20): no half-spaces are made in a corrected line, as no words were
  split in it already. Half-spaces were made in it like any line, and the endings rule joins تر to the word before,
  so a reader's "wet" (its own word, after a name) was joined to the name with no way back; 0.25.1 added a key for
  that (`"spacing": "as-is"`, `Line.as_is`), which made two rules and a key where one does: the person's text is
  the text, spaces too. The key is refused now with what to do, so a file isn't read as meaning something it no
  longer does. A correction typed from the engine's reading (plain spaces) would lose the half-spaces the rules make,
  so each one skipped is listed in `report.json` (`half_spaces_skipped`), and `work/lines.json` (below) gives each
  line's final text, half-spaces in, to copy from. Corrections are applied after the page cache and before anything is made of the
  lines (layout, running heads, notes, paragraphs), so `work/pages` stays the engine's reading and a run with another
  file needs no OCR. A corrected line has no confidence (it is sure: no rule that drops junk read with little
  confidence takes it) and is checked text: `Line.checked`, which is what turns the
  joined-word split, the half-spaces and the OCR punctuation fixes off, line by line, so
  the uncorrected lines beside it are repaired as ever; within a paragraph a checked line's « » and parentheses are
  counted and never changed. The steps every line gets still run (letters' forms, marks closed up, the joins between
  lines such as a می- broken at the line's end, digits).
  **Each line's way into the book** (0.26.0, 2026-12-20, `trail.py`): `work/lines.json` lists every line read or
  added, by page and reading order, with its box, the engine's reading, the text each step that changes words made
  (a correction, the split, the half-spaces: only where it changed), and its final text, read from its paragraph
  once the book is built (so the paragraph-wide repairs, a broken می- joined to the next line and the digits are in
  it), with the paragraph's id (the EPUB's) or why it was left out. Each line carries a record (`Line.trail`, never
  saved with a page) that the steps pass on when they replace a line; build_paragraphs notes the paragraph and the
  place in its segments the line went to. A corrections file's mistakes are found from the EPUB this way, and a
  correction copied from `text` keeps the half-spaces the rules made. Why not the paragraphs alone: they hide which
  step changed a word, and a correction is made by the line, not the paragraph.
  `report.json` has the file's SHA-256, the entries applied, those whose line read differently
  from `was`, the lines dropped, the headings made and the lines added (`corrections`). The regression, the snapshot tests and the readers' comparison never take
  a corrections file: baselines and release records are the engine's own output, and a test holds it.
- **Covers:** a cover is the page's largest image, or, when that covers less than most of the area all its images
  cover (a scan stored in strips), that whole area cut from the page rendered in colour. It is the package's cover
  image (`cover-image`, and `<meta name="cover">` for older systems), with no cover page in the spine: the book opens
  on its title page (2026-12-03: an SVG cover page showed blank in some readers, and they take the cover from
  `cover-image` anyway). `--no-cover` leaves the cover out.

## 5. CLI

Runs in Docker through the `./rtlbook` wrapper, which only shares the repository folder with the container:
`inspect`, `convert`, `append` (a page after a finished EPUB's text, §4.9), `eval` (accuracy against a checked text),
`regress` (the engine against its last output, and readers compared on its books, §4.10), `releases` (their
numbers as one page). Options: docs/USAGE.md.

A thin CLI (2026-12-15): `rtlbook convert`'s sequence (pages and their kinds, the script check, OCR or
saved pages, a person's corrections, `book.py`'s steps, title and author, the EPUB, epubcheck, report.json) is
`conversion.run(Settings, on_event)`, which returns the report; the command only parses and checks its options, shows
the events and prints. `rtlbook regress` is likewise `regress.run(Options, say)`. What an OCR language turns on
(Persian digits, half-spaces, joined words, the EPUB's language) is `conversion.language`. A pure refactor: before and
after, the full regression from fresh folders gave identical pages and text.

## 6. Review page — prototype

A local page for a person to settle what the engine can't: for each uncertain spot, a crop of the scan line, the
candidate readings as buttons, and a box to type the right text; "save" writes the decisions to a JSON file. Used to
check OCR ground truth against scans: far quicker and more reliable than correcting OCR text by eye.

## 7. Repository layout

`rtlbook` (the wrapper), `Makefile` (every task), `tools/release` (versions and releases), `docker/` (the image:
Tesseract, ParisaOCR's model exported by `parisaocr_onnx.py`, epubcheck, fonts, word lists; `Dockerfile.readers` the
other readers compared), `src/rtlbook/` (one module a stage: `doctype`, `pdf`, `preprocess`, `ocr`, `finders`, `readers`,
`pipeline`, `conversion`, `layout`, `text`, `punctuation`, `joined`, `halfspace`, `furniture`, `verse`, `notes`, `headings`,
`frontmatter`, `book`, `epub`, `validate`; `evaluate`, `bench`, `regress`; `corrections`; `bidi/`
Kraken's bidi algorithm), `tests/` (`tests/data/`: public-domain ground truth), `bench/` (the
regression's books, baselines and saved pages, the release records, the readers' records and charts), `docs/`, and the git-ignored `input/` and `output/`.

## 8. Early decisions (2026-09-24 – 10-08)

The first prototype's record in full: `git show c96c07a:docs/DESIGN.md` (§11–13).
- **Docker, local, private:** one image; the container sees only the repository folder; outside services (AI vision)
  opt-in only; no AGPL dependencies (PyMuPDF and `ebooklib` avoided: pypdfium2, our own EPUB writer). No GPU.
- **OCR every page, no text-layer route** (2026-10-02): of 8 novels exported from Word, pdfFactory, iText and others
  (3,231 pages), not one had usable stored text: 3 had garbled glyph maps, 5 stored words in visual (reversed)
  order. Rebuilding it needed rules per PDF tool; OCR misread about 0.5% of letters. Tesseract `fas` at 300 DPI,
  binarized first (a tinted background broke lines), `--psm 4` (the automatic layout dropped lines in larger type);
  400 DPI didn't help. The whole 472-page first book: about 2 minutes on an M2.
- **EPUB 3 the only output** (2026-10-08): KFX (Kindle Previewer, then calibre's KFX Output plugin) was built and read
  on a Kindle, AZW3 rendered Persian with heavy lag; turning an EPUB into a device's format is another tool's job,
  and dropping it made the image about 680 MB smaller. Device lessons remain in git history.
