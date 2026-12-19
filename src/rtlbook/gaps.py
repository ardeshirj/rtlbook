"""Word gaps decided with a word list where the line reader is unsure (DESIGN.md §4.7, "Word gaps"). ParisaOCR writes
the spaces itself; at a gap after a letter that never joins the next (ا د ذ ر ز ژ و), where the print often leaves
no gap at all or one as wide inside a word as between words, its own probability of a space there says how sure it
is. Where it is sure, its choice stands; where it is unsure, a word list given with `convert --words FILE` decides
between one word and two: how often the list has the whole word, against how often it has the two pieces side by side,
the winner needing at least MARGIN times the loser's count. A pair the list doesn't know keeps the reader's choice
(a name, say). Space or no space only: half-spaces are halfspace.py's. No list, nothing done; the engine ships none.

The list file: UTF-8, a line an entry, `COUNT<TAB>WORD` or `COUNT<TAB>WORD WORD` (two words side by side); words in
any spelling (compared as joined.py compares them), a half-space inside a word taken as a gap between two.
"""

from __future__ import annotations

import hashlib
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from rtlbook.chars import ZWNJ, normalize
from rtlbook.joined import NONJOIN, PUNCTUATION

UNSURE = 0.05  # the reader's space probability within UNSURE..1-UNSURE: the list decides
MARGIN = 2.0  # the list's winner needs at least this many times the loser's count
RULE = f"unsure {UNSURE}-{1 - UNSURE:g}, margin {MARGIN:g}"  # in the page cache key: a changed rule reads again


@dataclass
class WordList:
    words: Counter = field(default_factory=Counter)
    pairs: Counter = field(default_factory=Counter)

    @classmethod
    def read(cls, path: Path) -> WordList:
        """A list file (the module's docstring); a line that isn't COUNT<TAB>WORDS is an error naming it."""
        out = cls()
        for k, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            count, _, text = line.partition("\t")
            try:
                n = int(count)
            except ValueError:
                raise ValueError(f"{path}:{k}: not COUNT<TAB>WORD or COUNT<TAB>WORD WORD") from None
            ws = [normalize(w) for w in text.replace(ZWNJ, " ").split()]
            if len(ws) == 1 and ws[0]:
                out.words[ws[0]] += n
            elif len(ws) == 2 and all(ws):
                out.pairs[ws[0], ws[1]] += n
            else:
                raise ValueError(f"{path}:{k}: not COUNT<TAB>WORD or COUNT<TAB>WORD WORD")
        return out

    def space(self, first: str, second: str) -> bool | None:
        """Whether `first` and `second` (in reading order) are two words (True), one (False), or None: the list
        doesn't know, or doesn't know well enough (neither count MARGIN times the other)."""
        whole, apart = self.words[first + second], self.pairs[first, second]
        if apart > whole and apart >= MARGIN * whole:
            return True
        if whole > apart and whole >= MARGIN * apart:
            return False
        return None


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _rtl(c: str) -> bool:
    return c.isalpha() and unicodedata.bidirectional(c) == "AL"


def respace(letters: str, spaces: list[bool], probs: list[float], words: WordList) -> list[bool]:
    """The gaps of a line read in display order (left to right): `letters` its letters and marks without spaces,
    `spaces[i]` whether the reader put a space between letters[i] and letters[i + 1], `probs[i]` its probability of
    a space there. Returns the gaps, the unsure ones after a non-joining letter decided by `words`. A line with more
    Latin than Arabic-script letters is left as it is (read left to right, it has no such gaps)."""
    if sum(1 for c in letters if c.isalpha() and unicodedata.bidirectional(c) == "L") > sum(map(_rtl, letters)):
        return list(spaces)
    out = list(spaces)
    for i in range(len(letters) - 1):
        a, b = letters[i], letters[i + 1]  # b is read first
        if not (_rtl(a) and _rtl(b) and b in NONJOIN) or not UNSURE < probs[i] < 1 - UNSURE:
            continue
        k = i + 1
        while k + 1 < len(letters) and not spaces[k]:
            k += 1
        j = i
        while j > 0 and not spaces[j - 1]:
            j -= 1
        first = normalize(letters[i + 1:k + 1][::-1].strip(PUNCTUATION))
        second = normalize(letters[j:i + 1][::-1].strip(PUNCTUATION))
        if first and second and (s := words.space(first, second)) is not None:
            out[i] = s
    return out
