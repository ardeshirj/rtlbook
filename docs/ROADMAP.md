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
scorecard before it ships.

## 2. Where it stands

Version 0.17.1 (2026-12-14): exported PDFs (phase 1) convert well; a scan's lines are found by Tesseract and read by
ParisaOCR (the reader slot); footnotes are linked (0.14.0), couplets set in two columns laid out as verse (0.15.0);
books can also be built from checked lines (`convert --lines`). Every change to reading is checked by `make regress`
and the snapshot tests, each release by the full regression on GitHub (DESIGN.md §4.10).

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

Where the engine is weakest, in the order to work on it (2026-12-14; the reader on scans, first until 2026-10-16, is
built):
1. **Line finding on scans** (next item): half-height copies and pieces of lines, page frames cut into "lines",
   close verse lines merged.
2. **Spacing:** compound words' half-spaces (DESIGN.md §4.7: joined words split, five half-space patterns).
3. **Scan preprocessing:** deskew, spreads, uneven backgrounds, low resolution (below).
4. **Layout:** couplets stacked in prose, notes that run on to the next page (below).
5. **Readers' marks in scans** (below).
6. **Unusual fonts** (below).

Text clean-up, structure, the EPUB builder and validation hold up.

```mermaid
flowchart TD
    A[PDF] --> B[Inspect<br/>type · script]
    B --> P
    subgraph P [Each page]
        direction LR
        C[Render] --> D[Preprocess<br/>3 deskew · spreads] --> F[Find lines<br/>1 line finder<br/>4 verse · footnotes] --> X[Cut lines] --> R[Reader<br/>6 font fallback]
    end
    P --> T
    subgraph T [Text]
        direction LR
        N[Confidence] --> O[Reading order] --> H[Clean-up<br/>2 spacing<br/>5 handwriting]
    end
    T --> K
    subgraph K [Book]
        direction LR
        I[Structure<br/>4 verse] --> J[EPUB 3] --> V[epubcheck]
    end
    classDef planned fill:#fff1c2,stroke:#b8860b,color:#000
    classDef slot fill:#fff1c2,stroke:#b8860b,color:#000,stroke-dasharray: 6 4
    class D,H,I planned
    class F,R slot
```

Yellow: a change planned, numbered as the list above; dashed: a slot, where parts can be swapped. Plain: built and
holding up (DESIGN.md §3).

### Reader and line-finding slots, and the scorecard (since 2026-10-14)
- **Built:** Tesseract's `fas` capped scans at 6–14% letters wrong (it shrinks a line to 48 pixels, where the dots
  are a pixel or two, and was trained on rendered text; `fas_print` did no better). Since 2026-10-16 a scan's lines
  are cut and each read by ParisaOCR's model through ONNX Runtime (DESIGN.md §4.5), Tesseract still reading exported
  PDFs. The scorecard (`make bench`, `bench/README.md`) measures every reader on fixed public-domain cases: the 1932
  book's checked lines, its whole pages, spacing, the exported PDF in `tests/data/tomorrow/`, speed and memory. A
  case joins when work on its weak spot starts. **Baseline v1 (2026-10-15):** 109 checked lines of the 1932 book's
  five test pages, a fixed copy (data `9f4d258f7368`):

  | Reader (each line alone) | Letters wrong | Lines all right | Word gaps wrong | Seconds a line | Memory |
  |---|---|---|---|---|---|
  | ParisaOCR fa-0.1 (ONNX, in rtlbook's image since 2026-10-16; the same text as its own PyTorch reader) | 0.60% | 93 of 109 | 5.2% | 0.24 | 440 MB |
  | Tesseract 5.3.0 `fas` | 8.06% | 15 of 109 | 12.1% | 0.04 | 84 MB |
  | WeightedAI Persian_OCR | 13.18% | 0 of 109 | 11.7% | 0.55 | 1,097 MB |
  | Hezar `crnn-fa-printed-96-long` | 36.77% | 6 of 109 | 8.6% | 0.17 | 577 MB |
  | Ketab OCR 1.8.1 v10 (2026-12-14) | 1.81% (0.80% letters alone) | 83 of 109 | 13.5% | 0.06 | 401 MB |
  | Bina 0.4 Microscopy (2026-12-14, not used: CC BY-NC 4.0) | 4.84% (3.89% letters alone) | 31 of 109 | 12.8% | 0.02 | 511 MB |

  Letters wrong count joined words too (a joined word shifts the alignment: Ketab joins 149 word gaps, ParisaOCR
  38); in brackets, letters alone, spaces taken out. Whole pages 30, 54, 76 through `convert`: 0.32% letters wrong
  (Tesseract alone 8.7%), word gaps 4.0%, no line lost or merged, 1 extra; the exported PDF 0.52%. On 1960s type,
  Buried Alive 1963 against its checked text: 0.44% letters and 8.8% words wrong. The other readers run in their own
  image (`make readers`, `docker/Dockerfile.readers`), not rtlbook's. The line finder is a slot too since 2026-12-15
  (`--finder`, DESIGN.md §4.5), with one finder so far: Tesseract's layout analysis.
- **Still open:**
  - *Line finding is now the weak spot:* layout analysis sometimes gives a half-height copy of a line, or a piece
    of one, as a line of its own (pages 65, 124, 134 of the 1932 book), cuts an ornamental page frame into
    "lines" (a 2004 Saadi), and merges two close verse lines into one (a 2002 typesetting, two book pages to a
    PDF page): no reader can read those; ParisaOCR gives most of them 0 confidence. **Next (2026-12-14):** Ketab
    OCR's line finder (PaddleOCR's PP-OCRv5 mobile text detector in ONNX, 4.8 MB, Apache-2.0) with ParisaOCR
    reading. It gives one clean box a printed line (1932 book: 24, 23, 23 lines where Tesseract gives 31, 45, 38),
    leaves the Saadi frame out and finds each half-line of the 2002 verse; on pages 30, 54, 76 it lost no line
    (0.36% letters wrong, 4.3% word gaps, one line out of reading order), at 0.4–2 s a page. To build, as a second
    finder in the slot: its lines with the column gaps and rules `convert` uses today, its reading order, then every regression book.
  - *Clean-up fixes aimed at Tesseract's habits* (`»` for the Persian comma, `!` read as `ا`): whether they still
    fire, and help, on ParisaOCR's text.
  - *Speed:* 5.6 s a page on one Apple M2 thread; 1.7 s a page at 2 CPUs on GitHub's runner (Buried Alive 1963,
    the full regression). Quantized to 8 bits (2026-12-14): not used; the same on pages 30, 54, 76 and 2 times
    faster there, but on whole 1960s books its confidence drops (pages below 80: 50 of 177 and 76 of 159 where
    ParisaOCR has 1 and 0), letters wrong on Buried Alive go 0.44% → 0.76%, and it is only 1.2–1.5 times faster.
  - *The confidence map* (100 − 10 × (100 − c)) rests on 22 of 531 training lines below 96: recheck it on 1960s
    type.
- **Later:** continue training the scan reader on checked lines (Kraken's tools); another line finder (Kraken's
  segmenter) with verse and footnotes; Calamari as another trainable reader to measure. Swappable parts, not a
  plugin framework: a few built-in choices per slot, kept only when they win.
- **Not used:** parts under AGPL or with restricted weights (YOLO-based layout models, Surya); readers without
  Persian (TrOCR, Donut); readers measured weaker on this type (the table above):
  - WeightedAI's Persian_OCR (trained only on rendered lines) and Hezar's CRNN.
  - `fas_print` (an unreviewed pull request to tessdata_contrib, on a branch that can change; 4.75% against `fas`'s
    6.38% on the first 54 lines; back if it's merged).
  - Kraken's OpenITI Persian model (10.5281/zenodo.7051644): gibberish under Kraken 7 (its 1.9% in DESIGN.md came
    from an older Kraken).
  - Ketab OCR's reader (2026-12-14, 1.8.1 v10; Apache-2.0, a 5.6M CTC reader in ONNX): 3 times faster than
    ParisaOCR and as good at letters on 1960s type (Buried Alive: 0.39% against 0.44%), a little worse on 1932 type
    (0.80% against 0.60%, letters alone), but it joins words (words wrong on Buried Alive 10.0% against 8.8%; word
    gaps on pages 30, 54, 76 9.6% against 3.9%) and misreads note numbers and marks (Golestan's five marked pages:
    18 of 29 notes, 11 of 30 marks, against 28 and 25); its v7 and v8 do no better. Revisit if fine-tuned on our
    checked lines. Nor its layout model and couplet pairing: 2–6 s a page, no better than rtlbook's rules.
  - Bina 0.4 Microscopy (2026-12-14, an 8M CTC line reader in ONNX): its weights are CC BY-NC 4.0, so it can never
    ship in rtlbook; measured in the readers image only. Weaker besides: pages 30, 54, 76 3.20% in the reader slot
    (2.55% with its own line finder) against 0.32%; Buried Alive 0.76% letters and 11.1% words wrong (its own
    pipeline 1.68% and 14.0%) against 0.44% and 8.8%; fast, 1.0 s a page in the slot.

## 4. Next

### Letterpress type (1930s–60s): checked lines (ahead of phases 3–4)
- **Goal:** checked lines of old type, to measure readers with (the scorecard) and later to fine-tune the scan
  reader on. Training lines are scans and never go into git; only a model might ship.
- **Where it stands:** the 1932 Hedayat printing (`tests/data/`, public domain everywhere) is the first set: its
  test lines are baseline v1, its lines checked in a separate tool that reads the set from the private bucket
  ([TRAINING-DATA.md](TRAINING-DATA.md)). A 1960s book follows.
- **To build:** *dot-aware word suggestions* on the checking page: for a word that isn't in the word list, real
  words with the same letter shapes but other dots (ب پ ت ث ن ی, ج چ ح خ, د ذ, ر ز ژ, س ش, ک گ, …), ranked by how
  often they occur elsewhere in the book; offered, not applied, until measured.
- **Lessons from the first trial (2026-10-07, 349 lines of a 1963 printing, since dropped):** settle the rules
  (with real examples) before checking; a routine second look at lines that differ most from OCR (it changed 12 of
  21); crops must include marks at line edges; keep an append-only history of decisions.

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

### A boxed title's edge taken for the footnote rule (open, 2026-12-16)
- **Problem:** `notes.foot` takes the lowest printed rule in a page's lower three quarters as the rule over its
  notes. Where a short piece's title is set in a box, that rule is the box's bottom edge; a numbered list in the
  text below then matches `NOTE_START`, two signs agree, and the piece's whole text moves into the notes. Seen on a
  scan people converted with FarsiEPUB (short pieces and cartoons, no footnotes at all): its "notes" were these
  texts and the OCR of full-page cartoons.
- **Approach (to investigate):** a rule with another rule above it at the same width, a few lines up, is a box
  and no footnote rule; a footnote rule is short and over smaller type.
- **Test on:** no public-domain book with boxed titles found yet.

### Checked, no change needed: dropped slivers (2026-12-16)
- Scans people converted with FarsiEPUB had hundreds of slivers dropped (`layout.drop_slivers`); a sample of 200
  from five of them lost no text: page footers with misread digits, pieces of a line found twice inside the line
  that was read, empty boxes on blank space, watermarks, binding shadow and ornaments.

### Ragged lines end paragraphs (open, 2026-11-14)
- **Problem:** paragraphs are rebuilt partly from whether a line reaches the left margin. In a typed PDF whose
  lines are not justified (ragged), many lines stop short mid-sentence, and each one ends a paragraph. Seen on a
  short exported story (11 pages, typed from a weblog edition): 10 of its 25 paragraphs end mid-sentence, all in
  the middle of a page, none at a page break. A reader sees a sentence cut in two by a paragraph gap.
- **Approach (to investigate):** decide per book whether the text is justified (the share of full-width lines
  among lines that don't end a sentence). In a ragged book, a short line ends a paragraph only with sentence-final
  punctuation, a dialogue marker, a vertical gap or an indent on the next line, never by its length alone.
- **Measure:** paragraphs ending without sentence punctuation, on this story and on the justified books in the
  scorecard (which must not change).
- **Also seen there: missing commas.** The PDF's own text has 182 Persian commas; the EPUB has 85. Whether OCR
  misses them or a later step drops them is to find out. (Its Latin commas, OCR reading `،` as `,`, are fixed:
  DESIGN.md.)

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
  joined words from the whole book's words in the scorecard too (it takes them from the scored pages); in some bold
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
    output unchanged under `make regress`; a second Arabic book in another typeface; later, ParisaOCR fine-tuned on
    Arabic lines (Wikisource's proofread pages as training data). Urdu's Nastaliq and Hebrew's own script are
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
