"""Document model: OCR'd pages, their lines, and the paragraphs and sections built from them."""

from __future__ import annotations

import statistics
from dataclasses import asdict, dataclass, field


@dataclass
class Line:
    text: str
    bbox: tuple[int, int, int, int]  # (x0, y0, x1, y1) in pixels of the rendered page, origin top-left
    conf: float | None = None
    heading: bool = False  # a chapter heading, said so by a correction ("heading": true) or the
                           # contents page (contents.py); else found by layout
    id: str | None = None  # a set's line id until 0.22.0 (convert --lines, removed): always None now, kept so the
                           # saved and cached pages keep their shape (every line has "id": null)
    checked: bool = False  # its text is a person's (a corrected line), final: the steps that repair what OCR
                           # misreads (joined words, punctuation) and the half-spaces leave it alone. Never saved
                           # with a page: a cached or saved page is the engine's reading
    trail: dict | None = None  # its way through convert, for work/lines.json (trail.py); never saved with a page
    paragraph: str | None = None  # "start" or "continue": its paragraph break, said so by a correction ("paragraph"), final,
                                  # or by a title's second line (contents.py). Never saved with a page


@dataclass
class Page:
    number: int  # 1-based physical page number in the PDF
    route: str  # always "ocr" (kept in cached pages)
    width: int = 0
    height: int = 0
    lines: list[Line] = field(default_factory=list)
    settings: dict = field(default_factory=dict)  # what produced this result (cache key)
    seconds: float = 0.0
    stages: dict = field(default_factory=dict)  # seconds in each step of its reading: prepare (render, crop, rules),
                                                # find (the line finder), read (the reader; with Tesseract's whole page,
                                                # its finding too). Not in the cache key; left out of saved pages
    rules: list[tuple[int, int, int, int]] = field(default_factory=list)  # printed horizontal rules, boxes as bbox's
    notes: list[Line] = field(default_factory=list)  # the footnote block's lines, taken out of `lines` (notes.py)

    @property
    def mean_conf(self) -> float | None:
        confs = [ln.conf for ln in self.lines if ln.conf is not None]
        return sum(confs) / len(confs) if confs else None

    def to_dict(self) -> dict:
        d = asdict(self)
        for ln in d["lines"] + d["notes"]:
            del ln["checked"], ln["trail"], ln["paragraph"]
        return d

    @classmethod
    def from_dict(cls, d: dict) -> Page:
        line = lambda ln: Line(ln["text"], tuple(ln["bbox"]), ln["conf"], ln.get("heading", False),
                                ln.get("id"))
        return cls(**{**d, "lines": [line(ln) for ln in d["lines"]], "notes": [line(ln) for ln in d.get("notes", [])],
                      "rules": [tuple(r) for r in d.get("rules", [])]})


def usual_line_height(pages: list[Page]) -> float | None:
    """The book's usual line height: the median of its lines' heights, in pixels; None without lines."""
    heights = [ln.bbox[3] - ln.bbox[1] for p in pages for ln in p.lines]
    return statistics.median(heights) if heights else None


@dataclass
class Paragraph:
    # Inline segments: text strings, and ints marking where a physical page starts
    segments: list[str | int] = field(default_factory=list)
    heading: bool = False
    confs: list[float] = field(default_factory=list)  # OCR confidence of its lines
    sparse: bool = False  # from a title/credits/contents page
    verse: bool = False  # every line kept on its own (verse): the EPUB sets it apart
    end: bool = False  # a short line set against the end side, apart (a poem's place and date, a signature):
                       # a paragraph of its own, set at the end side (text.END_*)
    poem: bool = False  # couplets: "\n" between couplets, "\t" between a couplet's two half-lines
    id: str = ""  # its first line's page and place on it (p057-03): the EPUB's id for it
    link: tuple[str, int] | None = None  # a contents page's entry whose title was found: its heading's id, and which
                                         # segment (the title) the EPUB links to it
    from_contents: bool = False  # a heading whose text was taken from the contents page (text.apply_contents)

    @property
    def conf(self) -> float | None:
        return sum(self.confs) / len(self.confs) if self.confs else None

    def couplets(self) -> list[tuple[list[str | int], list[str | int]]]:
        """A poem's couplets, each its two half-lines' segments (text, and where pages start); a half-line found
        alone leaves the other empty."""
        out: list[tuple[list, list]] = [([], [])]
        half = 0
        for seg in self.segments:
            if seg == "\n":
                out.append(([], []))
                half = 0
            elif seg == "\t":
                half = 1
            else:
                out[-1][half].append(seg)
        return out

    @property
    def text(self) -> str:
        return "".join(s for s in self.segments if isinstance(s, str))


@dataclass
class Section:
    title: str
    paragraphs: list[Paragraph]
