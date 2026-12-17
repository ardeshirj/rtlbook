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


MARKS = re.compile("[\u064b-\u065f\u0670\u0640\u200c\u200d]")  # vowel marks, hamza above, tatweel, ZWNJ/ZWJ
NOT_LETTERS = re.compile("[^\u0621-\u063a\u0641-\u064a\u067e\u0686\u0698\u06a9\u06af\u06cc\u06c0]")


def normalize(word: str) -> str:
    """A word's comparison form: Persian ی/ک, no vowel marks, half-spaces or punctuation."""
    word = word.replace("\u064a", "\u06cc").replace("\u0649", "\u06cc").replace("\u0643", "\u06a9")
    return NOT_LETTERS.sub("", MARKS.sub("", word))
