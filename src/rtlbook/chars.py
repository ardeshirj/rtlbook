"""Characters and character classes several modules share, written once (as escapes: a half-space or a private-use
mark typed as itself can't be seen, and an editor can drop it without a visible change)."""

from __future__ import annotations

import re

ZWNJ = "\u200c"  # the half-space
ARABIC_LETTERS = "\u0621-\u064a\u067e-\u06d3"  # inside [...]: the Arabic script's letters Persian uses, no marks, digits
PRIVATE_USE = "\ue000-\uf8ff\U000f0000-\U000fffff"  # inside [...]: marks a caller put in the text (an annotation's
                                                     # spans, the BMP's area) and note marks (notes.NOTEREF, plane 15)
LETTERS = re.compile(r"[^\W\d_]")  # a letter, of any script
TO_PERSIAN_DIGITS = str.maketrans("0123456789٠١٢٣٤٥٦٧٨٩", "۰۱۲۳۴۵۶۷۸۹" * 2)  # Latin and Arabic-Indic
TO_LATIN_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")  # Persian and Arabic-Indic
