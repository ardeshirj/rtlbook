"""A PDF into an EPUB, the whole of `rtlbook convert` but its arguments and its console: the pages chosen and their
kinds, the script check, the OCR (or saved pages), a person's corrections of its lines
(corrections.py), book.py's steps on the text, the title and author, the EPUB, epubcheck and report.json. `convert`
builds the Settings, shows the events as they come (on_event) and prints the report run returns; any other program
can call run the same way.

Apart from book.py, which holds only the steps on the text that the footnotes' test (bench.py) shares: these read the PDF
and the page cache and write the work folder and the EPUB.
"""

from __future__ import annotations

import json
import os
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Callable

from rtlbook import __version__, pdf, script
from rtlbook.doctype import PageKind, confidence_message, document_type, page_kind

if TYPE_CHECKING:
    from rtlbook.backmatter import BackPage

COVER_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}  # --cover: suffix to media type


class ConvertError(Exception):
    """A conversion refused before its EPUB is written: the message to show, and the exit code (2: the input)."""

    def __init__(self, message: str, code: int = 2):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Language:
    """What the OCR language turns on: Farsi's own steps, and the EPUB's language."""

    epub: str  # the EPUB's language code
    digits: str  # --digits auto: "fa" (Persian ۰-۹) or "keep"
    split_joined: bool  # words run together split (joined.py; a scan's, and not in a checked line)
    half_spaces: bool  # half-spaces made (halfspace.py)


def language(lang: str) -> Language:
    """Tesseract's language(s), e.g. fas or fas+ara: Farsi first turns its steps on."""
    fas = lang.startswith("fas")
    return Language(epub="fa" if fas else lang[:2], digits="fa" if fas else "keep", split_joined=fas, half_spaces=fas)


@dataclass(frozen=True)
class Settings:
    """`rtlbook convert`'s options (its --help says what each does), output and work resolved, --back-matter read."""

    pdf: Path  # a PDF, or a folder of its saved pages (rtlbook regress)
    output: Path
    work: Path
    title: str | None = None
    author: str | None = None
    lang: str = "fas"
    pages: str | None = None
    dpi: int = 300
    psm: int = 4
    binarize: bool = True
    crop: float = 0.0
    jobs: int = 0  # 0: the CPUs it may use
    cover: Path | None = None
    no_cover: bool = False
    drop_lines: str | None = None
    digits: str = "auto"
    embed_font: bool = True
    min_line_conf: float = 0.0
    chunk_pages: int = 20
    check_script: bool = True
    reader: str = "auto"
    scan_reader: str = "parisaocr"
    finder: str = "tesseract"
    split_joined: bool = True
    half_spaces: bool = True
    back_page: BackPage | None = None
    corrections: Path | None = None
    words: Path | None = None  # a word list: ParisaOCR's unsure gaps decided by it (gaps.py)
    verse: bool = False  # a book of verse set flush right: its lines kept, stanzas and titles (text.build_paragraphs)


# on_event(kind, **fields), in this order: doctype (kinds), script (check; when checked), start (pages, document,
# script, script_expected), ocr (total), message (text, style) and page (page, done, total, cached) as they come,
# ocr_done, title (title, title_from, author, author_from)
OnEvent = Callable[..., None]


def parse_pages(spec: str | None, total: int) -> list[int]:
    if not spec:
        return list(range(1, total + 1))
    pages: set[int] = set()
    for part in spec.split(","):
        a, _, b = part.partition("-")
        pages.update(range(int(a), min(int(b or a), total) + 1))
    return sorted(p for p in pages if 1 <= p <= total)


def page_kinds(pdf_path: Path, numbers: list[int]) -> list[PageKind]:
    doc = pdf.open_book(pdf_path)
    return [page_kind(pdf.page_info(doc, n - 1)) for n in numbers]


def check_script_of(pdf_path: Path, numbers: list[int], lang: str, digest: str | None = None) -> script.ScriptCheck:
    doc = pdf.open_book(pdf_path)
    return script.check(lambda n: pdf.render(doc, n - 1, 300), numbers, lang, digest or pdf.digest(pdf_path))


def select_pages(pdf_path: Path, pages: str | None, saved: dict | None) -> tuple[list[int], list[PageKind]]:
    """The pages chosen and their kinds: from the PDF, or from its saved pages' source.json."""
    numbers = parse_pages(pages, saved["page_count"] if saved else len(pdf.open_book(pdf_path)))
    if saved:
        by_number = {k["number"]: PageKind(**k) for k in saved["kinds"]}
        numbers = [n for n in numbers if n in by_number] if not pages else numbers
        kinds = [by_number[n] for n in numbers if n in by_number]
    else:
        kinds = page_kinds(pdf_path, numbers)
    return numbers, kinds


def write_pages_txt(work: Path, page_results) -> None:
    # Raw per-page text, handy for reviewing OCR output
    with open(work / "pages.txt", "w", encoding="utf-8") as f:
        for p in page_results:
            conf = f" conf={p.mean_conf:.1f}" if p.mean_conf is not None else ""
            f.write(f"\n===== page {p.number} [{p.route}{conf}, {p.seconds}s] =====\n")
            f.write("\n".join(ln.text for ln in p.lines) + "\n")
            if p.notes:
                f.write("----- notes -----\n" + "\n".join(ln.text for ln in p.notes) + "\n")


def note_mark(book_notes):
    """A character of the text as written out: a note's mark as [^N] (evaluate.read_text leaves it out)."""
    from rtlbook import notes

    return lambda c: f"[^{book_notes[ord(c) - notes.NOTEREF].number}]" if notes.is_ref(c) else c


def write_text(work: Path, paras, book_notes) -> None:
    """The text as plain paragraphs, a note's mark as [^N], and the notes: what `rtlbook eval` scores and
    `rtlbook regress` compares."""
    mark = note_mark(book_notes)
    with open(work / "paragraphs.txt", "w", encoding="utf-8") as f:
        for p in paras:
            f.write(("## " if p.heading else "") + "".join(map(mark, p.text)) + "\n\n")
    (work / "notes.txt").write_text("".join(
        f"[page {n.page}] {'-' if n.number is None else n.number} - {n.text}\n\n" for n in book_notes), encoding="utf-8")


def stage_seconds(timed: list[dict], after_ocr: float, pages: int) -> dict:
    """Seconds a page in each step, to place a slowdown: prepare (rendering, cropping, rules), find (the line
    finder, its lost lines found again included) and read (the reader; Tesseract's whole page, its finding too: find
    is then None), each the time the page worker spent on it, summed over the pages read in this run (a cached page
    was read in another) and divided by them: with several workers, worker seconds, more than the wall clock's. And
    after_ocr: the wall clock from the end of the OCR to the end of epubcheck (layout, clean-up, building, epubcheck),
    divided by every page. pages_timed: how many pages the first three come from (0: all were cached)."""
    out: dict = {"pages_timed": len(timed)}
    for k in ("prepare", "find", "read"):
        vals = [t[k] for t in timed if k in t]
        out[k] = round(sum(vals) / len(vals), 3) if vals else None
    out["after_ocr"] = round(after_ocr / max(1, pages), 3)
    return out

def run(s: Settings, on_event: OnEvent = lambda kind, **fields: None) -> dict:
    """Convert s.pdf into s.output, its work files (pages, text, notes, lines.json, epubcheck's report, report.json) in s.work:
    returns the report (report.json's content). ConvertError when the input is refused (before the OCR, or saved pages
    read with other settings)."""
    from rtlbook import backmatter, book, corrections, epub, frontmatter, text, trail
    from rtlbook.pipeline import (OcrSettings, claim_cache, cpus, describe, extract_pages, reader_for, saved_pages,
                                  saved_source, words_key)
    from rtlbook.validate import epubcheck

    pdf_path, output, work, lang = s.pdf, s.output, s.work, s.lang
    title, author = s.title, s.author
    jobs = s.jobs or cpus()  # docker --cpus 2: 2, not the machine's count
    timings: dict[str, float] = {}
    work.mkdir(parents=True, exist_ok=True)
    language_on = language(lang)

    saved = saved_source(pdf_path) if pdf_path.is_dir() else None  # its saved pages, in place of the PDF
    if pdf_path.is_dir() and not saved:
        raise ConvertError(f"{pdf_path} is a folder: a PDF, or a folder of saved pages (with source.json)")
    fixes = None  # --corrections: its entries and the file's SHA-256, read before the OCR
    if s.corrections:
        try:
            fixes = corrections.load(s.corrections)
        except (OSError, corrections.CorrectionError) as e:
            raise ConvertError(f"--corrections: {e}")
    numbers, kinds = select_pages(pdf_path, s.pages, saved)
    on_event("doctype", kinds=kinds)
    digest = saved["digest"] if saved else pdf.digest(pdf_path)
    check_script = s.check_script and not saved  # saved pages have been read already
    t0 = time.perf_counter()
    scripts = check_script_of(pdf_path, numbers, lang, digest) if check_script else script.ScriptCheck(None)
    timings["script"] = time.perf_counter() - t0
    if check_script:
        on_event("script", check=scripts)
    on_event("start", pages=len(numbers), document=document_type(kinds).kind,
             script=scripts.found, script_expected=scripts.expected)

    read_with = reader_for(s.reader, document_type(kinds).kind, s.scan_reader)
    settings = OcrSettings(s.dpi, lang, s.psm, s.binarize, s.crop, read_with, s.finder,
                           str(s.words) if s.words else None)
    t0 = time.perf_counter()
    cached = 0
    finished = 0
    on_event("ocr", total=len(numbers))
    timed: list[dict] = []  # the steps' seconds of each page read in this run (a cached page's were another run's)

    def done(page, from_cache: bool) -> None:
        nonlocal cached, finished
        cached += from_cache
        finished += 1
        if not from_cache and page.stages:
            timed.append(page.stages)
        on_event("page", page=page.number, done=finished, total=len(numbers), cached=from_cache)

    if saved:
        try:
            page_results = saved_pages(pdf_path, numbers, settings, done)
        except ValueError as e:
            raise ConvertError(str(e))
    else:
        if removed := claim_cache(work / "pages", digest):
            on_event("message", text=f"{work} held {removed} pages read from another PDF: reading them again",
                     style="yellow")
        page_results = extract_pages(
            pdf_path, numbers, work / "pages", settings, max(1, jobs), done)
    on_event("ocr_done")
    timings["extract"] = time.perf_counter() - t0
    after_ocr = time.perf_counter()
    every = trail.start(page_results)  # each line's way through convert, for lines.json
    corrected = None
    if fixes:  # after the page cache (work/pages stays the engine's reading), before anything is made of the lines
        try:
            corrected = {"sha256": fixes[1], **corrections.apply(page_results, fixes[0])}
        except corrections.CorrectionError as e:
            raise ConvertError(f"--corrections {s.corrections}: {e}")
        trail.corrected(page_results, every)
        on_event("message", text=f"Corrections from {s.corrections.name}: {corrected['applied']} applied "
                 f"({corrected['dropped']} dropping its line, {corrected['headings']} making it a heading, {corrected['added']} adding a line, "
                 f"{corrected['paragraph_breaks']} setting a paragraph break, "
                 f"{corrected['differ_from_was']} on a line read differently from its 'was')", style=None)
    slivers, note_pages = book.lay_out(page_results)
    trail.left_out(page_results, every, "a sliver or speck (layout)")
    write_pages_txt(work, page_results)

    t0 = time.perf_counter()
    scan = document_type(kinds).kind == "scan"  # an exported PDF's gaps are the ones typed
    # checked lines (corrected ones) keep the book's gaps and marks, each by itself: joined.py, text.py
    unsure: list[dict] = []  # comparative endings joined: each may be تر, "wet" (halfspace.py)
    skipped: list[dict] = []  # half-spaces a corrected line would have had: it keeps its spaces (halfspace.py)
    split, halves = book.fix_words(page_results, s.split_joined and scan and language_on.split_joined,
                                   s.half_spaces and language_on.half_spaces, unsure, skipped)
    timings["joined"] = time.perf_counter() - t0  # and the half-spaces, a few milliseconds

    found_title, found_author = frontmatter.guess_title_author(page_results)
    title_from = "--title" if title else "title page" if found_title else "file name"
    author_from = "--author" if author else "title page" if found_author else "none"
    title = title or found_title or pdf_path.stem
    author = author or found_author or ""
    on_event("title", title=title, title_from=title_from, author=author, author_from=author_from)

    t0 = time.perf_counter()
    digit_style = language_on.digits if s.digits == "auto" else s.digits
    built = book.build(page_results, drop=s.drop_lines, min_line_conf=s.min_line_conf,
                       digit_style=digit_style, chunk_pages=s.chunk_pages, verse=s.verse)
    paras, sections, book_notes = built.paragraphs, built.sections, built.notes
    write_text(work, paras, book_notes)
    trail.write(work / "lines.json", page_results, every, note_mark(book_notes),
                text.persian_digits if digit_style == "fa" else str)

    cover_img = None
    if s.cover:
        cover_img = (s.cover.read_bytes(), COVER_TYPES[s.cover.suffix.lower()])
    elif not s.no_cover and not saved:
        cover_img = pdf.largest_image(pdf.open_book(pdf_path), 0)

    found = describe(settings)
    engine = {"rtlbook": __version__, "document": document_type(kinds).kind, **found}
    fonts_dir = Path(os.environ.get("RTLBOOK_FONTS", "/opt/fonts"))
    meta = epub.BookMeta(
        title=title,
        author=author,
        lang=language_on.epub,
        identifier=f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, 'rtlbook:' + digest)}",
        cover=cover_img,
        fonts=tuple(sorted(fonts_dir.glob("*.ttf"))) if s.embed_font and fonts_dir.exists() else (),
        engine={"version" if k == "rtlbook" else k: v for k, v in engine.items()},
    )
    epub.write_epub(output, meta, sections, book_notes)
    if s.back_page:
        backmatter.append(output, [s.back_page])
    timings["build"] = time.perf_counter() - t0

    t0 = time.perf_counter()
    ok, report = epubcheck(output)
    timings["epubcheck"] = time.perf_counter() - t0
    after_ocr = time.perf_counter() - after_ocr
    (work / "epubcheck.txt").write_text(report + "\n", encoding="utf-8")

    confs = [p.mean_conf for p in page_results if p.mean_conf is not None]
    mean_conf = round(sum(confs) / len(confs), 1) if confs else None
    low = [p.number for p in page_results if p.mean_conf is not None and p.mean_conf < 80]
    stats = {
        "pdf": str(pdf_path),
        "title": title,
        "title_from": title_from,
        "author": author,
        "author_from": author_from,
        "pages": len(page_results),
        "lines": sum(len(p.lines) for p in page_results),  # the lines read, every page's
        "words": sum(len(p.text.split()) for p in paras),  # the words of the book's text (its notes left out)
        "pages_from_cache": cached,
        "engine": engine,
        "ocr_settings": {"dpi": s.dpi, "lang": lang, "psm": s.psm, "binarize": s.binarize, "crop": s.crop, "jobs": jobs,
                         "reader": read_with, **words_key(settings)},
        "ocr_seconds_per_page_single_thread": round(
            sum(p.seconds for p in page_results) / max(1, len(page_results)), 2
        ),
        "mean_confidence": mean_conf,
        "low_confidence_pages": low,
        "joined_words_split": split,
        "slivers_dropped": slivers,
        "pages_with_notes": note_pages,
        "notes": len(book_notes),
        "notes_with_a_mark": sum(n.referenced for n in book_notes),
        "half_spaces_made": halves,
        "half_spaces_unsure": unsure if halves is not None else None,  # -tar joined: page, box, words around it
        "half_spaces_skipped": skipped if halves is not None and fixes else None,  # in corrected lines: as unsure's
        "corrections": corrected,
        "script": {"expected": scripts.expected, "found": scripts.found, "pages": scripts.seen} if check_script else None,
        "warning": confidence_message(mean_conf),
        "paragraphs": len(paras),
        "headings": sum(p.heading for p in paras),
        "poems": sum(p.poem for p in paras),
        "verse_book": s.verse,  # --verse
        "stanzas": sum(p.verse for p in paras),  # paragraphs of verse kept line by line
        "end_lines": sum(p.end for p in paras),  # lines set against the end side (a place and date, a signature)
        "couplets": sum(len(p.couplets()) for p in paras if p.poem),
        "sections": len(sections),
        "epub": str(output),
        "epub_bytes": output.stat().st_size,
        "epubcheck_ok": ok,
        "timings_seconds": {k: round(v, 1) for k, v in timings.items()},
        "stage_seconds_per_page": stage_seconds(timed, after_ocr, len(page_results)),
    }
    (work / "report.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")
    return stats
