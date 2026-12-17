# bench/: how rtlbook is measured

What the engine is measured on and what it measured, all in git. How the instruments fit together, and what the
numbers mean: the README's [How it is measured and checked](../README.md#how-it-is-measured-and-checked).

| Folder | What it holds | Written by |
|---|---|---|
| [`regress/`](regress/) | The regression's books, a folder each: where its scan is fetched from, its baseline (counts and paragraph fingerprints, never the text), its saved pages, and its checked text when it has one ([its README](regress/README.md)) | By hand; `make regress SAVE=1`, `make regress-pages` |
| [`releases/`](releases/) | Each release's full regression, `vX.Y.Z.json`: per book letters and words wrong, seconds a page by step, peak memory, lines and words read, and the processor | CI, on a release's tag |
| [`readers/`](readers/) | Readers compared on the regression's books with a checked text, `<reader>.json` (the latest run of each; git keeps the others), and the Farsi charts below | `make compare-readers` |

The releases' numbers are graphed release by release, a line per book, by `make bench-page`
(`output/releases.html`, not committed), with the readers after them.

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
  used, with their figures: docs/DESIGN.md §4.5.

![Letters wrong, Farsi](readers/charts/fa-letters-wrong.svg)

![Words wrong, Farsi](readers/charts/fa-words-wrong.svg)

![Word gaps wrong, Farsi](readers/charts/fa-word-gaps-wrong.svg)

![Seconds a page, Farsi](readers/charts/fa-seconds-a-page.svg)

**Why the default is not the shortest letters bar.** Ketab OCR gets a few letters fewer wrong, but it joins words
(more words and word gaps wrong), it reads footnote numbers and marks poorly (Golestan's five marked pages: 18 of 29
notes and 11 of 30 marks, where ParisaOCR finds 28 and 25), and it is behind on 1932 type (0.80% letters wrong on the
scorecard's lines, ParisaOCR 0.60%; DESIGN.md §4.5). It is about four times faster.

Until 0.22.0 this folder also held the scorecard: readers on 109 checked lines of a 1932 printing
(`results.jsonl`, `charts/`), retired when this comparison replaced it (docs/DESIGN.md §4.10). Git keeps them.
