# RTL PDF → E-book Converter: Design

**Status:** early (rtlbook 0.5). Exported Persian PDFs convert end to end to EPUB 3; scans convert with more
errors and aren't supported yet. · **Updated:** 2026-10-08

> Each section says what is **built** and what was **dropped**; what's planned is in [ROADMAP.md](ROADMAP.md).
> The dated decisions and measurements behind it are in §11 (first prototype, 2026-09-24), §12 (2026-10-01 – 10-02) and §13
> (2026-10-08).

## 1. Goal

Take a PDF of a book written in a right-to-left (RTL) language and produce a clean, reflowable EPUB 3 that reads
correctly in reading systems built on Readium, such as Thorium Reader. Persian first; Arabic, Urdu and Hebrew later, as configuration where possible.

Support grows **one document type at a time**. Each type is finished, with measured accuracy, before the next:

| Type | What it is | Status |
|---|---|---|
| **Exported PDF** | Made by a word processor or layout tool: the PDF draws the text | **Supported** (phase 1) |
| **Scan of modern print** | Page images of a 1970s+ book | Converts; to be measured and supported (phase 3) |
| **Scan of old letterpress** | Page images of a 1900–1960s book | Converts with many errors; needs another engine (phase 4) |
| **Typewritten** | Uneven ink, broken letters | Later |
| Handwriting, lithographs (چاپ سنگی) | Calligraphy, not type | Out of scope |

The phases are in [ROADMAP.md](ROADMAP.md).

Content types follow the same idea: prose first, then verse (couplets), mixed prose and verse, heavy footnotes.

**Why OCR even for exported PDFs:** their stored text looks right on screen but rarely copies out right in
Persian: wrong character codes, words in reversed (visual) order, missing spaces, each PDF tool scrambling
differently. rtlbook therefore OCRs every page (§4.1, §12).

### Non-goals (for now)
- Keeping the exact visual layout (that's what the PDF is for). The output is reflowable text.
- Handwriting recognition.
- Complex tables, math, and multi-column magazine layouts.
- Formats other than EPUB, and converting the EPUB for a device (Kindle, Kobo): other tools do that (§13).

---

## 2. Output formats

| Format | Status | Notes |
|---|---|---|
| **EPUB 3** | **Built** | `page-progression-direction="rtl"`, `dir`/`lang` on every document, embedded Parastoo font, cover, chapter TOC and print page list. Made for Readium-based reading systems (Thorium). The only output. |
| KFX (Kindle) | Dropped | Built 2026-09-24 – 10-08 (Kindle Previewer + calibre's KFX Output plugin); device formats are out of scope (§13). |
| AZW3 | Dropped | Tested on a Kindle: renders Persian with heavy lag (§11). |

---

## 3. Pipeline

```mermaid
flowchart TD
    A[PDF] --> B[Inspect<br/>type · script]
    B --> P
    subgraph P [Each page · parallel · cached]
        direction LR
        C[Render<br/>300 DPI] --> D[Preprocess<br/>binarize] --> E1[Find lines<br/>Tesseract] --> E2[Read lines<br/>reader slot]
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

Tesseract finds the lines. In a scan it finds them by layout analysis alone, and each line is then cut from the page
and read alone by a line reader, the reader slot (`readers.py`; ParisaOCR's model by default); in an exported PDF
finding and reading stay one Tesseract call (§4.5). The
scorecard (§4.10) scores the readers on checked lines.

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
usable as is; rebuilding it needed rules per PDF tool, while OCR misread about 0.5% of letters (§12).

### 4.2 Rendering — built
- Pages render at **300 DPI** with `pypdfium2` (permissive license). 400 DPI was slower with no gain (§11).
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
  164; three prose scans and two typed books, about 3,000 lines: no split before or after. The footnote scorecard is
  unchanged but for one more mark after its word (26 of 30), whole pages and the exported PDF the same.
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
  ground-truth books unchanged, except a site banner removed once more in two of them.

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
  (DejaVu Sans): heh and a combining hamza are in every Arabic font. It is also the training rules' form
  (TRAINING-DATA.md, rule 3); a readers' comparison uses it too.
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
  of the next. The training rules type it the same way (TRAINING-DATA.md, rule 3, version 3).
- **Joined words** (Farsi scans, `joined.py`; `--no-split-joined` turns it off): in old type the gap after a letter
  that never joins the next (ا د ذ ر ز ژ و) can be a hair wide, and Tesseract reads two words as one. A word no word
  list knows is split, only after such a letter, into the fewest known pieces: three letters or more from the
  everyday list or the book's own words seen three times or more, or one of a few short words (و از در با را…); an
  ending (ها، ترین، شان…) never stands alone, and a word in the large list is never split. The lists are built into
  the image: Tesseract's own Farsi word list (13,892 words, unpacked from `fas.traineddata`) and Lilak's (85,838
  words, Apache-2.0, a pinned commit). On the 1932 book's whole test pages, word gaps wrong 11.5% → 9.5%, letters
  untouched (24 splits: 15 right, none wrong, the rest inside words already misread); 815 words split in the book, in
  0.1 s. Exported
  PDFs are left alone: there a missing space after such a letter barely shows, while a wrong split visibly breaks a
  word. On the exported story, whose typist often left those spaces out, about 27 of 37 splits were right by the
  spacing rule, and about 10 broke words the lists lack (colloquial forms, a compound, a name).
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
Every paragraph and heading has an id (2026-10-21), its first line's: for a book from checked lines (`--lines`) the
set's line id (`p057-17`; a title an edition supplies, `p057-17-title`), else its page and its line on that page
(`p057-03`). The same lines give the same ids on every rebuild, so a link, a reported mistake or a narration's
timings can point at a paragraph and still find it after the text is corrected.
Footnotes (2026-12-03): a note's mark in the text is `<a epub:type="noteref" role="doc-noteref">`, its number raised,
linking to the note, an `<aside epub:type="footnote" role="doc-footnote">` among its chapter's notes at the chapter's
end, which links back (`doc-backlink`); reading systems built on Readium show the note on the mark. A note whose mark
wasn't found stays with the chapter its page starts in, without a link. Golestan (1937): 1,078 notes, 864 linked
both ways; epubcheck valid. A book from checked lines (`--lines`) gets them the same way.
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
The scorecard measures footnotes (`bench.score_notes`) on five Golestan pages whose notes and marks were marked by
hand (`tests/data/golestan`, chosen for their differences): 28 of 29 notes found, none that aren't; 25 of 30 marks
after the right word, none after another or that aren't (2026-12-03, ParisaOCR).

### 4.10 Validation — built
- **epubcheck** on every build; any error fails `convert`.
- **Accuracy:** `rtlbook eval` against checked text, and `tests/test_ground_truth.py`, which fails if accuracy on
  the public-domain pages in `tests/data/` drops below the baseline.
- **Scorecard:** `rtlbook bench` (`make bench SET=<a training set's folder>`) scores a line reader (`readers.py`)
  on a set's checked test lines read one by one, whole pages through `convert`'s OCR and joined-word splitting (the
  set's test pages whose every line is decided: older page texts don't follow its spacing rules), and
  an exported PDF, with spacing (word gaps) counted apart from letters and the speed and memory; each run is added to `bench/results.jsonl` and
  compared with the last. Lines and pages compare only between runs on the same checked data. `bench/README.md` shows
  the readers side by side, with bar charts it draws itself as SVG (`bench/charts/`: Mermaid's bars start before
  their axis's zero). Tesseract and ParisaOCR are in rtlbook's image; the other readers run in their own
  (`make readers`).
- **Regression check** (2026-12-11): `rtlbook regress` (`make regress`) converts a fixed set of books, each in its own
  work folder under `output/regress/` (OCR cached there, so a change after OCR reruns in under a minute), and
  compares each with its baseline: `report.json`'s counts (paragraphs, headings, poems, couplets, notes, slivers…) and
  each paragraph's fingerprint, a hash of its text, matched in order so a change shows where it is. Footnotes count
  too (2026-12-12): each note's text has a fingerprint after the paragraphs', and a note's mark is kept in its
  paragraph's text (`[^N]` in `paragraphs.txt`; `notes.txt` lists the notes), so a mark moved to another word or a
  note's text changed is a change; the accuracy score leaves the marks out. The scorecard
  measures accuracy on a few checked pages; this shows what a change does to whole books of every kind, so a feature
  for one (couplets) is seen to leave the others as they were, or its differences are looked at and accepted:
  `output/regress/report.html` shows each changed paragraph, the baseline's and the new side by side (the baseline's
  text is kept in `output/regress/baseline/`, never in git), and the command fails while anything differs.
  `make regress SAVE=1` makes the run the new baseline. Books: public-domain ones in `bench/regress-books.json`, their
  baselines in `bench/regress/` (committed, fingerprints and counts only); modern ones in
  `input/regress-books.json`, their baselines local. A book whose PDF isn't here is skipped. A book a person has
  checked names its checked text as `reference` (a FarsiEPUB library book at level `checked`, its EPUB fetched once
  from farsiepub.org into `output/regress/references/`): its output is also scored, letters and words wrong (`eval`'s
  measure), only the numbers kept in the baseline, and the check fails if either gets worse; it's scored only when
  its paragraphs changed (about two minutes a book). The first, *Buried Alive* 1963 pp. 9–126 (1,399 lines checked
  by a person): 0.44% of letters and 8.8% of words wrong (mostly spacing and the edition's own titles), the same in
  0.14.1 and 0.16.0, whose paragraphs are identical.
  **In CI, without PDFs:** the public-domain books' pages, as read from their PDFs, are kept in
  `bench/regress/pages/` (377 pages of five books, 2.5 MB of JSON, one text line to a line so a refresh's diff reads
  line by line; public domain only, checked before every commit, CLAUDE.md), with each PDF's page count, page kinds
  and digest (`source.json`). `convert` takes such a folder in place of the PDF and runs everything after the OCR; it
  refuses pages read with other OCR settings than the engine's. They are the **snapshot tests** (2026-12-14,
  `tests/test_snapshots.py`, in `make test` and CI's test step, about 25 s; until then a step of CI of its own): each
  book converted from its saved pages into a temporary folder must give its baseline, so nothing unaccepted is
  pushed. A change to the OCR itself is seen only by `make regress` from the
  PDFs here; `make regress-pages` then saves the pages again, in the same commit as the new baselines (stale pages
  no longer match them, so CI fails until it's done). Kept here, not in a repository of their own (tried for a day,
  2026-12-11): text, small, and like `tests/data/`'s pages, and an engine change, its pages and its baselines are
  then one commit; in one folder, so moving it out later is one path to purge. A run from the saved pages, no PDFs
  anywhere, gave exactly the baselines made from the PDFs (2026-12-11). Its first run, against
  0.14.1's output, found the couplet work's differences on all seven books (two typed and exported books unchanged,
  a junk rule that had joined two paragraphs, a list of works read as a couplet), which led to 0.16.0's fixes.
- **The full regression, before each release** (2026-12-14): the OCR itself, which the snapshot tests can't see,
  read where a server would read it. `regress --bench FILE` reads each book from its PDF (`--fetch`: from the public
  address in `bench/regress-books.json`, checked by its SHA-256; *Buried Alive* 1963 from Wikimedia Commons, 17.6 MB)
  and writes `ocr-bench.json`: letters and words wrong against its checked text, seconds a page, peak memory (its
  largest process), mean confidence, pages below 80, the CPU's model and count. It fails only when more letters or
  words are wrong than in the last release (its Release's `ocr-bench.json`, `--previous`), else than the book's
  baseline; a page 30% slower, or 30% more memory, only warns (shared runners vary by 10–20%). Changed text whose
  score holds doesn't fail it: the snapshot tests and `make regress` are for that. It runs on GitHub
  (`.github/workflows/regression.yml`, started by hand with the commit to read: the released image's build, `docker
  --cpus 2`, ParisaOCR as the scan reader). `make tag` (a step of `make release`) starts it for the commit it tags (or takes a run that passed
  for it already), waits, prints the numbers and tags only if it passed, the numbers in the tag's message; the tag's
  CI checks that such a run passed (else no release) and attaches its `ocr-bench.json` to the Release, without
  reading again.

---

### 4.11 Building from a checked set — built
- **`convert --lines SET`** (`fromset.py`) builds a book from a checked set of lines (docs/TRAINING-DATA.md) instead
  of OCR: each line keeps its box on the page and takes the set's text: a checked line's `.gt.txt`, else the text two
  independent readings agreed on (`.agreed.txt`), else an unsure line's best guess; skipped lines are left out, and a
  line nobody decided keeps its OCR. A frozen version's manifest, beside `lines.json` as `manifest.json`, has the last
  word on each status (it holds what freezing decided, such as a line skipped by agreement). Everything after reading
  runs as for OCR (reading order, page numbers and running titles, paragraphs, chapters, half-spaces), except the
  joined-word split: checked text keeps the book's gaps. `report.json` counts the lines by source
  (`lines_from_set`), and the engine block names the set. A 153-page book (1932 letterpress) builds in about 4 s.
- **An edition** (`--edition FILE`, JSON, with `--lines`) says what the lines can't: which lines start chapters
  (`chapters`: line ids; a title set in body type isn't found by layout, and a contents page's numbers are cut off as
  page numbers before it's read), which lines to leave out (`drop`: ids or patterns, such as the printed title and
  contents pages), the title and author, and editorial changes to the text (`replace`: regex patterns and what each
  becomes, applied to each line, such as an old typesetting of dialogue shown the way books set it today; 2026-10-19).
  A line marked as a chapter start becomes a heading as it is; a chapter can also bring its title (`title`), a heading
  just before its line, where the printed title isn't a usable line (cut in two, or never cut). `"quotes": "paired"`
  keeps only quotes that open and close in one paragraph, for old typesetting that repeats « at the start of every
  line of a long quotation. The set keeps the text as printed: an edition only changes the book.
- **Checked text is trusted** (2026-10-19): with `--lines`, the fixes for what OCR misreads are off (a » with no «
  before it in its paragraph is a real one, not a comma read wrong; no mirrored parentheses to turn), and a dialogue
  line starts a paragraph only after a sentence's end or a colon, so a turn opened mid-sentence at a line break stays
  in it. Unsure lines' text goes into the book (their print, where a crop held two lines or cut one).
- **Covers:** a cover is the page's largest image, or, when that covers less than most of the area all its images
  cover (a scan stored in strips), that whole area cut from the page rendered in colour. It is the package's cover
  image (`cover-image`, and `<meta name="cover">` for older systems), with no cover page in the spine: the book opens
  on its title page (2026-12-03: an SVG cover page showed blank in some readers, and they take the cover from
  `cover-image` anyway). `--no-cover` leaves the cover out.

## 5. CLI

Runs in Docker through the `./rtlbook` wrapper, which only shares the repository folder with the container.

```bash
./rtlbook inspect input/book.pdf                       # exported PDF or scan? right script?
./rtlbook convert input/book.pdf --title "…" --author "…"   # → output/book.epub
./rtlbook eval output/book.rtlbook ref.txt --pages 24  # accuracy against a checked text
./rtlbook regress                                      # the engine against its last output on a set of books
./rtlbook lines input/book.pdf --pages 12-40 --split train --out lines/book --common words.txt  # training lines (docs/TRAINING-DATA.md)
```

Main `convert` options: `--pages`, `-j/--jobs`, `--drop-lines REGEX`, `--min-line-conf`, `--crop`, `--digits`,
`--cover`, `--psm`, `--dpi`, `-o`, `--work`. Full list in the README.

*Dropped from the original plan:* `bench` (replaced by `eval`), and separate `ocr`/`review`/`build` steps (not
needed while each book is one `convert` with a page cache).

---

## 6. Review page — prototype

A local page for a person to settle what the engine can't: for each uncertain spot, a crop of the scan line, the
candidate readings as buttons, and a box to type the right text. A "save" button writes the decisions to a JSON
file, which a script applies to the text. A prototype was used to check OCR ground truth against scans: far quicker and more reliable than correcting OCR
text by eye.

---

## 7. Repository layout

```
rtlbook/
├─ rtlbook                   # wrapper: runs the CLI in Docker
├─ docker/Dockerfile         # Tesseract, ParisaOCR's model (made by parisaocr_onnx.py), epubcheck, fonts, word lists
├─ src/rtlbook/
│  ├─ cli.py                 # Typer commands: init, inspect, convert, eval
│  ├─ doctype.py             # exported PDF or scan
│  ├─ script.py              # script check: Tesseract OSD on a few random pages
│  ├─ pdf.py                 # PDFs: rendering, page info, cover image
│  ├─ preprocess.py          # binarize, crop
│  ├─ ocr.py                 # Tesseract, line boxes, column-gap splitting
│  ├─ readers.py             # line readers: ParisaOCR, Tesseract, and the scorecard's others
│  ├─ bidi/                  # the Unicode bidi algorithm (Kraken's), for ParisaOCR's output
│  ├─ pipeline.py            # parallel OCR with a per-page cache; sections
│  ├─ layout.py              # reading order (rows, right to left)
│  ├─ book.py                # the steps after OCR, shared by convert and the scorecard
│  ├─ chars.py               # characters and classes several modules use (half-space, digits, letters)
│  ├─ text.py                # normalization, OCR fixes, paragraphs, the contents page
│  ├─ punctuation.py         # commas read wrong, marks, quotes, parentheses
│  ├─ furniture.py           # running headers, footers and section heads
│  ├─ verse.py               # verse lines set apart, couplets
│  ├─ headings.py            # chapter headings
│  ├─ model.py               # Page, Line, Paragraph, Section
│  ├─ epub.py                # EPUB 3 writer
│  ├─ evaluate.py            # accuracy against a checked text
│  └─ validate.py            # epubcheck
├─ tests/                    # unit tests; tests/data/ = public-domain ground truth
├─ docs/                     # DESIGN.md (this file), ROADMAP.md (phases, planned work), LESSONS.md (troubleshooting)
├─ input/                    # PDFs to convert (git-ignored)
└─ output/                   # EPUBs, per-book OCR caches, experiment notes (git-ignored)
```

---

## 8. Phases

Moved to [ROADMAP.md](ROADMAP.md).

---

## 9. Risks and decisions

- **Licenses:** no AGPL dependencies (PyMuPDF and `ebooklib` avoided).
- **Privacy and copyright:** books may be copyrighted or private. Everything runs locally; the container only sees
  the repository folder. Outside services (AI vision) only ever opt-in. Book text is never committed, except
  public-domain test pages.
- **AI vision** can produce fluent but wrong text. Use it with an independent engine and review disagreements.

### Questions answered
1. Languages: **Persian first.**
2. E-readers: **EPUB 3 for Readium-based reading systems (Thorium)**; device formats out of scope (§13; KFX
   for Kindle until 2026-10-08).
3. **A local tool.**
4. Cloud OCR / AI: **opt-in only**; not used yet.
5. GPU: **none** (Apple Silicon CPU). Tesseract runs on CPU.
6. Typewriter books: **none found yet.**

---

## 10. Key tools and references
- OCR: Tesseract 5 + `tessdata_best` (`fas`, `ara`; `osd` for the script check)
- PDF and images: pypdfium2, Pillow
- E-book: EPUB 3.3 (W3C), epubcheck; reading systems: Readium, Thorium Reader
- Font: Parastoo (OFL); Vazirmatn until 2026-10-05

---

## 11. Decisions and POC results (2026-09-24)

**Decisions**
- **Runtime: Docker.** One image (`docker/Dockerfile`) with Tesseract 5 and `tessdata_best` (fas, ara, and osd for the script check), epubcheck 5.1, Java, the Parastoo font, and Python deps via uv. The `./rtlbook` wrapper runs the CLI with the current directory mounted.
- **First language: Persian.**
- **Kindle output: KFX, built locally** (dropped 2026-10-08, §13). Tested on the device: AZW3 (Calibre) renders Persian with heavy lag and multiple refreshes. KFX is much faster and has Persian reflow and real page numbers. The pipeline: EPUB (container) → **Kindle Previewer 4 on the Mac** (EPUB→KPF, macOS/Windows only) → calibre **KFX Output** plugin in the container (KPF→KFX). Run it with `./rtlbook kfx book.epub`. Nothing is uploaded to Amazon.
- **Digits:** Persian ۰–۹ by default for Persian books (`--digits`).
- **PDF library: pypdfium2.** **EPUB writer: our own** (§4.9). No AGPL dependencies.

**POC book:** *Parichehr* (پریچهر), 472 pages, exported from Word 2007.
- The text layer is **completely garbled** (a broken glyph→Unicode map). `inspect` detected this on every page (function-word score 0.009) and sent the pages to OCR. This confirmed §4.1: a born-digital PDF can't be trusted as-is. (That text-layer check was later removed: every page is OCR'd, §12.)
- **OCR:** Tesseract `fas` at 300 DPI, **binarized first**, which was essential because the tinted page background broke some lines. The full book took **~2 minutes** on an M2 (8 workers), with 86.8% mean confidence. 400 DPI didn't help.
- **Font-specific OCR quirks:** the Persian comma is read as `»`/`ء`, and closing parentheses come out mirrored. Both are fixed in post-processing, gated on book-level detection so books that OCR correctly aren't changed.
- **Paragraph rebuilding:** uses dialogue markers (`Name- …`), sentence-final punctuation, full-width lines (the RTL line end reaches the left margin), and large vertical gaps. Paragraphs join across page breaks.
- **Output:** a valid EPUB 3.3 (epubcheck: 0 errors, 0 warnings) with RTL page progression, the embedded font, a cover, and a print page list.

**Batch of 8 novels (3,231 pages).** All 8 converted to valid EPUB and KFX, about 13 minutes of OCR in total.
- **Not one had a usable text layer.** 3 had garbled glyph mappings. 5 stored words in **reversed (visual) order**: sentence punctuation started 28–52% of lines and ended ≤4%. One also split words at glyph boundaries. The per-page function-word score missed reversed order, so the checks were extended to the **book level** (punctuation position, share of one-letter words), before the text-layer route was dropped altogether (§12).
- Mean OCR confidence was 81.6–86.8 per book. The output passes the order checks (≤0.4% of paragraphs start with sentence punctuation).
- Added **fuzzy chapter headings** (edit distance on `فصل` + ordinals), and **running header/watermark removal** (lines repeated in the top/bottom 15% of ≥20% of pages, removed from 484–558 pages in 3 books).
- Remaining quirk: a bold font where `!` without a following space OCRs as `ا` (Shirin). Fixable with corpus word statistics.

**Next steps** (open ones have moved to [ROADMAP.md](ROADMAP.md))
1. ✅ Kindle tested on the device: KFX is good (AZW3 too slow).
2. ✅ Running header/footer removal and OCR-tolerant chapter headings.
3. ✅ Ground truth and accuracy measurement: `rtlbook eval` and `tests/data/` (§12).
4. ✅ Scanned books: collected and measured in experiments (§12).
5. ✅ **Title and author** from the title page; title, credits and contents pages kept out of the text (§4.8).
6. ✗ Repairing broken text layers: tried, and dropped in favour of OCR for every page (§12).

Practical lessons and troubleshooting: [LESSONS.md](LESSONS.md).

---

## 12. Decisions and results (2026-10-01 – 10-02)

**Measuring accuracy.** `rtlbook eval` compares OCR output with a correct text of the same pages: character and
word error rates (Persian spelling conventions such as ي/ی, digits, half-spaces and vowel marks count as equal),
plus line-based scores that separate misread letters from reading-order problems. `tests/data/` holds two
hand-checked, public-domain pages (Hedayat, *Three Drops of Blood*, 1932) and a test that fails if accuracy drops.

**OCR every page; no text-layer route.** Three more exported PDFs were tested. Their stored text had the right
letters but words in visual (reversed) order and missing spaces, scrambled differently by each PDF tool.
Rebuilding the text from character positions worked for some tools but needed rules per tool. OCR scored
**0.8% of letters wrong** on an exported story (measured against its own rebuilt text; ~0.5% real misreads,
the rest spacing) in 5.5 s, so the text-layer route (`classify.py`, `--force-ocr`) was removed. One exception
remains open: a decorative font OCRs badly (confidence ~55%) although its stored letters are right.

**OCR settings.** Tesseract `--psm 4` (one column of lines of any size) instead of `--psm 3`: the automatic layout
dropped lines in larger type. In that mode two-column verse comes back as one line, so lines are split where
wide word gaps line up across the page, and side-by-side lines are read row by row, right to left. A `»` with
no open `«` in its paragraph is read as a Persian comma.

**Support grows by document type.** Phase 1 is exported PDFs (prose). Scans come later. Experiments on scans,
for later phases: on 1932 letterpress, Kraken with OpenITI's Persian model misread 1.9% of letters against
6–8% for Tesseract, but did worse on 1960s type; an AI vision model read a hard two-column verse page best
and also handled its layout.

**Removed:** AZW3 output (KFX replaced it), the Ganjoor download command (only needed for verse, later).

---

## 13. Decisions (2026-10-08)

**EPUB 3 is the only output.** rtlbook's job is a correct EPUB; the reading systems it targets are those built on
Readium, such as Thorium Reader. Turning that EPUB into a device's own format is a separate problem with its own
tools, and out of scope. Removed: the `kfx` command (`kindle.py`), the wrapper's Kindle Previewer step, calibre and
the KFX Output plugin (the image is now what the `core` target was, about 680 MB smaller), and the Kindle-only
`primary-writing-mode` hint in the OPF. KFX had been built and read on a Kindle (§11); the Kindle lessons left
LESSONS.md and remain in git history.
