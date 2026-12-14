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

Version 0.12.2 (2026-11-14): exported PDFs (phase 1) convert well; scans convert, read by ParisaOCR or Tesseract
(the reader slot), with a warning; books can also be built from checked lines (`convert --lines`).

### Phases

Support grows one document type at a time (DESIGN.md §1); each phase is finished, with measured accuracy, before
the next.

| Phase | Scope | Done when |
|---|---|---|
| **1: Exported PDFs, prose** (current) | OCR every page ✅, - document type in `inspect` ✅, low-confidence warning ✅, title pages / TOC pages kept out of the text ✅, Latin footers kept out of the text, chapters ✅, title and author ✅, an exported-PDF regression test ✅ | Every exported prose book converts to an EPUB you'd read without noticing errors, with measured accuracy on sample pages |
| **2: Publishable output** | Front matter, the book's own TOC, footnotes, half-space normalization; checked in Thorium Reader (Readium) | One complete book you'd happily recommend |
| **3: Scans of modern print, then verse** | Deskew, spreads, low-resolution warnings; couplets laid out as verse in the EPUB | Measured accuracy on scanned pages; verse reads correctly |
| **4: Old letterpress** | A modern reader for scans in the reader slot (see the first work item); a second reading (opt-in AI vision), a review step for disagreements | A 1930s book converts with errors only a review can catch |
| Later | Typewriter, other languages | — |

## 3. Now

Where the engine is weakest, in the order to work on it (2026-10-14):
1. **The reader on scans** (next item): about ten times more letters wrong than a modern reader.
2. **Spacing:** half-spaces and spaces between words (text clean-up, below); every book, exported PDFs too. Words
   run together after a non-joining letter in scans are split since 2026-10-15 (DESIGN.md §4.7, "Joined words"), and
   five prefixes and endings get a half-space since 2026-10-17 ("Half-spaces"); compound words are open.
3. **Scan preprocessing:** deskew, spreads, uneven backgrounds, low resolution (below).
4. **Layout:** two-column verse with a narrow gutter (~46% of words found), bold titles; notes that run on to the next page (footnotes are found and linked since 0.14.0).
5. **Readers' marks in scans** (below).
6. **Unusual fonts** (below).

Line finding, text clean-up, structure, the EPUB builder and validation hold up; they wait until the letters are right.

```mermaid
flowchart TD
    A[PDF] --> B[Inspect<br/>type · script]
    B --> P
    subgraph P [Each page]
        direction LR
        C[Render] --> D[Preprocess<br/>3 deskew · spreads] --> F[Find lines<br/>4 verse · footnotes] --> X[Cut lines] --> R[Reader<br/>1 by document type<br/>6 font fallback]
    end
    P --> T
    subgraph T [Text]
        direction LR
        N[Confidence<br/>1 one scale] --> O[Reading order] --> H[Clean-up<br/>2 spacing<br/>5 handwriting]
    end
    T --> K
    subgraph K [Book]
        direction LR
        I[Structure<br/>4 verse] --> J[EPUB 3] --> V[epubcheck]
    end
    classDef planned fill:#fff1c2,stroke:#b8860b,color:#000
    classDef slot fill:#fff1c2,stroke:#b8860b,color:#000,stroke-dasharray: 6 4
    class D,H,I,N planned
    class F,R slot
```

Yellow: a change planned, numbered as the list above; dashed: a slot, where parts can be swapped. Plain: built and
holding up (DESIGN.md §3).

### Reader slot and scorecard — current focus (2026-10-14)
- **Problem:** Tesseract's `fas` model caps accuracy on scans: 6–14% of letters wrong on 1932 letterpress. The
  model shrinks each line to 48 pixels high, where the dots that tell ب ت ن ی apart are a pixel or two, and it was
  trained on text rendered in computer fonts (`synth20170629`). Retraining doesn't lift the cap: `fas_print` (`fas`
  fine-tuned on Persian print, tessdata_contrib) still misreads 7–12% of the same lines. On the very line images
  rtlbook cuts, ParisaOCR's model (Apache-2.0; PaddleOCR's PP-OCRv6 recognizer design run by Kraken, 3.1M
  parameters, lines 96 pixels high) misreads 1.3%. Line finding isn't the limit; the reader is.
- **Goal:** the reader chosen by document type: Tesseract for exported PDFs (0.5–0.8%, 1–2 s a page), a modern
  reader for scans; every change measured on the scorecard before it ships.
- **Where it leads** (DESIGN.md §3 has today's pipeline):

```mermaid
flowchart LR
    D[Page image] --> F[Find lines] --> X[Cut lines] --> R{Reader}
    R -- exported PDF --> T[Tesseract fas<br/>raw line]
    R -- scan --> M[Modern reader<br/>ParisaOCR first]
    T --> C[Confidence<br/>one scale]
    M --> C
    C --> O[Rest of convert<br/>unchanged]
    classDef slot stroke-dasharray: 6 4
    class F,R slot
```

  Dashed: a slot, where parts can be swapped (find lines: Tesseract today, Kraken or PaddleOCR later for verse and
  footnotes; the scan reader: trained further on checked lines later). The scorecard measures every change to one.
- **Approach:**
  1. *Scorecard* (`make bench`): fixed public-domain cases, one number per weak spot, saved per engine version so
     changes compare:
     - the reader alone: the 1932 book's checked test lines as fixed line images; letters wrong;
     - whole pages (line finding + reader + reading order): the same book's five test pages; letters wrong, lines
       lost or merged;
     - spacing, counted apart from letters: spaces and half-spaces;
     - the exported PDF in `tests/data/tomorrow/`: must not get worse;
     - speed and size: seconds a page, memory, image size.

     A case joins when work on its weak spot starts (1960s type, two-column verse), not before.
     **Built (2026-10-14):** `rtlbook bench`, `make bench SET=…`, results in `bench/results.jsonl` and the page
     `bench/README.md`. **Baseline v1 (2026-10-15):** the 1932 book's five test pages, 109 checked lines, their
     spacing rechecked against rule 2, kept as a fixed copy (data `9f4d258f7368`) so every reader is scored on
     the same lines:

     | Reader (each line alone) | Letters wrong | Lines all right | Word gaps wrong | Seconds a line | Memory |
     |---|---|---|---|---|---|
     | ParisaOCR fa-0.1 (ONNX, in rtlbook's image since 2026-10-16) | 0.60% | 93 of 109 | 5.2% | 0.18 | 364 MB |
     | ParisaOCR fa-0.1 (its own reader, PyTorch) | 0.60% | 93 of 109 | 5.2% | 0.52 | 702 MB |
     | Tesseract 5.3.0 `fas` (today) | 8.06% | 15 of 109 | 12.1% | 0.04 | 84 MB |
     | WeightedAI Persian_OCR | 13.18% | 0 of 109 | 11.7% | 0.55 | 1,097 MB |
     | Hezar `crnn-fa-printed-96-long` | 36.77% | 6 of 109 | 8.6% | 0.17 | 577 MB |
     | Ketab OCR 1.8.1 v10 (2026-12-14) | 1.81% (0.80% letters alone) | 83 of 109 | 13.5% | 0.06 | 401 MB |
     | Bina 0.4 Microscopy (2026-12-14, not used: CC BY-NC 4.0) | 4.84% (3.89% letters alone) | 31 of 109 | 12.8% | 0.02 | 511 MB |

     Letters wrong count a reader's joined words too: the words are aligned first, and a joined word shifts the
     alignment (Ketab joins 149 word gaps, ParisaOCR 38); the letters alone, spaces taken out of each line, are in
     brackets. A count of letters alone is to come.

     `convert` today on whole pages 30, 54 and 76 (68 lines; 104 and 128 join when their last lines are decided),
     reading a scan with ParisaOCR: 0.32% letters wrong (8.7% before the reader slot, 5.8% with it and Tesseract),
     no line lost or merged and 1 extra, about 5.6 s a page; word gaps wrong 4.0% (11.5% before joined words were
     split and the slot); the exported PDF 0.52%. The first baseline, on 54 of these lines, flattered Tesseract
     (6.4%): the lines checked later are harder for it. The other readers run in their own image (`make readers`,
     `docker/Dockerfile.readers`, 2.7 GB with PyTorch), not rtlbook's.
  2. *Reader slot:* **built (2026-10-15)**, DESIGN.md §4.5: in a scan, Tesseract finds the lines and each cut line is
     read alone, Tesseract behind the slot for now; whole pages 8.7% → 5.8% letters wrong, 1.0 s a page instead of 1.2.
  3. *ParisaOCR as the scan reader:* **built (2026-10-16)**, DESIGN.md §4.5: through ONNX Runtime in rtlbook's
     image (675 MB), its padding computed once (2.2 times faster), its confidence on Tesseract's scale. Still open:
     - *Line finding is now the weak spot:* layout analysis sometimes gives a half-height copy of a line, or a piece
       of one, as a line of its own (pages 65, 124, 134 of the 1932 book), cuts an ornamental page frame into
       "lines" (a 2004 Saadi), and merges two close verse lines into one (a 2002 typesetting, two book pages to a
       PDF page): no reader can read those. ParisaOCR gives fragments and ornaments 0 on Tesseract's scale, real
       lines 80–100, but a few real ones (a verse line, a line in two pieces) fall in the 30s. First a filter by
       confidence or overlap, measured on whole pages; then the line-finding slot (item 4). **Next (2026-12-14):**
       Ketab OCR's line finder (PaddleOCR's PP-OCRv5 mobile text detector in ONNX, 4.8 MB, Apache-2.0) with
       ParisaOCR reading. On those pages it gives one clean box a printed line (1932 book: 24, 23, 23 lines where
       Tesseract gives 31, 45, 38), leaves the Saadi frame out and finds each half-line of the 2002 verse, and on
       pages 30, 54, 76 it lost no line (0.36% letters wrong, 4.3% word gaps, one line out of reading order), at
       0.4–2 s a page. To build: its lines with the column gaps and rules `convert` uses today, its reading order,
       then every regression book.
     - *Clean-up fixes aimed at Tesseract's habits* (`»` for the Persian comma, `!` read as `ا`): whether they still
       fire, and help, on ParisaOCR's text.
     - *Time on the target machine:* 5.6 s a page on one Apple M2 thread; not yet measured on linux/amd64 hardware
       (only under emulation, which is several times slower). Quantized to 8 bits (2026-12-14, ONNX Runtime's dynamic
       quantization, 3 MB): not used. The same on pages 30, 54, 76 (0.32%, 3.3 s a page instead of 7.2), but on whole
       1960s books its confidence drops (pages below 80: 50 of 177 and 76 of 159 where ParisaOCR has 1 and 0), letters
       wrong on Buried Alive 1963 go 0.44% → 0.76% against its checked text, and it is only 1.2–1.5 times faster
       there.
     - *The confidence map* (100 − 10 × (100 − c)) rests on 22 of 531 training lines below 96: recheck it when harder
       type (1960s) is checked.
  4. *Later:* continue training the scan reader on checked lines (Kraken's tools); a second slot for line finding
     (Ketab OCR's line finder first, item 3; Kraken's segmenter) with verse and footnotes; Calamari as another
     trainable reader to measure. Swappable parts, not a plugin framework: a few built-in choices per slot, kept
     only when they win.
- **Not used:** parts under AGPL or with restricted weights (YOLO-based layout models, Surya); readers measured
  weaker on this type (WeightedAI's Persian_OCR, trained only on rendered lines, and Hezar's CRNN, above); readers
  without Persian (TrOCR, Donut); `fas_print` on the scorecard (an unreviewed pull request to tessdata_contrib,
  fetched from a branch that can change: 4.75% on the first 54 lines, against `fas`'s 6.38%; back if it's merged);
  Kraken's OpenITI Persian model (10.5281/zenodo.7051644), whose output under Kraken 7 is gibberish (its 1.9% in
  DESIGN.md came from an older Kraken); Ketab OCR's reader (2026-12-14, 1.8.1, v10; Apache-2.0 code and models, a
  5.6M CNN + transformer CTC reader, ONNX), 3 times faster than ParisaOCR (1.6–1.9 s a page against 5.2–6.3, one
  thread) and as good at letters on 1960s type (Buried Alive 1963: 0.39% against 0.44%), a little worse on 1932 type
  (0.80% against 0.60% on the checked lines, letters alone), but it joins words: words wrong on Buried Alive 10.0%
  against 8.8%, word gaps on pages 30, 54, 76 9.6% against 3.9% after `convert` splits joined words; and it misreads
  note numbers and marks (Golestan's five marked pages: 18 of 29 notes, 11 of 30 marks, against 28 and 25). Its v7
  and v8 do no better. Revisit if fine-tuned on our checked lines (it ships its training script). Nor its layout
  model and couplet pairing: 2–6 s a page, no better than rtlbook's rules on footnotes or couplets.
  Bina 0.4 Microscopy (2026-12-14, Reza2kn/Bina-0.4-Microscopy, an 8M CTC line reader in ONNX): its weights are
  CC BY-NC 4.0, non-commercial, so it can never ship in rtlbook whatever it scores; measured in the readers image
  only. Weaker than ParisaOCR besides: 3.89% letters wrong on the checked 1932 lines (letters alone; ParisaOCR
  0.60%); pages 30, 54, 76 in the reader slot 3.20% (its own line finder 2.55%) against 0.32%; Buried Alive 1963
  0.76% letters and 11.1% words wrong in the slot (its own pipeline 1.68% and 14.0%) against 0.44% and 8.8%. Fast:
  0.02 s a line, 1.0 s a page in the slot.
- **Open:** ParisaOCR on 1960s type has no checked text yet: on a 1963 printing, judged against Tesseract where the
  two disagreed, it was right or closer on all 18 lines a person could decide (Kraken's stock Persian model misread
  20–30% of the same type).

## 4. Next

### Letterpress type (1930s–60s) — training set in progress (ahead of phases 3–4)
- **Problem:** Tesseract misreads 6–12% of letters on a 1963 poetry printing and 6–8% on a 1932 prose printing
  (two hand-checked pages each). Most errors are dots (ی→ب, ن→ت, پ→د), گ read as ک, bold titles garbled, and specks
  read as characters. Kraken's stock Persian model does worse on the 1963 type (20–30%), better on the 1932 (2%).
- **Goal:** checked lines of old type: the test set the scorecard measures readers with, and later the data to
  fine-tune the scan reader on (not Tesseract: see the item above).
- **Approach:**
  1. *Line transcription page:* the review page (DESIGN.md §6) for whole lines: the line image, the OCR text
     filled in, and uncertain words (low confidence, or not in a word list) highlighted with suggestions. Its
     output is both ground truth and training data.
  2. *Dot-aware word suggestions:* for a word that isn't in the word list, real words with the same letter shapes
     but other dots (ب پ ت ث ن ی, ج چ ح خ, د ذ, ر ز ژ, س ش, ک گ, …), ranked by how often they occur elsewhere in
     the book. Offered on the review page, not applied automatically, until measured.
  3. *Fine-tuned Tesseract model, dropped (2026-10-14):* Tesseract's model caps the gain (`fas_print`, fine-tuned
     on more lines than one book has, still misreads 7–12%). The checked lines measure readers instead, and train
     a modern one later. Training lines are scans and never go into git; only a model might ship.
- **Not covered here:** layout (next item).
- **Trial (2026-10-07):** the line transcription page was tried on the 1963 printing: 349 lines decided, 324 of
  them checked. The data was then dropped for a clean start; the lessons were kept: settle the rules (with real
  examples) before checking; a routine second look at lines that differ most from OCR (it changed 12 of 21); crops
  must include marks at line edges; keep an append-only history of decisions.
- **Next:** a clean start on a book that is public domain everywhere, the 1932 Hedayat printing in `tests/data/`
  (1930s type; a 1960s book follows). Its lines are checked in a separate tool that reads the set from the private
  bucket (push and pull, [TRAINING-DATA.md](TRAINING-DATA.md)).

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
- **OCR engines (phase 4):** the reader slot is now the current focus (above). Still planned: choose the engine per book
  from a reviewed sample page; where two engines disagree, a person decides on the review page. An AI vision
  engine would send page images to an outside service: opt-in only, never the default.
- **Document model:** block types (verse, table), printed page labels.
- **Text clean-up:** half-space (ZWNJ) normalization (`می گویم` → `می‌گویم`), and spaces read as half-spaces
  (`داشته‌بود` for `داشته بود`); joined words from the whole book's words in the scorecard too (it takes them from the
  scored pages); in some bold fonts `!` without a
  following space OCRs as `ا` and merges words, fixable with corpus word statistics.
- **AI correction (opt-in):** correct low-confidence lines with a vision model, compared back to the OCR output;
  large edits are flagged, not accepted. Off by default.
- **Structure:** couplets stacked in prose, numbered couplets (Verse layout above).
- **Review page:** reviewing disagreements between two OCR engines; proofreading a whole book.
- **Readers:** check the EPUBs in Thorium Reader (Readium) and fix what renders wrong there: page direction, the
  embedded font, the page list, the TOC.

## 5. Later
- Typewritten books (none found yet).
- Arabic, Urdu and Hebrew, as configuration where possible. Each adds public-domain books to the regression check
  (their saved pages in `bench/regress/pages/`, about 0.5 MB of text a book). Move that folder to other storage (its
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
