# Changelog

rtlbook's versions, newest first. A version is a git tag `vX.Y.Z`, the number `rtlbook version` prints; its release
publishes the engine's image and puts it on GitHub's Releases page. A version's section here is its release's notes.
When the version changes is at the end, under "Versions and releases"; how to release, in the README.

## Unreleased
The titles on a book's contents pages become its headings, though nothing in the text sets them apart.

- **Contents pages found by their layout** (`contents.py`). Until now a contents page was one with few words, and an
  entry a line with a number in it: a long list was read as prose, and a title whose page number is printed far from it
  (found as a line of its own) was no entry. Now a page is a contents page when most of its rows are entries (a title,
  sometimes a name, a page number) and their numbers rise; each entry stays on its own line.
- **Titles found by page number.** The shift between the print's page numbers and the PDF's is the one at least three
  titles agree on; each title is then looked for on its page (or the one either side), over two lines too, and made
  a heading. A number out of order was misread: its title is looked for between its neighbours' pages. Without such
  an agreement no title is made a heading this way.
- **The printed contents links to the titles.** It stays in the book, as a reader's own list may lack its names or a
  title not found. An entry whose title was found is a link to it, and the print's page number is left out; the others
  stay as printed.
- **A corrected heading keeps its text**: the contents page could replace it.
- Not found yet: a title the contents shortens, or one with other lines between its parts. The regression's books come
  out the same (none has such a page).

## 0.26.3 (2026-12-21)
A short line set against the end side of the page, after a text's end, is a paragraph of its own set there: a poem's
place and date, a story's, a letter's closing.

- **Lines set against the end side.** A line starting at the column's end side (the left, in a right-to-left book)
  and reaching less than half across it, alone on its row, after a sentence's, a stanza's or a poem's end, becomes a
  paragraph of its own, `class="end"` in the EPUB (`text-align: end`: at the left in Farsi, as printed);
  `lines.json` marks its line `"end": true` and `report.json` counts them (`end_lines`). Until now such a line was an
  ordinary paragraph, set at the start side like prose, or ran on into the text before or after it. Measured: in
  Asir (1971, `--verse`), 43 of its 44 place-and-date lines and nothing else (the 44th, at a page's foot, repeats
  others' words and is dropped as a running foot: a correction of its line keeps it); in the regression's prose books,
  Buried Alive's 6 stories' places and dates, and in Three Drops a letter's closing, a quoted couplet with its poet
  (which had run on into the next paragraph) and a label on a front page, all set so in print; nothing in the others.
  Letters and words wrong as in 0.26.2.
- **With `--verse`, a corrected line is never joined to a piece beside it.** Two pieces of one printed line, found
  apart on a row, are joined; a corrected line was too, so a piece the OCR had read was appended to the person's text
  (14 lines of Asir's corrections). Now, as with the drop rules since 0.26.1, a corrected line is left as given.

## 0.26.2 (2026-12-21)
A corrections file can settle a line's paragraph break, and a closing » after a sentence's end is no longer turned
into a comma. Books converted without corrections change only there: in the regression's books, 43 such » kept (3 in
Buried Alive, 15 in Stray Dog, 24 in Three Drops, 1 in Tomorrow), no other change, letters and words wrong as in 0.26.1.

- **`"paragraph": "start"` or `"continue"` in a corrections file.** The line starts a paragraph, or continues the one
  before, whatever its text says; final like the rest of a correction. Until now a wrong break couldn't be fixed, and
  a correction could move one: a paragraph break follows the text (how the line before ends, a dialogue dash), so a
  correction that changed a mark changed it. Refused on an entry that leaves its line out, and `"continue"` on a
  heading. `report.json` counts them (`corrections.paragraph_breaks`).
- **A » right after `.` `!` `؟` `…` stays a closing quotation mark.** A » with no « before it in its paragraph is taken
  for a misread comma (Tesseract reads "،" so in some fonts), but after a sentence's end a comma is never right
  (`.،`): it closes a quotation whose « was lost. Its paragraph break was already decided on the » (the sentence
  ended); now the text says so too.
- **The repository moved to github.com/farsiepub/rtlbook**, and the image with it: from this version on,
  `ghcr.io/farsiepub/rtlbook:vX.Y.Z`. Earlier versions are there too, with the same digests
  (`ghcr.io/ardeshirj/rtlbook` was retired on 2026-12-21); the old repository address redirects.
- Not changed, measured: counting a page's letters instead of its words for title and contents pages (spacing can't
  move it) joined a list of works and split a story's opening on the regression's books, as many pages wrong as
  right; and the stricter dialogue rule of corrected lines for every line joined 56 of Blind Owl's 111 paragraphs.

## 0.26.1 (2026-12-20)
A fix for corrections files: a corrected line is always kept in the book. Books converted without corrections come
out as in 0.26.0.

- **A corrected line is never dropped as a running head, page number or debris.** A correction mended a line's text,
  but the line could still be left out afterwards: a story's short last line at a page's foot taken for a running
  head, a chapter's numeral alone taken for debris (no letters). A line a correction gives text to is now always
  text; only empty text drops a line, or `--drop-lines`. A test now runs a line through every drop rule, corrected
  and not, so a rule added later can't forget it.

## 0.26.0 (2026-12-20)
Each line's way into the book is written to `work/lines.json`, and a person's correction is final: its line's spaces
are kept as given, with no half-spaces made in it, and the `"spacing"` key that asked for this line by line is gone.
**A corrections file changes how it's read:** a corrected line copied from the engine's reading (plain spaces) no
longer gets the half-spaces the rules make, so write them in (or copy the line's text from `lines.json`);
`report.json` lists each one skipped. A file with `"spacing"` is refused: leave the key out. A book converted without
corrections comes out as in 0.25.1.

- **A correction is final (no half-spaces made in it).** No words were split in a corrected line already; half-spaces
  still were, unless the entry had `"spacing": "as-is"`. Now one rule: the person's text is the text, spaces too.
  Where the rules would have made a half-space in a corrected line, `report.json` lists it (`half_spaces_skipped`:
  the page, the line's box, the words around it) and `convert` says how many, so none is lost unseen.
- **`work/lines.json`: each line from its reading to its final text.** For every line, its page and box (as a
  correction takes them), the engine's reading, what a correction, the split of words run together and the
  half-spaces made of it (where they changed it), its final text as it is in the book, and the EPUB paragraph it is
  in, or why it was left out. A mistake seen in the EPUB leads straight to the line to correct, and copying a
  correction from its `text` keeps the half-spaces.

## 0.25.1 (2026-12-20)
A book of verse set flush right can be kept as verse, and a person's correction can keep its line's spacing as
given: both are asked for (an option, a key in a corrections file). The word تر, "wet", is no longer joined to a short
word before it as if it were the comparative ending, which changes a few word gaps in some books; otherwise a book
converted without the new option and key comes out as in 0.24.0. 0.25.0 was tagged but never released: build and
tests passed, then the full regression's books, split into a job each just before, failed when reusing main's
results (a `tools/release` command they called didn't exist); fixed in CI, so 0.25.1 is 0.25.0's engine unchanged.

- **تر "wet" left apart after a short word, and every -tar join listed.** The half-space rule joined every تر to the
  word before, also the word "wet" (16 places in six books). It's never joined now after a short word (و را با از …)
  nor in تر و تازه / تر و خشک; the joins still made (a noun before "wet" looks like a comparative) are listed in
  `report.json` (`half_spaces_unsure`) and counted at the end of `convert`, to keep apart with a correction. In the
  regression, 7 joins fewer over three books, all where the text has a space or an OCR split.
- **The regression counts word breaks of the wrong kind.** A half-space where the checked text has a space, and the
  reverse, are each kept in the release records and watched (a note, never a failure), so a rule that joins wrongly
  shows before a release: *Buried Alive* 14 and 435.
- **The full regression reads each book in its own job, and once a code.** CI's wait drops from about 22 minutes to
  the slowest book's; a docs-only push and a release's tag reuse a result already passed on the same code.
  `regress --merge` makes the books' records one `ocr-bench.json`, each book keeping the processor it was read on.

- **A correction can keep its line's spacing as given (`"spacing": "as-is"`).** Half-spaces were made in corrected
  lines too, so a word that only looks like an ending (تر, "wet", after a name) was joined to the word before, and no
  correction could keep the space. With the key, the line's spaces stay as written; other lines are unchanged.
- **`convert --verse`: a book of verse set flush right comes out as verse.** A collection of poems printed one
  half-line a line, flush right like prose (no indent, no centring), came out as run-together paragraphs. With the
  option each line stays a line, a gap taller than a line or a new page starts a stanza, a short line set apart above
  a poem becomes its title (a section), and the ornament under a title is dropped; a justified preface stays prose.
  Off without the option (no rule can tell such verse from ragged typed prose). On *Asir* (1970) against Wikisource:
  line breaks 290 → 1,384 found of about 1,390, stanzas 215 → 391, titles 8 → 42 of 44; letters wrong 1.11% → 0.96%.

## 0.25.0 (2026-12-20, not released)
Tagged, but its release failed in the full regression's CI jobs before anything was published: see 0.25.1, the same
engine. There is no `v0.25.0` image or Release.

## 0.24.0 (2026-12-18)
Word gaps on scans can be decided with a word list where the reader is unsure: a new option, off without a list. Every
book converted without one comes out as in 0.23.1.

- **`convert --words FILE`: word gaps decided with a word list where ParisaOCR is unsure.** At a gap after a letter
  that never joins the next, where the model is less than 95% sure of a space, the list (`COUNT<TAB>WORD` and
  `COUNT<TAB>WORD WORD` lines) decides between one word and two; a pair it doesn't know keeps the model's choice. Off
  without a list, and RTLBook ships none; exported PDFs never change. On a 1977 children's book, word gaps wrong
  9.0% → 6.4% and words wrong 22.3% → 16.8%; on *Buried Alive* 4.47% → 4.30%; letters wrong never rise. A list is in
  the page cache key (by its SHA-256) only when given: caches and saved pages read without one stay valid.

## 0.23.1 (2026-12-18)
The image runs natively on arm64 as well, word gaps are watched in the full regression, and words run together the
same way throughout a scan are split. Computer-made PDFs come out the same; on the regression's scans only word gaps
change. 0.23.0 was tagged but never released: every check passed and both platforms' images were pushed
(`v0.23.0-amd64`, `v0.23.0-arm64`), then joining them under one tag failed (two tags, `vX.Y.Z` and `latest`, passed
as one name); fixed here, so 0.23.1 is 0.23.0 plus that fix.

- **Word gaps watched in the full regression:** each book's record (`bench/releases/vX.Y.Z.json`) has its word gaps
  wrong against its checked text (spaces and half-spaces: `spacing_wrong`, `spacing_errors`, `spacing_gaps`), the
  run prints them, `make bench-page` charts them, and more of them than the last release is a note, not a failure.
  Run-together and split words already fail it as words wrong; half-spaces weren't seen at all.
- **Words run together the same way many times are split** (scans only): the joined-word splitter kept any word
  seen three times or more in the book whole, so a gap the reader missed every time (a name and the verb after it)
  stayed missing. Now such a word, in no word list, is split when the book writes its two pieces apart at least as
  often. A 1977 children's book: word gaps wrong 9.29% → 9.01%; *Buried Alive* 4.48% → 4.47%; every change on the
  regression's scans a gap only; computer-made PDFs unchanged. One paragraph of *Blind Owl* is no longer broken
  mid-sentence: three words and a dash at a line's start had read as a speaker's turn.
- **The image for arm64 too:** a release's image (`ghcr.io/ardeshirj/rtlbook:vX.Y.Z`) is one tag and one digest for
  linux/amd64 and linux/arm64, so it runs natively on Apple Silicon and other arm64 hosts instead of emulated, 2-5x
  slower; each is also `vX.Y.Z-amd64` and `vX.Y.Z-arm64`. amd64's is now the very image CI tested, not a rebuild
  from its cache; arm64's is built natively on GitHub's arm64 runners when a release is published, and only checked
  to run and print its version (the tests and the full regression run on amd64).

## 0.23.0 (2026-12-18, not released)
Tagged, but its release failed after every check passed: see 0.23.1, which is 0.23.0 plus the fix. Its per-platform
images (`v0.23.0-amd64`, `v0.23.0-arm64`) were pushed; there is no `v0.23.0` image or Release.

## 0.22.0 (2026-12-16)
How the engine is measured, in one place: readers compared on the regression's own books, a fuller record of each
release, and the tools nothing uses any more taken out. No change to how a book is read: every regression book comes
out the same.

- **Removed: `rtlbook lines`, `convert --lines SET` and `convert --edition FILE`** (the set route: a book cut into
  line images for a person to check, then built from the checked lines), with `docs/TRAINING-DATA.md`. Checking
  every line didn't scale and no reader is trained any more: a proofread text compared with the engine's output, and
  `convert --corrections FILE` for the lines that differ, replace it (DESIGN.md §4.11). `report.json` no longer has
  `lines_from_set`.
- **Removed: the scorecard** (`rtlbook bench`, `make bench SET=`, `bench/results.jsonl`, `bench/charts/`): readers
  on 109 checked lines kept outside the repository. The comparison below replaces it; its figures that explain a
  decision are in DESIGN.md §4.5 and §4.10, and its footnotes case is now a test (`tests/test_ground_truth.py`).
- **Readers compared on the regression's books:** `rtlbook regress --readers R1,R2` (`make compare-readers READERS=…
  [BOOK=…] [JOBS=…]`) converts each book that has a checked text and a scan with each reader, in its own work
  folder, and keeps a record a reader in `bench/readers/`, shaped like a release's, with word gaps wrong and what
  the reader is (model, licence, image, language). Baselines, saved pages and release records are left alone.
  On *Buried Alive* 1963, letters and words wrong: ParisaOCR (the default) 0.43%, 8.8%; Ketab OCR 0.37%, 10.1%;
  Bina 0.73%, 11.1%; Tesseract 1.42%, 13.7%. Ketab reads about four times faster and joins more words; why the
  default stays: `bench/README.md`, with the four Farsi charts.
- **`report.json` says more:** the lines read and the book's words (`lines`, `words`), and seconds a page by step
  (`stage_seconds_per_page`: preparing the page, finding the lines, reading them, everything after the OCR), so a
  slowdown can be placed. Pages from the cache aren't timed (`pages_timed`).
- **The release record** (`bench/releases/vX.Y.Z.json`) has each book's lines, words and seconds by step. Dropped
  from it: the mean confidence (each reader has its own scale), the paragraphs changed from the baseline (always 0
  in a release), and the totals of speed, memory and pages below 80 (they move whenever a book joins). Older records
  keep theirs.
- **`rtlbook releases`** (`make bench-page`): the releases' numbers as one page of graphs, a line a book, then the
  readers on the same books, a section a language (`output/releases.html`, not committed).
- **Tomorrow (2006) is scored** in the regression against its checked text: 0.59% letters, 3.3% words wrong.
- **Hezar's and WeightedAI's readers are gone** from the readers image (`make readers`, 2.63 GB → 1.38 GB), with the
  PyTorch only they needed: far behind the others (13% and 37% letters wrong on the scorecard's lines).
- **Docs:** the README is half its length, its detail in `docs/USAGE.md` (every option) and `bench/README.md` (how
  the engine is measured); limits found on scans people converted are in the roadmap.

## 0.21.0 (2026-12-16)
- **Story titles are no longer taken for running heads** (since 0.14.0): in a collection whose stories' titles are
  set in ordinary type, a title alone on its page, or sunk at the top of the story's first page, was left out of
  the text, because the same words head the pages after it. A page's top row is now its edge only where the book's
  pages start (within 4 line heights; the bottom row likewise), so such a title stays and its running heads still
  go. Three Drops of Blood (1962): 8 titles back; Stray Dog (1963): 7; Buried Alive (1963): 6, letters wrong
  against its checked text 414 → 389, words 2,083 → 2,087 (the titles come back as printed, in two words and
  beside ornaments read as words, where the checked text writes three of them as one word). Golestan's running
  heads are removed as before; no other text changed in the regression's books. A title that joins the paragraph
  beside it is not yet made a heading.
- **A person's corrections:** `rtlbook convert … --corrections FILE` takes a JSON list of `{page, bbox, text, was}`
  (the PDF's page, the line's box as in the work folder's `pages/NNNN.json`) and replaces the text of the one line
  each entry matches; empty text leaves the line out. A corrected line is taken as checked, like a set's line (no
  joined words split, no punctuation repaired), while the lines beside it are repaired as before. An entry matching
  no line, or two, or a line already corrected, stops the run, named by page and box; a line now read differently
  from `was` is still corrected and counted. `"heading": true` in an entry makes its line a heading that starts a
  section (a story's title in ordinary type, which isn't found as one); its text may be the engine's own. Not with
  `--lines`; `"add": true` puts a line where the engine found none (a
  title alone on a page it found nothing on, a heading the print lacks): with text, without `was`, its box touching
  no found line.
  `report.json` has the file's SHA-256 and the counts (`corrections`). The regression, the snapshot tests and the
  scorecard never take one.
- **`rtlbook lines` no longer cuts one line as two** where a word in it was found but read as nothing: the hole it
  left between the words read was taken for the wide gap that parts a running title from its page number. A gap now
  counts only as far as the page is blank there. Buried Alive (1963), page 72: the last line, found again after
  Tesseract's layout lost it, is one crop as `convert` finds it, where `convert --lines` set its two halves as a
  couplet inside a sentence; the other 268 crops of 13 pages cut before and after are the same.
- **The regression's data, a folder per book:** `bench/regress/<book>/` holds a book's list entry, baseline, saved
  pages and checked text (`bench/regress/README.md`); `bench/regress-books.json` is gone. A release's record now
  has its checked text's SHA-256, so a text corrected in place is known from one only moved.

## 0.20.0 (2026-12-15)
- **The line finder is pluggable, as the line reader is:** `rtlbook convert --finder` (default `tesseract`, the only
  one yet) picks what finds a scan's lines before a line reader reads them. By itself it changes no line or text.
- **An unknown `--reader`, `--scan-reader` or `--finder` is refused before the OCR**, with the valid names, where it
  stopped with a Python error or was ignored.
- **The full regression reads four books, from a copy of our own:** *Stray Dog* 1963 and *Three Drops of Blood*
  1962 join it. Each book's `url` in `bench/regress-books.json` is now FarsiEPUB's copy of the scan, named by its
  SHA-256, so a file deleted, moved or overwritten at its source no longer stops a release or strands the baselines;
  `source` records where it came from and is never fetched. The search of a Wikimedia Commons file's history for the
  pinned version is gone with it. A missing file or another SHA-256 stops the run, naming the book.
- **Lines Tesseract's layout lost are found again:** on some pages it found no line at all in a row of clean print (a
  paragraph's short last line, a whole line, a story's title, a running head, a couplet), in every page mode. Each row
  of ink that no found line covers is now cut out alone and its lines found there, as a raw line if no layout mode
  finds one; `rtlbook lines` (training lines) finds them too. Charand-o Parand (1962) against Wikisource's proofread
  text: runs of missing words 26 → 8, letters wrong 2.41% → 1.81%; Bustan's pages in the regression: 63 couplets
  more. Every page is read again (the OCR's revision is 2).
- **Buried Alive's checked text is kept in the repository** (`bench/regress/references/`), so the regression depends
  on no published book, with six lines the edition lacked (lost by the engine it was checked from): on it 0.19.0 has
  0.59% of letters wrong, this version 0.46%. When a book's checked text changes, the regression compares its errors
  with the book's baseline, not with the last release's on the other text.
- **Running heads beside a page number:** a page's top and bottom row counts as its edge, not only its topmost line,
  so a section's head set beside the page number leaves the text (Golestan).

## 0.19.0 (2026-12-15)
- **A page after the text** (an "About this book" page, say): `rtlbook convert … --back-matter about.xhtml
  [--back-matter-css about.css]`, or for a finished EPUB, without converting it again, `rtlbook append book.epub
  about.xhtml [--css about.css] [-o out.epub]`. The page is an XHTML document, or only what goes in its body; it is
  added last in the spine and to the table of contents (the nav, and the NCX) under its first heading, its CSS linked
  from that page only. `append` leaves the rest of the book as it was (its text, ids, page list and media overlays),
  replaces a page appended before under the same name, and checks the result with epubcheck.
- **No empty page list:** a book without printed pages (a translation, say) has no page-list nav, which epubcheck
  rejected when empty.

## 0.18.4 (2026-12-15)
- **The version is the tag:** written into the image when it's built (`rtlbook version` prints the tag's, or between
  releases git describe's, such as `0.18.3-2-gabc1234`), so a release makes no version commit. `make tag` tags the
  commit with the dated section once CI has passed on it; then `git push origin vX.Y.Z`. `make bump` is gone.

## 0.18.3 (2026-12-15)
- **Released with `make tag V=x.y.z`, then `git push origin main vX.Y.Z`.** The pushed tag runs CI's pipeline
  (build, then the tests and the full regression), and only if both pass are the image and the Release published; a
  failed tag stays unreleased. The regression's numbers are then committed to main (`bench/releases/`). `make
  release`, its dry run and CI's "Run workflow" with a version are gone.
- **A slowdown no longer stops a release; it's reported,** as on a push: GitHub's runners gave four processor models
  in one day (1.27 to 3.08 s a page for the same code), so speed was rarely comparable. Accuracy still stops a
  release.

## 0.18.2 (2026-12-15)
- **The full regression reads every book with a public scan** (`bench/regress-books.json`: a book joins there, no
  workflow to change), so line finding and cutting are checked on more than one book: *The Blind Owl* (1936, the
  handwritten Bombay edition, from Wikimedia Commons) joins *Buried Alive*. A book with a checked text is scored and
  fails on more errors; the others are measured, and their changed paragraphs reported for a person to judge. Each
  book passes or fails alone; their total (errors summed, seconds over all pages) is reported too, for reading only: a
  total could hide one book's loss behind another's gain.
- **The full regression runs in CI on every push,** beside the tests (about 15 minutes), so a change to line finding
  or reading shows on the push that makes it: more errors fail it, a slowdown and changed paragraphs are reported. A
  release runs it again and also stops on a confirmed slowdown. The workflow to start it by hand (`regression.yml`) is
  gone; `rtlbook regress --bench` takes `--speed-reported`.
- **CI is one pipeline, a release its last stage:** build (once), then test and regression side by side, then, only
  when started with a version (`make release`, or Actions → CI → Run workflow), release. Its write access is the
  release stage's alone, and no push cancels a release run. `release.yml` is folded into `ci.yml`.
- **A scan on Wikimedia Commons stays the version pinned:** if the file is overwritten there, the download takes
  the kept version with the named SHA-256 from its history, instead of stopping the release.

## 0.18.1 (2026-12-14)
- **A release is one GitHub Actions run** (`make release V=x.y.z`, or Actions → Release): the version set and its
  section here dated, the tests, then the full regression; only if all of it passed, the commit "rtlbook x.y.z", its
  tag (both pushed at once), the image and the GitHub Release, its notes with the regression's numbers. A stopped
  release leaves main, the tags and the registry as they were; `DRY_RUN=1` tries all of it but the push.
- **Each release's numbers are kept in the repository** (`bench/releases/vx.y.z.json`), and the next release is
  compared with them. A page 30% slower, or 30% more memory, than the last release on the same processor (50% over
  the first, or the last accepted), read twice, stops a release unless `ACCEPT_SLOWER="why"` accepts it; on another
  processor they aren't compared, and the notes say so. `rtlbook regress --bench` takes `--previous bench/releases`
  and `--accept-slower`.
- **The checked text is pinned** by its SHA-256 (`reference_sha256` in `bench/regress-books.json`), as the scan is:
  a changed one stops the regression until it is re-baselined, instead of shifting the error counts.

## 0.18.0 (2026-12-14)
- **Tested in two layers:** the snapshot tests (the public-domain books from their saved pages, against their
  baselines) are part of `make test` and CI's tests on every push; before each release, the full regression on GitHub
  reads *Buried Alive* (1963) from its public scan on 2 CPUs, scores it against its checked text and measures it
  (`rtlbook regress --fetch --bench ocr-bench.json`, `.github/workflows/regression.yml`). `make tag` (and so `make release`) runs it and tags
  only if no more letters or words are wrong than in the last release; the Release carries its `ocr-bench.json`.
- **One command to release:** `make release V=x.y.z` bumps, dates the version's section here, commits, pushes and
  waits for CI, runs the full regression, tags and pushes the tag. CI's release job refuses a tag whose commit has
  no full regression that passed.
- **Scorecard:** Bina 0.4 Microscopy measured (`rtlbook bench --reader bina`, the readers image only); not used, its
  weights being CC BY-NC 4.0 (docs/ROADMAP.md). The page marks the readers rtlbook ships.

## 0.17.1 (2026-12-14)
- **A footer repeated on many pages is no footnote.** A line in the margins of most pages, such as a download site's
  address stamped at the foot of a scan, which ParisaOCR reads (Tesseract skipped it), was taken into the footnotes:
  as a note of its own, added to the page's real notes, or, with a rule low on the page, with the text's last lines
  pulled into a note beside it. Footnotes are now looked for without such lines, which are then removed as page
  furniture. A short note repeated page after page ("1 - the same") stays a note. Of the regression books only
  Masnavi changes: its running footer had been added to two notes and read as half a couplet.
- **Faster in a container:** `-j` defaults to the CPUs rtlbook may use, a container's limit included
  (`docker --cpus 2`: 2 pages at a time, not as many as the machine has CPUs), and each page's line reader gets its
  share of them. Buried Alive 1963 (118 pages) at `--cpus 2` on an 8-CPU machine: 730 s → 322 s, the text the same.
- **Scorecard:** Ketab OCR's reader measured against ParisaOCR (`make readers`, `rtlbook bench --reader ketab`);
  not used, the numbers in docs/ROADMAP.md. The readers image builds again (Hezar's `requests`).

## 0.17.0 (2026-12-12)
- **A work folder's cached pages belong to their PDF.** The folder remembers the PDF's digest: another PDF with the
  same name, or a better scan of the same book, is read again instead of quietly giving a book built from the old
  pages. The cache key is now one `OCR_REVISION` plus what read the lines, by name and version (ParisaOCR's model,
  Tesseract and its language models by digest), so a new reader or model never reuses old pages; every page is read
  once more after this update.
- **An interrupted run no longer breaks the next one:** a cached page is written whole or not at all, an unreadable
  one is read again, and a page that fails keeps the pages that finished after it, so a rerun reads only the rest.
- **Footnotes in the work folder:** `paragraphs.txt` marks each note as `[^N]` where it stands, and `notes.txt` holds
  the notes' text. `make regress` compares them too, so a change to notes no longer passes CI unseen.
- **Checks up front:** a `--cover` that isn't PNG or JPEG is refused before the OCR starts (exit code 2), and
  `--edition` warns about keys it doesn't know and lines it can't find.
- **A note's mark at a line's end** no longer hides that line's full stop from the check for a repeated «.
- **Inside, with no change in output** (`make regress` the same on all six books, the scorecard unchanged): the steps
  after OCR in one place for `convert` and the scorecard; `text.py` split into punctuation, page furniture and verse;
  shared character tables written once; invisible characters in patterns written as escapes. ParisaOCR's model name
  is asked of a process of its own, so the page workers never fork from one that has loaded it.

## 0.16.1 (2026-12-12)
- **A short running head misread by one letter is removed.** Heads of 3–5 letters (a story's title, "تجلی") had no
  allowance for OCR variants, so one read with a letter wrong ("نجلی" beside its page number) stayed in the text and
  joined the next paragraph. Now a one-letter difference is allowed for them only on the page's outermost top or
  bottom line, and only when it carries a page number, so a line of text is never taken for one. Against 0.16.0: eight
  books the same paragraph for paragraph; the rule drops exactly one line in them and Stray Dog, that head.
- **Stray Dog 1963 joins the regression books** (`bench/regress-books.json`, pages 9–167, 159 saved pages for CI;
  Hedayat d. 1951, a reprint with no editor): 381 paragraphs, its misread head on printed page 115 now covered.

## 0.16.0 (2026-12-11)
- **`rtlbook regress` (`make regress`): the engine against its own last output.** Converts a fixed set of books
  (public-domain ones in `bench/regress-books.json`, others in `input/regress-books.json`), compares each with its
  baseline, its counts and each paragraph's fingerprint (a hash: no book text in git), and writes
  `output/regress/report.html`, every changed paragraph's old and new text side by side; it fails while anything
  differs. `make regress SAVE=1` saves the run as the baseline. Against 0.14.1, seven books: an exported book and a
  typed one unchanged; the couplet books' changes as meant (Golestan 1937, 31 pages: 10 paragraphs before, one of
  12,824 letters, now 105, with its 12 حکایت titles; Bustan: 696 couplets); and what led to the fix below.
- **A book a person has checked is scored too:** its checked text named as `reference` (FarsiEPUB's published
  *Buried Alive*, fetched from farsiepub.org, never kept in git), `make regress` reports letters and words wrong
  against it and fails if either gets worse. *Buried Alive* 1963, pp. 9–126: 0.44% of letters wrong, the same in
  0.14.1 and 0.16.0 (identical paragraphs).
- **The regression check runs in CI**, from the public-domain books' saved pages (`bench/regress/pages/`: 377
  pages of five books, their OCR results as JSON, public domain only): any change to their output fails the build.
  `convert` takes a folder of saved pages (`source.json` and `pages/`) in place of the PDF; `make regress-pages`
  saves them again after an OCR change.
- **Slivers and specks: words of a line are never dropped.** 0.15.0 dropped any small line read with confidence
  under 30; checked against 0.14.1 on four whole books, two cases went wrong. A paragraph's one-word last line whose
  box Tesseract's layout cut short (read as nonsense, but ending the paragraph) went, and the paragraph ran into the
  next (Three Drops 1962, p. 142). And on a handwritten page a word Tesseract cut from its line, beside the rest of the
  row, would go. Now such a line is dropped only where it lies between the rows of text, outside the text column (a
  frame), or within another line's box (that line's own letters, found twice: all of 0.15.0's drops on a handwritten
  book were these, or nonsense); one in a row of text, or starting at the column's right edge where lines start,
  stays. Against 0.14.1: Darya (60 pages) and Tomorrow (11) the same paragraph for paragraph; Blind Owl 1936 (40
  pages) 32 nonsense or duplicated fragments gone, a sentence no longer cut at a page turn; Three Drops 1962 (177)
  the same but for its list of the author's works, where a work's title and its place and year are now two lines (one
  read as a couplet, one as a heading; three words found that were missing).

## 0.15.0 (2026-12-11)
- **Couplets set in two columns are laid out as couplets:** a book of verse printed two half-lines to a line (a
  couplet's right half, a gap, its left half) came out as prose, every couplet run into paragraphs of 40 to 70
  lines. Two lines side by side, each between a sixth and half of the text column wide, about as wide as each other,
  the gap between them in the column's middle, are a couplet; one with no couplet next to it must be more alike and
  read with confidence, so a prose line cut in two isn't one. Couplets in a row make a poem, across pages; a line
  alone in one of a page's verse columns, next to a couplet, is a half-line whose other half wasn't found; a short
  line centred over the couplets is a title (a حکایت): verse has no sentence ends, so titles over it were never
  found. Saadi's Bustan (a 2004 typesetting, 41 pages): 695 couplets in 34 poems, 31 titles; typed novels, about
  37,000 paragraphs: 1 couplet (a prose line cut in two).
- **Couplets in the EPUB:** a poem is `<div class="poem">`, each couplet `<p class="b">` with its half-lines
  `<span class="m1">` and `<span class="m2">` (Ganjoor's names). On a wide screen one couplet to a line, two columns
  as wide as the poem's longest half-line, centred, each half filling its column as printed; on a narrow one the
  halves stacked, no indent, a gap between couplets. A reader without the CSS shows each couplet on one line.
  `report.json` counts `poems` and `couplets`.
- **Couplets' gaps are found:** Tesseract's layout often gives a whole half-line as one word, so a line has one or
  two gaps and no usual word spacing to compare with; such a gap needed to be twice the line's height to split the
  line, and printed gutters are 1.2–1.5 times. Now a gap wider than the line is high counts (the lines' gaps must still
  line up down the page). Masnavi, 8 pages: 59 lines split before, 164 now; Bustan 112, now 164; prose books
  unchanged. Pages read before are read again (the cache key changed).
- **Slivers and specks are dropped:** a "line" under 40% of the book's usual line height (the tails of the letters
  above) or narrower than that height (a piece of an ornamental frame, a smudge), read with confidence under 30 and
  without digits (a page number is short too), was read as a word. Bustan: 4 on 41 pages; a framed Golestan: 125 on
  16; typed novels: 2 to 33 a book, each of 0–2 letters. `report.json`: `slivers_dropped`.

## 0.14.1 (2026-12-07)
- **No cover page:** the cover is the package's cover image (`cover-image`, `<meta name="cover">`), and the book
  opens on its title page. The SVG cover page showed blank in some readers, and reading apps take the cover from
  `cover-image` anyway; the navigation never pointed at it.

## 0.14.0 (2026-12-03)
- **Running heads that change by section are removed:** a book that heads its pages with the chapter's name (and its
  subject on the facing page), a new head for every chapter, had them left in the text: no one head was on enough of
  the book's pages, and on deep-margined scans they sat below the top 15%. A short line at a page's top or bottom that
  repeats, read with OCR's variants, on 3 pages or more within a stretch (each within 4 pages of the one before) is
  a head; a chapter's title in big type stays. Golestan 1937: 67 heads left before, 3 now.
- **Footnotes are found and taken out of the text:** a page's foot is its notes when two of three signs agree: a
  printed rule above it, smaller type, and a note's start ("۳ - ..."). The page model has the page's rules and its
  notes (`rules`, `notes`); `pages.txt` shows a page's notes under its text. Golestan 1937: notes found on all 202
  of its 207 text pages that have them; lines starting like a note left in the text, 277 before, 3 now (running heads,
  removed later). Each block is split into its notes at their numbers, which run on from 1 on each page (OCR's
  misreadings of a number or its dash accepted only as the next number): 1,057 notes, 34 numbers missing from pages'
  runs. A note's mark in the text, digits OCR read by a word, is found where the page has a note with that number:
  866 of 1,057 notes have theirs.
- **Footnotes in the EPUB:** a note's mark is a raised number linking to its note (`epub:type="noteref"`), and each
  chapter ends with its notes (`<aside epub:type="footnote">`), each linked back to its mark; a note whose mark
  wasn't found stays with its page's chapter, without links. Thorium and other Readium-based readers show a note on
  its mark. Golestan 1937: 1,078 notes, 864 linked both ways, epubcheck valid; books from checked lines (`--lines`)
  too. `report.json` counts them (`notes`, `notes_with_a_mark`).
- **The scorecard measures footnotes:** five Golestan pages with their notes and marks marked by hand
  (`tests/data/golestan`); `rtlbook bench` scores notes found and marks after the right word (`--notes`): 28 of 29
  notes, 25 of 30 marks, nothing extra. A note number read twice with a gap before it fills the gap (۶، ۸، ۸).
- **The lines under a page's foot rule are found again on their own:** Tesseract took the rule and the line under it
  for a picture and lost the line (the first line of a page's notes); the strip under the rule is laid out alone, and
  the widest reading of it kept. Golestan: 5% more letters read there, the text above unchanged. Pages read before
  are read again once (the OCR cache key changed).

## 0.13.0 (2026-12-02)
- **One form of the ezafe after heh:** a book's text always has heh + hamza above (U+0647 U+0654), never U+06C0.
  ParisaOCR's lines had U+06C0 and checked or Wikisource text the other, so a book from a set mixed the two (Three
  Drops 1962: 241 and 238); some fonts have no U+06C0 (DejaVu Sans), so a reader falling back to one drew half the
  ezafes wrong. Readings are compared in the same form.
- **« repeated at the start of every line of verse or a long quotation is dropped:** old type sets « at each line's
  start and closes the quotation once; inside a paragraph, a line's « goes when the line before opened the same
  still-open quotation and didn't end a sentence, and the run of such lines goes on until the quotation closes or
  the paragraph ends (or is three lines or more). Dialogue turns, a quotation over several paragraphs (each opening
  with «, as printed) and a letter's greeting keep theirs; no » is ever added. Three Drops 1962: 19 of 453 « dropped,
  in the book's verse and songs; OCR'd books and checked sets alike.
- **Verse keeps its lines:** lines of verse set in prose (indented or centred, short) were run together into one
  paragraph. Where a line joins the next and both are set apart from the text column (short at its left edge, inset
  from its right, against their own page's column), the line break stays: `<br/>` in the EPUB, the paragraph and its
  one id as before; a paragraph made only of such lines is `<p class="verse">` (indented, aligned to the start, not
  justified). Prose lines after a paragraph's first start at the column's right edge, so prose is untouched. Three
  Drops 1962: 27 passages of verse, 28 paragraphs set as verse; typed novels and the ground-truth books: none.
  Couplets set side by side stay as before.
- **Marks a caller put in the text don't hide a sentence's end:** private-use characters (an annotation copy's
  spans) at a line's end or start are passed over when a line is checked for a sentence's end or a dialogue dash;
  before, a line whose last mark (» or .) came before one didn't end its paragraph (Three Drops 1962's annotation copy: 678
  paragraphs, 694 now).

## 0.12.2 (2026-11-14)
- **A Persian comma read as a Latin `,` is a Persian comma again:** in some typed books OCR reads `،` as `,`; a `,`
  with Persian before it and Persian or the line's end after it becomes `،` (numbers such as `۱,۰۰۰` and Latin text
  keep theirs; off for checked lines). On an exported story, 51 of 85 commas were Latin; 2 are left, after a full stop.
- **A ready-built image:** `ghcr.io/ardeshirj/rtlbook:v0.12.2` (the `core` image, linux/amd64), published by CI
  with the release, to pull instead of building; it carries the Tesseract models' license too (README, "The
  published image"). 0.12.2 was released again for it, the same day, from the later commit.

## 0.12.1 (2026-10-21)
- **A story's own running header is removed:** in a collection, the story's title printed over every other page of
  that story was left in the text (too few of the book's pages to count as a header). A heading is never removed, and
  a line that only mentions a header's words is kept.

## 0.12.0 (2026-10-21)
- **Every paragraph and heading in the EPUB has an id,** its first line's: a set's line id for a book from checked
  lines (`p057-17`), else its page and line (`p057-03`). Stable across rebuilds, for links, corrections and timings.

## 0.11.1 (2026-10-21)
- **A fine-tuned ParisaOCR model reads under its own name:** the export (`docker/parisaocr_onnx.py OUT_DIR MODEL
  NAME`) writes the name into the model file's metadata, and results (`report.json`, `rtlbook:read-by`, a
  scorecard) carry it; before, any model in `RTLBOOK_MODELS` was named as the stock one.

## 0.11.0 (2026-10-20)
- **A verb broken at a line's end is whole again in the EPUB:** a line ending in `می-` or `نمی-` (the print breaking
  a verb after its prefix) joins the next line without the dash, with a half-space, instead of keeping the dash and
  a space.

## 0.10.0 (2026-10-19)
- **Books from checked lines trust their text:** no OCR clean-ups (a real closing » was turned into a comma when its
  « was in an earlier paragraph), and a dialogue line opened mid-sentence at a line break no longer starts a
  paragraph.
- **Editions:** `"quotes": "paired"` keeps only quotes that open and close in one paragraph; a chapter can bring its
  `title` where the printed one isn't a usable line.
- **Training data:** rules 4 and 5 reworded (no new version): a crop with two lines or a cut line that holds print
  is unsure, with the print typed, so a book keeps it; can't use is for no print worth keeping.

## 0.9.0 (2026-10-19)
- **An edition can change the book's text** (`replace` in `--edition`: regex patterns and what each becomes, applied
  to each line), for editorial choices such as an old typesetting of dialogue; the set keeps the print.
  `report.json` counts the changes (`lines_from_set`: `replaced`).
- **No space between a comma and a closing mark:** 0.8.0's comma fix added one back where a paragraph has quotes
  (`،»` became `، »`).

## 0.8.0 (2026-10-19)
- **`convert --lines SET` builds a book from a checked set of lines** instead of OCR: each line keeps its box and
  takes the set's text (checked, else agreed, else an unsure best guess; skipped lines left out), and everything
  after reading runs as for OCR. `--edition` names the lines that start chapters and the lines to leave out;
  `--no-cover` leaves the cover out, and a cover from a scan stored in strips now fits the screen.
- **Half-spaces as Farsi is spelled today** before five endings and after mi-/nemi-/bi- (`--no-half-spaces` turns
  it off; `report.json`: `half_spaces_made`).
- **Marks against their words:** no space before `. ؛ : ؟ ! »`, none after `«`, also across a line break. Old type
  often sets a gap there; in the EPUB it was a stray space where a line could break.
- **Training data:** the transcription rules' version 3 (marks against their words, whatever gap the type leaves),
  which `rtlbook lines` stamps on new lines; a line can be `agreed` (two independent readings, in a frozen version);
  `summary.json` lists its lines' rules versions; `examples.json` (per-book crops for the rules) is no longer part of
  the format.

## 0.7.0 (2026-10-16)
- **Scans are read by ParisaOCR's model** (Apache-2.0), run by ONNX Runtime inside the image (675 MB, from 550; no
  PyTorch). On the 1932 test pages 0.3% of letters are wrong, against 8.7% in 0.6.0; on a 1963 printing and three
  modern editions it was judged right far more often than Tesseract. About five times slower than Tesseract on a
  scan (5–6 s a page on one core). `--scan-reader tesseract` keeps scans on Tesseract.
- **A scan's lines are found by Tesseract's layout analysis and read one by one** (the reader slot, `--reader`,
  default `auto`): exported PDFs keep Tesseract's whole-page call, unchanged. `--reader page` reads a scan's whole
  pages as 0.6.0 did.
- **Words run together in scans are split** after a letter that never joins the next, with word lists built into the
  image (Tesseract's own and Lilak's); `--no-split-joined` turns it off, and `report.json` counts them.
- **The EPUB says how it was made:** `rtlbook:version`, `rtlbook:document`, `rtlbook:lines-found-by` and
  `rtlbook:read-by` in its package metadata.
- **`report.json`: `engine`** (rtlbook's version, scan or exported, what found and what read the lines) replaces
  `ocr_engine`, which named Tesseract whatever read the book. ParisaOCR's confidence is put on Tesseract's scale,
  so `mean_confidence`, the low-confidence warning and `--min-line-conf` mean the same as before.
- **`rtlbook bench`**, the scorecard: line readers on a set's checked lines, whole pages and an exported PDF, saved
  per run to `bench/` (`make bench`; the other readers in `make readers`).

## 0.6.0 (2026-10-12)
- **`rtlbook lines`** cuts a book's pages into training lines for checking (`docs/TRAINING-DATA.md`): what
  `tools/transcribe/prepare.py` did, now a command released with rtlbook's versions, so a set can be cut by a known
  version. `lines.json` records it (`engine`). `tools/transcribe/prepare.py` is gone.
- **Suggestions come in one order on every run:** words that rank the same are listed alphabetically (they followed
  an order that could change between runs).
- **Transcription rules version 2:** two words printed with no gap get a space (version 1 read as a half-space); the
  aim comes first: type what the ink shows. New lines are stamped `rules: 2`.

## 0.5.0 (2026-10-08)
The first tagged version.
- **EPUB 3 is the only output**, made for reading systems built on Readium, such as Thorium Reader. The `kfx`
  command and calibre are gone: converting for a device (Kindle, Kobo) is out of scope.
- **Exported Persian PDFs** convert end to end; scans convert with more errors and aren't supported yet.
- The status is early, no longer a proof of concept.

## Versions and releases

The same pattern as FarsiEPUB's (2026-11-14: this file was docs/VERSIONS.md); since 0.18.4 the number is only the
tag, as there.

### When the version changes

- **A new middle number** (0.5.0 → 0.6.0) for a change in what rtlbook produces or how it's used: a new kind of
  book supported, a change to the EPUB, a command or option added, removed or renamed.
- **A new last number** (0.5.0 → 0.5.1) for a fix that doesn't change any of that.
- **No change** for docs and experiments.

While the version is below 1.0, any release may break how rtlbook is used; its section above says how.

### Where the number is

Only in the tag. `make build` writes `git describe`'s version into the image (`RTLBOOK_VERSION`: `0.18.4`, or between
releases `0.18.4-2-gabc1234`), which `rtlbook version` prints; a tag's CI build writes the tag's. `pyproject.toml`
says `0` and `src/rtlbook/__init__.py` reads the image's, so no file is edited to release and there's no version
commit.

How to release: the README's "Versions" section.
