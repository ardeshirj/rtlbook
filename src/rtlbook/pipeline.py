"""Per-page extraction with caching and process-level parallelism."""

from __future__ import annotations

import json
import os
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable

from rtlbook import ocr, pdf, preprocess, readers
from rtlbook.chars import TO_PERSIAN_DIGITS
from rtlbook.model import Line, Page, Paragraph, Section

_DOC = None  # the PDF, opened once per worker process
_READERS: dict = {}  # line readers, made once per worker process
PAGE = "page"  # the reader setting for whole pages read in Tesseract's one call
LINE_PAD = (8, 12)  # pixels above and below, and at each end, around a cut line at 300 dpi (DESIGN.md §4.5)
OCR_REVISION = 1  # raised by any change to what a page's OCR finds or reads, here, in preprocess or ocr (a threshold,
                  # a constant, a step): every cached and saved page is read again (DESIGN.md §3). A new Tesseract,
                  # its language models or a reader's model need none: cache_key holds the version, the models' digest
                  # and the reader's name (a ParisaOCR fine-tuned again is exported under a new name)
MIN_LINE_H, MAX_LINE_H = 12, 400  # pixels at 300 dpi: a shorter "line" is a speck, a taller one a picture


@dataclass(frozen=True)
class OcrSettings:
    dpi: int = 300
    lang: str = "fas"
    psm: int = 4
    binarize: bool = True
    crop: float = 0.0
    reader: str = PAGE  # PAGE, or a line reader (readers.READERS) for lines cut from the page


CPU_MAX = Path("/sys/fs/cgroup/cpu.max")  # a container's CPU quota (cgroup v2): "200000 100000" for docker --cpus 2


def cpus() -> int:
    """The CPUs this process may use: the machine's, or fewer when its affinity or its container's quota
    (`docker --cpus 2`: cgroup v2's cpu.max) says so; os.cpu_count() counts the machine's in a container too."""
    n = len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count() or 1
    try:
        quota, period = CPU_MAX.read_text().split()[:2]
        if quota != "max":
            n = min(n, max(1, int(quota) // int(period)))
    except (OSError, ValueError):
        pass
    return n


def _init_worker(pdf_path: str, threads: int = 1) -> None:
    global _DOC
    _DOC = pdf.open_book(Path(pdf_path))
    os.environ["RTLBOOK_READER_THREADS"] = str(threads)  # the line reader's share of the CPUs (readers.ParisaOCR)


def _process_page(number: int, settings: dict) -> dict:
    start = time.perf_counter()
    page = Page(number, "ocr", settings=settings)
    gray = preprocess.crop_margins(pdf.render(_DOC, number - 1, settings["dpi"]), settings["crop"])
    img = preprocess.binarize(gray) if settings["binarize"] else gray
    page.width, page.height = img.size
    page.rules = preprocess.horizontal_rules(img if settings["binarize"] else preprocess.binarize(gray), settings["dpi"])
    rule = foot_rule(page.rules, page.height)
    if settings["reader"] == PAGE:
        page.lines = _with_foot(lambda im, psm: ocr.ocr_lines(im, settings["lang"], psm or settings["psm"]), img, rule,
                                lambda ln: ln.bbox,
                                lambda ln, dy: replace(ln, bbox=(ln.bbox[0], ln.bbox[1] + dy, ln.bbox[2], ln.bbox[3] + dy)))
    else:
        page.lines = read_lines(gray, img, settings, rule)
    page.seconds = round(time.perf_counter() - start, 2)
    return page.to_dict()


def foot_rule(rules: list[tuple[int, int, int, int]], height: int) -> tuple[int, int, int, int] | None:
    """The lowest printed rule in the page's lower half: the one above its notes, if it has any."""
    low = [r for r in rules if r[1] > height / 2]
    return max(low, key=lambda r: r[1]) if low else None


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


def read_lines(gray, img, settings: dict, rule: tuple[int, int, int, int] | None = None) -> list[Line]:
    """Tesseract's layout analysis finds the lines (and column gaps) on the page without reading them; each line is cut
    from the unbinarized page with a little padding and read alone by the line reader. Specks, pictures and lines read
    as nothing are dropped (Tesseract reading the page drops them too: it finds no letters there)."""
    name = settings["reader"]
    if name not in _READERS:
        _READERS[name] = readers.get(name, settings["lang"])
    reader = _READERS[name]
    scale = settings["dpi"] / 300
    py, px = (round(p * scale) for p in LINE_PAD)
    lines = []
    found = _with_foot(lambda im, psm: ocr.split_columns(ocr.layout_words(im, settings["lang"], psm or settings["psm"])),
                       img, rule, lambda words: (min(w.x0 for w in words), min(w.y0 for w in words), max(w.x1 for w in words),
                                        max(w.y1 for w in words)),
                       lambda words, dy: [replace(w, y0=w.y0 + dy, y1=w.y1 + dy) for w in words])
    for words in found:
        x0, x1 = min(w.x0 for w in words), max(w.x1 for w in words)
        y0, y1 = min(w.y0 for w in words), max(w.y1 for w in words)
        if not MIN_LINE_H * scale <= y1 - y0 <= MAX_LINE_H * scale:
            continue
        text, conf = reader.read(gray.crop((max(0, x0 - px), max(0, y0 - py), min(gray.width, x1 + px),
                                            min(gray.height, y1 + py))))
        if text.strip():
            lines.append(Line(text, (x0, y0, x1, y1), conf))
    return lines


def reader_for(choice: str, document: str, scan_reader: str = "parisaocr") -> str:
    """The reader setting for --reader `choice` ("auto", PAGE or a line reader) and the document type: auto reads a
    scan's lines one by one with `scan_reader` (--scan-reader; ParisaOCR by default: on old print a tenth of
    Tesseract's letters wrong, five times slower) and an exported PDF's whole pages with Tesseract (ParisaOCR barely
    better there, six times slower)."""
    if choice != "auto":
        return choice
    return scan_reader if document == "scan" else PAGE


def cache_key(settings: OcrSettings) -> dict:
    """What a page's OCR result depends on, kept in it: the settings, the engine's OCR_REVISION, and what found and
    read the lines, by name and version (readers.describe: Tesseract's version, the reader's model), with Tesseract's
    language models by their digest. A page read otherwise is read again."""
    return {"route": "ocr", "dpi": settings.dpi, "lang": settings.lang, "psm": settings.psm,
            "binarize": settings.binarize, "crop": settings.crop, "reader": settings.reader,
            "revision": OCR_REVISION, **readers.describe(settings.reader, settings.lang),
            "tesseract_models": ocr.models_digest(settings.lang)}


SOURCE = "source.json"  # in a folder of saved pages: what the PDF would tell (saved_source)


def saved_source(folder: Path) -> dict | None:
    """A folder of saved pages stands in for its PDF (`rtlbook regress` in CI, where there are no PDFs): its
    source.json gives the PDF's page count, each page's kind (scan or exported) and digest; its pages/ the OCR
    results. None when the folder isn't one."""
    f = folder / SOURCE
    return json.loads(f.read_text(encoding="utf-8")) if folder.is_dir() and f.exists() else None


def saved_pages(folder: Path, numbers: list[int], settings: OcrSettings,
                on_done: Callable[[Page, bool], None] | None = None) -> list[Page]:
    """The saved OCR results of these pages; an error when one is missing or was read with other settings (the
    engine's OCR changed since: the pages are saved again from the PDF, `make regress-pages`)."""
    s, out = cache_key(settings), []
    for n in numbers:
        f = folder / "pages" / f"{n:04d}.json"
        if not f.exists():
            raise ValueError(f"page {n} isn't saved in {folder}")
        page = Page.from_dict(json.loads(f.read_text(encoding="utf-8")))
        if page.settings != s:
            raise ValueError(f"page {n} in {folder} was read with other OCR settings ({page.settings}, now {s}): "
                             "save the pages again from the PDF (make regress-pages)")
        out.append(page)
        if on_done:
            on_done(page, True)
    return out


CACHE_SOURCE = ".pdf-digest"  # in a page cache: the digest of the PDF its pages were read from (not *.json, which
                              # readers of a cache folder take for pages)


def claim_cache(cache_dir: Path, digest: str) -> int:
    """Make the page cache the PDF's: when it holds pages read from another PDF (two books with one file name, a PDF
    replaced by a new scan), they are removed, else their settings would match and the other book's text be reused.
    Returns how many pages were removed. A cache from before this check (no digest kept) is taken as the PDF's."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    marker = cache_dir / CACHE_SOURCE
    removed = 0
    if marker.exists() and marker.read_text(encoding="utf-8").strip() != digest:
        for f in cache_dir.glob("*.json"):
            f.unlink()
            removed += 1
    marker.write_text(digest + "\n", encoding="utf-8")
    return removed


def _cached_page(f: Path) -> Page | None:
    """A cached page, or None when there is none or it can't be read (cut short by an interrupted run, or written by
    another version of rtlbook): such a page is read again."""
    try:
        return Page.from_dict(json.loads(f.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError, KeyError):
        return None


def _write_atomically(f: Path, text: str) -> None:
    """Write the whole file or nothing: a run stopped while writing leaves the old file, or none. The temporary file's
    name is made unique (not the process id: in Docker every run is pid 1), so two runs on one work folder don't take
    each other's file."""
    fd, tmp = tempfile.mkstemp(dir=f.parent, prefix=f.name + ".", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as out:
        out.write(text)
    os.chmod(tmp, 0o644)  # as a plain write makes it (mkstemp's is 600)
    os.replace(tmp, f)


def extract_pages(
    pdf_path: Path,
    numbers: list[int],
    cache_dir: Path,
    settings: OcrSettings,
    jobs: int,
    on_done: Callable[[Page, bool], None] | None = None,
) -> list[Page]:
    """OCR every page, reusing cached results produced with identical settings."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    results: dict[int, Page] = {}
    todo: list[int] = []
    s = cache_key(settings)

    for number in numbers:
        cached = _cached_page(cache_dir / f"{number:04d}.json")
        if cached is not None and cached.settings == s:
            results[number] = cached
            if on_done:
                on_done(cached, True)
            continue
        todo.append(number)

    workers = max(1, min(jobs, len(todo)))  # each reads its pages' lines on its share of the CPUs, none idle
    with ProcessPoolExecutor(max_workers=workers, initializer=_init_worker,
                             initargs=(str(pdf_path), max(1, cpus() // workers))) as ex:
        futures = [ex.submit(_process_page, n, s) for n in todo]
        failed = None
        for fut in as_completed(futures):  # each page cached as it's done: one failing doesn't lose the others
            try:
                page = Page.from_dict(fut.result())
            except Exception as e:  # the others still read and cached; the first failure raised after them
                failed = failed or e
                continue
            _write_atomically(cache_dir / f"{page.number:04d}.json",
                              json.dumps(page.to_dict(), ensure_ascii=False, indent=1))
            results[page.number] = page
            if on_done:
                on_done(page, False)
    if failed:
        raise failed
    return [results[n] for n in numbers]


def split_sections(paras: list[Paragraph], chunk_pages: int = 20) -> list[Section]:
    """Split at detected headings; without headings, chunk every ~N pages at a paragraph boundary."""
    if sum(p.heading for p in paras) >= 2:
        sections: list[Section] = []
        for p in paras:
            if p.heading or not sections:
                sections.append(Section(p.text if p.heading else "آغاز", []))
            sections[-1].paragraphs.append(p)
        return sections

    sections = []
    current: list[Paragraph] = []
    start_page = None
    for p in paras:
        pages = [s for s in p.segments if isinstance(s, int)]
        if start_page is None and pages:
            start_page = pages[0]
        if current and pages and start_page is not None and pages[0] - start_page >= chunk_pages:
            sections.append(Section(f"صفحهٔ {str(start_page).translate(TO_PERSIAN_DIGITS)}", current))
            current, start_page = [], pages[0]
        current.append(p)
    if current:
        sections.append(Section(f"صفحهٔ {str(start_page or 1).translate(TO_PERSIAN_DIGITS)}", current))
    return sections
