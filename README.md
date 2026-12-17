<p align="center">
  <img src="docs/brand/rtlbook-logo-by.svg#gh-light-mode-only" alt="RTLBook, by FarsiEPUB" height="72">
  <img src="docs/brand/rtlbook-logo-by-dark.svg#gh-dark-mode-only" alt="RTLBook, by FarsiEPUB" height="72">
</p>

<p align="center">
  The engine behind <a href="https://farsiepub.org/">FarsiEPUB</a>.<br>
  It turns RTL PDFs into EPUB books, Farsi first.
</p>

<p align="center">
  <a href="https://github.com/ardeshirj/rtlbook/actions/workflows/ci.yml"><img src="https://github.com/ardeshirj/rtlbook/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"></a>
  <a href="https://github.com/ardeshirj/rtlbook/releases/latest"><img src="https://img.shields.io/github/v/release/ardeshirj/rtlbook" alt="Release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-blue" alt="License: Apache-2.0"></a>
</p>

## Why it exists

Most Farsi books on a screen are PDFs: pages fixed at the printed size, too small to read on a phone or an e-reader, and
their stored text is rarely usable (wrong character codes, words in reversed order, missing spaces), so they can't be
searched or reflowed either.

RTLBook reads every page of a PDF and builds the book again as text: words that join, lines that run right to left,
chapters you can jump to. It handles PDFs exported from a word processor and scanned books; scans are read with
ParisaOCR's model and work well on the few measured so far. More kinds of print, and Arabic, Urdu and Hebrew, are on the
[roadmap](docs/ROADMAP.md). How it works: [docs/DESIGN.md](docs/DESIGN.md).

It is part of [FarsiEPUB](https://farsiepub.org/), which converts Farsi PDFs to EPUB online, free, and keeps a library
of public-domain Farsi classics; RTLBook makes every one of those books. This repository is for developers and publishers
who want to run the conversion themselves.

> **Note:** This project was designed and written by **Claude Opus 5.5** (Anthropic) in
> [Claude Code](https://claude.com/claude-code). See [Credits](#credits).

## Quick start (Docker)

You need [Docker](https://docs.docker.com/get-docker/) and a Farsi PDF. Build the image once, put the PDF in `input/`,
convert it, and open `output/<name>.epub` in [Thorium Reader](https://thorium.edrlab.org/) (Windows, macOS, Linux) or
another reading app built on Readium. To try
it without installing anything, convert the PDF on [FarsiEPUB](https://farsiepub.org/) instead.
No Farsi PDF at hand? Save any Farsi document as a PDF from a word processor: that is the kind RTLBook reads best.

```bash
# Get the code; every command below runs from this folder
git clone https://github.com/ardeshirj/rtlbook.git
cd rtlbook

# Build the Docker image (make build; `make` lists the other commands)
docker build -f docker/Dockerfile -t rtlbook:dev .

# Create input/ and output/, then put your PDF in input/
./rtlbook init

# Exported PDF or scan? Right script?
./rtlbook inspect input/book.pdf

# Convert to EPUB → output/book.epub
./rtlbook convert input/book.pdf --title "…" --author "…"
```

`./rtlbook` runs the CLI in Docker. **Only this repository folder is shared with the container**,
so the tool can't see or change anything else on your machine. Input PDFs must therefore be inside the
repo. Copy them into `input/`, since a path like `~/Downloads/book.pdf` isn't visible to it. Paths work
the same inside and outside the container, relative or absolute, including when you run from a
subfolder. Running it from outside the repo stops with an error. Your local `src/` is mounted too, so
code changes apply without a rebuild.

## The published image

Since 0.13.0, each release `vX.Y.Z` is also a ready-built image (Linux, amd64), so you can pull it
instead of building: `ghcr.io/ardeshirj/rtlbook:vX.Y.Z`, the `core` image above. A version's image never changes;
its digest, for pinning, is in the release's notes on GitHub, or ask the registry for it.

```bash
docker pull ghcr.io/ardeshirj/rtlbook:vX.Y.Z
docker buildx imagetools inspect ghcr.io/ardeshirj/rtlbook:vX.Y.Z   # its digest (sha256:…)

# Convert book.pdf in this folder → output/book.epub
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD":/work ghcr.io/ardeshirj/rtlbook:vX.Y.Z \
  convert book.pdf --title "…" --author "…"

# Or with ./rtlbook in a clone checked out at that tag
RTLBOOK_IMAGE=ghcr.io/ardeshirj/rtlbook:vX.Y.Z ./rtlbook convert input/book.pdf
```

What the image carries, each with its license beside it: rtlbook (Apache-2.0, `/app`), Tesseract's `tessdata_best`
models (Apache-2.0, `/opt/tessdata`), ParisaOCR's model (Apache-2.0, `/opt/models/parisaocr`), Lilak's word list
(Apache-2.0, `/opt/words`), the Parastoo font (SIL OFL 1.1, `/opt/fonts`), epubcheck and its libraries (BSD-3-Clause,
MIT, MPL-2.0, W3C; `/opt/epubcheck/licenses`), Python packages (MIT, BSD, Apache-2.0, ISC), and Debian 12 packages
(Tesseract, Leptonica, OpenJDK and the base system: Apache-2.0, BSD, GPL-2.0 with the Classpath exception, GPL and
others; `/usr/share/doc/*/copyright`, their sources in Debian's archive).

## Limitations

What has been verified:
- 8 Persian novels (3,231 pages, born-digital PDFs from Word, pdfFactory, iText and others) converted to
  EPUB 3 that passes epubcheck.
- Apple Silicon Mac (M2) with Docker Desktop, and linux/amd64 on GitHub's runners (CI and the full regression).

Not yet done or known to be weak:
- **Scans and accuracy are measured on few books so far:** on hand-checked pages of a 1932 letterpress scan, 0.3% of
  letters are misread (Tesseract alone: 6–8%); on a whole 1963 printing against its checked text, 0.46% of letters and
  8.8% of words; an exported story against its own stored text, 0.5%. Typewriters aren't measured; ornamental frames
  and very close lines can still turn into junk lines; a scan takes about five times as long as an exported PDF
  (about 5–6 s a page on one core).
- **Persian only:** Arabic, Urdu and Hebrew are on the [roadmap](docs/ROADMAP.md), not built.
- **Known OCR quirks:** in some bold fonts, `!` without a following space is read as `ا`, which merges
  words. Front pages (catalogue records, site banners) can come out as junk text.
- **Titles and authors** are read from the title page when it has them in text; check what `convert`
  reports and pass `--title`/`--author` when it's wrong or missing.
- **No interface but the CLI here.** FarsiEPUB runs the same engine as a free converter online.

See [DESIGN.md](docs/DESIGN.md) for the dated decisions and measurements, and
[ROADMAP.md](docs/ROADMAP.md) for what's next.
Practical lessons and troubleshooting (OCR, EPUB, Docker on macOS) are in [LESSONS.md](docs/LESSONS.md).

## How changes and releases are checked

Four layers, the last one gating each release:

| Check | Runs | Reads | Fails on |
|---|---|---|---|
| **Tests** (`make test`) | Every push (CI) | Made-up sentences; hand-checked pages | A broken rule, or lower accuracy |
| **Snapshot tests** (in `make test`) | Every push (CI) | 6 public-domain books, saved OCR | Any changed paragraph, heading, couplet or note |
| **Regression** (`make regress`) | Before and after an OCR change | The same books from their PDFs, plus local ones | Any change, until a person accepts it |
| **Full regression** | Every push (CI), and in each release before anything is pushed | Every book with a public scan (*Buried Alive* 1963, *The Blind Owl* 1936, *Stray Dog* 1963, *Three Drops of Blood* 1962) from its PDF, line finding included | More errors in a scored book (a slowdown only reported) |

The full regression reads the books from their scans, so it sees what the saved pages can't: line finding, cutting
and reading. It fails on more errors, which in a release means nothing is committed, tagged or published; a
slowdown and changed paragraphs are reported (speed only between runs on the same processor: GitHub's vary).
Each release's numbers are kept in `bench/releases/vX.Y.Z.json` and on its GitHub Release (0.18.0: 0.44% of letters
and 8.8% of words wrong); `make bench-page` graphs them release by release, a line per book
(`output/releases.html`). Readers are compared on a separate scorecard ([bench/README.md](bench/README.md)).

CI is one pipeline ([Actions → CI](https://github.com/ardeshirj/rtlbook/actions/workflows/ci.yml) draws it); each
stage runs only if the ones before it passed. Every push runs the first three; a pushed version tag runs all four:

1. **build:** no book files in git; the image built once (on a tag, also: the tag is the version in the code, with
   its CHANGELOG section, and no image for it yet).
2. **test:** the tests and snapshot tests.
3. **regression,** beside test: each book with a public scan read from its PDF, against the last release in
   `bench/releases/`. More errors in a scored book stop it; a slowdown is reported.
4. **release,** on a version tag only: the image and the GitHub Release, then the regression's numbers kept on main
   as `bench/releases/vX.Y.Z.json`.

On a tag, a failed check publishes nothing: fix it and release the next version.

## Folders

| Folder | What goes there | In git? |
|---|---|---|
| `input/` | PDFs to convert. Copy them here, because the container can only see the repo folder | No, fully ignored |
| `output/` | Results: `<name>.epub`, plus `<name>.rtlbook/`, the per-book work folder | No, fully ignored |
| `output/<name>.rtlbook/` | OCR cache (`pages/*.json`), `pages.txt`, `paragraphs.txt`, `notes.txt`, `report.json`, `epubcheck.txt` | No |

`./rtlbook init` creates both folders (`convert` also creates `output/` if it's missing). Books can be
copyrighted or private, so the folders and everything in them are git-ignored and never committed.
`convert` writes to `output/<pdf name>.epub` unless you pass `-o`. It reuses the OCR cache in
`output/<name>.rtlbook/`, so re-running with different text or EPUB options takes seconds.

Convert a whole folder:

```bash
for pdf in input/*.pdf; do
  ./rtlbook convert "$pdf"
done
```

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
| `--reader tesseract` | Read a scan's lines with Tesseract instead of ParisaOCR: five times faster, many more letters wrong (default `auto`: a scan's lines cut and read one by one by ParisaOCR, an exported PDF's whole pages by Tesseract; `page`: whole pages in one Tesseract call) |
| `--scan-reader tesseract` | With `--reader auto`, read a scan's lines with Tesseract instead of ParisaOCR; exported PDFs keep Tesseract's whole-page call |
| `--finder tesseract` | What finds a scan's lines before a line reader reads them (default and, so far, the only one: Tesseract's layout analysis); not used with `--reader page` |
| `--no-split-joined` | Keep words run together as read (scans only; see below) |
| `--cover IMAGE` | The cover, a PNG or JPEG (default: the largest image on page 1) |
| `--no-cover` | No cover image |
| `--lines SET` | Build from a checked set of lines (`rtlbook lines`' format, docs/TRAINING-DATA.md) instead of OCR |
| `--corrections FILE` | A person's corrections of lines the engine read (see below); not with `--lines` |
| `--no-half-spaces` | Keep the spaces before endings and after prefixes as read (see below) |
| `-o PATH` | Output EPUB (default `output/<pdf name>.epub`) |
| `--work DIR` | Work/cache folder (default `output/<name>.rtlbook/`). Re-runs reuse per-page OCR results |

What `convert` does automatically:
- **OCRs every page.** The text stored inside Persian PDFs is rarely usable as is: wrong character codes, words in reversed (visual) order, missing spaces. On an exported story whose stored text could be rebuilt, OCR still got over 99% of letters right.
- **Cleans up OCR:** Persian letters and digits, commas read as `»`/`ء`, mirrored parentheses, stray marks, and **running headers/watermarks** repeated on many pages.
- **Reads a scan's lines with ParisaOCR's model** (Tesseract finds the lines); an exported PDF's pages with Tesseract.
- **Splits words run together** in scans of old type, where the gap after a letter that doesn't join the next is a hair wide (`ورفتم` → `و رفتم`), using word lists; `report.json` counts them (`joined_words_split`).
- **Puts half-spaces where today's spelling has them**, before the plural `ها`, `تر`/`ترین` and a few endings, and after the prefixes `می`/`نمی` and `بی` (`می رفت` → `می‌رفت`), so the word doesn't break across lines and search finds it; `report.json` counts them (`half_spaces_made`).
- **Takes a person's corrections** (`--corrections FILE`): a JSON list of `{"page": 72, "bbox": [362, 2869, 1707, 2941], "text": "…", "was": "…"}`, the PDF's page and the line's box as in the work folder's `pages/NNNN.json`. Each entry replaces the text of the one line whose box it matches (overlapping it by half or more); empty text leaves the line out; `was`, optional, is the reading that was corrected; `"heading": true`, optional, makes the line a heading that starts a section (a story's title in ordinary type isn't found as one; `text` may then be the same as `was`). A corrected line is taken as checked, like a set's line: no joined words split in it, no punctuation repaired. An entry that matches no line, or two, or a line another entry corrects, stops the run and is named by page and box; a line now read differently from `was` is still corrected and counted. `"add": true` puts a line where the engine found none (a title alone on a page it found nothing on, a heading the print doesn't have): it needs text, takes no `was`, and its box may not touch a found line's. `report.json` records the file's SHA-256 and the counts (`corrections`: applied, read differently from `was`, dropped, headings, added); the page cache stays the engine's own reading.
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

`output/<name>.rtlbook/` keeps `pages/*.json` (per-page OCR with boxes and confidence),
`pages.txt`, `paragraphs.txt` (a note's mark as `[^N]`), `notes.txt` (the footnotes, each with its page and
number), `report.json` and `epubcheck.txt` for review.

## Measuring OCR accuracy

`eval` compares OCR output with a correct text of the same pages, e.g. hand-corrected. Spelling conventions that differ between
an old printing and a modern transcription (Arabic `ي`/`ك`, digits, half-spaces, vowel marks) count as
equal.

```bash
./rtlbook eval output/book.rtlbook output/ref.txt --pages 24 --diff output/diff.txt
```

It reports the character error rate (CER, spaces ignored), the word error rate (WER), how many reference
words appear anywhere in the OCR text, and a CER that matches each reference line to its closest OCR line.
When the last two are much better than the first, the words were read correctly but in the wrong order,
which is a layout problem (e.g. two-column verse) rather than misread letters. A reference longer than
the pages (a whole chapter for a page that shows only its end) is trimmed to the part the OCR covers.

## Training lines

`lines` cuts pages of a book into one image per text line, with what OCR read and its uncertain words, for a person
to check; the checked lines become ground truth and training data for the line readers. The format, the rules for checking
and how test lines are kept out of training: [docs/TRAINING-DATA.md](docs/TRAINING-DATA.md).

```bash
./rtlbook lines input/book.pdf --pages 30,54 --split test --out lines/book --common words.txt
./rtlbook lines input/book.pdf --pages 1-29,31-53 --split train --out lines/book --common words.txt
```

## Versions

`rtlbook version` prints the version: a release's tag `vX.Y.Z` (without the v), written into the image when it's built,
or between releases git describe's (such as `0.18.3-2-gabc1234`). What changed in each version, and when
the version changes: [CHANGELOG.md](CHANGELOG.md).

### How to release

Write the version's section at the top of [CHANGELOG.md](CHANGELOG.md) as `## 0.6.0 (unreleased)` while it grows (it
becomes the release's notes); to release, date it (`## 0.6.0 (2026-12-15)`), commit and push it, and once CI has
passed on it:

```bash
make tag V=0.6.0 NOTE="What changed"   # NOTE is optional
git show v0.6.0                        # check it
git push origin v0.6.0                 # CI releases it if every check passes
```

`make tag` (`tools/release`) checks it's on main, the same as GitHub's and passed by CI there, with nothing
uncommitted, no such tag yet, newer than the last, something new since it and the section dated, then tags it (the
note and the commits since the last tag). There's no version commit: the version is only the tag. It pushes nothing.
The pushed tag runs CI's pipeline (`.github/workflows/ci.yml`; its stages above, under "How changes and releases are
checked"): the build, then the tests and the full regression (docs/DESIGN.md §4.10) against the last release's numbers
in `bench/releases/`, on the tagged commit. Only if both pass does it publish the image
`ghcr.io/ardeshirj/rtlbook:v0.6.0` (the `core` target, linux/amd64) and the GitHub Release (this section, the numbers,
the image's `name:tag@digest`, `ocr-bench.json` attached), then commit the numbers to main as
`bench/releases/v0.6.0.json`, the next release's to compare with. If a check fails, nothing is published and the tag
stays unreleased: fix the cause, then release the next version. If only the Release's
step failed, `make github-release V=0.6.0` makes it by hand. The first push of the image makes a private package: set it
to public once, in the package's settings on GitHub.

## Credits

- **Code and design:** written by Claude Opus 5.5 (Anthropic) using Claude Code, with the project
  maintainer supplying the test books, checking the outputs, and making the product decisions (Docker,
  local-only, EPUB only).
- **Built on:** [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) and its
  `tessdata_best` models (Apache-2.0) · [PDFium](https://pdfium.googlesource.com/pdfium/) via
  [pypdfium2](https://github.com/pypdfium2-team/pypdfium2) · [W3C EPUBCheck](https://github.com/w3c/epubcheck)
  · [Parastoo](https://github.com/rastikerdar/parastoo-font) font by Saber Rastikerdar (SIL OFL 1.1),
  embedded in the EPUBs · [Lilak](https://github.com/b00f/lilak), a Persian spelling dictionary by Mostafa Sedaghat
  Joo (Apache-2.0), whose word list splits joined words · [ParisaOCR](https://github.com/givia/ParisaOCR) by Ali
  Javadi (Apache-2.0), whose recognition model reads scans, run by [ONNX Runtime](https://onnxruntime.ai/) (MIT) ·
  [Kraken](https://github.com/mittagessen/kraken) by Benjamin Kiessling (Apache-2.0), whose bidi algorithm puts
  ParisaOCR's output in reading order.

## License

The code is under the [Apache License 2.0](LICENSE); credits for what it builds on are in [NOTICE](NOTICE). The names
RTLBook and FarsiEPUB and their logos are not part of the license: all rights reserved. RTLBook is by FarsiEPUB. Please
don't use the names or logos for your own product or fork. [BRAND.md](BRAND.md) says how they may be used.

The public-domain ground-truth texts in `tests/data/` are not ours and not covered by the
license (see the README in each folder). The tools RTLBook runs (Tesseract and its models, ParisaOCR's model,
ONNX Runtime, epubcheck), the Parastoo font and Lilak's word list keep their own licenses; none of them is stored in
this repository, and the published image carries each one's license (see "The published image"). `src/rtlbook/bidi/` is Kraken's code with tables from Unicode's data, and `readers.py` follows
ParisaOCR's code for its model: see [NOTICE](NOTICE).
