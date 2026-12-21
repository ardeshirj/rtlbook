"""The engine against its own last output on a fixed set of books (`make regress`, docs/DESIGN.md §4.12).

This catches what a change does to whole books, paragraph by paragraph: a feature for one kind of book (couplets,
say) must leave the others as they were, or its differences are seen and accepted. Each book is converted as `convert` does, in its own work folder under
output/regress/ (the OCR cache stays there, so a change after OCR reruns in seconds), and compared with its baseline:
the report's counts, and each paragraph's fingerprint (a hash of its text, never the text: no book text in git).

The books: public-domain ones each in its own folder, bench/regress/<book>/ (committed; bench/regress/README.md):
book.json (its PDF, pages, scan address and checked text), baseline.json, and its saved pages; the rest (modern,
copyrighted) listed in input/regress-books.json, their baselines in output/regress/baseline/ (both git-ignored).
The text of every baseline is kept in output/regress/baseline/ (git-ignored), for the report page that shows what
changed, old and new side by side.

Where there are no PDFs (CI), a public-domain book is converted from its saved pages instead: the OCR results of its
pages, with what the PDF would tell (page count, page kinds, digest), in its folder's pages/ and source.json (committed: public
domain only, checked first, CLAUDE.md). Everything after the OCR is then checked on every push, by the snapshot tests
(tests/test_snapshots.py); a change to the OCR itself only by `make regress` here, from the PDFs, after which the
pages are saved again (`make regress-pages`). Pages read with other OCR settings than the engine's are refused.

A book whose text a person has checked names it as its `reference`: a file (a public-domain book's, reference.txt in
its folder) or an EPUB's address (fetched once into input/references/). Its output is then also scored against it,
letters and words wrong, so a change is seen to make the text more or less right, not only different. Only the
scores are kept in the baseline, never the text.
"""

from __future__ import annotations

import difflib
import hashlib
import html
import http.client
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

SAVED = Path("bench/regress")  # public-domain books, a folder each (committed): BOOK, BASELINE, its saved pages
BOOK = "book.json"  # in a book's folder: its PDF, pages, scan address (url, sha256, source) and checked text
BASELINE = "baseline.json"
LOCAL_BOOKS = Path("input/regress-books.json")  # the rest, a list (git-ignored)
WORK = Path("output/regress")  # work folders, local baselines, every baseline's text, the report page
NOTES = "===== notes ====="  # after the paragraphs, the book's notes, one to a paragraph, compared the same way
COUNTS = ("pages", "paragraphs", "headings", "sections", "poems", "couplets", "end_lines", "notes", "notes_with_a_mark",
          "half_spaces_made", "joined_words_split", "slivers_dropped", "epubcheck_ok")


@dataclass
class Book:
    name: str
    pdf: Path
    pages: str | None = None  # e.g. "1-60"; all when None
    reference: str | None = None  # a checked text of the same pages: an EPUB's URL or a local path
    url: str | None = None  # where its PDF is fetched: the copy kept for the regression; and the file's SHA-256
    sha256: str | None = None
    reference_sha256: str | None = None  # the checked text's file, pinned: a changed one is a new baseline
    language: str = "fa"  # the book's language, as its readers are compared (compare_readers)

    @property
    def public(self) -> bool:
        return self.pdf.parts[:2] == ("input", "public-domain")

    @property
    def baseline(self) -> Path:
        return self.saved / BASELINE if self.public else WORK / "baseline" / f"{self.name}.json"

    @property
    def baseline_text(self) -> Path:
        return WORK / "baseline" / f"{self.name}.txt"

    @property
    def saved(self) -> Path:
        """A public-domain book's folder: its saved pages (source.json, pages/) beside its baseline."""
        return SAVED / self.name

    def source(self) -> Path | None:
        """What to convert: the PDF, else its saved pages; None when neither is here."""
        from rtlbook.pipeline import saved_source

        if self.pdf.exists():
            return self.pdf
        return self.saved if self.public and saved_source(self.saved) else None


def books(only: list[str] | None = None) -> list[Book]:
    """The public-domain books (each folder of SAVED with a BOOK, by name; a checked text named there is a file in
    the folder, or an address), then the local list's."""
    book = lambda name, b, ref: Book(name, Path(b["pdf"]), b.get("pages"), ref, b.get("url"), b.get("sha256"),
                                     b.get("reference_sha256"), b.get("language", "fa"))
    found = []
    for path in sorted(SAVED.glob(f"*/{BOOK}")):
        b = json.loads(path.read_text("utf-8"))
        ref = b.get("reference")
        found.append(book(path.parent.name, b, str(path.parent / ref) if ref and "://" not in ref else ref))
    if LOCAL_BOOKS.exists():
        found += [book(b["name"], b, b.get("reference")) for b in json.loads(LOCAL_BOOKS.read_text("utf-8"))]
    return [b for b in found if not only or b.name in only]


AGENT = {"User-Agent": "rtlbook-regress (https://github.com/farsiepub/rtlbook)"}


def _get(url: str, timeout: int = 300) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=timeout) as r:
        return r.read()


def fetch(book: Book) -> None:
    """The book's PDF from its address into its place (input/public-domain/), when it isn't there: the full
    regression can then read it anywhere (CI's runners). The address is the copy kept for the regression, named by the
    file's SHA-256, which the file must match; where it came from (`source` in its book.json) is a record, never
    fetched."""
    if not book.url:
        return
    right = lambda d: bool(d) and (not book.sha256 or hashlib.sha256(d).hexdigest() == book.sha256)
    if book.pdf.exists() and right(book.pdf.read_bytes()):
        return  # already here, the file named (a local copy, or CI's cache)
    book.pdf.parent.mkdir(parents=True, exist_ok=True)
    try:
        data = _get(book.url)
    except (OSError, http.client.HTTPException) as e:  # not there, not answering, or cut short
        raise RuntimeError(f"{book.name}: its PDF couldn't be fetched from {book.url} ({e})") from e
    if not right(data):
        raise RuntimeError(f"{book.name}: {book.url} isn't the file named, its SHA-256 differs")
    tmp = book.pdf.with_suffix(".part")
    tmp.write_bytes(data)
    tmp.replace(book.pdf)


def fingerprint(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


# runs a command and prints, last, its peak memory (the largest of its processes) and its exit code
_MEASURED = ("import json, resource, subprocess, sys; r = subprocess.run(sys.argv[1:]); "
             "print(json.dumps({'rc': r.returncode, 'peak_mb': resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss // 1024}))")


def convert(book: Book, jobs: int, source: Path | None = None, work: Path | None = None,
            measure: dict | None = None, reader: str | None = None) -> tuple[dict, list[str]]:
    """The book through `convert`, in its own work folder (under `work`, default WORK): the report's counts and the
    paragraphs' texts, then its notes' (NOTES between them): a change to a note's text or a mark's place shows like
    any other. `source`: what to convert, its PDF or its saved pages (default: Book.source). `measure`, a dict, gets
    the run's seconds and peak memory (MB, its largest process: `convert` or a page worker) and its report. `reader`:
    the line reader for a scan's lines (--scan-reader), else convert's own."""
    out = work or WORK
    work = out / f"{book.name}.rtlbook"
    cmd = [sys.executable, "-c", "from rtlbook.cli import app; app()", "convert", str(source or book.source()), "--work",
           str(work), "-o", str(out / f"{book.name}.epub"), "-j", str(jobs), "--progress", "plain"]
    if book.pages:
        cmd += ["--pages", book.pages]
    if reader:
        cmd += ["--scan-reader", reader]
    if measure is not None:
        cmd = [sys.executable, "-c", _MEASURED] + cmd
    start = time.perf_counter()
    run = subprocess.run(cmd, capture_output=True, text=True, env={**os.environ, "COLUMNS": "200"})
    seconds = time.perf_counter() - start
    rc = run.returncode
    if measure is not None and rc == 0:
        tail = json.loads(run.stdout.strip().splitlines()[-1])
        rc = tail["rc"]
        measure.update(seconds=round(seconds, 1), peak_mb=tail["peak_mb"])
    if rc:
        raise RuntimeError("convert failed: " + " ".join((run.stdout + run.stderr).split()[-60:]))
    report = json.loads((work / "report.json").read_text("utf-8"))
    if measure is not None:
        measure["report"] = report
    paras = [p for p in (work / "paragraphs.txt").read_text("utf-8").split("\n\n") if p]
    found = [n for n in (work / "notes.txt").read_text("utf-8").split("\n\n") if n]
    return {k: report.get(k) for k in COUNTS}, paras + ([NOTES] + found if found else [])


def text_only(paras: list[str]) -> list[str]:
    """The book's paragraphs without its notes (after NOTES): what is scored against a checked text."""
    return paras[:paras.index(NOTES)] if NOTES in paras else paras


def _page_json(d: dict) -> str:
    """A saved page, one text line to a line, so a diff of two savings reads line by line."""
    d = {**d, "seconds": 0}  # the time it took: different every reading
    d.pop("stages", None)  # its steps' times, likewise
    head = ",\n".join(f" {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in d.items()
                      if k not in ("lines", "notes"))
    rows = lambda ls: "[" + ",".join("\n  " + json.dumps(ln, ensure_ascii=False) for ln in ls) + ("\n ]" if ls else "]")
    return "{\n" + head + f',\n "lines": {rows(d["lines"])},\n "notes": {rows(d.get("notes", []))}\n}}\n'


def save_pages(book: Book) -> int:
    """The book's pages, as last read from its PDF (its work folder's cache), into its folder (bench/regress/<name>/:
    pages/ and source.json) with what the PDF tells: what CI converts from. Returns the number of pages saved."""
    from dataclasses import asdict

    from rtlbook import __version__, pdf
    from rtlbook.conversion import page_kinds, parse_pages

    numbers = parse_pages(book.pages, len(pdf.open_book(book.pdf)))
    cache = WORK / f"{book.name}.rtlbook" / "pages"
    folder = book.saved / "pages"
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("*.json"):
        old.unlink()
    for n in numbers:
        page = json.loads((cache / f"{n:04d}.json").read_text("utf-8"))
        (folder / f"{n:04d}.json").write_text(_page_json(page), "utf-8")
    (book.saved / "source.json").write_text(json.dumps({
        "name": book.name, "pdf": book.pdf.name, "pages": book.pages, "page_count": len(pdf.open_book(book.pdf)),
        "digest": pdf.digest(book.pdf), "saved_by": __version__,
        "kinds": [asdict(k) for k in page_kinds(book.pdf, numbers)]}, ensure_ascii=False, indent=1) + "\n", "utf-8")
    return len(numbers)


def epub_text(data: bytes) -> str:
    """An EPUB's paragraphs and headings, in reading order, as plain text (page-break markers left out)."""
    import io
    import zipfile

    z = zipfile.ZipFile(io.BytesIO(data))
    opf_path = re.search(r'full-path="([^"]+)"', z.read("META-INF/container.xml").decode()).group(1)
    opf = z.read(opf_path).decode()
    base = opf_path.rsplit("/", 1)[0] + "/" if "/" in opf_path else ""
    items = {i: h for i, h in re.findall(r'<item\b[^>]*\bid="([^"]+)"[^>]*\bhref="([^"]+)"', opf)}
    items |= {i: h for h, i in re.findall(r'<item\b[^>]*\bhref="([^"]+)"[^>]*\bid="([^"]+)"', opf)}
    out = []
    for ref in re.findall(r'<itemref\b[^>]*\bidref="([^"]+)"', opf):
        body = re.search(r"<body.*?</body>", z.read(base + items[ref]).decode("utf-8"), re.S)
        if not body:
            continue
        t = re.sub(r'<span[^>]*epub:type="pagebreak"[^>]*?(/>|>.*?</span>)', "", body.group(0), flags=re.S)
        for p in re.findall(r"<(?:p|h[1-6])\b[^>]*>(.*?)</(?:p|h[1-6])>", t, re.S):
            s = html.unescape(re.sub(r"<[^>]+>", "", p)).strip()
            if s:
                out.append(s)
    return "\n\n".join(out)


def reference_file(book: Book) -> Path | None:
    """The book's checked text, as a file here: its own, or fetched once into input/references/ when it's an address
    (an input, beside the scans)."""
    if not book.reference:
        return None
    if not book.reference.startswith(("http://", "https://")):
        return Path(book.reference)
    kept = Path("input/references") / f"{book.name}.epub"
    pinned = lambda: not book.reference_sha256 or hashlib.sha256(kept.read_bytes()).hexdigest() == book.reference_sha256
    if not kept.exists() or not pinned():
        kept.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(book.reference, headers={"User-Agent": "rtlbook regress"})
        with urllib.request.urlopen(req, timeout=60) as r:
            kept.write_bytes(r.read())
        if not pinned():
            raise RuntimeError(f"{book.name}: its checked text ({book.reference}) changed: its errors would count "
                               "differently. Re-baseline it: make regress SAVE=1, then its new reference_sha256 "
                               "where the book is listed")
    return kept


def reference_text(book: Book) -> str | None:
    path = reference_file(book)
    if path is None:
        return None
    return epub_text(path.read_bytes()) if path.suffix == ".epub" else path.read_text("utf-8")


def reference_sha256(book: Book) -> str | None:
    """The checked text's file, by its content: what tells a corrected text from a moved one (check)."""
    try:
        path = reference_file(book)
        return hashlib.sha256(path.read_bytes()).hexdigest() if path else None
    except (OSError, RuntimeError):
        return None  # it couldn't be read: the book isn't scored either, which fails the run


def score(book: Book, paras: list[str]) -> dict | None:
    """Letters and words wrong against the book's checked text (rtlbook eval's measure); None without one."""
    from rtlbook import evaluate

    ref = reference_text(book)
    if ref is None:
        return None
    r = evaluate.compare(ref, evaluate.read_text("\n\n".join(text_only(paras))))
    return {"cer": round(r.cer, 4), "char_errors": r.char_errors, "ref_chars": r.ref_chars,
            "wer": round(r.wer, 4), "word_errors": r.word_errors, "ref_words": r.ref_words}


def save(book: Book, counts: dict, paras: list[str]) -> None:
    from rtlbook import __version__

    book.baseline.parent.mkdir(parents=True, exist_ok=True)
    book.baseline.write_text(json.dumps({
        "pdf": str(book.pdf), "pages": book.pages, "version": __version__, "counts": counts,
        "score": score(book, paras), "paragraphs": [fingerprint(p) for p in paras]},
        ensure_ascii=False, indent=1) + "\n", "utf-8")
    book.baseline_text.parent.mkdir(parents=True, exist_ok=True)
    book.baseline_text.write_text("\n\n".join(paras), "utf-8")


@dataclass
class Change:
    kind: str  # replace, insert, delete
    at: int  # the first paragraph's number in the new output (1-based)
    old: list[str]  # old texts, when the baseline's text is kept here; else their fingerprints
    new: list[str]


@dataclass
class Result:
    book: Book
    counts: dict[str, tuple]  # count: (baseline, now), where they differ
    paragraphs: int
    changes: list[Change]
    baseline_version: str | None = None
    missing: str | None = None  # why it wasn't compared
    score: tuple[dict, dict] | None = None  # (baseline's, now) against the checked text, when the output changed

    @property
    def same(self) -> bool:
        return not self.missing and not self.counts and not self.changes

    @property
    def worse(self) -> bool:
        """Further from the checked text: more letters or more words wrong."""
        if not self.score or not self.score[0]:
            return False
        was, now = self.score
        return now["char_errors"] > was["char_errors"] or now["word_errors"] > was["word_errors"]


def compare(book: Book, counts: dict, paras: list[str]) -> Result:
    if not book.baseline.exists():
        return Result(book, {}, len(paras), [], missing="no baseline (make regress SAVE=1)")
    base = json.loads(book.baseline.read_text("utf-8"))
    old_texts = book.baseline_text.read_text("utf-8").split("\n\n") if book.baseline_text.exists() else None
    if old_texts is not None and [fingerprint(p) for p in old_texts] != base["paragraphs"]:
        old_texts = None  # the text kept here is from another baseline
    new_prints = [fingerprint(p) for p in paras]
    changes = []
    sm = difflib.SequenceMatcher(None, base["paragraphs"], new_prints, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag != "equal":
            changes.append(Change(tag, j1 + 1, old_texts[i1:i2] if old_texts else base["paragraphs"][i1:i2],
                                  paras[j1:j2]))
    was = base["counts"]
    diff = {k: (was.get(k), v) for k, v in counts.items()
            if was.get(k) != v and not (was.get(k) is None and not v)}  # a count the baseline's version hadn't, 0
    r = Result(book, diff, len(paras), changes, base.get("version"))
    if book.reference and (changes or not base.get("score")):  # unchanged text scores the same: skip the minutes
        r.score = (base.get("score"), score(book, paras))
    return r


SLOWER = 1.3  # the full regression stops a release when a page takes this much longer than the last release's, or
             # memory grows this much: on the same processor (shared runners vary by 10-20% from run to run)
DRIFT = 1.5  # … or this much more than the reference for drift: the first release measured, or the last one whose
             # slowdown was accepted, so that many small slowdowns add up to one that stops a release


def cpu_model() -> str:
    """The processor, as Linux names it (CI's runners differ from run to run): its speed means nothing without it."""
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    import platform

    return platform.processor() or platform.machine()


def bench_record(book: Book, paras: list[str], measure: dict) -> dict:
    """What the full regression keeps of a book (ocr-bench.json): how right (against its checked text), how fast and
    how big, how much it read (lines and words), its word gaps wrong (watched, never failed: check()), and its pages
    below 80, the confidence `convert` warns under. Not the
    mean confidence: each reader has its own scale, so it compares nothing (dropped after 0.21.0)."""
    rep = measure["report"]
    pages = rep.get("pages") or 1
    return {"pdf": str(book.pdf), "pages": book.pages, "reference": book.reference,
            "reference_sha256": reference_sha256(book), "page_count": pages, "lines": rep.get("lines"),
            "words": rep.get("words"), "read_by": rep["engine"].get("read_by"),
            "jobs": rep["ocr_settings"].get("jobs"), "score": score(book, paras),
            "seconds_a_page": round(measure["seconds"] / pages, 2),
            "seconds_a_page_one_thread": rep.get("ocr_seconds_per_page_single_thread"),
            "stage_seconds_a_page": rep.get("stage_seconds_per_page"),
            "peak_mb": measure["peak_mb"], "low_confidence_pages": len(rep.get("low_confidence_pages") or []),
            "paragraphs": rep.get("paragraphs"), **(spacing_score(book, paras) or {})}


def from_scans(found: list[Book]) -> list[Book]:
    """The books the full regression reads: those with a scan to fetch. One with a checked text is scored too;
    the others are measured, and their text compared with their baseline (reported, not failed: a person decides)."""
    return [b for b in found if b.url]


BREAKS = {"half_for_space": "half-spaces where the checked text has a space",
          "space_for_half": "spaces where the checked text has a half-space"}  # bench.breaks, each watched


def total(books: dict) -> dict | None:
    """All the books of an ocr-bench.json as one: errors summed over the checked text. For reading at a glance: a
    release passes or fails book by book, since a total can hide one book's loss behind another's gain. No speed,
    memory or low-confidence totals (dropped after 0.21.0): they move whenever a book joins."""
    s = [b for b in books.values() if b.get("score")]
    if not s:
        return None
    chars, words = sum(b["score"]["ref_chars"] for b in s), sum(b["score"]["ref_words"] for b in s)
    c_err, w_err = sum(b["score"]["char_errors"] for b in s), sum(b["score"]["word_errors"] for b in s)
    pages = sum(b["page_count"] for b in books.values())
    gapped = [b for b in s if "spacing_gaps" in b]
    g_err, g = sum(b["spacing_errors"] for b in gapped), sum(b["spacing_gaps"] for b in gapped)
    return {"books": len(books), "pages": pages, "char_errors": c_err, "ref_chars": chars,
            "cer": round(c_err / chars, 4), "word_errors": w_err, "ref_words": words, "wer": round(w_err / words, 4),
            **({"spacing_errors": g_err, "spacing_gaps": g, "spacing_wrong": round(g_err / g, 4)} if g else {}),
            **{k: sum(b[k] for b in gapped if k in b) for k in BREAKS if any(k in b for b in gapped)}}


def release_results(folder: Path, upto: str | None = None) -> list[dict]:
    """The releases' full-regression results kept in the repository (bench/releases/vX.Y.Z.json), oldest first; only
    versions up to `upto` when given (a release never finds its own: it refuses to start if it's there)."""
    key = lambda v: tuple(int(x) for x in v.split("."))
    m = re.match(r"\d+\.\d+\.\d+", upto or "")
    upto = m.group() if m else None  # git describe's 0.18.3-2-gabc1234 is after 0.18.3; "dev": every release
    found = []
    for path in folder.glob("v*.json") if folder.is_dir() else []:
        v = path.stem[1:]
        if v.replace(".", "").isdigit() and (upto is None or key(v) <= key(upto)):
            found.append((key(v), json.loads(path.read_text("utf-8"))))
    return [d for _, d in sorted(found, key=lambda x: x[0])]


def book_cpu(run: dict, book: dict) -> tuple:
    """The processor a book was read on, and how many of it: its own (CI reads each book on its own runner, which
    may differ), else its run's (records before 0.25.0)."""
    return book.get("cpu") or run.get("cpu"), book.get("cpus") or run.get("cpus")


def merge(parts: list[dict], version: str, commit: str | None) -> dict:
    """One ocr-bench.json from the full regression's parts, a book or more each (CI reads each book in its own job):
    the books together, each part's verdict kept (a book passes or fails on its own, check()), the total recounted.
    The run's processor is the parts' one, or each named when they differ (each book keeps its own)."""
    import datetime

    books: dict = {}
    for p in parts:
        books.update({name: {"cpu": p.get("cpu"), "cpus": p.get("cpus"), **b} for name, b in p["books"].items()})
    cpus_seen = list(dict.fromkeys((p.get("cpu"), p.get("cpus")) for p in parts))
    joined = lambda k: [x for p in parts for x in p.get(k) or []]
    accepted = [p["accepted_slower"] for p in parts if p.get("accepted_slower")]
    now = {"version": version, "commit": commit, "date": max((p.get("date") for p in parts if p.get("date")),
                                                             default=datetime.date.today().isoformat()),
           "cpu": " / ".join(str(c) for c, _ in cpus_seen) if len(cpus_seen) > 1 else cpus_seen[0][0] if parts else None,
           "cpus": cpus_seen[0][1] if len({n for _, n in cpus_seen}) == 1 else None,
           "books": books, "total": total(books)}
    failures = joined("failures") + ([] if books else ["no book read"])
    now.update(passed=bool(parts) and all(p.get("passed") for p in parts) and not failures, failures=failures,
               slower=joined("slower"), notes=list(dict.fromkeys(joined("notes"))),
               compared_with=next((p["compared_with"] for p in parts if p.get("compared_with")), "the baselines"))
    if accepted:
        now["accepted_slower"] = "; ".join(dict.fromkeys(accepted))
    return now


def check(now: dict, releases: list[dict]) -> tuple[list[str], list[str], list[str]]:
    """The full regression's verdict on ocr-bench.json's books: (failures, slower, notes). Failures: more letters or
    words wrong than the last release (the newest of `releases`, oldest first), else than the book's baseline; than
    the baseline also when the last release scored the book against another checked text, which a note says: errors
    are compared like for like. Another text: another file by its content (`reference_sha256`, in the records after
    0.20.0) when both records have it, so a moved or renamed text is the same and one corrected in place is not; else
    another path or address (`reference`). Slower:
    a page more than SLOWER times the last release's seconds, or peak memory more than SLOWER times its, or more than
    DRIFT times the drift reference's (the last release whose slowdown was accepted, else the first); compared only on
    the same processor, which a note says otherwise. A slowdown stops a release unless it is accepted. Notes: also
    more word gaps wrong (spaces, half-spaces) than the last release on the same checked text, watched and never
    failed: a missing or extra space already changes the words, and a checked text's gaps are less sure than its
    letters (half-spaces typed by today's spelling, or leaning toward the reader it was corrected from)."""
    failures, slower, notes = [], [], []
    last = releases[-1] if releases else None
    drift = next((r for r in reversed(releases) if r.get("accepted_slower")), releases[0] if releases else None)
    for name, b in now["books"].items():
        prev = (last or {}).get("books", {}).get(name)
        was = (prev or {}).get("score")
        old, new = prev and prev.get("reference_sha256"), b.get("reference_sha256")
        by = "reference_sha256" if old and new else "reference"
        if was is not None and prev.get(by) != b.get(by):
            notes.append(f"{name}: its checked text changed since {last.get('version')} ({prev.get('reference')} -> "
                         f"{b.get('reference')}{', another file by its SHA-256' if old and new else ''}): errors "
                         "compared with its baseline")
            was = None
        if was is None:
            base = Book(name, Path(b["pdf"]))
            was = json.loads(base.baseline.read_text("utf-8")).get("score") if base.baseline.exists() else None
        gaps = prev.get("spacing_errors") if prev and prev.get(by) == b.get(by) else None
        if gaps is not None and b.get("spacing_errors", 0) > gaps:
            notes.append(f"{name}: more word gaps wrong, {gaps} -> {b['spacing_errors']} (watched, not failed)")
        for k, what in BREAKS.items():
            was_k = prev.get(k) if prev and prev.get(by) == b.get(by) else None
            if was_k is not None and b.get(k, 0) > was_k:
                notes.append(f"{name}: more {what}, {was_k} -> {b[k]} (watched, not failed)")
        s = b.get("score")
        if s and was:
            for k, what in (("char_errors", "letters"), ("word_errors", "words")):
                if s[k] > was[k]:
                    failures.append(f"{name}: more {what} wrong, {was[k]} -> {s[k]}")
        elif not s and b.get("reference"):
            failures.append(f"{name}: not scored (its checked text couldn't be read)")
        refs = [(last, SLOWER, "the last release")] + ([(drift, DRIFT, "the drift reference")] if drift is not last else [])
        for ref, limit, label in refs:
            if not ref:
                continue
            r = ref.get("books", {}).get(name)
            if not r:
                continue
            was_cpu, now_cpu = book_cpu(ref, r), book_cpu(now, b)
            if was_cpu != now_cpu:
                notes.append(f"{name}: speed and memory not compared with {ref.get('version')}: read on "
                             f"{was_cpu[0]}, {was_cpu[1]} CPUs; now {now_cpu[0]}, {now_cpu[1]} CPUs")
                continue
            for k, what in (("seconds_a_page", "seconds a page"), ("peak_mb", "peak memory, MB")):
                if r.get(k) and b[k] > limit * r[k]:
                    slower.append(f"{name}: {what} {r[k]} -> {b[k]} (+{b[k] / r[k] - 1:.0%} over "
                                  f"{ref.get('version')}, {label}; at most +{limit - 1:.0%})")
    return failures, slower, list(dict.fromkeys(notes))


def write_page(results: list[Result], path: Path) -> None:
    """The changes, old and new side by side (Persian shows right only in a browser)."""
    e = lambda t: html.escape(t).replace("\n", "<br/>").replace("\t", " <span class=tab>⇥</span> ")
    out = []
    for r in results:
        head = f"<h2>{e(r.book.name)}</h2><p class=meta>{e(str(r.book.pdf))} {e(r.book.pages or 'all pages')}"
        if r.missing:
            out.append(head + f" — {e(r.missing)}</p>")
            continue
        head += f" · {r.paragraphs} paragraphs · baseline from {e(r.baseline_version or '?')}</p>"
        if r.score:
            was, now = r.score
            f = lambda s: f"{s['cer']:.2%} letters, {s['wer']:.1%} words wrong" if s else "not scored"
            head += (f"<p class={'worse' if r.worse else 'meta'}>Against its checked text: {e(f(was))} → "
                     f"{e(f(now))}</p>")
        if r.same:
            out.append(head + "<p class=same>The same as its baseline.</p>")
            continue
        counts = "".join(f"<tr><td>{e(k)}</td><td>{e(str(a))}</td><td>{e(str(b))}</td></tr>" for k, (a, b) in r.counts.items())
        rows = "".join(
            f"<tr><td class=n>{c.kind} at ¶{c.at}</td><td dir=rtl>{''.join(f'<p>{e(t)}</p>' for t in c.old)}</td>"
            f"<td dir=rtl>{''.join(f'<p>{e(t)}</p>' for t in c.new)}</td></tr>" for c in r.changes)
        out.append(head + (f"<table class=counts><tr><th>count</th><th>baseline</th><th>now</th></tr>{counts}</table>"
                           if counts else "")
                   + (f"<table class=diff><tr><th></th><th>baseline</th><th>now</th></tr>{rows}</table>" if rows else ""))
    css = ("body{font-family:system-ui;margin:1.5em;background:#f6f5f2} .meta{color:#666} .same{color:#2a7a2a}"
           " table{border-collapse:collapse;margin:.6em 0;background:#fff} td,th{border:1px solid #ddd;padding:6px 10px;"
           "vertical-align:top} .diff td[dir=rtl]{font-family:'Vazirmatn','Noto Naskh Arabic','Geeza Pro',serif;"
           "font-size:16px;line-height:1.8;width:45%} .diff p{margin:0 0 .5em} .n{white-space:nowrap;color:#666} .worse{color:#b00;font-weight:600}"
           " .tab{color:#bbb}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"<!doctype html><meta charset=utf-8><title>Regression: the engine against its baseline</title>"
                    f"<style>{css}</style><h1>The engine against its baseline</h1>" + "".join(out), "utf-8")


@dataclass(frozen=True)
class Options:
    """`rtlbook regress`'s options (its --help says what each does)."""

    save: bool = False
    save_pages: bool = False
    only: list[str] | None = None
    jobs: int = 4  # 0: the CPUs it may use
    fetch: bool = False
    bench: Path | None = None
    previous: Path | None = None
    accept_slower: str | None = None
    speed_reported: bool = False


def run(o: Options, say: Callable[[str], None] = print) -> int:
    """The regression (`rtlbook regress`): each book converted and compared with its baseline, or saved as it, or its
    pages saved; with o.bench, the full regression's verdict written there. Each line it reports goes to say, in Rich's
    markup; returns the exit code."""
    import datetime
    import tempfile

    from rtlbook.pipeline import cpus

    jobs = o.jobs or cpus()
    benched: dict = {}
    fresh = Path(tempfile.mkdtemp(prefix="rtlbook-bench-")) if o.bench else None  # measured without a cached page
    for n in ("1", "2") if fresh else ():
        (fresh / n).mkdir()

    found = books(o.only)
    if o.bench and not o.only:
        found = from_scans(found)  # the full regression: every book with a public scan
    if not found:
        say(f"No books: a folder each in {SAVED}/ (with {BOOK}), or listed in {LOCAL_BOOKS}")
        return 2
    results, failed = [], False
    for book in found:
        if o.fetch or o.bench:
            try:
                fetch(book)
            except (OSError, RuntimeError) as e:
                say(f"{book.name}: [red]couldn't fetch its PDF: {e}[/]")
                failed = True
                continue
        if o.bench and not book.pdf.exists():
            say(f"{book.name}: skipped, the full regression reads PDFs and {book.pdf} isn't here")
            continue
        source = book.source()
        if o.save_pages and not (book.public and book.pdf.exists()):
            continue  # only public-domain books' pages are saved, from their PDFs
        if source is None:
            results.append(Result(book, {}, 0, [], missing="its PDF isn't here, nor its saved pages"))
            say(f"{book.name}: skipped, neither {book.pdf} nor {book.saved} is here")
            continue
        say(f"{book.name}: converting {source} {book.pages or ''}…")
        measure: dict | None = {} if o.bench else None
        try:
            counts, paras = convert(book, jobs, work=fresh / "1" if fresh else None, measure=measure)
        except RuntimeError as e:
            results.append(Result(book, {}, 0, [], missing=str(e)))
            say(f"  [red]{e}[/]")
            failed = True
            continue
        if o.save_pages:
            say(f"  {save_pages(book)} pages saved in {book.saved}")
            continue
        if o.save:
            save(book, counts, paras)
            say(f"  baseline saved: {len(paras)} paragraphs, {book.baseline}")
            s = json.loads(book.baseline.read_text("utf-8")).get("score")
            if s:
                say(f"  against its checked text: letters wrong {s['cer']:.2%} ({s['char_errors']} of "
                    f"{s['ref_chars']}), words wrong {s['wer']:.1%}")
            continue
        if o.bench:
            benched[book.name] = {**bench_record(book, paras, measure), "cpu": cpu_model(), "cpus": cpus()}
            b = benched[book.name]
            say(f"  {b['seconds_a_page']} s a page ({b['jobs']} at a time), peak {b['peak_mb']} MB, {b['lines']} lines, "
                f"{b['words']} words, {b['low_confidence_pages']} pages below 80"
                + (f"; letters wrong {b['score']['cer']:.2%}, words wrong {b['score']['wer']:.1%}, "
                   f"word gaps wrong {b['spacing_wrong']:.1%} ({b['half_for_space']} half-spaces for spaces, {b['space_for_half']} spaces for half-spaces)" if b["score"] else ""))
        r = compare(book, counts, paras)
        results.append(r)
        if r.missing:
            say(f"  {r.missing}")
        elif r.same:
            say(f"  the same as its baseline ({r.paragraphs} paragraphs)")
        else:
            changed = sum(max(len(c.old), len(c.new)) for c in r.changes)
            say(f"  [yellow]changed:[/] {changed} paragraphs in {len(r.changes)} places"
                + "".join(f"; {k} {a} → {b}" for k, (a, b) in r.counts.items()))
        if r.score and r.score[1]:
            was, now = r.score
            colour = "red" if r.worse else "green"
            say(f"  [{colour}]against its checked text:[/] letters wrong "
                + (f"{was['cer']:.2%} → " if was else "") + f"{now['cer']:.2%} ({now['char_errors']} of "
                f"{now['ref_chars']}), words wrong " + (f"{was['wer']:.1%} → " if was else "")
                + f"{now['wer']:.1%}")
    if o.save_pages or o.save:
        return 1 if failed else 0
    page = WORK / "report.html"
    write_page(results, page)
    say(f"What changed, old and new side by side: {page}")
    if o.bench:
        from rtlbook import __version__ as version

        if o.previous and o.previous.is_dir():
            releases = release_results(o.previous, upto=version)
        else:
            releases = [json.loads(o.previous.read_text("utf-8"))] if o.previous and o.previous.exists() else []
        now = {"version": version, "commit": os.environ.get("GITHUB_SHA"), "date": datetime.date.today().isoformat(),
               "cpu": cpu_model(), "cpus": cpus(), "books": benched}
        failures, slower, notes = check(now, releases)
        if slower and not failures and not o.speed_reported:  # once more on the same machine: both readings must be slower
            say("[yellow]slower:[/] " + "; ".join(slower) + ". Reading again…")
            for name in list(benched):
                book = next(b for b in found if b.name == name)
                again: dict = {}
                _, paras2 = convert(book, jobs, work=fresh / "2", measure=again)
                second = bench_record(book, paras2, again)
                first = benched[name]
                first["readings"] = [{k: r[k] for k in ("seconds_a_page", "peak_mb")} for r in (first, second)]
                first["seconds_a_page"] = min(first["seconds_a_page"], second["seconds_a_page"])
                first["peak_mb"] = min(first["peak_mb"], second["peak_mb"])
            failures, slower, notes = check(now, releases)
        failures += [] if benched else ["no book read"]
        now["total"] = total(benched)
        last = releases[-1] if releases else None
        now.update(passed=not failures and not failed and (not slower or bool(o.accept_slower) or o.speed_reported),
                   failures=failures,
                   slower=slower, notes=notes, compared_with=(last or {}).get("version") or "the baselines")
        if slower and o.accept_slower:
            now["accepted_slower"] = o.accept_slower
        o.bench.parent.mkdir(parents=True, exist_ok=True)
        o.bench.write_text(json.dumps(now, ensure_ascii=False, indent=1) + "\n", "utf-8")
        for n in notes:
            say(f"note: {n}")
        for w in slower:
            say(f"[yellow]slower:[/] {w}" + (" (accepted)" if o.accept_slower else
                                              " (reported only)" if o.speed_reported else ""))
        for f in failures:
            say(f"[red]worse:[/] {f}")
        say(f"{'Passed' if now['passed'] else 'Failed'} against {now['compared_with']} ({now['cpu']}, "
            f"{now['cpus']} CPUs): {o.bench}")
        return 0 if now["passed"] else 1  # changed text alone doesn't fail it: its score decides
    if failed or any(not r.same and not r.missing for r in results):
        return 1
    return 0


READER_WORK = Path("output/readers")  # a work folder per reader, <reader>/<book>.rtlbook; a named book's record
READER_RECORDS = Path("bench/readers")  # <reader>.json: each reader's latest run on the books with a checked text
LEANS = ("A checked text made from one reader's output, then checked by a person, can lean toward that reader in word "
         "gaps (spaces, half-spaces): its letters were checked against the printed page, its gaps less surely.")


def reader_books(only: list[str] | None = None) -> list[Book]:
    """The books readers are compared on: those with a checked text and a scan to fetch; a book named, any."""
    found = books(only)
    return found if only else [b for b in found if b.url and b.reference]


def spacing_score(book: Book, paras: list[str]) -> dict | None:
    """Word gaps wrong (spaces, half-spaces) against the book's checked text, and of them the breaks of the wrong kind
    (bench.breaks: a half-space for a space, a space for a half-space); None without a checked text."""
    from rtlbook import bench, evaluate

    ref = reference_text(book)
    if ref is None:
        return None
    found = bench.gap_errors_long(ref, evaluate.read_text("\n\n".join(text_only(paras))))
    errors, gaps = sum(found.values()), sum(bool(g) for g in bench._gapped(ref)[1][:-1])
    return {"spacing_wrong": round(errors / max(1, gaps), 4), "spacing_errors": errors, "spacing_gaps": gaps,
            **bench.breaks(found)}


def compare_readers(names: list[str], only: list[str] | None = None, jobs: int = 4, image_mb: int | None = None,
                    commit: str | None = None, say: Callable[[str], None] = print) -> int:
    """Readers on the regression's own books (`rtlbook regress --readers`, DESIGN.md 4.10): each converts each book's
    PDF with it as the scan reader, in its own work folder (READER_WORK/<reader>/, emptied first: measured without a
    cached page), never the regression's, its baselines or its saved pages (the default reader's). Its record, shaped
    like a release's: READER_RECORDS/<reader>.json when it read every book of reader_books(); a run on named books,
    or one that failed on a book, in READER_WORK/<reader>.json instead. Returns the exit code."""
    import datetime
    import shutil

    from rtlbook import readers
    from rtlbook.pipeline import cpus

    unknown = [n for n in names if n not in readers.READERS]
    if unknown or not names:
        say(f"[red]Readers: one or more of {', '.join(readers.READERS)}[/]")
        return 2
    found = reader_books(only)
    if not found:
        say(f"No books: those of {SAVED}/ with a checked text and a scan address, or one named")
        return 2
    jobs = jobs or cpus()
    failed = False
    for name in names:
        rec = {"reader": name, **readers.about(name), "model": None, "engine": None, "commit": commit,
               "date": datetime.date.today().isoformat(), "cpu": cpu_model(), "cpus": cpus(), "jobs": jobs,
               "image_mb": image_mb, "note": LEANS, "books": {}}
        work = READER_WORK / name
        complete = not only
        for book in found:
            try:
                fetch(book)
            except (OSError, RuntimeError) as e:
                say(f"{name}, {book.name}: [red]couldn't fetch its PDF: {e}[/]")
                failed, complete = True, False
                continue
            if not book.pdf.exists():
                say(f"{name}, {book.name}: [red]skipped, readers read PDFs and {book.pdf} isn't here[/]")
                failed, complete = True, False
                continue
            shutil.rmtree(work / f"{book.name}.rtlbook", ignore_errors=True)
            say(f"{name}, {book.name}: converting {book.pdf} {book.pages or ''}…")
            measure: dict = {}
            try:
                _, paras = convert(book, jobs, source=book.pdf, work=work, measure=measure, reader=name)
            except RuntimeError as e:
                say(f"  [red]{e}[/]")
                failed, complete = True, False
                continue
            engine = measure["report"]["engine"]
            rec["engine"] = {k: engine.get(k) for k in ("rtlbook", "lines_found_by", "read_by")}
            rec["model"] = engine.get("read_by")
            b = {**bench_record(book, paras, measure), "language": book.language}
            rec["books"][book.name] = b
            say(f"  {b['seconds_a_page']} s a page ({b['jobs']} at a time), peak {b['peak_mb']} MB, read by "
                f"{b['read_by']}" + (f"; letters wrong {b['score']['cer']:.2%}, words wrong {b['score']['wer']:.1%}, "
                                     f"word gaps wrong {b['spacing_wrong']:.1%}" if b["score"] else ""))
        if not rec["books"]:
            continue
        path = (READER_RECORDS if complete else READER_WORK) / f"{name}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(rec, ensure_ascii=False, indent=1) + "\n", "utf-8")
        say(f"{name}: {path}")
        if complete:
            for chart in write_reader_charts():
                say(f"  chart: {chart}")
    return 1 if failed else 0


def reader_records(folder: Path | None = None) -> list[dict]:
    """The readers' records kept in the repository (READER_RECORDS/<reader>.json)"""
    folder = folder or READER_RECORDS
    return [json.loads(p.read_text("utf-8")) for p in sorted(folder.glob("*.json"))] if folder.is_dir() else []


def write_reader_charts(folder: Path | None = None) -> list[Path]:
    """The Farsi readers' charts as SVG (releases.reader_charts) beside their records, from the records there; an
    old chart no record makes any more is removed. Returns the charts written."""
    from rtlbook import releases

    folder = folder or READER_RECORDS
    charts = releases.reader_charts(reader_records(folder))
    for old in (folder / "charts").glob("*.svg"):
        if f"charts/{old.name}" not in charts:
            old.unlink()
    written = []
    for name, svg in charts.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(svg, "utf-8")
        written.append(folder / name)
    return written
