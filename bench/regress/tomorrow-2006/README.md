# Tomorrow 2006: its checked text

`book.json`'s `reference` names `tests/data/tomorrow/reference.txt`, the story's ground truth there
([its README](../../../tests/data/tomorrow/README.md): what it is, why public domain), so the text is kept once.
`rtlbook regress` scores this book's output against it, letters and words wrong, when its text changes (the
snapshot tests keep the text as the baseline's, and so its score).

- **The text:** pages 2–11 of the 2006 retyping, rebuilt from the PDF's own stored text: the letters are exact, the
  gaps between words may differ from the print in places. The book is converted whole, so its title page (page 1)
  counts against it too.
- **Why public domain:** author d. 1951; a retyping, no editor.

## Baseline (2026-12-16)

0.21.0's output, unchanged: 91 letters wrong of 15,531 (0.59%), words wrong 3.3%.
