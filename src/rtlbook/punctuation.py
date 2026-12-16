"""Punctuation OCR misreads or old type sets differently (DESIGN.md §4.7): a comma read as » ء or a Latin comma, gaps
before closing marks, « repeated at every line's start, unopened », mirrored parentheses, an edition's paired quotes."""

from __future__ import annotations

import re
from dataclasses import dataclass

from rtlbook.chars import PRIVATE_USE, ZWNJ
from rtlbook.model import Page, Paragraph

# Real words ending in a bare hamza; other word-final "ء" in a comma-misread book is a comma
HAMZA_WORDS = frozenset(
    "جزء شیء سوء بطیء کفء اجزاء اعضاء انشاء املاء ابتداء انتهاء علماء فقهاء شعراء اولیاء"
    " انبیاء اشیاء احیاء امضاء استثناء اقتضاء اطباء ادباء حکماء خلفاء رؤساء وزراء اغنیاء"
    " فقراء سماء هواء دعاء بناء".split()
)
FINAL_HAMZA = re.compile(r"([\u0600-\u06FF]*)ء(?=\s|[\u0600-\u06FF\u200c]|$)")


@dataclass(frozen=True)
class CommaFix:
    hamza: bool = False  # word-final "ء" -> "،" ("»" is handled per paragraph: fix_unopened_guillemets)
    latin: bool = False  # "," between Persian words -> "،" (any OCR'd book: Persian text has no Latin commas)


def detect_comma_misreads(pages: list[Page]) -> CommaFix:
    """Tesseract (fas) reads the Arabic comma in some fonts (e.g. Arial) as "»" or "ء". Only
    correct when the book has almost no real "،", so correctly OCR'd books are untouched."""
    from rtlbook.text import normalize_letters  # text imports this module

    text = normalize_letters("\n".join(ln.text for p in pages for ln in p.lines))
    closing = text.count("»")
    hamzas = sum(1 for m in FINAL_HAMZA.finditer(text) if m.group(1) + "ء" not in HAMZA_WORDS)
    suspects = closing + hamzas
    if suspects < 5 or text.count("،") >= 0.1 * suspects:
        return CommaFix()
    return CommaFix(hamza=hamzas >= 3)


# A Latin comma with Persian on both sides, or Persian before it at a line's end (marks and spaces between allowed). OCR reads "،" as "," in some typed
# books; Persian text never uses ",", so it's always a misread there. Digits on both sides ("۱,۰۰۰") are left alone.
_LATIN_COMMA = re.compile(r"(?<=[\u0600-\u06FF\u200c»)\]])(\s*),(?=\s*[\u0600-\u06FF«(\[]|\s*$)")
_DIGIT = "0123456789۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩"


def _latin_to_persian_commas(s: str) -> str:
    def swap(m: re.Match) -> str:
        before, after = s[m.start() - 1], s[m.end():].lstrip()[:1]
        return m.group(0) if before in _DIGIT and after in _DIGIT else "،"
    return _LATIN_COMMA.sub(swap, s)


def fix_misread_commas(s: str, fix: CommaFix) -> str:
    if fix.latin:
        s = _latin_to_persian_commas(s)
    if fix.hamza:
        s = FINAL_HAMZA.sub(lambda m: m.group(0) if m.group(1) + "ء" in HAMZA_WORDS else m.group(1) + "، ", s)
    s = re.sub(r"\s*،[\s\u200c]*", "، ", s)  # no space before a comma, one after
    s = re.sub(r"،(?:\s*،)+", "،", s)
    return re.sub(r" {2,}", " ", s).strip()


# A gap between a mark and its word is the typesetter's, not the text's (old type often sets one before ". ؟ ! :"):
# none before a closing mark, none after «. Commas are fix_misread_commas's. The training rules type it the same way
# (docs/TRAINING-DATA.md, rule 3).
_GAP_BEFORE_MARK = re.compile(r"[ \t\u200c]+(?=[.؛:؟!»?;])")
_GAP_AFTER_QUOTE = re.compile(r"«[ \t\u200c]+")
_CLOSING = tuple(".؛:؟!»?;،")


def close_marks(s: str) -> str:
    """No space before a closing mark, none after «."""
    return _GAP_AFTER_QUOTE.sub("«", _GAP_BEFORE_MARK.sub("", s))


def close_marks_across_lines(p: Paragraph) -> None:
    """The same where a line break falls in the gap: a line that starts with a closing mark, or a line that ends with
    «, loses the space (or kept verse break) that joins it to its neighbour (page markers between them stay)."""
    for i, seg in enumerate(p.segments):
        if seg not in (" ", "\n") or p.poem:  # a poem's breaks part its couplets
            continue
        before = next((x for x in reversed(p.segments[:i]) if isinstance(x, str) and x.strip()), "")
        after = next((x for x in p.segments[i + 1:] if isinstance(x, str) and x.strip()), "")
        if after.startswith(_CLOSING) or before.endswith("«"):
            p.segments[i] = ""


def pair_quotes(p: Paragraph) -> None:
    """Quotes only where they pair: a « kept with the » that closes it in the same paragraph (nested ones too), any
    other « or » left out. An edition's choice (convert --edition, "quotes": "paired"), for old typesetting that
    repeats « at the start of every line of a long quotation and often never closes it."""
    marks = [(si, ci, ch) for si, seg in enumerate(p.segments) if isinstance(seg, str)
             for ci, ch in enumerate(seg) if ch in "«»"]
    opened, keep = [], set()
    for si, ci, ch in marks:
        if ch == "«":
            opened.append((si, ci))
        elif opened:
            keep.update({opened.pop(), (si, ci)})
    gone = {(si, ci) for si, ci, _ in marks} - keep
    if not gone:
        return
    first = next((i for i, s in enumerate(p.segments) if isinstance(s, str) and s.strip()), None)
    for si, seg in enumerate(p.segments):
        if not isinstance(seg, str) or not any(g[0] == si for g in gone):
            continue
        seg = re.sub(r" {2,}", " ", "".join(ch for ci, ch in enumerate(seg) if (si, ci) not in gone))
        p.segments[si] = seg.lstrip() if si == first else seg


_SENTENCE_END = tuple(".!?؟…")
MIN_QUOTE_RUN = 3  # lines starting with « that are the repeating habit even where the quotation goes on without it
_LINE_EDGE = " \t" + ZWNJ + PRIVATE_USE  # spaces, half-spaces, and private-use marks (a caller's, note marks)


def _bare(line: str) -> str:
    return re.sub(f"^[{_LINE_EDGE}]+|[{_LINE_EDGE}]+$", "", line)


def drop_repeated_quotes(p: Paragraph) -> None:
    """Old type repeats « at the start of every line of verse or a long quotation, and closes it once. Such a « is
    dropped: one at a line's start when the line before also started with «, the quotation that opened there is
    still open at that line's end, and that line doesn't end a sentence (after one, a « can open a new quotation, such
    as the next turn of a dialogue). A run of such lines counts only if it looks like the habit throughout: it goes on
    until its quotation closes or the paragraph ends, or it has at least MIN_QUOTE_RUN lines. Two lines that start
    with « followed by more of the same quotation without one are two printed paragraphs the paragraphs joined, such
    as a letter's greeting and its first paragraph, each opening with « as a quotation over several paragraphs does.
    No » is added: the print's own close the quotation, and one over several paragraphs closes only in its last."""
    lines = [i for i, seg in enumerate(p.segments) if isinstance(seg, str) and seg.strip()]
    depth = 0  # quotations open
    level = None  # in a run of lines that start with «: the depth of the quotation they repeat
    run: list[int] = []  # the run's lines whose « would go (segment indexes)
    prev = ""  # the line before, without its edges

    def settle(closed: bool) -> None:
        nonlocal depth
        if run and not closed and len(run) + 1 < MIN_QUOTE_RUN:
            depth += len(run)  # not the habit: the « stay, each opening a quotation
        else:
            for i in run:
                at = p.segments[i].index("«")
                p.segments[i] = p.segments[i][:at] + p.segments[i][at + 1:].lstrip(" ")
        run.clear()

    for n, i in enumerate(lines):
        seg = p.segments[i]
        bare = _bare(seg)
        start = seg.index("«") if bare.startswith("«") else None
        if start is not None and level is not None and depth >= level and not prev.rstrip("»>").endswith(_SENTENCE_END):
            run.append(i)  # a repeat: the run goes on; its « is left out of the count
            skip = start
        else:
            if level is not None:
                settle(closed=depth < level)
            level = depth + 1 if start is not None else None  # a « opening a line: a run may start here
            skip = None
        for j, ch in enumerate(seg):
            if j == skip:
                continue
            if ch == "«":
                depth += 1
            elif ch == "»" and depth:
                depth -= 1
                if level is not None and depth < level and (skip is not None or j > start):  # after the opening «
                    settle(closed=True)
                    level = None  # the quotation closed on this line
        prev = bare
    settle(closed=True)  # the paragraph's end ends the run


def fix_unopened_guillemets(p: Paragraph, keep: frozenset[int] | set[int] = frozenset()) -> None:
    """Tesseract often reads the Persian comma "،" as "»". A "»" with no open "«" before it in the
    paragraph can't be a closing quotation mark, so it's a comma. Works per paragraph, because a
    quotation can open on one line and close on the next. `keep`: the segments that are checked lines (their marks
    are real: counted, never changed)."""
    open_ = 0
    for i, seg in enumerate(p.segments):
        if not isinstance(seg, str) or not ("»" in seg or "«" in seg):
            continue
        if i in keep:
            for ch in seg:
                open_ += 1 if ch == "«" else -1 if ch == "»" and open_ else 0
            continue
        out = []
        for ch in seg:
            if ch == "«":
                open_ += 1
            elif ch == "»":
                if open_:
                    open_ -= 1
                else:
                    ch = "،"
            out.append(ch)
        seg = re.sub(r"[ \t]+،", "،", "".join(out))  # no space before a comma...
        p.segments[i] = re.sub(r"،[ \t\u200c]*(?=[^\s.؛:؟!»?;])", "، ", seg)  # ...one after, unless a closing mark follows


def fix_mirrored_parens(p: Paragraph, keep: frozenset[int] | set[int] = frozenset()) -> None:
    """RTL OCR often emits the closing parenthesis as "(" (its visual shape), and
    parentheticals often span lines: "(با صدای آهسته(" -> "(با صدای آهسته)".
    Only paragraphs with more "(" than ")" are touched. `keep`: the segments that are checked lines (their
    parentheses are real: followed, never changed)."""
    text = p.text
    if text.count("(") <= text.count(")"):
        return
    open_ = False
    for i, seg in enumerate(p.segments):
        if not isinstance(seg, str):
            continue
        chars = list(seg)
        for j, ch in enumerate(chars):
            if ch == "(":
                if i in keep:
                    open_ = True
                    continue
                if open_:
                    chars[j] = ")"
                open_ = not open_
            elif ch == ")":
                open_ = False
        p.segments[i] = "".join(chars)
