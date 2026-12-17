"""The scorecard (ROADMAP.md "Reader and line-finding slots, and the scorecard"): fixed public-domain cases, one number per weak spot, saved
per engine version so that a change shows what it gained or lost.

- lines: a set's checked test lines (docs/TRAINING-DATA.md), each line image read on its own by a reader (readers.py);
- pages: whole pages through `convert`'s own OCR (line finding, reading, reading order, joined words split in a scan;
  not its half-spaces, which follow today's spelling rather than the print the checked text keeps)
  against checked text; the book's words for the splitter come from the scored pages only, not the whole book;
- exported: an exported PDF through everything after OCR (paragraphs) against its reference text;
- notes: a scan's footnotes on pages marked by hand, through `convert`'s own reading (notes found, their marks);
- speed: seconds a line and a page, peak memory.

Letters wrong ignore spaces and half-spaces (evaluate.compare); spacing is counted on its own (spacing()). Pages and
the exported PDF go through `convert`'s own reading whatever the reader above (its reader chosen by document type).
"""

from __future__ import annotations

import difflib
import hashlib
import html
import json
import re
import resource
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

from rtlbook import __version__, book, evaluate, pdf, pipeline
from rtlbook.chars import ZWNJ
from rtlbook.doctype import document_type, page_kind
from rtlbook.readers import Reader

PAGE_FILE = re.compile(r"p(\d+)\.txt")


def _gapped(text: str) -> tuple[str, list[str]]:
    """The text's letters (evaluate's normalization) and what follows each: "" (joined), "half" or "space"."""
    letters, gaps = "", []
    for word in text.split():
        first = True
        for part in word.split(ZWNJ):
            if not (ls := "".join(evaluate.words(part))):
                continue
            if gaps:
                gaps[-1] = "space" if first else "half"
            letters += ls
            gaps += [""] * len(ls)
            first = False
    return letters, gaps


def spacing(reference: str, text: str) -> tuple[int, int]:
    """(spacing errors, gaps between words in the reference): where the letters line up, each place where one text
    has a space, a half-space or nothing and the other something else counts once."""
    rl, rg = _gapped(reference)
    hl, hg = _gapped(text)
    errors = sum(rg[a + k] != hg[b + k]
                 for a, b, size in difflib.SequenceMatcher(None, rl, hl, autojunk=False).get_matching_blocks()
                 for k in range(size - 1))
    return errors, sum(bool(g) for g in rg[:-1])


def spacing_long(reference: str, text: str) -> tuple[int, int]:
    """spacing() for a whole book: the words lined up first (as evaluate.compare does), then spacing() on each stretch
    where they differ. Letters alone line up badly over a book (some 32 of them, each seen thousands of times) and
    slowly. Between two words that match, the gap is a space in both: never an error."""
    ref, hyp = reference.split(), text.split()
    errors = 0
    for tag, a1, a2, b1, b2 in difflib.SequenceMatcher(None, ref, hyp, autojunk=False).get_opcodes():
        if tag != "equal":
            errors += spacing(" ".join(ref[a1:a2]), " ".join(hyp[b1:b2]))[0]
    return errors, sum(bool(g) for g in _gapped(reference)[1][:-1])


def _decisions(set_dir: Path) -> tuple[list[dict], dict]:
    index = json.loads((set_dir / "lines.json").read_text(encoding="utf-8"))
    review = set_dir / "review.json"
    return index["lines"], json.loads(review.read_text(encoding="utf-8")) if review.exists() else {}


def _checked(set_dir: Path, line_id: str) -> str | None:
    gt = set_dir / f"{line_id}.gt.txt"
    return gt.read_text(encoding="utf-8").strip() if gt.exists() else None


def score_lines(set_dir: Path, reader: Reader) -> dict:
    """The reader on each checked test line of the set, alone."""
    lines, _ = _decisions(set_dir)
    test = [(ln["id"], ref) for ln in lines if ln["split"] == "test" and (ref := _checked(set_dir, ln["id"])) is not None]
    chars = errors = exact = sp_errors = sp_gaps = 0
    seconds = 0.0
    for line_id, ref in test:
        image = Image.open(set_dir / f"{line_id}.png")
        start = time.perf_counter()
        text, _ = reader.read(image)
        seconds += time.perf_counter() - start
        r = evaluate.compare(ref, text, trim=False)
        chars += r.ref_chars
        errors += r.char_errors
        exact += r.char_errors == 0
        e, g = spacing(ref, text)
        sp_errors += e
        sp_gaps += g
    data = "\n".join(f"{i}\t{ref}" for i, ref in sorted(test))
    return {"set": set_dir.name, "data": hashlib.sha256(data.encode()).hexdigest()[:12], "lines": len(test),
            "letters_wrong": round(errors / max(1, chars), 4), "exact": exact,
            "spacing_wrong": round(sp_errors / max(1, sp_gaps), 4),
            "seconds_a_line": round(seconds / max(1, len(test)), 3)}


def page_references(set_dir: Path | None, ref_dir: Path | None) -> dict[int, str]:
    """Checked text of whole pages: `p<N>.txt` files in ref_dir, and the set's test pages whose every line is decided
    (done, or skip: not a line of text), which take precedence."""
    refs = {}
    if ref_dir:
        for f in ref_dir.glob("p*.txt"):
            if m := PAGE_FILE.fullmatch(f.name):
                refs[int(m.group(1))] = f.read_text(encoding="utf-8")
    if set_dir:
        lines, review = _decisions(set_dir)
        by_page: dict[int, list[dict]] = {}
        for ln in lines:
            if ln["split"] == "test":
                by_page.setdefault(ln["page"], []).append(ln)
        for page, lns in by_page.items():
            status = [review.get(ln["id"], {}).get("status") for ln in lns]
            if all(s in ("done", "skip") for s in status) and "done" in status:
                refs[page] = "\n".join(t for ln in sorted(lns, key=lambda ln: ln["id"])
                                       if (t := _checked(set_dir, ln["id"])) is not None)
    return refs


def _document(pdf_path: Path, numbers: list[int]) -> str:
    doc = pdf.open_book(pdf_path)
    return document_type([page_kind(pdf.page_info(doc, n - 1)) for n in numbers]).kind


def _read(pdf_path: Path, numbers: list[int], jobs: int, find_notes: bool = False) -> tuple[list, str, int | None]:
    """The pages as `convert` reads them (its reader chosen by document type) and takes them on (book.lay_out,
    book.fix_words: joined words split in a scan only, no half-spaces); that reader; the words split."""
    document = _document(pdf_path, numbers)
    reader = pipeline.reader_for("auto", document)
    with tempfile.TemporaryDirectory() as cache:
        pages = pipeline.extract_pages(pdf_path, numbers, Path(cache), pipeline.OcrSettings(reader=reader), jobs)
    book.lay_out(pages, find_notes)
    split, _ = book.fix_words(pages, split_joined=document == "scan", half_spaces=False)
    return pages, reader, split


def score_pages(pdf_path: Path, refs: dict[int, str], jobs: int) -> dict:
    pages, reader, split = _read(pdf_path, sorted(refs), jobs)
    total = {"ref_chars": 0, "char_errors": 0, "line_ref_chars": 0, "line_char_errors": 0, "missing_lines": 0,
             "extra_ocr_lines": 0}
    ref_lines = sp_errors = sp_gaps = 0
    for page in pages:
        text = "\n".join(ln.text for ln in page.lines)
        r = evaluate.compare(refs[page.number], text, trim=False)
        for k in total:
            total[k] += getattr(r, k)
        e, g = spacing(refs[page.number], text)
        sp_errors, sp_gaps = sp_errors + e, sp_gaps + g
        ref_lines += sum(1 for t in refs[page.number].splitlines() if evaluate.words(t))
    return {"pages": sorted(refs), "lines": ref_lines,
            "letters_wrong": round(total["char_errors"] / max(1, total["ref_chars"]), 4),
            "letters_wrong_by_line": round(total["line_char_errors"] / max(1, total["line_ref_chars"]), 4),
            "lines_missing": total["missing_lines"], "lines_extra": total["extra_ocr_lines"],
            "spacing_wrong": round(sp_errors / max(1, sp_gaps), 4), "joined_split": split, "reader": reader,
            "seconds_a_page": round(sum(p.seconds for p in pages) / max(1, len(pages)), 2)}


def score_exported(pdf_path: Path, reference: Path, jobs: int) -> dict:
    from rtlbook.text import build_paragraphs

    pages, reader, split = _read(pdf_path, list(range(1, len(pdf.open_book(pdf_path)) + 1)), jobs)
    text = "\n".join(p.text for p in build_paragraphs(pages))
    ref = reference.read_text(encoding="utf-8")
    r = evaluate.compare(ref, text)
    e, g = spacing(ref, text)
    return {"pdf": pdf_path.name, "pages": len(pages), "letters_wrong": round(r.cer, 4),
            "spacing_wrong": round(e / max(1, g), 4), "joined_split": split, "reader": reader,
            "seconds_a_page": round(sum(p.seconds for p in pages) / max(1, len(pages)), 2)}


def score_notes(pdf_path: Path, truth: dict, jobs: int) -> dict:
    """Footnotes on pages marked by hand (tests/data/golestan): the pages through `convert`'s own reading, notes
    found and split, marks found in the text. A mark is right when it is the note's and follows the word marked (its
    letters, allowing for a misread one); a note with two marks counts both."""
    from rtlbook.notes import NOTEREF, is_ref, mark_refs

    pages, reader, _ = _read(pdf_path, sorted(int(n) for n in truth), jobs, find_notes=True)
    marked = mark_refs(pages)
    found = {}  # page: [(note number, the word before its mark)]
    for page in pages:
        for ln in page.lines:
            words = ln.text.split(" ")
            for i, w in enumerate(words):
                for at, ch in enumerate(w):
                    if is_ref(ch):
                        before = w[:at] or (words[i - 1] if i else "")
                        found.setdefault(page.number, []).append((marked[ord(ch) - NOTEREF].number, before))
    letters = lambda w: "".join(evaluate.words(w))
    same = lambda a, b: letters(a).endswith(letters(b)) or \
        difflib.SequenceMatcher(None, letters(a)[-len(letters(b)) - 2:], letters(b)).ratio() >= 0.75
    score = dict.fromkeys(("notes", "notes_found", "notes_extra", "marks", "marks_right", "marks_wrong_word",
                           "marks_extra"), 0)
    for n, want in truth.items():
        n = int(n)
        numbers = {b.number for b in marked if b.page == n and b.number is not None}
        score["notes"] += len(want["notes"])
        score["notes_found"] += len(numbers & set(want["notes"]))
        score["notes_extra"] += len(numbers - set(want["notes"]))
        left = list(found.get(n, []))
        score["marks"] += len(want["marks"])
        for number, word in want["marks"]:
            hit = next((f for f in left if f[0] == number and same(f[1], word)), None) or \
                next((f for f in left if f[0] == number), None)
            if hit:
                left.remove(hit)
                score["marks_right" if same(hit[1], word) else "marks_wrong_word"] += 1
        score["marks_extra"] += len(left)
    return {"pdf": pdf_path.name, "pages": sorted(int(n) for n in truth), "reader": reader, **score}


def peak_memory_mb() -> int:
    """The largest resident size of this process or any page worker it waited for (Linux reports kB)."""
    kb = max(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
    return round(kb / 1024)


def record(reader: Reader, **parts) -> dict:
    return {"date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "engine": __version__,
            "reader": reader.name, **{k: v for k, v in parts.items() if v is not None}}


BEST, WORST, REST = "#2f6fb0", "#e07b24", "#9a9a9a"  # bar colours


def _chart(title: str, labels: list[str], values: list[float], show) -> str:
    """A horizontal bar chart as SVG, fewer is better: the lowest bar blue and the highest orange when one reader
    alone holds it, each value at its bar's end. Drawn here, not in Mermaid: its bars start a little before the
    axis's zero, and its values on bars all shrink to fit the shortest bar."""
    width, left, row, top = 640, 230, 28, 32
    span = (width - left - 80) / (max(values + [0]) or 1)
    best = min(values) if values.count(min(values)) == 1 and len(set(values)) > 1 else None
    worst = max(values) if values.count(max(values)) == 1 and len(set(values)) > 1 else None
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{top + row * len(values) + 4}" '
           'font-family="-apple-system, Segoe UI, Helvetica, Arial, sans-serif" font-size="13">',
           "<style>text { fill: #1f2328 } .label { fill: #59636e } @media (prefers-color-scheme: dark) "
           "{ text { fill: #e6edf3 } .label { fill: #9198a1 } }</style>",
           f'<text x="0" y="18" font-size="14" font-weight="600">{html.escape(title)}</text>']
    for k, (label, v) in enumerate(zip(labels, values)):
        y, w = top + row * k, round(v * span, 1)
        colour = BEST if v == best else WORST if v == worst else REST
        out += [f'<text class="label" x="{left - 10}" y="{y + row / 2}" dy="0.35em" text-anchor="end">'
                f"{html.escape(label)}</text>",
                f'<rect x="{left}" y="{y + 5}" width="{w}" height="{row - 10}" rx="2" fill="{colour}"/>',
                f'<text x="{left + w + 6}" y="{y + row / 2}" dy="0.35em">{html.escape(show(v))}</text>']
    out.append(f'<line x1="{left}" x2="{left}" y1="{top}" y2="{top + row * len(values)}" stroke="#8c959f"/>')
    return "\n".join(out + ["</svg>"]) + "\n"


def _label(reader: str) -> str:
    """A reader's name on the scorecard page, marked when rtlbook's image ships it"""
    if reader.startswith("tesseract") or reader == "parisaocr fa-0.1 onnx":
        return f"{reader} (**in rtlbook**)"
    if reader == "parisaocr fa-0.1":
        return f"{reader} (PyTorch, the reference)"
    return reader


READER_CHARTS = Path("bench/readers/charts")  # the readers compared on the regression's books (regress.compare_readers)


def report(entries: list[dict], reader_charts: Path = READER_CHARTS) -> dict[str, str]:
    """bench/README.md (the readers on the regression's books, when compared there; the readers side by side on the
    newest checked lines, convert's own numbers, and every run) and its charts in charts/, by path."""
    out = ["# Scorecard", "",
           "Written by `make bench` from [`results.jsonl`](results.jsonl) after every run: don't edit by hand. What each "
           "number means: `src/rtlbook/bench.py` and docs/ROADMAP.md (\"Reader and line-finding slots, and the scorecard\").",
           ""]
    compared = sorted(reader_charts.glob("fa-*.svg")) if reader_charts.is_dir() else []
    if compared:
        out += ["## Readers on the regression's books", "",
                "The same scan read by each reader and scored against the same checked text, by `make compare-readers` "
                "(records in [`readers/`](readers/), all their figures on `make bench-page`): what replaces the lines "
                "below once it ranks the readers as they do.", "",
                *(f"![{p.stem.replace('-', ' ')}](readers/charts/{p.name})\n" for p in compared)]
    charts = {}
    with_lines = [e for e in entries if e.get("lines")]
    if with_lines:
        data = with_lines[-1]["lines"]["data"]
        latest = {}
        for e in with_lines:
            if e["lines"]["data"] == data:
                latest[e["reader"]] = e
        rows = sorted(latest.values(), key=lambda e: e["lines"]["letters_wrong"])
        ln = rows[0]["lines"]
        out += ["## Line readers on the same checked lines", "",
                f"Each reader reads the {ln['lines']} checked test lines of `{ln['set']}` (data `{data}`) one line "
                "image at a time, cut by rtlbook. Letters wrong ignore spaces and half-spaces; word gaps wrong count "
                "only those. Fewer is better. Image size: rtlbook's own image for Tesseract `fas` and ParisaOCR, the "
                "readers image (all the other readers together) for the rest. **In rtlbook**: the readers its image "
                "ships; ParisaOCR's own PyTorch reader is the reference its ONNX version matches.", "",
                "| Reader | Letters wrong | Lines all right | Word gaps wrong | Seconds a line | Memory, MB | Image, MB "
                "| Run |", "|---|---|---|---|---|---|---|---|"]
        for e in rows:
            ln = e["lines"]
            out.append(f"| {_label(e['reader'])} | {ln['letters_wrong']:.2%} | {ln['exact']} of {ln['lines']} | "
                       f"{ln['spacing_wrong']:.1%} | {ln['seconds_a_line']} | {e.get('memory_mb', '')} | "
                       f"{e.get('image_mb', '')} | {e['date'][:10]}, `{e.get('commit', '')}` |")
        names = [e["reader"] for e in rows]
        charts = {
            "charts/letters-wrong.svg": _chart("Letters wrong", names, [100 * e["lines"]["letters_wrong"] for e in rows],
                                               lambda v: f"{v:.2f}%"),
            "charts/word-gaps-wrong.svg": _chart("Word gaps wrong", names,
                                                 [100 * e["lines"]["spacing_wrong"] for e in rows], lambda v: f"{v:.1f}%"),
            "charts/time.svg": _chart("Milliseconds a line", names, [1000 * e["lines"]["seconds_a_line"] for e in rows],
                                      lambda v: f"{v:.0f} ms"),
            "charts/memory.svg": _chart("Memory", names, [e.get("memory_mb", 0) for e in rows], lambda v: f"{v} MB"),
        }
        out += ["", "Fewer is better in all four: the best blue, the worst orange. The first two: how well each reads; "
                "the last two: what it costs to run, one CPU thread.", "",
                *(f"![{path.split('/')[-1].removesuffix('.svg').replace('-', ' ')}]({path})\n" for path in charts)]
    with_pages = [e for e in entries if e.get("pages") or e.get("exported")]
    if with_pages:
        e = with_pages[-1]
        out += ["## Whole pages and an exported PDF, through `convert`", "",
                "`convert`'s own OCR, whatever the reader above: Tesseract finds the lines; a scan's are cut and read one "
                "by one (`--reader auto`: ParisaOCR from 2026-10-16, Tesseract before), an exported PDF's whole pages in "
                "one Tesseract call (`page`).", "",
                "| Case | Read with | Letters wrong | Word gaps wrong | More | Seconds a page |", "|---|---|---|---|---|---|"]
        via = lambda d: f"`{d.get('reader', 'page')}`"
        gaps = lambda d: f"{d['spacing_wrong']:.1%}" if "spacing_wrong" in d else ""
        split = lambda d: f"words split: {d['joined_split']}" if d.get("joined_split") is not None else ""
        if pg := e.get("pages"):
            out.append(f"| Pages {', '.join(map(str, pg['pages']))} ({pg['lines']} lines) | {via(pg)} | {pg['letters_wrong']:.2%} "
                       f"| {gaps(pg)} | lines lost or merged: {pg['lines_missing']}, extra: {pg['lines_extra']}"
                       f"{', ' + split(pg) if split(pg) else ''} | {pg['seconds_a_page']} |")
        if ex := e.get("exported"):
            out.append(f"| Exported PDF, `{ex['pdf']}` ({ex['pages']} pages) | {via(ex)} | {ex['letters_wrong']:.2%} | {gaps(ex)} | "
                       f"{split(ex)} | {ex['seconds_a_page']} |")
        out += ["", f"From the run of {e['date'][:10]} (`{e.get('commit', '')}`, rtlbook {e['engine']}).", ""]
    with_notes = [e for e in entries if e.get("notes")]
    if with_notes:
        e = with_notes[-1]
        nt = e["notes"]
        out += ["## Footnotes in a scan, through `convert`", "",
                f"Pages {', '.join(map(str, nt['pages']))} of `{nt['pdf']}`, their notes and note marks marked by hand "
                "(`tests/data/golestan`): notes found and split at their numbers, and the marks in the text, each "
                "right when it is its note's and follows the word marked.", "",
                "| Notes found | Notes that aren't | Marks right | Marks after another word | Marks that aren't |",
                "|---|---|---|---|---|",
                f"| {nt['notes_found']} of {nt['notes']} | {nt['notes_extra']} | {nt['marks_right']} of {nt['marks']} | "
                f"{nt['marks_wrong_word']} | {nt['marks_extra']} |", "",
                f"From the run of {e['date'][:10]} (`{e.get('commit', '')}`, rtlbook {e['engine']}).", ""]
    out += ["## Every run", "", "Newest first. Lines and pages compare only between runs on the same data.", "",
            "| Date | Commit | rtlbook | Reader | Lines (data) | Letters wrong | Word gaps wrong | Pages, letters wrong "
            "| Exported, letters wrong |", "|---|---|---|---|---|---|---|---|---|"]
    for e in reversed(entries):
        x, pg, ex = e.get("lines") or {}, e.get("pages") or {}, e.get("exported") or {}
        pct = lambda d, k, f=".2%": format(d[k], f) if k in d else ""
        out.append(f"| {e['date'][:16].replace('T', ' ')} | `{e.get('commit', '')}` | {e['engine']} | {e['reader']} | "
                   f"{x.get('lines', '')} (`{x.get('data', '')}`) | {pct(x, 'letters_wrong')} | "
                   f"{pct(x, 'spacing_wrong', '.1%')} | {pct(pg, 'letters_wrong')} | {pct(ex, 'letters_wrong')} |")
    return {"README.md": "\n".join(out) + "\n", **charts}
