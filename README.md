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

## Using it

PDFs go in `input/`, results come out in `output/`: `<name>.epub`, and `<name>.rtlbook/`, the book's work folder with
the OCR cache, so converting again with other options takes seconds. Both folders are git-ignored. The options used most:

| Option | Purpose |
|---|---|
| `--title "…" --author "…"` | When the title page doesn't give them, or gives them wrong |
| `--pages 1-120` | Convert part of a book |
| `--cover IMAGE` | The cover (default: the largest image on page 1) |
| `--drop-lines REGEX` | Remove watermark or banner lines |
| `--corrections FILE` | A person's corrections of lines the engine read: a line's text, a heading, a line added or left out |
| `--reader tesseract` | Read a scan with Tesseract instead of ParisaOCR: faster, more letters wrong |

Every option, what `convert` does on its own (clean-up, half-spaces, chapters, footnotes), pages added after the text,
and `eval`: [docs/USAGE.md](docs/USAGE.md).

## The published image

Since 0.13.0, each release `vX.Y.Z` is also a ready-built image (Linux, amd64; arm64 too after 0.22.0), so you can
pull it instead of building: `ghcr.io/ardeshirj/rtlbook:vX.Y.Z`, the `core` image above. A version's image never
changes; its digest, for pinning, is in the release's notes on GitHub, or ask the registry for it. One platform's
alone is `vX.Y.Z-amd64` or `vX.Y.Z-arm64`.

```bash
docker pull ghcr.io/ardeshirj/rtlbook:vX.Y.Z
docker buildx imagetools inspect ghcr.io/ardeshirj/rtlbook:vX.Y.Z   # its digest (sha256:…)

# Convert book.pdf in this folder → output/book.epub
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD":/work ghcr.io/ardeshirj/rtlbook:vX.Y.Z \
  convert book.pdf --title "…" --author "…"

# Or with ./rtlbook in a clone checked out at that tag
RTLBOOK_IMAGE=ghcr.io/ardeshirj/rtlbook:vX.Y.Z ./rtlbook convert input/book.pdf
```

What the image carries, each with its license: [docs/USAGE.md](docs/USAGE.md#the-published-image).

## Limitations

What has been verified:
- 8 Persian novels (3,231 pages, born-digital PDFs from Word, pdfFactory, iText and others) converted to
  EPUB 3 that passes epubcheck.
- Apple Silicon Mac (M2) with Docker Desktop, and linux/amd64 on GitHub's runners (CI and the full regression);
  the arm64 image is built on GitHub's arm64 runners and checked only to run.

Not yet done or known to be weak:
- **Scans and accuracy are measured on few books so far:** on hand-checked pages of a 1932 letterpress scan, 0.3% of
  letters are misread (Tesseract alone: 6–8%); on a whole 1963 printing against its checked text, 0.43% of letters and
  8.8% of words; an exported story against its own stored text, 0.5%. Typewriters aren't measured; ornamental frames
  and very close lines can still turn into junk lines; a scan takes about five times as long as an exported PDF
  (about 5–6 s a page on one core).
- **Persian only:** Arabic, Urdu and Hebrew are on the [roadmap](docs/ROADMAP.md), not built.
- **Layouts it doesn't handle yet:** a scan with two book pages to a PDF page comes out scrambled; long books
  whose chapters are marked by a lone number, or by a title in ordinary type, get few or no headings (a
  corrections file can mark them).
- **Known OCR quirks:** in some bold fonts, `!` without a following space is read as `ا`, which merges
  words. Front pages (catalogue records, site banners) can come out as junk text.
- **Titles and authors** are read from the title page when it has them in text; check what `convert`
  reports and pass `--title`/`--author` when it's wrong or missing.
- **No interface but the CLI here.** FarsiEPUB runs the same engine as a free converter online.

Dated decisions and measurements: [HISTORY.md](docs/HISTORY.md). What's next: [ROADMAP.md](docs/ROADMAP.md).
Troubleshooting (OCR, EPUB, Docker on macOS): [LESSONS.md](docs/LESSONS.md).

## How it is measured

Every change is measured before it ships. *Letters wrong* and *words wrong* are the share of a checked text's letters
and words that the output gets wrong, a checked text being one a person has compared with the print. Today (0.22.0): a
whole 1963 printing, 0.43% of letters and 8.8% of words; hand-checked pages of a 1932 printing, 0.3% of letters; an
exported story, 0.5%.

- **On every push:** the tests, and six public-domain books rebuilt from their saved OCR, where any changed
  paragraph fails.
- **On every push and every release:** the full regression reads four scans from their PDFs, each in its own job,
  and compares the result with the last release; more errors stop a release. Code it already passed on (a docs-only
  push, a tag on a commit main passed) isn't read again.
- **Kept:** each release's numbers in `bench/releases/`, and the Farsi readers compared on the same book in
  `bench/readers/`.

What each number means, what runs when, and how to read the records: [bench/README.md](bench/README.md).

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

`make tag` checks it's on main, the same as GitHub's and passed by CI there, then tags it; it pushes nothing and makes
no version commit. The pushed tag runs CI again on the tagged commit (the full regression reused from main's run on it),
and only if every check passes publishes the image `ghcr.io/ardeshirj/rtlbook:v0.6.0` and the GitHub Release, then keeps
the regression's numbers on main as `bench/releases/v0.6.0.json`. If a check fails nothing is published: fix the cause
and release the next version (`make github-release V=0.6.0` if only the Release's step failed).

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
this repository, and the published image carries each one's license ([docs/USAGE.md](docs/USAGE.md#the-published-image)). `src/rtlbook/bidi/` is Kraken's code with tables from Unicode's data, and `readers.py` follows
ParisaOCR's code for its model: see [NOTICE](NOTICE).
