"""Half-spaces where today's spelling has them (DESIGN.md §4.7, "Half-spaces"): a full space between a word and a
prefix or ending that belongs to it becomes a half-space (ZWNJ), so a reading system keeps the word whole when it
breaks lines, searches or looks a word up. Readers mostly read a half-space as a space, and older type often sets
these with a visible gap. Five patterns only, each checked against a proofread text: the plural ها and its forms,
تر/ترین, the endings ام/ای/اش/ایم/اید/اند after a silent ه, the verb prefixes می/نمی, and بی. Compound words are
left alone: which of them take a half-space is word knowledge, and spellings differ.

تر is also a word of its own ("wet"), so the comparative endings are never joined to a short word (و را با از به در
که ...: nothing compares them) nor in "تر و تازه" / "تر و خشک"; every other join of them, which a noun before "wet"
still gets, is listed for a person to skim (`unsure`, report.json's half_spaces_unsure) and kept apart with a
correction of its line.

A corrected line (Line.checked) is final: no half-spaces are made in it. Where the rules would have made one, it is
listed (`skipped`, report.json's half_spaces_skipped), so a correction typed from the engine's reading, which has
plain spaces, doesn't lose its half-spaces unseen.
"""

from __future__ import annotations

import re

from rtlbook.chars import ZWNJ, normalize
from rtlbook.joined import SHORT
from rtlbook.model import Page

PLURAL = frozenset("ها های هایی هایم هایت هایش هایمان هایتان هایشان".split())
COMPARATIVE = frozenset("تر ترین تری".split())
AFTER_SILENT_H = frozenset("ام ای اش ایم اید اند".split())
PREFIXES = frozenset("می نمی بی".split())
WET_WITH = frozenset("تازه خشک".split())  # "تر و تازه", "تر و خشک": wet, never the comparative
CONTEXT = 3  # words each side of an unsure join, in report.json
EDGES = re.compile(r"^(\W*)(.*?)(\W*)$", re.S)  # punctuation around a word: «می» or ها،


def _belongs(word: str, after: str) -> bool:
    """Whether `after` is an ending of `word`, or `word` a prefix of `after` (both bare, in comparison form; `word`
    whole, so the end of a word with a half-space is never taken for a prefix: بی‌بی خانم stays two words)."""
    if not word or not after:
        return False
    last = word.split(ZWNJ)[-1]
    return (after in PLURAL or after in COMPARATIVE or (after in AFTER_SILENT_H and last.endswith("ه"))
            or word in PREFIXES)


def _wet(word: str, after: str, rest: list[str]) -> bool:
    """تر after `word` is the word "wet", not the comparative: after a short word, or in تر و تازه / تر و خشک."""
    bare = lambda t: normalize(EDGES.match(t).group(2))
    return word in SHORT or (after == "تر" and len(rest) >= 2 and bare(rest[0]) == "و" and bare(rest[1]) in WET_WITH)


def join(text: str, unsure: list[str] | None = None, every: list[str] | None = None) -> tuple[str, int]:
    """The text with those spaces made half-spaces, and how many. A comparative ending joined is put in `unsure`
    (when given) with CONTEXT words each side: it may be "wet"; `every` (when given) gets each join so."""
    out, n, joins, joined = [], 0, [], []
    toks = text.split(" ")
    for i, tok in enumerate(toks):
        if out:
            _, word, trail = EDGES.match(out[-1]).groups()
            lead, after, _ = EDGES.match(tok).groups()
            if not trail and not lead and word.replace(ZWNJ, "").isalpha() and after.replace(ZWNJ, "").isalpha():
                word_n, after_n = ZWNJ.join(normalize(x) for x in word.split(ZWNJ)), normalize(after.split(ZWNJ)[0])
                comparative = after_n in COMPARATIVE and not _belongs_otherwise(word_n, after_n)
                if _belongs(word_n, after_n) and not (comparative and _wet(word_n, after_n, toks[i + 1:])):
                    out[-1] += ZWNJ + tok
                    n += 1
                    joined.append(len(out) - 1)
                    if comparative:
                        joins.append(len(out) - 1)
                    continue
        out.append(tok)
    around = lambda k: " ".join(out[max(0, k - CONTEXT):k + CONTEXT + 1])
    if unsure is not None:
        unsure += [around(k) for k in joins]
    if every is not None:
        every += [around(k) for k in joined]
    return " ".join(out), n


def _belongs_otherwise(word: str, after: str) -> bool:
    """`after` belongs to `word` by a rule other than the comparative's (a prefix: بی تر is بی‌تر whatever تر is)."""
    return word in PREFIXES


def join_pages(pages: list[Page], unsure: list[dict] | None = None, skipped: list[dict] | None = None) -> int:
    """Half-spaces put in the pages' lines: how many. Each comparative ending joined goes in `unsure` (when given):
    the page, the line's box, the words around it. A corrected line (Line.checked) is left as it is; each half-space
    it would have had goes in `skipped` (when given) so."""
    count = 0
    for p in pages:
        for ln in p.lines:
            if ln.checked:  # a correction is final: its spaces are the person's
                if skipped is not None:
                    would: list[str] = []
                    join(ln.text, every=would)
                    skipped += [{"page": p.number, "bbox": list(ln.bbox), "words": w} for w in would]
                continue
            found: list[str] = []
            ln.text, n = join(ln.text, found)
            count += n
            if unsure is not None:
                unsure += [{"page": p.number, "bbox": list(ln.bbox), "words": w} for w in found]
    return count
