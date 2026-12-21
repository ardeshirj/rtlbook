"""Each line's way through `convert`, written to work/lines.json (DESIGN.md §4.11): its page and box, the engine's
reading, what each step that changes a line's words made of it (a correction, the joined-word split, the
half-spaces), and its final text: its share of its paragraph once every step is done (letters' forms, the
punctuation repairs, a broken می- joined to the next line, the book's digits), with the paragraph's id (the EPUB's),
or why it was left out. A person correcting a book goes from a mistake in the EPUB to the line's box, and sees which
step made it.

A line's record (Line.trail, a dict) is made when the pages are read and kept by the steps; a step that replaces a
Line (a note's mark put in, --verse's pieces joined) passes the same dict on. build_paragraphs puts in it the
paragraph and the place in its segments the line's text went to (`at`), read when the book is done. What lies
between lines (the space or line break joining them, a space taken out before a closing mark that starts a line)
is the paragraph's: paragraphs.txt. A heading whose text was taken from the contents page gives its first line the
whole heading, its other lines "" (`contents`: true).
"""

from __future__ import annotations

import json
from pathlib import Path

from rtlbook.model import Page

STEPS = ("corrected", "split", "half_spaces")  # the steps before paragraphs, each kept only where it changed the text


def start(pages: list[Page]) -> list[dict]:
    """A record for each line read: every record, in page order (the book's lines, as `lines.json` lists them)."""
    every = []
    for p in pages:
        for ln in p.lines:
            ln.trail = {"page": p.number, "bbox": list(ln.bbox), "read": ln.text}
            every.append(ln.trail)
    return every


def corrected(pages: list[Page], every: list[dict]) -> None:
    """After the corrections: a corrected line's text (an added line's record made: it has no reading), a line made a
    heading by one, a line one dropped."""
    for p in pages:
        for ln in p.lines:
            if ln.trail is None:
                ln.trail = {"page": p.number, "bbox": list(ln.bbox), "read": None}
                every.append(ln.trail)
            if ln.checked:
                ln.trail["corrected"] = ln.text
    left_out(pages, every, "a correction")


def step(pages: list[Page], name: str) -> None:
    """After a step that changes lines' words (STEPS): its text, where it changed it."""
    for p in pages:
        for ln in p.lines:
            if ln.trail is not None and ln.text != _last(ln.trail):
                ln.trail[name] = ln.text


def left_out(pages: list[Page], every: list[dict], why: str) -> None:
    """Records of lines no longer on their pages (nor among their notes): left out for `why`."""
    there = {id(ln.trail) for p in pages for ln in p.lines + p.notes}
    for t in every:
        if id(t) not in there and "dropped" not in t:
            t["dropped"] = why


def _last(t: dict) -> str | None:
    return next((t[k] for k in reversed(STEPS) if k in t), t["read"])


def write(path: Path, pages: list[Page], every: list[dict], mark, digits) -> None:
    """lines.json, once the book is built: a JSON list, a line of the file each, in page order, by reading order
    within a page (its notes after its text, then the lines left out). `mark` writes a note's mark ([^N], as
    paragraphs.txt); `digits` puts the book's digits in a note's line (a paragraph has them already)."""
    for p in pages:
        for ln in p.notes:
            if ln.trail is not None:
                ln.trail.update(note=True, text=digits(ln.text))
    order = {id(ln.trail): k for p in pages for k, ln in enumerate(p.lines + p.notes)}
    first = {}  # a paragraph's first line's place in it
    for t in every:
        if "at" in t:
            first[id(t["at"][0])] = min(first.get(id(t["at"][0]), t["at"][1]), t["at"][1])
    rows = []
    for t in sorted(every, key=lambda t: (t["page"], id(t) not in order, order.get(id(t), 0), t["bbox"][1])):
        row = {k: t[k] for k in ("page", "bbox", "read", *STEPS) if k in t}
        row["text"] = None
        if "at" in t:
            para, k = t["at"]
            if para.from_contents:
                text = para.text if k == first[id(para)] else ""
                row["contents"] = True
            else:
                text = para.segments[k]
            row.update(text="".join(map(mark, text)), paragraph=para.id, **({"heading": True} if para.heading else {}), **({"end": True} if para.end else {}))
        elif "text" in t:
            row["text"] = "".join(map(mark, t["text"]))
        row.update({k: t[k] for k in ("note", "dropped") if k in t})
        rows.append(json.dumps(row, ensure_ascii=False))
    path.write_text("[\n" + ",\n".join(rows) + "\n]\n", encoding="utf-8")
