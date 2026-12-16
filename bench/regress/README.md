# The regression's data: what is kept where

`rtlbook regress` (`make regress`, and CI's full regression) reads and writes only the places below. A new kind of
data goes in one of them, not in a new place.

| Data | Path | Written by | Rule |
|---|---|---|---|
| The regression books | `bench/regress-books.json` | hand | Each book's PDF, pages, scan address (`url`, `sha256`, `source`) and checked text (`reference`). [Adding a book](pages/README.md#adding-a-book) |
| A book's baseline | `bench/regress/<book>.json` | `make regress SAVE=1` | Counts, score and paragraph fingerprints, never the text. Saved only after a person looked at every changed place |
| A book's checked text | `bench/regress/references/<book>.txt` | hand, from a person's check | In git, never fetched. Public domain only. [The books and their numbers](references/README.md) |
| Saved pages | `bench/regress/pages/<book>/` | `make regress-pages` | A book's OCR results, for the snapshot tests. Public domain only, never edited by hand. [The books and why](pages/README.md) |
| A release's numbers | `bench/releases/vX.Y.Z.json` | CI, on a release | What the next release is compared with. Never by hand |
| The scans | FarsiEPUB's copy, `farsiepub.org/rtlbook/regression/<sha256>.pdf` | FarsiEPUB's repository | PDFs only, named by their SHA-256, so a file there never changes. Too large for git |
| Books that aren't public | `input/regress-books.json`; their baselines, and every book's baseline text, in `output/regress/baseline/` | the same commands | Git-ignored: never committed |

Beside these, `tests/data/` holds the small checked samples the unit tests and the scorecard read (a few pages, one
short story), each with its README; nothing of the regression's goes there.

## Two rules

- **The regression depends on nothing a library publishes.** A book's checked text is a file in this repository, so
  rtlbook is released without waiting for a published book, and a book is published (with a released rtlbook)
  without touching the regression. The scans are the one thing fetched, and they can't change.
- **A checked text is corrected only with a person's check against the scan**, in the commit that needs it, with the
  errors before and after on the new text written in `references/README.md`. Errors counted against two different
  texts aren't comparable: the regression then compares a book with its baseline, not with the last release, and
  says so.
