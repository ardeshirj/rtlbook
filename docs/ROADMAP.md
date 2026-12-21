# rtlbook roadmap

What isn't built yet. [DESIGN.md](DESIGN.md) says what is built, [HISTORY.md](HISTORY.md) why. When an item ships it
goes into both (a few lines, then in full) and into [CHANGELOG.md](../CHANGELOG.md), and leaves this file. Engine
only. The sections follow FarsiEPUB's shared pattern (Vision · Where it stands · Now · Next · Later · Open decisions);
[FarsiEPUB](https://farsiepub.org), which builds its library and converter on this engine, sets the order of work.
Before this layout (2026-11-19): `git show 53c4483:docs/ROADMAP.md`.

## 1. Vision

Persian books printed as PDFs, born digital or scanned, become EPUB 3 you would read without noticing the
conversion: the right letters, half-spaces and punctuation, the book's own structure, verse as verse. One document
type at a time, each measured on the regression's books before it ships.

## 2. Where it stands

Version 0.25.1 (2026-12-20). Exported PDFs convert well. A scan's lines are found by Tesseract (lost ones found
again) and read by ParisaOCR; footnotes are linked, couplets in two columns laid out, `--verse` keeps a book of verse,
`--words` decides unsure gaps. A person's corrections go in as a file, final as typed, and `lines.json` follows each
line into the book (unreleased). Every change is checked by `make regress` and the snapshot tests, every push and
release by the full regression on four public scans (DESIGN.md §4.10).

| Phase | Scope | Done when |
|---|---|---|
| **1: Exported PDFs, prose** (current) | OCR every page ✅, document type ✅, low-confidence warning ✅, front pages kept out ✅, chapters ✅, title and author ✅, a regression book ✅; Latin footers | Every exported prose book reads without noticeable errors, measured |
| **2: Publishable output** | Footnotes ✅, half-spaces (five patterns ✅, compounds), front matter, the book's own TOC; checked in Thorium | One complete book you'd happily recommend |
| **3: Scans of modern print, then verse** | Deskew, spreads, low-resolution warnings; couplets (two columns ✅, stacked) | Measured accuracy on scans; verse reads correctly |
| **4: Old letterpress** | A modern reader ✅ (ParisaOCR); an opt-in second reading, a review step for disagreements | A 1930s book with errors only a review can catch |
| Later | Typewriter, other languages | — |

## 3. Now

Where the engine is weakest, in the order to work on it (2026-12-16; none is a regression):
1. **Two-page spreads:** the only case where a book comes out unusable.
2. **Chapter headings in long books:** the text is right, the contents empty.
3. **Line finding's gaps:** half-height copies and pieces of lines, page frames cut into "lines", close verse lines
   merged, a page's only line or a lone numeral lost.
4. **Spacing:** compound words' half-spaces.
5. **Layout:** couplets stacked in prose, notes running on to the next page, a boxed title taken for a footnote rule.
6. **Readers' marks in scans.**
7. **Unusual fonts** (§6).

Each has its item under §4. Text clean-up, structure, the EPUB and validation hold up.

### Readers and finders
- **Next:** a checked text of 1932 type in the regression; the readers' comparison run in CI after each release (to
  decide).
- **A second finder, measured, not being built (2026-12-14):** Ketab OCR's detector (PP-OCRv5 mobile, ONNX, 4.8 MB,
  Apache-2.0) gives one clean box a printed line (1932 book: 24 lines where Tesseract gives 31–45), leaves a page
  frame out, finds each half-line of close verse; on pages 30, 54, 76 with ParisaOCR, 0.36% letters and 4.3% gaps
  wrong, no line lost, 0.4–2 s a page. It would go in the finder slot with today's column gaps and rules; the default
  stays Tesseract's until a book's score says otherwise.
- **Still open:** whether the clean-up fixes aimed at Tesseract (`»` for `،`, `!` read as `ا`) still fire on
  ParisaOCR's text; speed (5.6 s a page on one M2 thread, 1.7 s at 2 CPUs on GitHub); the confidence map
  (100 − 10 × (100 − c)) rests on 22 training lines below 96: recheck on 1960s type.
- **Later:** Kraken's segmenter with verse and footnotes. A few built-in choices per slot, kept only when they win;
  no reader training of our own (2026-12-16).

## 4. Next

### Two-page spreads (open, 2026-12-16)
A PDF page holding two book pages side by side is read as one: the two pages' lines at one height are taken for
couplets (prose becomes hundreds of poems) and read interleaved. Seen on a scan people converted with FarsiEPUB.
**Approach:** split per page, right-hand page first, from the page's shape and a gutter with no ink. **Test on:**
`buried-alive-1930-spreads.pdf`; `divan-of-parvin-2002.pdf` (verse two pages to a PDF page) must not break.

### Chapter titles the heading rules miss (open, 2026-12-16)
Long books came out with almost no headings. Two kinds are read well and missed: *a keyword, ordinal and title on
one line* ("فصل دوم: …"; `match_heading` takes only keyword and ordinal, and the type is under big type's 1.6), and
*a lone centred numeral* (`is_debris` drops a line without letters first).
**Rules measured on saved readings:** R1, keyword and ordinal then `:` or a dash and 1–6 words: all but one of a
book's ~20 titles, wrong only on contents pages (skip sparse pages). R2, 1–3 digits alone, centred within 5%, outside
the top and bottom 15%, 1.5 line heights clear above and below: nine in ten of one book's numbers, six in ten of
another's (the rest lost by line finding), one wrong hit in eighteen books. Neither fires on the regression's books,
which have few such chapters. Big type at 1.35 brought noise. **Test on:** `metamorphosis-hedayat.pdf` (Roman
numerals, R2); no public-domain book for R1 yet.
**Out of a text rule's reach:** numerals line finding never found (a dozen in one scan; a watermark at every top also
hid the sunk opening pages), and calligraphic title pages (only the contents page could name them, by page number).

### A page whose only line the layout lost (open, 2026-12-16)
Lost lines are found again from uncovered ink, measured by the page's found lines, so not on a page with none: Three
Drops of Blood (1962) p. 146, a story's half-title, runs into the story before. Until fixed, a correction adds it.
**Approach:** measure by the book's line height and the page's ink. **Cost:** an OCR change: every page read again,
saved pages rewritten, a full regression.

### Section breaks are lost (open, 2026-12-17)
Two marks of a scene break come out as nothing: *a row of evenly spaced dots* (Buried Alive p. 17, Stray Dog 1963
p. 61; under the lost-row recovery's half-line minimum) and *a small centred ornament* (Buried Alive pp. 100, 105,
110; read as nonsense and kept: neither sliver nor speck). Letter-only comparisons don't see it.
**Approach:** rules: a gap well over the usual spacing with evenly spaced dots, or a small cluster near the centre
with no known letters; output `<hr>` shown as a small centred mark, never text (the maintainer's choice).
**Measure:** Wikisource's * * * against breaks found on the regression's and three library books.

### Word gaps: watched, not yet failed (open, 2026-12-17)
The full regression records gaps wrong per book; a rise is a note. **Decide after a release or two:** fail on a rise
(with a reason to accept one) if it tracks real spacing changes; otherwise keep watching, or fail on spaces only.
Seen: a 1977 children's book has 9.3% of gaps wrong (Buried Alive 4.5%), nearly all after a letter that doesn't join
the next; only word knowledge helps (`--words`).

### The regression by line (open, 2026-12-20)
Compare `lines.json` instead of paragraphs, and report the lines that changed and at which step.

### Verse layout (phase 3)
- **Couplets stacked and stepped in prose** (Golestan): kept as lines, not paired; a prototype paired them but
  missed one on a framed page.
- **A couplet's number in the margin** (a numbered Masnavi): read into its half-line, which then spans the gutter;
  cut lines at the column's edge once the columns are known.
- **Two book pages on one PDF page** (Divan of Parvin 2002): needs spreads split first.
- **Chapter titles on a page of their own** (Bustan's باب): lines, not headings; one found twice.
- A wide gap inside a verse line is sometimes split as a column gap.

### Ragged lines end paragraphs (open, 2026-11-14)
In a typed PDF with unjustified lines, a short line ends a paragraph mid-sentence (10 of 25 in an 11-page story).
**Approach:** decide per book whether it's justified; in a ragged one a short line ends a paragraph only with a
sentence end, a dialogue mark, a gap or an indent. **Measure:** paragraphs ending without punctuation; the regression
must not change. Also there: 182 commas in the PDF's text, 85 in the EPUB, cause unknown.

### A boxed title's edge taken for the footnote rule (open, 2026-12-16)
A box's bottom edge is taken for the notes' rule, and a numbered list below moves into the notes. **Approach:** a
rule with another of its width a few lines above is a box. **Test on:** no public-domain book found yet.

### Readers' marks in scans (open)
Earlier readers' handwriting is read as nonsense words, and damages printed words under it (a 1963 poetry printing,
a 1925 Masnavi). **Goal:** no handwriting as text; a lost printed word shown as a gap marker (`[ناخوانا]`), never a
guess. **Approach:** drop low-confidence words beyond the book's column edges; mark very low-confidence words inside
good lines (threshold measured on checked pages); list marked-up pages in `report.json`; fill a gap only from another
copy or edition of the text, recorded. **Measure:** nonsense let through and real words lost, on checked pages.

### Checked text of old type
Books are checked by comparing their lines with a proofread text of the same printing and correcting only those that
differ (`--corrections`). **Next:** a corrected book's text as a regression book's checked text, so more than one
book is scored, noting that a text made from one reader's output leans toward it in spacing.

### Planned, by stage
- **Input:** a folder of page images instead of a PDF (dropped 2026-10-06; old books often come so).
- **Preprocessing:** deskew, spreads, denoise, adaptive binarization, low-resolution warnings.
- **Layout:** notes running on to the next page; note marks OCR doesn't read (a fifth of Golestan's): cut the raised
  numbers out before reading; Latin page furniture; multi-column prose.
- **Readers (phase 4):** the engine chosen per book from a reviewed sample; where two disagree, a person decides. An
  outside AI service only opt-in.
- **Document model:** block types (verse, table), printed page labels.
- **Text:** compound words' half-spaces; spaces read as half-spaces; `!` read as `ا` in bold fonts.
- **AI correction (opt-in):** low-confidence lines corrected by a vision model, large edits flagged.
- **Review page:** disagreements between readers; proofreading a whole book.
- **Readers' rendering:** check the EPUBs in Thorium (direction, font, page list, TOC).

## 5. Later
- Typewritten books (none found yet).
- Arabic, Urdu and Hebrew as configuration. **Arabic trial (2026-12-11):** Gibran's دمعة وابتسامة (1914), 20 pages
  against Wikisource, no code changes: letters / words wrong, Tesseract `ara` 12.9% / 43%, ParisaOCR 7.3% / 27%
  (10.0% / 38% counting what Arabic keeps apart). Reading isn't the gap; the Persian clean-up is (ي/ك/ى, digits).
  Next: a language profile, Persian's output unchanged; a second Arabic book. Each language adds regression books;
  move saved pages out of git past ~100 MB.
- Side outputs: searchable PDF, Markdown/HTML/DOCX, hOCR/ALTO; fixed-layout EPUB where reflow fails.
- Narrated EPUBs (media overlays): a Farsi TTS voice or an aligned recording; unwritten vowels and the ezafe make
  voices misread. Try DAISY Pipeline 2's enhancer and Storyteller first.

## 6. Open decisions

### Unusual fonts: a fallback, or none
Decorative fonts defeat Tesseract; `convert` warns below confidence 70. On one book (confidence 55) no setting helped
(word recall 37–45%), while the PDF's stored text, rebuilt from positions, had every letter right but stray spaces in
1 word in 5. Options: an opt-in text-layer fallback (brings back per-PDF rules) or opt-in AI vision. Deferred.
