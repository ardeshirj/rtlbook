# Buried Alive 1963: its checked text

`reference.txt`: what `rtlbook regress` scores this book's output against (`reference` in `book.json`), letters and
words wrong, so a change is seen to make the text more or less right, not only different. Kept here, not fetched:
the regression doesn't depend on a published book. Public domain only, as the saved pages (CLAUDE.md).

- **The book:** زنده بگور (Buried Alive), Hedayat; 6th printing, Tehran 1342 (1963), Amir Kabir.
- **The text:** FarsiEPUB's checked edition as `regress.epub_text` reads it (its paragraphs, then its notes), with six body lines added (pages 17, 20, 28, 38, 72, 81; 42 words) that the edition lacked, each checked against the scan by a person: Tesseract's layout had lost them in the engine output it was checked from.
- **Why public domain:** author d. 1951; a reprint, no editor; the checked text a plain retyping.

## Baselines (2026-12-15)

Buried Alive, pages 9–126: 0.19.0, 535 letters wrong of 90,802 (0.59%), 2,115 words; 0.20.0 (the lines Tesseract's
layout lost found again), 414 (0.46%), 2,083 words. Against the edition without the six lines 0.19.0 had 401: the
lines it lost were in neither text, so the score undercounted.
