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

`./rtlbook` runs the CLI in Docker, and **only this repository folder is shared with the container**: a PDF must be
inside it (copy it into `input/`; `~/Downloads/book.pdf` isn't visible), and running from outside the repo stops with
an error. Your local `src/` is mounted too, so code changes apply without a rebuild.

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
  letters are misread (Tesseract alone: 6–8%); on a whole 1963 printing against its checked text, 0.43% of letters and
  8.8% of words; an exported story against its own stored text, 0.5%. Typewriters aren't measured; ornamental frames
  and very close lines can still turn into junk lines; a scan takes about five times as long as an exported PDF
  (about 5–6 s a page on one core).
- **Persian only:** Arabic, Urdu and Hebrew are on the [roadmap](docs/ROADMAP.md), not built.
- **Layouts it doesn't handle yet:** a scan with two book pages to a PDF page comes out scrambled; long books
  whose chapters are marked by a lone number, or by a title in ordinary type, get few or no headings (a
  corrections file can mark them, below).
- **Known OCR quirks:** in some bold fonts, `!` without a following space is read as `ا`, which merges
  words. Front pages (catalogue records, site banners) can come out as junk text.
- **Titles and authors** are read from the title page when it has them in text; check what `convert`
  reports and pass `--title`/`--author` when it's wrong or missing.
- **No interface but the CLI here.** FarsiEPUB runs the same engine as a free converter online.

Dated decisions and measurements: [DESIGN.md](docs/DESIGN.md). What's next: [ROADMAP.md](docs/ROADMAP.md).
Troubleshooting (OCR, EPUB, Docker on macOS): [LESSONS.md](docs/LESSONS.md).

## How it is measured and checked

**The numbers.** *Letters wrong* and *words wrong* are the share of a **checked text**'s letters (spaces ignored) and
words that the engine's output gets wrong; a checked text is one a person has compared with the print. Spelling that
differs between an old printing and today's (Arabic `ي`/`ك`, digits, half-spaces, vowel marks) counts as equal. Words
wrong runs far above letters wrong: one wrong letter, or a word joined to its neighbour or split in two, makes the
whole word wrong. Today (0.21.0): a whole 1963 printing, 118 pages, 0.43% of letters and 8.8% of words wrong; hand-checked
pages of a 1932 printing, 0.3% of letters; an exported story, 0.5%.

**Four instruments,** each for one question:

| Question | Instrument | Compares |
|---|---|---|
| How right is this book? | `rtlbook eval` | One conversion with a checked text of the same pages |
| Did my change alter any book? | `make regress`, and the snapshot tests | Each book with its **baseline**, its last accepted output (a fingerprint of every paragraph, never the text) |
| Did a release get worse or slower? | The full regression | The engine with its own last release, book by book |
| Which reader reads best? | `make compare-readers READERS=parisaocr,tesseract,…` | Readers with each other, on the regression's books with a checked text: the same scan, the same text (`bench/readers/<reader>.json`) |
| | The scorecard, [bench/README.md](bench/README.md) | Readers with each other, on 109 checked lines of a 1932 printing (to be retired once the comparison above ranks the readers as it does) |

**The Farsi readers on the same book** (`make compare-readers`, 2026-12-17: *Buried Alive* 1963, pages 9–126, against
its checked text; all their figures, word gaps and memory too, on `make bench-page`). ParisaOCR, the default, has the
fewest words and word gaps wrong; Ketab OCR a few letters fewer but more words, as it joins words; Bina's weights
are non-commercial, so it can't ship. Seconds a page at two pages at a time on one machine (an Apple laptop's 8 CPUs
in Docker), so they compare only with each other:

![Letters wrong, Farsi](bench/readers/charts/fa-letters-wrong.svg)

![Seconds a page, Farsi](bench/readers/charts/fa-seconds-a-page.svg)

**What runs when:**

| Check | Runs | Reads | Fails on |
|---|---|---|---|
| **Tests** (`make test`) | Every push (CI) | Made-up sentences; hand-checked pages | A broken rule, or lower accuracy |
| **Snapshot tests** (in `make test`) | Every push (CI) | 6 public-domain books, saved OCR | Any changed paragraph, heading, couplet or note |
| **Regression** (`make regress`) | Before and after an OCR change | The same books from their PDFs, plus local ones | Any change, until a person accepts it |
| **Full regression** | Every push (CI), and again on a release's tag | Every book with a public scan (*Buried Alive* 1963, *The Blind Owl* 1936, *Stray Dog* 1963, *Three Drops of Blood* 1962) from its PDF, line finding included | More errors in a scored book (a slowdown only reported) |

The full regression reads the books from their scans, so it sees what the saved pages can't: line finding, cutting
and reading. Each release's numbers are kept in `bench/releases/vX.Y.Z.json` and on its GitHub Release, and `make
bench-page` graphs them release by release, a line per book (`output/releases.html`), then the readers compared
on the same books (`make compare-readers`; their records and charts in `bench/readers/`, the charts filled by a
first run of every reader). Reading them:
- **Per book, not in total:** the list of books grows, and a total moves when one joins.
- **Speed and memory only between runs on the same processor:** GitHub's runners vary, and the same book has read
  at 1.7 and 2.9 seconds a page on two of them. The record names its processor, and a slowdown is reported, never failed.
- **Scores only against the same checked text:** when a checked text is corrected, the errors counted against it
  change too; the record keeps the text's SHA-256, and the graph marks where it changed.
- **Two books are scored so far** (*Buried Alive* 1963, and *Tomorrow*, an exported PDF, by `make regress` only: it has
  no scan to fetch); the others show that nothing changed, not how right
  they are. More checked texts are on the [roadmap](docs/ROADMAP.md).

`eval` on a book of your own, against a correct text of the same pages:

```bash
./rtlbook eval output/book.rtlbook output/ref.txt --pages 24 --diff output/diff.txt
```

It also reports how many of the reference's words appear anywhere in the output, and the letters wrong with each
reference line matched to its closest line. When those two are much better than the plain figures, the words were
read right but in the wrong order: a layout problem (two-column verse, say), not misread letters.

CI is one pipeline ([Actions → CI](https://github.com/ardeshirj/rtlbook/actions/workflows/ci.yml) draws it): build,
then the tests beside the full regression, and on a pushed version tag the release, each stage only if the ones
before it passed. On a tag, a failed check publishes nothing: fix it and release the next version.

## Converting: folders and options

| Folder | What goes there | In git? |
|---|---|---|
| `input/` | PDFs to convert. Copy them here, because the container can only see the repo folder | No, fully ignored |
| `output/` | Results: `<name>.epub`, plus `<name>.rtlbook/`, the per-book work folder | No, fully ignored |
| `output/<name>.rtlbook/` | For review: the OCR cache (`pages/*.json`, each line with its box and confidence), `pages.txt`, `paragraphs.txt` (a note's mark as `[^N]`), `notes.txt`, `report.json`, `epubcheck.txt` | No |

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
| `--cover IMAGE` | The cover, a PNG or JPEG (default: the largest image on page 1) |
| `--no-cover` | No cover image |
| `--lines SET` | Build from a checked set of lines (`rtlbook lines`' format, docs/TRAINING-DATA.md) instead of OCR |
| `--corrections FILE` | A person's corrections of lines the engine read (see below); not with `--lines` |
| `--no-half-spaces` | Keep the spaces before endings and after prefixes as read (see below) |
| `-o PATH` | Output EPUB (default `output/<pdf name>.epub`) |
| `--work DIR` | Work/cache folder (default `output/<name>.rtlbook/`). Re-runs reuse per-page OCR results |

What `convert` does automatically:
- **OCRs every page:** the text stored inside Persian PDFs is rarely usable (above), and on an exported story OCR gets over 99% of letters right.
- **Cleans up OCR:** Persian letters and digits, commas read as `»`/`ء`, mirrored parentheses, stray marks, and **running headers/watermarks** repeated on many pages.
- **Reads a scan's lines with ParisaOCR's model** (Tesseract finds the lines); an exported PDF's pages with Tesseract.
- **Splits words run together** in scans of old type, where the gap after a letter that doesn't join the next is a hair wide (`ورفتم` → `و رفتم`), using word lists; `report.json` counts them (`joined_words_split`).
- **Puts half-spaces where today's spelling has them**, before the plural `ها`, `تر`/`ترین` and a few endings, and after the prefixes `می`/`نمی` and `بی` (`می رفت` → `می‌رفت`), so the word doesn't break across lines and search finds it; `report.json` counts them (`half_spaces_made`).
- **Takes a person's corrections** (`--corrections FILE`): a JSON list of entries such as `{"page": 72, "bbox": [362, 2869, 1707, 2941], "text": "…", "was": "…"}`, the PDF's page and the line's box as in the work folder's `pages/NNNN.json`. Each replaces the text of the one line its box matches; empty text leaves the line out, `"heading": true` makes it a chapter heading, `"add": true` puts a line where none was found. An entry that fits no line stops the run, and a corrected line is left as written (no joined words split, no punctuation repaired). The rules in full: [DESIGN.md](docs/DESIGN.md) §4.11.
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
uncommitted, a new and newer version and its section dated, then tags it; there's no version commit, and it pushes
nothing. The pushed tag runs the pipeline above on the tagged commit, and only if every check passes publishes the
image `ghcr.io/ardeshirj/rtlbook:v0.6.0` (linux/amd64) and the GitHub Release (this section, the numbers, the
image's `name:tag@digest`), then commits the numbers to main as `bench/releases/v0.6.0.json`. If a check fails,
the tag stays unreleased: fix the cause and release the next version. If only the Release's step failed, `make
github-release V=0.6.0` makes it by hand. The first push of the image makes a private package: set it to public
once, in the package's settings on GitHub.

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
