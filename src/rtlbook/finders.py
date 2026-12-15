"""Line finders: a page's image in, its printed lines out, each a box (and its words' boxes where the finder gives
them), for a line reader (readers.py) to read one by one (`pipeline.read_lines`). `convert --finder` picks one;
Tesseract's layout analysis is the only one yet (DESIGN.md §3)."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Protocol

from PIL import Image

from rtlbook import ocr, preprocess

Box = tuple[int, int, int, int]  # x0, y0, x1, y1 in the page's pixels


@dataclass(frozen=True)
class FoundLine:
    box: Box
    words: tuple[Box, ...] = ()  # its words' boxes, right to left, where the finder gives them


class Finder(Protocol):
    name: str

    def find(self, image: Image.Image, rule: Box | None) -> list[FoundLine]:
        """The lines of a binarized page, top to bottom; `rule`: the rule above the page's notes, if it has one
        (pipeline.foot_rule)."""
        ...


FOOT_PSMS = (4, 6)  # the strip under the foot rule, cut out alone, read as a column of lines and as one block of text


def _with_foot(find, img, rule, box, shift):
    """What `find(image, psm)` finds on the page (its lines), those under the foot rule found again on the strip below
    it, cut out alone with the rule taken out (`shift` moves one back to its place on the page): Tesseract's layout can
    take a rule and the line just under it together for a picture and lose the line (Golestan, 1937: the first line
    of a page's notes). On so little text neither of its modes finds every line on every page, so the page's own
    lines there and each mode's compete: the widest in all wins (`box`: a line's box). Only there: taking the page's
    other rules out too (the one under a running head) changes how it lays out the whole page, and loses lines of
    text."""
    found = find(img, None)
    if rule is None:
        return found
    middle = lambda f: (box(f)[1] + box(f)[3]) / 2
    strip = preprocess.erase(img, [rule], pad=4).crop((0, rule[1], img.width, img.height))
    tries = [[f for f in found if middle(f) >= rule[3]]] + [[shift(f, rule[1]) for f in find(strip, psm)] for psm in FOOT_PSMS]
    best = max(tries, key=lambda fs: sum(box(f)[2] - box(f)[0] for f in fs))
    return [f for f in found if middle(f) < rule[3]] + best


def _box(words: list[ocr.Word]) -> Box:
    return min(w.x0 for w in words), min(w.y0 for w in words), max(w.x1 for w in words), max(w.y1 for w in words)


class Tesseract:
    """Tesseract's layout analysis alone, without reading (`ocr.layout_words`, in the page mode `psm`), its lines split
    at column gaps (`ocr.split_columns`) and those under the foot rule found again (`_with_foot`)."""

    def __init__(self, lang: str = "fas", psm: int = 4):
        self.lang, self.psm = lang, psm
        self.name = self.named(lang)

    @staticmethod
    def named(lang: str) -> str:
        return f"{ocr.tesseract_version()} {lang}"  # e.g. "tesseract 5.3.0 fas": another version is another finder

    def find(self, image: Image.Image, rule: Box | None) -> list[FoundLine]:
        found = _with_foot(lambda im, psm: ocr.split_columns(ocr.layout_words(im, self.lang, psm or self.psm)),
                           image, rule, _box, lambda words, dy: [replace(w, y0=w.y0 + dy, y1=w.y1 + dy) for w in words])
        return [FoundLine(_box(words), tuple((w.x0, w.y0, w.x1, w.y1) for w in words)) for words in found]


DEFAULT = "tesseract"
FINDERS = {  # each made for the book's OCR language(s) and Tesseract's page mode (--psm)
    "tesseract": Tesseract,
}


def describe(name: str, lang: str) -> str:
    """The finder's name with its version, for report.json and the OCR cache key: without making it where it can
    name itself (`named`)."""
    if name not in FINDERS:
        raise ValueError(f"unknown line finder {name!r}: one of {', '.join(FINDERS)}")
    named = getattr(FINDERS[name], "named", None)
    return named(lang) if named else get(name, lang).name


def get(name: str, lang: str = "fas", psm: int = 4) -> Finder:
    if name not in FINDERS:
        raise ValueError(f"unknown line finder {name!r}: one of {', '.join(FINDERS)}")
    return FINDERS[name](lang, psm)
