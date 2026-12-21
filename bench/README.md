# bench/: how rtlbook is measured

What the engine is measured on and what it measured, all in git: the folders, how to read the numbers, then the
Farsi readers compared on the same book.

| Folder | What it holds | Written by |
|---|---|---|
| [`regress/`](regress/) | The regression's books, a folder each: where its scan is fetched from, its baseline (counts and paragraph fingerprints, never the text), its saved pages, and its checked text when it has one ([its README](regress/README.md)) | By hand; `make regress SAVE=1`, `make regress-pages` |
| [`releases/`](releases/) | Each release's full regression, `vX.Y.Z.json`: per book letters and words wrong, seconds a page by step, peak memory, lines and words read, and the processor | CI, on a release's tag |
| [`readers/`](readers/) | Readers compared on the regression's books with a checked text, `<reader>.json` (the latest run of each; git keeps the others), and the Farsi charts below | `make compare-readers` |

The releases' numbers are graphed release by release, a line per book, by `make bench-page`
(`output/releases.html`, not committed), with the readers after them.

## How to read the numbers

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
| Which reader reads best? | `make compare-readers READERS=parisaocr,tesseract,…` | Readers with each other, on the regression's books with a checked text: the same scan, the same text (below) |

**What runs when:**

| Check | Runs | Reads | Fails on |
|---|---|---|---|
| **Tests** (`make test`) | Every push (CI) | Made-up sentences; hand-checked pages | A broken rule, or lower accuracy |
| **Snapshot tests** (in `make test`) | Every push (CI) | 6 public-domain books, saved OCR | Any changed paragraph, heading, couplet or note |
| **Regression** (`make regress`) | Before and after an OCR change | The same books from their PDFs, plus local ones | Any change, until a person accepts it |
| **Full regression** | Every push that changes code (CI), a job a book; a release's tag reuses main's result | Every book with a public scan (*Buried Alive* 1963, *The Blind Owl* 1936, *Stray Dog* 1963, *Three Drops of Blood* 1962) from its PDF, line finding included | More errors in a scored book (a slowdown only reported) |

The full regression reads the books from their scans, so it sees what the saved pages can't: line finding, cutting
and reading. Each release's numbers are kept in `bench/releases/vX.Y.Z.json` and on its GitHub Release, and `make
bench-page` graphs them release by release, a line per book (`output/releases.html`, not committed), then the
readers compared on the same books (`bench/readers/`). Reading them:
- **Per book, not in total:** the list of books grows, and a total moves when one joins.
- **Speed and memory only between runs on the same processor:** GitHub's runners vary, and the same book has read
  at 1.7 and 2.9 seconds a page on two of them. Each book's record names its processor (CI reads each book on its
  own runner), and a slowdown is reported, never failed.
- **Scores only against the same checked text:** when a checked text is corrected, the errors counted against it
  change too; the record keeps the text's SHA-256, and the graph marks where it changed.
- **Two books are scored so far** (*Buried Alive* 1963, and *Tomorrow*, an exported PDF, by `make regress` only: it has
  no scan to fetch); the others show that nothing changed, not how right
  they are. More checked texts are on the [roadmap](../docs/ROADMAP.md).

CI is one pipeline ([Actions → CI](https://github.com/farsiepub/rtlbook/actions/workflows/ci.yml) draws it): build,
then the tests beside the full regression (a job a book, then merged; a book already passed on the same code, docs
aside, isn't read again), and on a pushed version tag the release, each stage only if the ones before it passed. On a tag, a failed check publishes nothing: fix it and release the next version.

## Readers on the same book

Each reader converts the same scan with `convert` (as the scan reader, `--scan-reader`) and is scored against the
same checked text: *Buried Alive* 1963, pages 9–126, against `regress/buried-alive-1963/reference.txt` (90,802
letters, 23,626 words), on 2026-12-17. The default reader, ParisaOCR, is drawn in colour and named; it gives the same
figures as the release record of 0.21.0. Fewer is better in all four.

- **Letters wrong** ignore spaces and half-spaces; **words wrong** count a word joined to its neighbour or split in
  two; **word gaps wrong** count only those (spaces, half-spaces). A checked text made from one reader's output, then
  checked by a person, can lean toward that reader in word gaps: its letters were checked against the printed page,
  its gaps less surely.
- **Seconds a page** come from one machine, two pages at a time: they compare the readers with each other, not with
  other machines or with the releases' figures.
- Bina's weights are non-commercial (CC BY-NC 4.0): it is measured, never shipped. Readers measured before and not
  used, with their figures: `git show 9fb3150:docs/HISTORY.md` §4.5.

![Letters wrong, Farsi](readers/charts/fa-letters-wrong.svg)

![Words wrong, Farsi](readers/charts/fa-words-wrong.svg)

![Word gaps wrong, Farsi](readers/charts/fa-word-gaps-wrong.svg)

![Seconds a page, Farsi](readers/charts/fa-seconds-a-page.svg)

**Why the default is not the shortest letters bar.** Ketab OCR gets a few letters fewer wrong, but it joins words
(more words and word gaps wrong), it reads footnote numbers and marks poorly (Golestan's five marked pages: 18 of 29
notes and 11 of 30 marks, where ParisaOCR finds 28 and 25), and it is behind on 1932 type (0.80% letters wrong on the
scorecard's lines, ParisaOCR 0.60%; the same record, §4.5). It is about four times faster.

Until 0.22.0 this folder also held the scorecard: readers on 109 checked lines of a 1932 printing
(`results.jsonl`, `charts/`), retired when this comparison replaced it (`git show 9fb3150:docs/HISTORY.md`
§4.10). Git keeps them.
