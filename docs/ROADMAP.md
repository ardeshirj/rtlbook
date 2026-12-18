# rtlbook roadmap

What's next for the engine. [DESIGN.md](DESIGN.md) describes what is built and why; this file holds what isn't
built yet. When an item ships, its design goes into DESIGN.md, its line into [CHANGELOG.md](../CHANGELOG.md), and the
item is removed from here, so the two never overlap. Like DESIGN.md, this is about the engine only.

The sections follow the pattern FarsiEPUB's projects share: Vision · Where it stands · Now · Next · Later · Open
decisions. The order of work across FarsiEPUB's projects is set by [FarsiEPUB](https://farsiepub.org), which builds
its library and its converter on this engine; this file follows it. The roadmap as it was before this layout
(2026-11-19): `git show 53c4483:docs/ROADMAP.md`.

## 1. Vision

Persian books printed as PDFs, born digital or scanned, become EPUB 3 you would read without noticing the
conversion: the right letters, half-spaces and punctuation, the book's own structure, verse as verse. Support grows
one document type at a time, each finished and measured before the next; every change to reading is measured on the
regression's books before it ships.

## 2. Where it stands

Version 0.21.0 (2026-12-16): exported PDFs (phase 1) convert well; a scan's lines are found by Tesseract, those its
layout loses found again (0.20.0), and read by ParisaOCR (the reader and finder slots); footnotes are linked
(0.14.0), couplets set in two columns laid out as verse (0.15.0), story titles kept apart from running heads
(0.21.0). A person's corrections of read lines go in as a file (`convert --corrections`, 0.21.0: a line's text,
a heading, a line added or left out). Every change
to reading is checked by `make regress` and the snapshot tests, each push and release by the full regression on
GitHub, four scans read from their PDFs (DESIGN.md §4.10; a folder a book in `bench/regress/`).

### Phases

Support grows one document type at a time (DESIGN.md §1); each phase is finished, with measured accuracy, before
the next.

| Phase | Scope | Done when |
|---|---|---|
| **1: Exported PDFs, prose** (current) | OCR every page ✅, document type in `inspect` ✅, low-confidence warning ✅, title pages / TOC pages kept out of the text ✅, Latin footers kept out of the text, chapters ✅, title and author ✅, an exported-PDF regression test ✅ | Every exported prose book converts to an EPUB you'd read without noticing errors, with measured accuracy on sample pages |
| **2: Publishable output** | Front matter, the book's own TOC, footnotes ✅, half-spaces (five patterns ✅, compound words); checked in Thorium Reader (Readium) | One complete book you'd happily recommend |
| **3: Scans of modern print, then verse** | Deskew, spreads, low-resolution warnings; couplets laid out as verse (two columns ✅, stacked) | Measured accuracy on scanned pages; verse reads correctly |
| **4: Old letterpress** | A modern reader for scans ✅ (ParisaOCR); a second reading (opt-in AI vision), a review step for disagreements | A 1930s book converts with errors only a review can catch |
| Later | Typewriter, other languages | — |

## 3. Now

Where the engine is weakest, in the order to work on it (2026-12-16; the reader on scans and the lines the layout
lost, first until then, are built). Nothing here is a regression: each has been so since before 0.21.0.
1. **Two-page spreads** (scan preprocessing, below): the only case where a book comes out unusable.
2. **Chapter headings in long books** (below): the text is right, the contents empty.
3. **Line finding's remaining gaps:** half-height copies and pieces of lines, page frames cut into "lines", close
   verse lines merged, a page's only line or a lone numeral lost (below).
4. **Spacing:** compound words' half-spaces (DESIGN.md §4.7: joined words split, five half-space patterns).
5. **Layout:** couplets stacked in prose, notes that run on to the next page, a boxed title's edge taken for the
   footnote rule (below).
6. **Readers' marks in scans** (below).
7. **Unusual fonts** (below).

In hand beside these, on the measuring side: readers compared on the regression's books, and lines and words a
book in each release's record (the slots section below).

Text clean-up, structure, the EPUB builder and validation hold up.

```mermaid
flowchart TD
    A[PDF] --> B[Inspect<br/>type · script]
    B --> P
    subgraph P [Each page]
        direction LR
        C[Render] --> D[Preprocess<br/>1 spreads · deskew] --> F[Find lines<br/>3 line finder<br/>5 verse · footnotes] --> X[Cut lines] --> R[Reader<br/>7 font fallback]
    end
    P --> T
    subgraph T [Text]
        direction LR
        N[Confidence] --> O[Reading order] --> H[Clean-up<br/>4 spacing<br/>6 handwriting]
    end
    T --> K
    subgraph K [Book]
        direction LR
        I[Structure<br/>2 headings · 5 verse] --> J[EPUB 3] --> V[epubcheck]
    end
    classDef planned fill:#fff1c2,stroke:#b8860b,color:#000
    classDef slot fill:#fff1c2,stroke:#b8860b,color:#000,stroke-dasharray: 6 4
    class D,H,I planned
    class F,R slot
```

Yellow: a change planned, numbered as the list above; dashed: a slot, where parts can be swapped. Plain: built and
holding up (DESIGN.md §3).

### Reader and line-finding slots, and measuring readers (since 2026-10-14)
- **Built** (DESIGN.md §4.5, §4.10): a scan's lines are cut and each read by ParisaOCR's model through ONNX Runtime,
  Tesseract still reading exported PDFs; the reader and the line finder are slots (`--reader`, `--finder`), with
  one finder so far, Tesseract's layout analysis. Readers are compared on the regression's own books (`make
  compare-readers`, [bench/README.md](../bench/README.md)): on Buried Alive 1963 (2026-12-17) ParisaOCR has the
  fewest words and word gaps wrong (0.43% letters, 8.8% words), Ketab OCR a few letters fewer but more words. The
  scorecard on 109 checked lines it replaced was retired in 0.22.0; the readers measured and not used: §4.5.
- **Next:** a checked text of 1932 type in the regression (the scorecard's lines were the only measure of it), and
  the comparison run in CI after each release rather than on one machine (to decide).
- **Still open:**
  - *Line finding:* layout analysis sometimes gives a half-height copy of a line, or a piece of one, as a line of
    its own (pages 65, 124, 134 of the 1932 book), cuts an ornamental page frame into "lines" (a 2004 Saadi), and
    merges two close verse lines into one (a 2002 typesetting, two book pages to a PDF page): no reader can read
    those; ParisaOCR gives most of them 0 confidence. **A second finder, measured and not being built
    (2026-12-14):** Ketab OCR's (PaddleOCR's PP-OCRv5 mobile text detector in ONNX, 4.8 MB, Apache-2.0) with
    ParisaOCR reading gives one clean box a printed line (1932 book: 24, 23, 23 lines where Tesseract gives 31, 45,
    38), leaves the Saadi frame out and finds each half-line of the 2002 verse; on pages 30, 54, 76 it lost no line
    (0.36% letters wrong, 4.3% word gaps, one line out of reading order), at 0.4–2 s a page. It would go in the
    finder slot with the column gaps and rules `convert` uses today and its own reading order, then every
    regression book; the default stays Tesseract's until a book's score says otherwise.
  - *Clean-up fixes aimed at Tesseract's habits* (`»` for the Persian comma, `!` read as `ا`): whether they still
    fire, and help, on ParisaOCR's text.
  - *Speed:* 5.6 s a page on one Apple M2 thread; 1.7 s a page at 2 CPUs on GitHub's runner (Buried Alive 1963,
    the full regression).
  - *The confidence map* (100 − 10 × (100 − c)) rests on 22 of 531 training lines below 96: recheck it on 1960s
    type. It sends every line the reader is under 90% sure of to 0 (a handwritten edition averages 2), and the
    thresholds that read it (the low-confidence warning, headings, `--min-line-conf`) were tuned on Tesseract.
- **Later:** another line finder (Kraken's segmenter) with verse and footnotes. Swappable parts, not a plugin
  framework: a few built-in choices per slot, kept only when they win. Training a reader of our own is not planned
  (2026-12-16): readers are taken as published and measured.

## 4. Next

### Two-page spreads are not split (open, 2026-12-16)
- **Problem:** a scan whose PDF pages each hold two book pages side by side (landscape, the gutter in the middle) is
  read as one page. Each book page's lines are under half the spread wide and meet at the middle, so
  `verse.couplet_roles` takes the two pages' lines at one height for a couplet's halves: prose comes out as
  hundreds of poems, and the reading order interleaves the two pages line by line. Seen on a prose scan people
  converted with FarsiEPUB: on most of its pages half the lines or more were made half-lines.
- **Approach:** the spread splitting planned under preprocessing (below; right-hand page first), decided per page
  from the page's shape and a gutter of no ink down its middle.
- **Test on:** `buried-alive-1930-spreads.pdf` (the same shape; split by an experiment's script so far), and
  `divan-of-parvin-2002.pdf`, verse set two book pages to a PDF page, the case a splitter must not break (its couplets
  are also side by side; see Verse layout above).

### Chapter titles the heading rules miss (open, 2026-12-16)
- **Problem:** long books people converted with FarsiEPUB came out with almost no headings. Two kinds of title are
  read well and still missed:
  1. *Keyword, ordinal and a title on one line* ("فصل دوم: …"): `headings.match_heading` takes only a keyword and an
     ordinal, so the words after the colon make it no heading; set a little larger than the text (1.4–1.6 line
     heights), they are under big type's 1.6 too.
  2. *A lone centred numeral* over a chapter's first lines, on a sunk opening page or mid-page after a gap:
     `text.is_debris` drops a line with no letters before any heading test, and `numbered_title` needs words after
     the number.
- **Rules measured** (on the saved readings, no OCR): **R1**, a chapter keyword and ordinal, then a colon or a dash
  and 1–6 words, found all but one of one book's ~20 titles; its only wrong hits were entries on contents pages, so it
  must skip sparse pages, as `_layout_heading` does. **R2**, a line of 1–3 digits only, centred (within 5% of the
  page's width), outside the top and bottom 15% of the page, with 1.5 line heights of space above (or first on the
  page) and below, found about nine in ten of one book's chapter numbers and about six in ten of another's (the rest
  lost by line finding, below), with one wrong hit in eighteen books (a figure's label). Lowering big type to 1.35
  added scattered lines that are no titles: not pursued.
- **Weak evidence:** neither rule fires on the regression's books, but they have almost no chapters of either
  kind, so that shows little about wrong hits elsewhere.
- **Test on:** `metamorphosis-hedayat.pdf` marks its parts II and III with a centred Roman numeral mid-page: R2
  with Roman numerals too. No public-domain book found yet for R1.

### Chapter titles no text rule reaches (open, 2026-12-16)
- **Numerals lost by line finding:** in one scan people converted with FarsiEPUB, Tesseract's layout found no line
  for about a dozen of its lone chapter numbers (a single glyph in a wide gap), so no rule on the text can see them.
  Lost lines are found again from rows of uncovered ink (DESIGN.md §4.4), but not this one; see also "A page whose
  only line the layout lost" above. A watermark at every page's top also hid the sunk opening pages there
  (`furniture.usual_edges` takes it for the top row).
- **Calligraphic title pages:** each chapter on a page of its own, a name in large calligraphy over a pale
  ornament: line finding finds nothing or junk, and the page is sparse, which `_layout_heading` and
  `apply_contents` skip. Only the contents page could name them, matched to these pages by its page numbers.

### A page whose only line the layout lost (open, 2026-12-16)
- **Problem:** lines Tesseract's layout loses are found again from the rows of ink no found line covers (DESIGN.md
  §4.4), but not on a page where it found no line at all. Three Drops of Blood (1962), PDF page 146: a half-title
  page with one word, a story's title, has no line, so the story runs on inside the one before; nine pages of the
  same layout are read. Until it is fixed a person adds the line (`convert --corrections`, `"add": true`).
- **Cause (not yet proven):** the recovery measures a lost row by the page's found lines (their usual height, the
  column they span), and gives up when there are none (`finders._with_missed`).
- **Approach (to investigate):** on such a page, measure by the book's usual line height and the page's ink.
- **Cost:** a change to the OCR: its revision raised, every page read again, the saved pages written again, a full
  regression from the PDFs. Not in 0.21.0.

### Section breaks are lost (open, 2026-12-17)
- **Problem:** the print marks a break between scenes in two ways, and the book shows neither; the next scene starts
  as an ordinary paragraph. Seen in three FarsiEPUB library books rebuilt on 0.21.0.
  1. *A row of evenly spaced dots* across the column (Buried Alive, scan page 17; Stray Dog 1963, scan page 61):
     Tesseract's layout finds no line there, and the recovery of lost rows (DESIGN.md §4.4) takes only a row of ink at
     least half a usual line height high (`finders.missed_rows`, `MISSED_MIN_H`), which dots are not; only a gap of
     two to three line spacings is left, and the gap alone makes no break.
  2. *A small centred ornament*, three flowers (Buried Alive, scan pages 100, 105, 110): found as a short line, read
     as nonsense with confidence 0, and kept: `layout.drop_slivers` drops a line read badly only if it is a sliver
     (under 0.4 of the usual line height high) or a speck (narrower than that height), and the ornament is neither. A
     person deletes it with `convert --corrections`; text put there ("* * *") would come out as an ordinary
     right-aligned line, not a break.
- **Why no check caught it:** a comparison with a proofread text looks at letters only, and Wikisource marks a break
  as * * *, punctuation to it; a dropped row leaves no line to compare.
- **Approach (to investigate):** rules, no training. Within a page (not its top or bottom), a gap between two text
  lines well over the book's usual spacing, whose ink is evenly spaced small dots in a row, or a small cluster near
  the column's centre with no known letters (or very low confidence); an empty gap followed by an indented line is
  weaker evidence. Output a real break, `<hr>`, shown as space with a small centred mark (the user's choice: it
  survives a screen turn, where a blank line alone does not), never text: nothing for search, narration or
  comparisons. The EPUB has no such break yet.
- **Measure:** Wikisource's * * * against breaks found, page by page, on the regression's books and the three
  library books: found, missed, invented. Counts still to make: the proofread texts' page numbers do not all match
  the scans'.

### Word gaps: watched, not yet failed (open, 2026-12-17)
- **Now:** the full regression records word gaps wrong (spaces, half-spaces) per book and charts them; a rise is a
  note, not a failure (DESIGN.md §4.10). Run-together and split words already fail it as words wrong.
- **Decide after a release or two:** if gaps wrong rise only when spacing truly got worse, fail on a rise, with a
  reason to accept one (as `--accept-slower`); if they move with the checked texts' own spelling (half-spaces typed by
  today's rules or leaning toward the reader a text was corrected from), keep watching, or count spaces and
  half-spaces apart and fail on spaces only.
- **Seen:** a 1977 children's book from the FarsiEPUB library (Crows, read by ParisaOCR) gets 9.3% of gaps wrong
  against Wikisource, twice *Buried Alive*'s 4.5%. Nearly every error is right after a letter that doesn't join the
  next: the print sets some word gaps solid and leaves word-wide gaps inside words, so no reader sees them. Only word
  knowledge can put them back (next entry).

### Word gaps decided where the reader is unsure (experiment, not built; 2026-12-17)
- **Problem:** ParisaOCR writes the spaces itself (greedy CTC on the line image); the engine never sees a gap's
  width. On Crows its own lines have 11.4% of word gaps wrong; the joined-word splitter and the half-space rules bring
  that to 9.3%. What remains is mostly at letters that don't join the next, where the print shows no gap.
- **Ruled out, measured on the output (Crows, *Buried Alive*, *Tomorrow*):** word-list rules on the text alone gain
  2-4% of Crows' errors at best, and a rule trusting the book's own counts makes it worse where the misreading is the
  majority (a name split more often than not). Gap widths per book: the reader gives no word boxes, and a gap the
  print doesn't have can't be measured. Grayscale: nothing for a 1-bit scan like Crows (still to try on grayscale
  scans). Training: no reader is trained since 0.22.0.
- **Approach (to try):** at each gap after a non-joining letter, the model's own probability of a space there (from
  the CTC output, not just its best guess); where it is sure, keep its choice; only where it is unsure, a word list
  decides between the whole word and the two (a list with frequencies, its licence checked first).
- **Measure:** gaps wrong (`bench.spacing_long`) and words wrong on Crows (against Wikisource), *Buried Alive* and
  *Tomorrow* (its half-spaces set aside: its checked text has none), in `output/poc/`; a computer-made PDF must not get
  worse.

### Verse layout (phase 3)
- Couplets set in two columns are laid out as couplets since 0.15.0 (DESIGN.md §4.7, §4.9), tried on Saadi's Bustan.
  Still to do, the clearest first:
- **Couplets stacked and stepped in prose** (Golestan: the first half from the right, the second shifted left, on
  lines of their own): kept as verse lines today, not paired. A prototype paired them on the 2004 Kolliyat's Golestan
  and the 1937 scan, but missed a couplet on a framed page.
- **A couplet's number in the margin** (a Masnavi edition, every couplet numbered): read into its right half-line,
  which then spans the gutter, so the couplet is no couplet and the poem breaks there. Once a page's columns are
  known, cut lines at the column's edge.
- **Two book pages on one PDF page** (Divan of Parvin 2002): four columns, read row by row across both pages. Needs
  spreads split first (phase 3, preprocessing).
- **Chapter titles on a page of their own** (Bustan's باب): stand alone as lines, not headings; Tesseract also finds
  one title line twice there.
- A wide word gap inside one verse line is sometimes split as a column gap; the pieces are no couplet (too uneven),
  but stay two lines.

### Ragged lines end paragraphs (open, 2026-11-14)
- **Problem:** paragraphs are rebuilt partly from whether a line reaches the left margin. In a typed PDF whose
  lines are not justified (ragged), many lines stop short mid-sentence, and each one ends a paragraph. Seen on a
  short exported story (11 pages, typed from a weblog edition): 10 of its 25 paragraphs end mid-sentence, all in
  the middle of a page, none at a page break. A reader sees a sentence cut in two by a paragraph gap.
- **Approach (to investigate):** decide per book whether the text is justified (the share of full-width lines
  among lines that don't end a sentence). In a ragged book, a short line ends a paragraph only with sentence-final
  punctuation, a dialogue marker, a vertical gap or an indent on the next line, never by its length alone.
- **Measure:** paragraphs ending without sentence punctuation, on this story and on the justified books in the
  regression (which must not change).
- **Also seen there: missing commas.** The PDF's own text has 182 Persian commas; the EPUB has 85. Whether OCR
  misses them or a later step drops them is to find out. (Its Latin commas, OCR reading `،` as `,`, are fixed:
  DESIGN.md.)

### A boxed title's edge taken for the footnote rule (open, 2026-12-16)
- **Problem:** `notes.foot` takes the lowest printed rule in a page's lower three quarters as the rule over its
  notes. Where a short piece's title is set in a box, that rule is the box's bottom edge; a numbered list in the
  text below then matches `NOTE_START`, two signs agree, and the piece's whole text moves into the notes. Seen on a
  scan people converted with FarsiEPUB (short pieces and cartoons, no footnotes at all): its "notes" were these
  texts and the OCR of full-page cartoons.
- **Approach (to investigate):** a rule with another rule above it at the same width, a few lines up, is a box
  and no footnote rule; a footnote rule is short and over smaller type.
- **Test on:** no public-domain book with boxed titles found yet.

### Readers' marks in scans (open)
- **Problem:** scans of library copies carry earlier readers' handwriting: notes in the margins and between
  lines, underlining, arrows. OCR reads it as Persian-looking nonsense words inside the lines of text, and a note
  written over printed words damages them too. Seen on a 1963 poetry printing (a page of glosses) and in a 1925
  Masnavi scan (pencil notes). Nothing in the pipeline catches it today.
- **Goal:** no handwriting reaches the book as text. Where printed words are lost under it, the book shows a
  visible gap marker instead of a guess or nonsense, the way printed editions mark an unreadable word.
- **Approach (to investigate):**
  1. *Drop margin notes:* printed lines share column edges across the book; words beyond those edges with low
     confidence are notes, not text.
  2. *Mark damaged words:* a word with very low confidence inside an otherwise good line becomes a marker in the
     EPUB (for example `[ناخوانا]`, "illegible"), styled so readers see something is missing. The threshold is
     measured on checked pages so real words aren't replaced.
  3. *Report the pages:* list pages that look marked up in `report.json`, so a person can check them.
  4. *Recover from the print, never from the handwriting:* a note is a reader's gloss or "correction", not the
     printed text. A lost word is filled in only from another source of the same text: a clean scan of another
     copy of the same printing (which rtlbook could OCR and use for just the damaged spots), or else a later
     edition, recorded as such. Until then the gap marker stays.
- **Measure:** on checked pages from both books, nonsense words that reach the text and real words wrongly
  dropped or marked.

### Checked text of old type (1930s–60s)
- **Goal:** text of old print that a person has checked, to measure the engine with. A scan and its line images never go into git; a checked text of a public-domain book can (CLAUDE.md).
- **Where it stands (2026-12-17):** a book is converted, its lines compared with a proofread text of the same
  printing where one exists, and a person settles only the lines that differ, written as a corrections file
  (`convert --corrections`, DESIGN.md §4.11). Buried Alive 1963's checked text, in the regression, came from the
  line-by-line route this replaced (dropped in 0.22.0, §4.11).
- **Next:** a corrected book's text as its checked text in the regression (`bench/regress/<book>/reference.txt`,
  with what it was checked against), so more than one book is scored; a checked text made from one reader's output
  can lean toward that reader in spacing, to say beside its scores.

### Planned, by stage
- **Input:** a folder of page images instead of a PDF, for scans: old books are often only available as page
  images (dropped 2026-10-06, DESIGN.md §4.2).
- **Preprocessing (scans):** deskew, two-page spread splitting (right-hand page first), denoise, adaptive
  binarization, low-resolution warnings.
- **Layout:** a note that runs on to the next page's notes (today kept apart, without a number); note marks OCR
  doesn't read (a fifth of Golestan's): cut the small raised numbers out of the page image before reading; page
  furniture in Latin script, multi-column prose.
- **OCR engines (phase 4):** choose the engine per book from a reviewed sample page; where two engines disagree, a person decides on the review page. An AI vision
  engine would send page images to an outside service: opt-in only, never the default.
- **Document model:** block types (verse, table), printed page labels.
- **Text clean-up:** half-spaces in compound words, and spaces read as half-spaces (`داشته‌بود` for `داشته بود`);
  in some bold
  fonts `!` without a following space OCRs as `ا` and merges words, fixable with corpus word statistics.
- **AI correction (opt-in):** correct low-confidence lines with a vision model, compared back to the OCR output;
  large edits are flagged, not accepted. Off by default.
- **Review page:** reviewing disagreements between two OCR engines; proofreading a whole book.
- **Readers:** check the EPUBs in Thorium Reader (Readium) and fix what renders wrong there: page direction, the
  embedded font, the page list, the TOC.

## 5. Later
- Typewritten books (none found yet).
- Arabic, Urdu and Hebrew, as configuration where possible. Each adds public-domain books to the regression check
  (their saved pages in `bench/regress/<book>/pages/`, about 0.5 MB of text a book). Move those to other storage (its
  own repository, Git LFS, or a release asset CI downloads) once the repository passes ~100 MB or the check needs page
  images; until then plain git keeps a refresh's diff readable line by line.
  - **Arabic, first trial (2026-12-11):** Gibran's دمعة وابتسامة (New York 1914, ~170 dpi Naskh), 20 pages
    (1,927 words) against Arabic Wikisource's proofread text, with no code changes. Letters / words wrong: Tesseract
    `ara` 12.9% / 43%, Tesseract `fas` 20.2% / 57%, ParisaOCR (trained on Persian) 7.3% / 27%, about what the
    1932 Persian scan gets (`tests/data/three-drops/`). Counting what Arabic keeps apart and `rtlbook eval`
    forgives (ة/ه, hamza seats, ى/ي), ParisaOCR goes to 10.0% / 38%. So reading is not the gap; the text is:
    rtlbook's Persian clean-up turns ي/ك/ى and the digits Persian. Next: a language profile (letter range,
    normalization, digits, chapter words, the contents page's title, font, which Persian-only steps run), Persian's
    output unchanged under `make regress`; a second Arabic book in another typeface. Urdu's Nastaliq and Hebrew's own script are
    bigger steps.
- Side outputs: searchable PDF, Markdown/HTML/DOCX, hOCR/ALTO; fixed-layout EPUB as a fallback where reflow fails.
- Narrated EPUBs (EPUB 3 media overlays): audio synced to the text, sentence by sentence, so the book reads aloud
  with the text highlighted even where the device has no Farsi voice (Thorium plays them). The audio comes from a
  Farsi TTS voice (Azure's neural voices) or aligned from a recording. Farsi doesn't write short vowels or the
  ezafe, so a voice misreads some words; verse needs vowel marks or a pronunciation list. Try first: DAISY
  Pipeline 2's EPUB 3 enhancer (TTS), Storyteller (aligns a recording with Whisper).

## 6. Open decisions

### Unusual fonts: a fallback, or none
Decorative fonts defeat Tesseract. `convert` warns (mean confidence below 70) but has no fallback. Findings on one
book (a handwriting-style font, confidence 55): no Tesseract setting helped (resolution, binarization,
`ara`/`fas+ara`, `--psm 6`: word recall 37–45%); the PDF's own stored text, rebuilt from character positions, had
**every letter right** but stray spaces inside about 1 word in 5. Options: an opt-in text-layer fallback (perfect
letters, spacing glitches, brings back per-PDF rules), or opt-in AI vision. Deferred to keep the pipeline simple.

