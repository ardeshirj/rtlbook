# Ground truth: گلستان (Golestan), footnotes on five pages

The notes and note marks of five pages, for the scorecard's footnotes (`rtlbook bench`, `bench.score_notes`). Every
other test uses made-up sentences; these few words are the exception because the edition is in the public domain.

- **Book:** Saadi, *گلستان*, edited by Mohammad Ali Foroughi, Tehran 1316 (1937).
- **Public domain:** Saadi died about 1291, Foroughi in 1942: free everywhere with life + 70 (since 2013) and in Iran.
- **Pages:** 30, 48, 100, 140 and 165 of the PDF scan (`input/public-domain/golestan-1937.pdf`, not in git). Chosen
  for their differences: page 30 has a mark OCR doesn't read and a note line under the rule that Tesseract's layout
  lost; 48, a running head whose page number OCR splits into two numbers; 100, verse, and a shadda that looks like a
  raised ۳; 140, a dotted foot rule, two marks for one note, and a note printed with the wrong number (۸ for ۷);
  165, notes at mid-page above an ornament and the printer's sheet number.

## `notes.json`

For each page: `notes`, the numbers of its notes (as meant: page 140's misprinted ۸ is 7), and `marks`, each mark in
the text as `[note, word]`, the word the raised number follows, in reading order. Read from the scan by eye
(2026-12-03, Claude), then checked against the scan by a person, all five pages (2026-12-03): every note list and
every mark right, nothing missed.

Baseline (2026-12-03, rtlbook 0.14.0, ParisaOCR): see `bench/README.md` once `make bench` has run.
