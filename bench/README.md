# Scorecard

Written by `make bench` from [`results.jsonl`](results.jsonl) after every run: don't edit by hand. What each number means: `src/rtlbook/bench.py` and docs/ROADMAP.md ("Reader and line-finding slots, and the scorecard").

## Readers on the regression's books

The same scan read by each reader and scored against the same checked text, by `make compare-readers` (records in [`readers/`](readers/), all their figures on `make bench-page`): what replaces the lines below once it ranks the readers as they do.

![fa letters wrong](readers/charts/fa-letters-wrong.svg)

![fa seconds a page](readers/charts/fa-seconds-a-page.svg)

## Line readers on the same checked lines

Each reader reads the 109 checked test lines of `three-drops-1932-test-v1` (data `9f4d258f7368`) one line image at a time, cut by rtlbook. Letters wrong ignore spaces and half-spaces; word gaps wrong count only those. Fewer is better. Image size: rtlbook's own image for Tesseract `fas` and ParisaOCR, the readers image (all the other readers together) for the rest. **In rtlbook**: the readers its image ships; ParisaOCR's own PyTorch reader is the reference its ONNX version matches.

| Reader | Letters wrong | Lines all right | Word gaps wrong | Seconds a line | Memory, MB | Image, MB | Run |
|---|---|---|---|---|---|---|---|
| parisaocr fa-0.1 (PyTorch, the reference) | 0.60% | 93 of 109 | 5.2% | 0.522 | 702 | 2736 | 2026-10-15, `v0.6.0-8-gc6bc59b-dirty` |
| parisaocr fa-0.1 onnx (**in rtlbook**) | 0.60% | 93 of 109 | 5.2% | 0.237 | 440 | 667 | 2026-12-14, `v0.17.0-dirty` |
| ketab-ocr 1.8.1 v10 | 1.81% | 83 of 109 | 13.5% | 0.062 | 401 | 2525 | 2026-12-14, `v0.17.0-dirty` |
| ketab-ocr 1.8.1 v10 crop=True split=True | 1.81% | 83 of 109 | 13.5% | 0.097 | 452 | 2525 | 2026-12-14, `v0.17.0-dirty` |
| ketab-ocr 1.8.1 v8 | 1.83% | 86 of 109 | 13.2% | 0.067 | 399 | 2572 | 2026-12-14, `v0.17.0-dirty` |
| ketab-ocr 1.8.1 v10 crop=False split=False | 1.93% | 80 of 109 | 13.5% | 0.053 | 353 | 2525 | 2026-12-14, `v0.17.0-dirty` |
| ketab-ocr 1.8.1 v7 | 1.96% | 79 of 109 | 13.5% | 0.064 | 400 | 2572 | 2026-12-14, `v0.17.0-dirty` |
| bina 0.4 microscopy | 4.84% | 31 of 109 | 12.8% | 0.02 | 511 | 2625 | 2026-12-14, `v0.17.1-6-ge07db23-dirty` |
| tesseract 5.3.0 fas (**in rtlbook**) | 8.06% | 15 of 109 | 12.1% | 0.032 | 263 | 674 | 2026-10-16, `v0.6.0-21-g4a08059-dirty` |
| weightedai persian_ocr | 13.18% | 0 of 109 | 11.7% | 0.552 | 1097 | 2736 | 2026-10-15, `v0.6.0-8-gc6bc59b-dirty` |
| hezar crnn-fa-printed-96-long | 36.77% | 6 of 109 | 8.6% | 0.168 | 577 | 2736 | 2026-10-15, `v0.6.0-8-gc6bc59b-dirty` |

Fewer is better in all four: the best blue, the worst orange. The first two: how well each reads; the last two: what it costs to run, one CPU thread.

![letters wrong](charts/letters-wrong.svg)

![word gaps wrong](charts/word-gaps-wrong.svg)

![time](charts/time.svg)

![memory](charts/memory.svg)

## Whole pages and an exported PDF, through `convert`

`convert`'s own OCR, whatever the reader above: Tesseract finds the lines; a scan's are cut and read one by one (`--reader auto`: ParisaOCR from 2026-10-16, Tesseract before), an exported PDF's whole pages in one Tesseract call (`page`).

| Case | Read with | Letters wrong | Word gaps wrong | More | Seconds a page |
|---|---|---|---|---|---|
| Pages 30, 54, 76 (68 lines) | `parisaocr` | 0.32% | 3.9% | lines lost or merged: 0, extra: 1, words split: 19 | 4.82 |
| Exported PDF, `tomorrow-2006.pdf` (11 pages) | `page` | 0.52% | 13.8% |  | 1.86 |

From the run of 2026-12-14 (`v0.17.1-6-ge07db23-dirty`, rtlbook 0.17.1).

## Footnotes in a scan, through `convert`

Pages 30, 48, 100, 140, 165 of `golestan-1937.pdf`, their notes and note marks marked by hand (`tests/data/golestan`): notes found and split at their numbers, and the marks in the text, each right when it is its note's and follows the word marked.

| Notes found | Notes that aren't | Marks right | Marks after another word | Marks that aren't |
|---|---|---|---|---|
| 28 of 29 | 0 | 26 of 30 | 0 | 0 |

From the run of 2026-12-14 (`v0.17.1-6-ge07db23-dirty`, rtlbook 0.17.1).

## Every run

Newest first. Lines and pages compare only between runs on the same data.

| Date | Commit | rtlbook | Reader | Lines (data) | Letters wrong | Word gaps wrong | Pages, letters wrong | Exported, letters wrong |
|---|---|---|---|---|---|---|---|---|
| 2026-12-14 22:22 | `v0.17.1-6-ge07db23-dirty` | 0.17.1 | bina 0.4 microscopy | 109 (`9f4d258f7368`) | 4.84% | 12.8% | 0.32% | 0.52% |
| 2026-12-14 08:23 | `v0.17.0-dirty` | 0.17.0 | parisaocr fa-0.1 onnx | 109 (`9f4d258f7368`) | 0.60% | 5.2% | 0.32% | 0.52% |
| 2026-12-14 08:21 | `v0.17.0-dirty` | 0.17.0 | ketab-ocr 1.8.1 v8 | 109 (`9f4d258f7368`) | 1.83% | 13.2% | 0.32% | 0.52% |
| 2026-12-14 08:20 | `v0.17.0-dirty` | 0.17.0 | ketab-ocr 1.8.1 v7 | 109 (`9f4d258f7368`) | 1.96% | 13.5% | 0.32% | 0.52% |
| 2026-12-14 08:19 | `v0.17.0-dirty` | 0.17.0 | ketab-ocr 1.8.1 v10 crop=False split=False | 109 (`9f4d258f7368`) | 1.93% | 13.5% | 0.32% | 0.52% |
| 2026-12-14 08:17 | `v0.17.0-dirty` | 0.17.0 | ketab-ocr 1.8.1 v10 crop=True split=True | 109 (`9f4d258f7368`) | 1.81% | 13.5% | 0.32% | 0.52% |
| 2026-12-14 08:16 | `v0.17.0-dirty` | 0.17.0 | ketab-ocr 1.8.1 v10 | 109 (`9f4d258f7368`) | 1.81% | 13.5% | 0.32% | 0.52% |
| 2026-12-04 00:34 | `v0.13.0-6-g4539af5-dirty` | 0.14.0 | parisaocr fa-0.1 onnx | 109 (`9f4d258f7368`) | 0.60% | 5.2% | 0.32% | 0.52% |
| 2026-10-16 17:00 | `v0.6.0-21-g4a08059-dirty` | 0.6.0 | tesseract 5.3.0 fas | 109 (`9f4d258f7368`) | 8.06% | 12.1% | 0.32% | 0.52% |
| 2026-10-16 16:59 | `v0.6.0-21-g4a08059-dirty` | 0.6.0 | parisaocr fa-0.1 onnx | 109 (`9f4d258f7368`) | 0.60% | 5.2% | 0.32% | 0.52% |
| 2026-10-16 16:56 | `v0.6.0-21-g4a08059` | 0.6.0 | parisaocr fa-0.1 onnx | 109 (`9f4d258f7368`) | 0.60% | 5.2% | 0.32% | 0.52% |
| 2026-10-16 00:17 | `v0.6.0-19-g8a92d8b` | 0.6.0 | tesseract 5.3.0 fas | 109 (`9f4d258f7368`) | 8.06% | 12.1% | 5.75% | 0.52% |
| 2026-10-15 22:59 | `v0.6.0-17-g979dc07` | 0.6.0 | tesseract 5.3.0 fas | 109 (`9f4d258f7368`) | 8.06% | 12.1% | 6.50% | 0.52% |
| 2026-10-15 22:13 | `v0.6.0-13-g3a0fe71` | 0.6.0 | tesseract 5.3.0 fas | 109 (`9f4d258f7368`) | 8.06% | 12.1% | 8.66% | 0.52% |
| 2026-10-15 21:54 | `v0.6.0-11-g627b31a` | 0.6.0 | tesseract 5.3.0 fas | 109 (`9f4d258f7368`) | 8.06% | 12.1% | 8.44% | 0.52% |
| 2026-10-15 17:40 | `v0.6.0-8-gc6bc59b-dirty` | 0.6.0 | hezar crnn-fa-printed-96-long | 109 (`9f4d258f7368`) | 36.77% | 8.6% | 8.44% | 0.52% |
| 2026-10-15 17:39 | `v0.6.0-8-gc6bc59b-dirty` | 0.6.0 | weightedai persian_ocr | 109 (`9f4d258f7368`) | 13.18% | 11.7% | 8.44% | 0.52% |
| 2026-10-15 17:38 | `v0.6.0-8-gc6bc59b-dirty` | 0.6.0 | parisaocr fa-0.1 | 109 (`9f4d258f7368`) | 0.60% | 5.2% | 8.44% | 0.52% |
| 2026-10-15 17:37 | `v0.6.0-8-gc6bc59b-dirty` | 0.6.0 | tesseract 5.3.0 fas | 109 (`9f4d258f7368`) | 8.06% | 12.1% | 8.44% | 0.52% |
| 2026-10-15 02:14 | `v0.6.0-8-gc6bc59b-dirty` | 0.6.0 | parisaocr fa-0.1 | 54 (`4ad3d36463cd`) | 0.75% | 8.4% | 6.95% | 0.52% |
| 2026-10-15 02:13 | `v0.6.0-8-gc6bc59b-dirty` | 0.6.0 | hezar crnn-fa-printed-96-long | 54 (`4ad3d36463cd`) | 35.93% | 8.8% | 6.95% | 0.52% |
| 2026-10-15 02:12 | `v0.6.0-8-gc6bc59b-dirty` | 0.6.0 | weightedai persian_ocr | 54 (`4ad3d36463cd`) | 12.49% | 12.7% | 6.95% | 0.52% |
| 2026-10-15 00:19 | `v0.6.0-7-g6f0934f-dirty` | 0.6.0 | parisaocr fa-0.1 | 54 (`4ad3d36463cd`) | 0.75% | 8.4% | 6.95% | 0.52% |
| 2026-10-14 23:42 | `v0.6.0-4-g4b4bc28-dirty` | 0.6.0 | tesseract 5.3.0 fas | 54 (`4ad3d36463cd`) | 6.38% | 13.3% | 6.95% | 0.52% |
