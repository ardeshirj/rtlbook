"""A person's corrections of lines the engine read (`convert --corrections FILE`, DESIGN.md §4.11): a JSON list of
{"page": the PDF's page, "bbox": the line's box as in work/pages/NNNN.json, "text": the right text, "was": the
engine's reading that was corrected (optional), "heading": true for a line that is a chapter's or a story's title
(optional)}. Each entry replaces the text of the one line whose box it matches
(MATCH); empty text leaves the line out. A corrected line is checked text (model.Line.checked) and has no
confidence: it is sure. Its text is final: no words are split in it and no half-spaces made (its spaces are the
person's), only what joins lines into paragraphs (text.build_paragraphs) and the book's digits touch it. A heading
entry makes its line a heading (model.Line.heading; its text may be the engine's own, `text` the same as `was`): a
paragraph of its own that starts a section, never taken for a running head. "paragraph": "start" or "continue" settles its line's paragraph break: it
starts a paragraph, or continues the one before (the book's first line, with nothing before it, starts one all the
same); final, as the text is: no rule of text.build_paragraphs moves it. A heading always starts its paragraph, so a
heading entry can't continue one.

"add": true puts a line where the engine found none (a title on a page its layout found nothing on; a heading the
print doesn't have): a new checked line at the entry's box, taking its place on the page by reading order like any
other. It needs text and has no `was`. Its box may not touch a found line's at all (nor another added line's): the
person draws it in the blank it fills, so any overlap is a line that is there already, to correct and not to add;
the share that matches an entry to its line (MATCH) would let half a found line be set twice.

A file that doesn't fit the pages is refused whole, every problem named: an entry matching no line (without "add")
or more than one, two entries for one line, a line added over a found one. A line read differently from an entry's `was` (another engine version) is still corrected,
and counted.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from rtlbook.model import Line, Page

MATCH = 0.5  # an entry is a line's when their boxes overlap this much (intersection over union; lines.carry_over's)
KEYS = {"page", "bbox", "text", "was", "heading", "add", "paragraph"}
BREAKS = ("start", "continue")  # "paragraph": a corrected line starts a paragraph, or continues the one before
GONE = {"spacing": "\"spacing\" was removed in 0.26.0: every corrected line keeps its spaces as given now; "
                   "leave the key out"}  # a key a file may still carry, refused with what to do


class CorrectionError(ValueError):
    """A corrections file that can't be read, or doesn't fit the pages: the message says where."""


def load(path: Path) -> tuple[list[dict], str]:
    """The file's entries, checked, and its SHA-256 (for report.json)."""
    data = path.read_bytes()
    try:
        entries = json.loads(data.decode("utf-8"))
    except ValueError as e:
        raise CorrectionError(f"{path}: not JSON ({e})") from e
    if not isinstance(entries, list):
        raise CorrectionError(f"{path}: a JSON list of {{page, bbox, text, was}} entries")
    number = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
    for n, e in enumerate(entries, 1):
        for key in set(e) & set(GONE) if isinstance(e, dict) else ():
            raise CorrectionError(f"{path}: entry {n}: {GONE[key]}: {json.dumps(e, ensure_ascii=False)[:200]}")
        ok = (isinstance(e, dict) and set(e) <= KEYS and isinstance(e.get("page"), int)
              and not isinstance(e.get("page"), bool) and isinstance(e.get("text"), str)
              and isinstance(e.get("bbox"), list) and len(e["bbox"]) == 4 and all(map(number, e["bbox"]))
              and isinstance(e.get("was", ""), str) and isinstance(e.get("heading", False), bool)
              and isinstance(e.get("add", False), bool) and e.get("paragraph", "start") in BREAKS)
        if not ok:
            raise CorrectionError(f"{path}: entry {n} isn't {{page: number, bbox: [x0, y0, x1, y1], text: string, "
                                  f"was: string (optional), heading, add: true or false (optional), paragraph: \"start\" or "
                                  f"\"continue\" (optional)}}: "
                                  f"{json.dumps(e, ensure_ascii=False)[:200]}")
        for wrong, why in ((e.get("heading") and not e["text"].strip(), "is a heading without text (empty text drops a line)"),
                           (e.get("add") and not e["text"].strip(), "adds a line without text"),
                           (e.get("add") and "was" in e, "adds a line and has a `was` (there was no reading)"),
                           ("paragraph" in e and not e["text"].strip(), "sets the paragraph break of a line it leaves out"),
                           (e.get("heading") and e.get("paragraph") == "continue",
                            "is a heading that continues a paragraph (a heading starts its own)")):
            if wrong:
                raise CorrectionError(f"{path}: entry {n} {why}: {json.dumps(e, ensure_ascii=False)[:200]}")
    return entries, hashlib.sha256(data).hexdigest()


def _overlap(a, b) -> float:
    """Intersection over union of two boxes (x0, y0, x1, y1), as lines.overlap."""
    w, h = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
    inter = max(0, w) * max(0, h)
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union else 0.0


def _touch(a, b) -> bool:
    """Two boxes share some area."""
    return min(a[2], b[2]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[1], b[1])


def apply(pages: list[Page], entries: list[dict]) -> dict[str, int]:
    """Correct the pages' lines in place, before anything is made of them (layout, furniture, notes, paragraphs):
    how many entries were applied, how many of their lines read differently from `was`, how many lines were dropped,
    how many were made headings, how many lines were added, how many paragraph breaks were set.
    CorrectionError, and no line changed, when an entry doesn't match exactly one line of its own, or adds a line
    where there is one."""
    by_number = {p.number: p for p in pages}
    problems, taken, matched, added = [], set(), [], []
    for e in entries:
        where = f"page {e['page']}, box {e['bbox']}"
        page = by_number.get(e["page"])
        if page is not None and e.get("add"):
            over = [list(ln.bbox) for ln in page.lines if _touch(ln.bbox, e["bbox"])]
            again = [a["bbox"] for p, a in added if p is page and _touch(a["bbox"], e["bbox"])]
            if over:
                problems.append(f"{where}: adds a line over the found line{'s' * (len(over) > 1)} at "
                                f"{', '.join(map(str, over))}")
            elif again:
                problems.append(f"{where}: adds a line over the one added at {again[0]}")
            else:
                added.append((page, e))
            continue
        hits = [ln for ln in page.lines if _overlap(ln.bbox, e["bbox"]) >= MATCH] if page else []
        if page is None:
            problems.append(f"{where}: the page isn't among those converted")
        elif not hits:
            problems.append(f"{where}: matches no line")
        elif len(hits) > 1:
            problems.append(f"{where}: matches {len(hits)} lines ({', '.join(str(list(h.bbox)) for h in hits)})")
        elif id(hits[0]) in taken:
            problems.append(f"{where}: a second correction of the line at {list(hits[0].bbox)}")
        else:
            taken.add(id(hits[0]))
            matched.append((page, hits[0], e))
    if problems:
        raise CorrectionError(f"{len(problems)} of {len(entries)} corrections don't fit the pages: " + "; ".join(problems))
    differ = dropped = headings = 0
    breaks = sum("paragraph" in e for e in entries)
    for page, ln, e in matched:
        differ += "was" in e and ln.text.strip() != e["was"].strip()
        if e["text"].strip():
            ln.text, ln.conf, ln.checked = e["text"].strip(), None, True
            ln.paragraph = e.get("paragraph")
            if e.get("heading"):
                ln.heading = True
                headings += 1
        else:
            page.lines = [other for other in page.lines if other is not ln]
            dropped += 1
    for page, e in added:  # its place among the page's lines is made later, from the boxes (book.lay_out)
        page.lines.append(Line(e["text"].strip(), tuple(round(v) for v in e["bbox"]), None, bool(e.get("heading")),
                               checked=True, paragraph=e.get("paragraph")))
        headings += bool(e.get("heading"))
    return {"applied": len(matched) + len(added), "differ_from_was": differ, "dropped": dropped, "headings": headings,
            "added": len(added), "paragraph_breaks": breaks}
