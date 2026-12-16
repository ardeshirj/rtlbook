"""A book's pages from a checked set of lines (docs/TRAINING-DATA.md) instead of OCR: `convert --lines SET`. Each line
keeps its place on the page (its box) and takes the set's text: a checked line's `<id>.gt.txt`, else the text two
independent readings agreed on (`<id>.agreed.txt`, in a frozen version), else an unsure line's best guess; a line
marked skip (not printed text) is left out, and a line nobody decided keeps what OCR read. A frozen version's manifest
(`manifest.json` beside lines.json, docs/TRAINING-DATA.md "Frozen versions") has the last word on each line's status:
it also holds what was decided at freeze, such as a line skipped by agreement. Everything after reading
(reading order, page numbers and running titles, footnotes, paragraphs, chapters) then runs as for OCR (DESIGN.md §4.11):
the page's printed rules, which the footnotes need, are found on the PDF's page.
"""

from __future__ import annotations

import fnmatch
import json
import re
from collections import Counter
from pathlib import Path

from rtlbook import pdf, preprocess
from rtlbook.model import Line, Page

CHECKED_CONF = 100.0  # a line's confidence: the text is a person's, or two readings that agree


def line_text(folder: Path, line: dict, decision: dict | None) -> tuple[str | None, str]:
    """The text a line takes (None: leave it out) and where it came from: checked, agreed, unsure, skip or ocr."""
    status = (decision or {}).get("status")
    gt, agreed = folder / f"{line['id']}.gt.txt", folder / f"{line['id']}.agreed.txt"
    if status == "skip":
        return None, "skip"
    if status == "done":
        return (gt.read_text(encoding="utf-8") if gt.exists() else decision.get("text", "")).strip(), "checked"
    if agreed.exists():
        return agreed.read_text(encoding="utf-8").strip(), "agreed"
    if status == "unsure":
        return (decision.get("text") or line.get("ocr", "")).strip(), "unsure"
    return line.get("ocr", "").strip(), "ocr"


def pages(folder: Path, pdf_path: Path, numbers: list[int], dpi: int = 300,
          edition: dict | None = None) -> tuple[list[Page], Counter]:
    """The PDF's pages `numbers` with the set's lines, and how many lines took each source. The set's boxes are in
    pixels of the page rendered at `dpi` (rtlbook lines' default, 300). An edition (convert --edition) names the lines
    that start chapters (`chapters`: [{"line": id}], the line itself the heading; or {"line": id, "title": text}, a
    heading with that title just before the line, where the printed title isn't a usable line) and the lines to leave
    out (`drop`: ids, or patterns like
    "p152-*"), by the set's line ids, and editorial changes to the text (`replace`: [{"pattern": regex, "with": text}],
    applied to each line in turn, such as an old typesetting of dialogue the book shows another way); the set keeps
    the text as printed."""
    edition = edition or {}
    starts = {c["line"] for c in edition.get("chapters", []) if not c.get("title")}
    titled = {c["line"]: c["title"] for c in edition.get("chapters", []) if c.get("title")}
    drop = edition.get("drop", [])
    replace = [(re.compile(r["pattern"]), r["with"]) for r in edition.get("replace", [])]
    index = json.loads((folder / "lines.json").read_text(encoding="utf-8"))
    review_file, manifest_file = folder / "review.json", folder / "manifest.json"
    review = json.loads(review_file.read_text(encoding="utf-8")) if review_file.exists() else {}
    if manifest_file.exists():  # a status decided at freeze (agreed, or skip by agreement) is in the manifest only
        for e in json.loads(manifest_file.read_text(encoding="utf-8")).get("lines", []):
            review[e["id"]] = {**review.get(e["id"], {}), "status": e["status"]}
    doc = pdf.open_book(pdf_path)
    by_page: dict[int, list[Line]] = {n: [] for n in numbers}
    sources: Counter = Counter()
    for ln in sorted(index["lines"], key=lambda ln: ln["id"]):
        if ln["page"] not in by_page:
            continue
        if any(fnmatch.fnmatchcase(ln["id"], d) for d in drop):
            sources["dropped"] += 1
            continue
        text, source = line_text(folder, ln, review.get(ln["id"]))
        sources[source] += 1
        for pattern, new in replace if text else ():
            text, n = pattern.subn(new, text)
            sources["replaced"] += n
        if ln["id"] in titled:  # a chapter whose title isn't a usable line: the title, a heading just above the line
            x0, y0, x1, _ = ln["box"]
            by_page[ln["page"]].append(Line(titled[ln["id"]], (x0, y0 - 2, x1, y0 - 1), CHECKED_CONF, True,
                                            ln["id"] + "-title", checked=True))
            sources["titles"] += 1
        if text:
            by_page[ln["page"]].append(Line(text, tuple(ln["box"]), CHECKED_CONF, ln["id"] in starts, ln["id"],
                                            checked=True))
    out = []
    for n in numbers:
        w, h = doc[n - 1].get_size()
        out.append(Page(n, "ocr", round(w * dpi / 72), round(h * dpi / 72), by_page[n],
                        {"route": "set", "set": folder.name, "dpi": dpi}, rules=page_rules(doc, n, dpi)))
    return out, sources


EDITION_KEYS = {"chapters", "drop", "replace", "quotes", "title", "author"}


def edition_problems(folder: Path, edition: dict) -> list[str]:
    """What in an edition would silently do nothing: a key it doesn't know (a misspelling), a chapter's line or a
    line to drop that isn't in the set."""
    ids = {ln["id"] for ln in json.loads((folder / "lines.json").read_text(encoding="utf-8"))["lines"]}
    problems = [f"unknown key {k!r} (known: {', '.join(sorted(EDITION_KEYS))})" for k in edition if k not in EDITION_KEYS]
    problems += [f"chapter line {c.get('line')!r} isn't in the set" for c in edition.get("chapters", [])
                 if c.get("line") not in ids]
    problems += [f"drop {d!r} matches no line" for d in edition.get("drop", [])
                 if not any(fnmatch.fnmatchcase(i, d) for i in ids)]
    return problems


RULES_DPI = 150  # enough to find a printed rule, in half the time of the set's 300


def page_rules(doc, number: int, dpi: int) -> list[tuple[int, int, int, int]]:
    """The page's printed rules (the one above its notes), in pixels of the page rendered at `dpi`, as OCR finds
    them (pipeline): a set keeps its lines, not the page's rules."""
    img = preprocess.binarize(pdf.render(doc, number - 1, RULES_DPI))
    k = dpi / RULES_DPI
    return [tuple(round(v * k) for v in r) for r in preprocess.horizontal_rules(img, RULES_DPI)]
