from __future__ import annotations

import collections
import json
import os
import sys
import time
from pathlib import Path
from typing import Annotated, Optional

import typer
from rich.console import Console
from rich.progress import BarColumn, MofNCompleteColumn, Progress, TextColumn, TimeElapsedColumn
from rich.table import Table

from rtlbook import __version__, pdf, script
from rtlbook.conversion import COVER_TYPES, check_script_of, page_kinds, parse_pages
from rtlbook.doctype import PageKind, confidence_message, document_type

DEFAULT_OUTPUT_DIR = Path("output")  # relative to the directory ./rtlbook is run from
INPUT_HELP = "Input PDF"

app = typer.Typer(no_args_is_help=True, add_completion=False, help="Convert RTL-language PDF books to EPUB.")
console = Console()


def doctype_table(kinds: list[PageKind]) -> Table:
    t = Table(title="Document type")
    for col in ("pages are", "pages", "example pages", "resolution"):
        t.add_column(col)
    groups = collections.defaultdict(list)
    for k in kinds:
        groups[k.kind].append(k)
    for kind, ks in sorted(groups.items()):
        dpis = sorted(k.dpi for k in ks if k.dpi)
        res = f"~{dpis[len(dpis) // 2]} dpi" if dpis else "-"
        t.add_row("exported (text drawn by the PDF)" if kind == "exported" else "scanned (page images)",
                  str(len(ks)), ", ".join(str(k.number) for k in ks[:8]), res)
    return t


def print_doctype(kinds: list[PageKind]) -> None:
    dt = document_type(kinds)
    console.print(doctype_table(kinds))
    console.print(f"[green]{dt.message()}[/]" if dt.supported else f"[yellow]{dt.message()}[/]")


def print_script(check: script.ScriptCheck) -> None:
    console.print(f"[yellow]{check.message()}[/]" if check.mismatch else check.message())


@app.command()
def init() -> None:
    """Create the input/ and output/ folders here, and say what to do next."""
    for name in ("input", DEFAULT_OUTPUT_DIR.name):
        folder = Path(name)
        state = "exists" if folder.is_dir() else "created"
        folder.mkdir(exist_ok=True)
        console.print(f"{name}/ {state}")
    console.print("Next: put a PDF in input/, then: [bold]rtlbook convert input/book.pdf[/]")


@app.command()
def version() -> None:
    """Print the version."""
    print(__version__)


@app.command()
def inspect(
    pdf_path: Annotated[Path, typer.Argument(exists=True, dir_okay=False, help=INPUT_HELP)],
    pages: Annotated[Optional[str], typer.Option(help="Page selection, e.g. 1-20,35")] = None,
    json_out: Annotated[Optional[Path], typer.Option("--json", help="Write per-page results as JSON")] = None,
    lang: Annotated[str, typer.Option(help="OCR language(s) the book should be in; its script is checked on a few pages")] = "fas",
) -> None:
    """Say what kind of document this is (exported PDF or scan), whether it's supported yet, and its script."""
    start = time.perf_counter()
    numbers = parse_pages(pages, len(pdf.open_book(pdf_path)))
    kinds = page_kinds(pdf_path, numbers)
    print_doctype(kinds)
    print_script(check_script_of(pdf_path, numbers, lang))
    console.print(f"[dim]{len(kinds)} pages inspected in {time.perf_counter() - start:.1f}s[/]")
    if json_out:
        json_out.write_text(json.dumps([k.__dict__ for k in kinds], indent=1), encoding="utf-8")


def read_back_page(page: Path | None, css: Path | None):
    """--back-matter's page, its errors before any work is done."""
    from rtlbook.backmatter import BackMatterError, BackPage

    if css and not page:
        console.print("[red]--back-matter-css goes with --back-matter[/]")
        raise typer.Exit(2)
    if not page:
        return None
    try:
        back = BackPage.read(page, css)
        back.label()  # parses it
    except BackMatterError as e:
        console.print(f"[red]{e}[/]")
        raise typer.Exit(2)
    return back


@app.command()
def convert(
    pdf_path: Annotated[Path, typer.Argument(exists=True, help=INPUT_HELP + ", or a folder of its saved pages "
                                             "(rtlbook regress: source.json and pages/, no OCR)")],
    output: Annotated[Optional[Path], typer.Option("-o", "--output", help="Output .epub (default: output/<pdf name>.epub)")] = None,
    title: Annotated[Optional[str], typer.Option(help="Book title (default: from the title page, else the file name)")] = None,
    author: Annotated[Optional[str], typer.Option(help="Author (default: from the title page)")] = None,
    lang: Annotated[str, typer.Option(help="Tesseract language(s), e.g. fas or fas+ara")] = "fas",
    pages: Annotated[Optional[str], typer.Option(help="Page selection, e.g. 1-20")] = None,
    dpi: Annotated[int, typer.Option(help="Render resolution for OCR")] = 300,
    psm: Annotated[int, typer.Option(help="Tesseract page segmentation mode (4: one column of lines of any size; column gaps are split afterwards)")] = 4,
    binarize: Annotated[bool, typer.Option(help="Otsu-binarize pages before OCR")] = True,
    crop: Annotated[float, typer.Option(help="Fraction to cut off each page edge (e.g. 0.075 for framed pages)")] = 0.0,
    jobs: Annotated[int, typer.Option("-j", "--jobs", help="Parallel pages (default: the CPUs it may use)")] = 0,
    cover: Annotated[Optional[Path], typer.Option(help="Cover image (default: largest image on page 1)")] = None,
    no_cover: Annotated[bool, typer.Option("--no-cover", help="No cover page or cover image")] = False,
    work: Annotated[Optional[Path], typer.Option(help="Work/cache dir (default: <output>.rtlbook)")] = None,
    drop_lines: Annotated[Optional[str], typer.Option(help="Regex: drop matching lines (watermarks, site banners)")] = None,
    digits: Annotated[str, typer.Option(help="Digits in the text: auto (Persian ۰-۹ for fas), fa, or keep")] = "auto",
    embed_font: Annotated[bool, typer.Option(help="Embed the Parastoo font (off: use the reader's own font)")] = True,
    min_line_conf: Annotated[float, typer.Option(help="Drop OCR lines below this confidence (0 keeps all)")] = 0.0,
    chunk_pages: Annotated[int, typer.Option(help="Pages per EPUB section when no chapters are found")] = 20,
    progress: Annotated[str, typer.Option(help="Progress output: bar, or json (one JSON line per event on stderr, for other programs)")] = "bar",
    check_script: Annotated[bool, typer.Option(help="Before OCR, check that a few pages are in the OCR language's script")] = True,
    reader: Annotated[str, typer.Option(help="How lines are read: auto (a scan's lines cut and read one by one by ParisaOCR, an exported PDF's whole pages by Tesseract), page (Tesseract reads whole pages in one call), or a line reader: parisaocr, tesseract")] = "auto",
    scan_reader: Annotated[str, typer.Option(help="With --reader auto, the line reader for a scan's lines: parisaocr (fewer letters wrong) or tesseract (five times faster)")] = "parisaocr",
    finder: Annotated[str, typer.Option(help="What finds the lines a line reader reads: tesseract (its layout analysis); not used when Tesseract reads whole pages")] = "tesseract",
    split_joined: Annotated[bool, typer.Option(help="Split words run together after a letter that never joins the next (Farsi scans; the image's word lists)")] = True,
    lines: Annotated[Optional[Path], typer.Option("--lines", help="Build from a checked set of lines (rtlbook lines' format, docs/TRAINING-DATA.md) instead of OCR: its text, each line in its place on the page")] = None,
    edition: Annotated[Optional[Path], typer.Option(help="With --lines: a JSON file naming the lines that start chapters (chapters: [{line: id}], or [{line: id, title: text}] for a heading before the line) and lines to leave out (drop: ids or patterns), editorial changes to the text (replace: [{pattern: regex, with: text}]; quotes: paired keeps only quotes that open and close in one paragraph), and the book's title and author")] = None,
    half_spaces: Annotated[bool, typer.Option(help="Make the space before an ending (the plural -ha, -tar) or after a prefix (mi-, bi-) a half-space, as Farsi is spelled today")] = True,
    back_matter: Annotated[Optional[Path], typer.Option(exists=True, dir_okay=False, help="A page added after the text (an XHTML document, or what goes in its body), in the table of contents under its first heading; its name (letters, digits, - and _) names its file (rtlbook append adds one to a finished book)")] = None,
    back_matter_css: Annotated[Optional[Path], typer.Option(exists=True, dir_okay=False, help="With --back-matter: its CSS, linked from that page only")] = None,
) -> None:
    """Convert a PDF into an RTL EPUB 3."""
    from rtlbook import conversion, finders, readers
    from rtlbook.pipeline import PAGE

    output = output or DEFAULT_OUTPUT_DIR / f"{pdf_path.stem}.epub"
    work = work or output.with_name(output.stem + ".rtlbook")
    work.mkdir(parents=True, exist_ok=True)

    def emit(**event) -> None:
        if progress == "json":
            print(json.dumps(event, ensure_ascii=False), file=sys.stderr, flush=True)

    back_page = read_back_page(back_matter, back_matter_css)  # before the OCR, like the cover
    if cover and cover.suffix.lower() not in COVER_TYPES:  # before the OCR: another type fails epubcheck at the end
        console.print(f"[red]--cover {cover.name}: a PNG or JPEG image ({', '.join(COVER_TYPES)})[/]")
        raise typer.Exit(2)
    for option, value, names in (("--reader", reader, ["auto", PAGE, *readers.READERS]),  # before the OCR, any document
                                 ("--scan-reader", scan_reader, list(readers.READERS)),
                                 ("--finder", finder, list(finders.FINDERS))):
        if value not in names:
            console.print(f"[red]{option} {value}: one of {', '.join(names)}[/]")
            raise typer.Exit(2)

    settings = conversion.Settings(
        pdf_path, output, work, title=title, author=author, lang=lang, pages=pages, dpi=dpi, psm=psm,
        binarize=binarize, crop=crop, jobs=jobs, cover=cover, no_cover=no_cover, drop_lines=drop_lines, digits=digits,
        embed_font=embed_font, min_line_conf=min_line_conf, chunk_pages=chunk_pages, check_script=check_script,
        reader=reader, scan_reader=scan_reader, finder=finder, split_joined=split_joined, lines=lines, edition=edition,
        half_spaces=half_spaces, back_page=back_page)
    prog: Progress | None = None  # the OCR's bar, from its first page to its last

    def show(kind: str, **e) -> None:
        nonlocal prog
        if kind == "doctype":
            print_doctype(e["kinds"])
        elif kind == "script":
            print_script(e["check"])
        elif kind == "ocr":
            prog = Progress(TextColumn("OCR"), BarColumn(), MofNCompleteColumn(), TimeElapsedColumn(), console=console,
                            disable=progress == "json")
            prog.start()
            prog.add_task("pages", total=e["total"])
        elif kind == "page":
            prog.advance(prog.task_ids[0])
        elif kind == "ocr_done":
            prog.stop()
            prog = None
        elif kind == "message":
            console.print(f"[{e['style']}]{e['text']}[/]" if e["style"] else e["text"])
        elif kind == "title":
            given = e["title_from"] == "--title" and e["author_from"] == "--author"
            console.print(f"Title: [bold]{e['title']}[/] [dim]({e['title_from']})[/] · "
                          f"Author: [bold]{e['author'] or '-'}[/] [dim]({e['author_from']})[/]"
                          + ("" if given else " [dim]Use --title/--author to change.[/]"))
        if kind in ("start", "page"):
            emit(event=kind, **e)

    try:
        stats = conversion.run(settings, show)
    except conversion.ConvertError as e:
        console.print(f"[red]{e}[/]")
        raise typer.Exit(e.code)
    finally:
        if prog:  # stopped as the OCR's `with` block stopped it, on any error
            prog.stop()
    ok = stats["epubcheck_ok"]

    emit(event="done", ok=ok, epub=str(output), report=str(work / "report.json"), title=stats["title"],
         author=stats["author"], warning=stats["warning"])
    console.print_json(data=stats)
    if warning := confidence_message(stats["mean_confidence"]):
        console.print(f"[yellow]{warning}[/]")
    console.print(("[green]epubcheck: valid[/]" if ok else "[red]epubcheck: FAILED[/]") + f" (see {work / 'epubcheck.txt'})")
    if not ok:
        raise typer.Exit(1)


@app.command()
def append(
    epub_path: Annotated[Path, typer.Argument(exists=True, dir_okay=False, help="The EPUB (changed in place unless -o)")],
    page: Annotated[Path, typer.Argument(exists=True, dir_okay=False, help="The page: an XHTML document, or what goes in its body; its name (letters, digits, - and _) names its file, and a page appended before under the same name is replaced")],
    css: Annotated[Optional[Path], typer.Option(exists=True, dir_okay=False, help="Its CSS, linked from that page only")] = None,
    output: Annotated[Optional[Path], typer.Option("-o", "--output", help="Write the result here instead")] = None,
) -> None:
    """Add a page after a finished EPUB's text (an "About this book" page, say), without converting it again: the
    book's text, ids, page list and media overlays stay as they are. epubcheck checks the result."""
    from rtlbook import backmatter
    from rtlbook.validate import epubcheck

    back = read_back_page(page, css)
    try:
        backmatter.append(epub_path, [back], output)
    except (backmatter.BackMatterError, KeyError) as e:
        console.print(f"[red]{epub_path.name}: {e}[/]")
        raise typer.Exit(1)
    out = output or epub_path
    ok, report = epubcheck(out)
    console.print(f"{out}: {back.name} appended as \"{back.label()}\"")
    if not ok:
        console.print(f"[red]epubcheck: FAILED[/]\n{report}")
        raise typer.Exit(1)
    console.print("[green]epubcheck: valid[/]")


@app.command("eval")
def eval_cmd(
    ocr: Annotated[Path, typer.Argument(exists=True, help="OCR text: a convert work folder (<name>.rtlbook), its pages.txt/paragraphs.txt, or any text file")],
    reference: Annotated[Path, typer.Argument(exists=True, dir_okay=False, help="Correct text of the same pages (e.g. hand-corrected)")],
    pages: Annotated[Optional[str], typer.Option(help="Only these pages of pages.txt, e.g. 76-77")] = None,
    raw: Annotated[bool, typer.Option(help="For a work folder: use raw OCR (pages.txt) instead of the cleaned-up paragraphs.txt")] = False,
    keep_marks: Annotated[bool, typer.Option(help="Count vowel marks (harakat) as characters")] = False,
    trim: Annotated[Optional[bool], typer.Option("--trim/--no-trim", help="Cut the reference to the part the OCR text covers (default: when the reference is clearly longer)")] = None,
    json_out: Annotated[Optional[Path], typer.Option("--json", help="Write the results as JSON")] = None,
    diff: Annotated[Optional[Path], typer.Option(help="Write every mismatch (reference → OCR) to this file")] = None,
) -> None:
    """Measure OCR accuracy against a correct text: character and word error rates."""
    from rtlbook import evaluate

    if ocr.is_dir():
        ocr = ocr / ("pages.txt" if raw or pages else "paragraphs.txt")
    wanted = set(parse_pages(pages, 100_000)) if pages else None
    ocr_text = ocr.read_text(encoding="utf-8")
    if wanted and not ocr_text.lstrip().startswith("====="):
        console.print("[red]--pages needs rtlbook's pages.txt (it has page markers)[/]")
        raise typer.Exit(2)
    res = evaluate.compare(
        reference.read_text(encoding="utf-8"),
        evaluate.read_text(ocr_text, wanted),
        keep_marks, trim,
    )
    t = Table(title=f"OCR accuracy: {ocr.name} vs {reference.name}")
    t.add_column("metric")
    t.add_column("value", justify="right")
    t.add_column("meaning")
    t.add_row("CER", f"{res.cer:.1%}", f"{res.char_errors:,} of {res.ref_chars:,} letters wrong (spaces ignored)")
    t.add_row("WER", f"{res.wer:.1%}", f"{res.word_errors:,} of {res.ref_words:,} words wrong")
    t.add_row("word recall", f"{res.word_recall_unordered:.1%}", "reference words found anywhere, ignoring order")
    if res.line_cer is not None:
        t.add_row("CER by line", f"{res.line_cer:.1%}",
                  f"each reference line vs its closest OCR line, ignoring order ({res.extra_ocr_lines} extra OCR lines not counted)")
    if res.line_order is not None:
        t.add_row("line order", f"{res.line_order:.1%}",
                  f"{res.line_pairs_in_order} of {res.line_pairs} consecutive reference lines also consecutive in the OCR text")
    console.print(t)
    if res.trimmed:
        console.print(f"[dim]Reference trimmed to words {res.trimmed[0]}–{res.trimmed[1]} (the part the OCR covers)[/]")
    if res.word_recall_unordered - (1 - res.wer) > 0.2 or (res.line_cer is not None and res.cer - res.line_cer > 0.2):
        console.print("[yellow]Many words are right but out of order: likely a reading-order/layout problem "
                      "(e.g. two-column verse)[/]")
    if res.confusions:
        c = Table(title="Most common character errors")
        for col in ("reference", "OCR", "count"):
            c.add_column(col)
        for (r, h), n in res.confusions.most_common(12):
            c.add_row(r or "∅ (extra)", h or "∅ (missing)", str(n))
        console.print(c)
    if json_out:
        json_out.write_text(json.dumps(res.to_dict(), ensure_ascii=False, indent=1), encoding="utf-8")
    if diff:
        diff.write_text("".join(f"{r or '∅'}\n  → {h or '∅'}\n\n" for r, h in res.mismatches), encoding="utf-8")


@app.command()
def bench(
    reader: Annotated[str, typer.Option(help="The line reader to score: tesseract, parisaocr (in rtlbook's image), hezar-crnn, weightedai, ketab (ketab-v7, ketab-v8, ketab-split, ketab-asis), bina (the readers image)")] = "tesseract",
    set_dir: Annotated[Optional[Path], typer.Option("--set", file_okay=False, help="A training set's folder (docs/TRAINING-DATA.md): its checked test lines")] = None,
    scan: Annotated[Path, typer.Option(help="The scan the set and the page texts are from")] = Path("input/public-domain/three-drops-1932.pdf"),
    page_texts: Annotated[Path, typer.Option(help="Checked whole pages, p<N>.txt, used without --set (the set's pages follow its spacing rules; these may not)")] = Path("tests/data/three-drops"),
    exported: Annotated[Path, typer.Option(help="An exported PDF")] = Path("input/public-domain/tomorrow-2006.pdf"),
    exported_text: Annotated[Path, typer.Option(help="Its reference text")] = Path("tests/data/tomorrow/reference.txt"),
    notes_truth: Annotated[Path, typer.Option("--notes", help="Footnotes marked by hand on a scan's pages (notes.json: the PDF, each page's notes and marks)")] = Path("tests/data/golestan/notes.json"),
    save: Annotated[Optional[Path], typer.Option(help="Add the results to this file (JSON lines), compare with its last entry for this reader, and write README.md beside it")] = None,
    image_mb: Annotated[Optional[int], typer.Option(help="The image's size, measured outside it")] = None,
    commit: Annotated[Optional[str], typer.Option(help="The source's commit, recorded with the results")] = None,
    jobs: int = 2,
) -> None:
    """The scorecard: the reader alone on checked lines, whole pages, an exported PDF, speed (ROADMAP.md)."""
    from rtlbook import bench as scorecard, readers

    r = readers.get(reader)
    skipped = []
    lines_score = pages_score = exported_score = None
    if set_dir and (set_dir / "lines.json").exists():
        console.print(f"Reading the checked test lines of {set_dir.name} with {r.name}…")
        lines_score = scorecard.score_lines(set_dir, r)
    else:
        skipped.append("lines (no --set)")
    refs = scorecard.page_references(set_dir, None if set_dir or not page_texts.is_dir() else page_texts)
    if scan.exists() and refs:
        console.print(f"Whole pages {', '.join(map(str, sorted(refs)))} of {scan.name}…")
        pages_score = scorecard.score_pages(scan, refs, jobs)
    else:
        skipped.append(f"pages ({scan} missing)" if not scan.exists() else "pages (no checked pages)")
    if exported.exists() and exported_text.exists():
        console.print(f"The exported PDF {exported.name}…")
        exported_score = scorecard.score_exported(exported, exported_text, jobs)
    else:
        skipped.append(f"exported ({exported} missing)")
    notes_score = None
    truth = json.loads(notes_truth.read_text(encoding="utf-8")) if notes_truth.exists() else None
    if truth and Path(truth["pdf"]).exists():
        console.print(f"Footnotes on pages {', '.join(sorted(truth['pages'], key=int))} of {Path(truth['pdf']).name}…")
        notes_score = scorecard.score_notes(Path(truth["pdf"]), truth["pages"], jobs)
    else:
        skipped.append(f"notes ({truth['pdf'] if truth else notes_truth} missing)")
    rec = scorecard.record(r, commit=commit, lines=lines_score, pages=pages_score, exported=exported_score, notes=notes_score,
                           memory_mb=scorecard.peak_memory_mb(), image_mb=image_mb)

    entries = []
    if save and save.exists():
        entries = [json.loads(x) for x in save.read_text(encoding="utf-8").splitlines() if x.strip()]
    last = next((e for e in reversed(entries) if e["reader"] == r.name), None)
    t = Table(title=f"Scorecard: rtlbook {__version__}, {r.name}")
    for col in ("case", "measure", "this run"):
        t.add_column(col, justify="right" if col == "this run" else "left")
    if last:
        t.add_column(f"last saved ({last['reader']}, {last['date'][:10]})", justify="right")
    pct = lambda v: f"{v:.2%}"
    rows = [
        ("lines", "letters_wrong", "Reader alone: letters wrong", pct),
        ("lines", "exact", "Reader alone: lines with every letter right", str),
        ("lines", "spacing_wrong", "Reader alone: word gaps wrong (space, half-space)", pct),
        ("lines", "seconds_a_line", "Reader alone: seconds a line", str),
        ("pages", "letters_wrong", "Whole pages: letters wrong", pct),
        ("pages", "letters_wrong_by_line", "Whole pages: letters wrong, line by line", pct),
        ("pages", "lines_missing", "Whole pages: lines lost or merged", str),
        ("pages", "lines_extra", "Whole pages: extra lines", str),
        ("pages", "spacing_wrong", "Whole pages: word gaps wrong", pct),
        ("pages", "joined_split", "Whole pages: joined words split", str),
        ("pages", "seconds_a_page", "Whole pages: seconds a page", str),
        ("exported", "letters_wrong", "Exported PDF: letters wrong", pct),
        ("exported", "spacing_wrong", "Exported PDF: word gaps wrong", pct),
        ("exported", "joined_split", "Exported PDF: joined words split", str),
        ("exported", "seconds_a_page", "Exported PDF: seconds a page", str),
        ("notes", "notes_found", "Footnotes: notes found (of notes)", str),
        ("notes", "notes_extra", "Footnotes: notes that aren't", str),
        ("notes", "marks_right", "Footnotes: marks found after the right word (of marks)", str),
        ("notes", "marks_wrong_word", "Footnotes: marks after another word", str),
        ("notes", "marks_extra", "Footnotes: marks that aren't", str),
        (None, "memory_mb", "Peak memory, MB", str),
        (None, "image_mb", "Image size, MB", str),
    ]
    for case, key, label, fmt in rows:
        now = (rec.get(case) or {}).get(key) if case else rec.get(key)
        if now is None:
            continue
        cells = [case or "", label, fmt(now)]
        if last:
            before = (last.get(case) or {}).get(key) if case else last.get(key)
            cells.append(fmt(before) if before is not None else "")
        t.add_row(*cells)
    console.print(t)
    if lines_score:
        console.print(f"[dim]Lines: {lines_score['lines']} checked test lines of {lines_score['set']} "
                      f"(data {lines_score['data']}: compare only runs on the same data)[/]")
    if pages_score:
        console.print(f"[dim]Pages: {', '.join(map(str, pages_score['pages']))}, {pages_score['lines']} lines, "
                      "through convert's own OCR[/]")
    if last and last.get("lines", {}).get("data") != (lines_score or {}).get("data"):
        console.print("[yellow]The checked lines changed since the last saved run: their numbers don't compare[/]")
    if last and last.get("pages", {}).get("pages") != (pages_score or {}).get("pages"):
        console.print("[yellow]The checked pages changed since the last saved run: their numbers don't compare[/]")
    for s in skipped:
        console.print(f"[dim]Skipped: {s}[/]")
    if save:
        save.parent.mkdir(parents=True, exist_ok=True)
        with save.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        for path, text in scorecard.report(entries + [rec]).items():
            (save.parent / path).parent.mkdir(parents=True, exist_ok=True)
            (save.parent / path).write_text(text, encoding="utf-8")
        console.print(f"Saved to {save}, and the page {save.parent / 'README.md'}")


@app.command()
def regress(
    save: Annotated[bool, typer.Option("--save", help="Make this run the books' baselines (after checking what changed)")] = False,
    save_pages: Annotated[bool, typer.Option("--save-pages", help="Save the public-domain books' pages, as read from their PDFs, into bench/regress/pages/ (what CI converts from)")] = False,
    only: Annotated[Optional[list[str]], typer.Option("--book", help="Only this book (its name; can repeat)")] = None,
    jobs: Annotated[int, typer.Option("-j", "--jobs", help="Parallel pages (0: the CPUs it may use)")] = 4,
    fetch: Annotated[bool, typer.Option("--fetch", help="Download a book's PDF from its public address when it isn't here (checked by its SHA-256)")] = False,
    bench: Annotated[Optional[Path], typer.Option(help="The full regression: read each book from its PDF and write how right, fast and big to this file (ocr-bench.json); fails only if more letters or words are wrong than before")] = None,
    previous: Annotated[Optional[Path], typer.Option(help="With --bench: the releases' results to compare with, a folder of vX.Y.Z.json (bench/releases) or one ocr-bench.json (else each book's baseline score)")] = None,
    accept_slower: Annotated[Optional[str], typer.Option(help="With --bench: release although slower or bigger, and why (kept in ocr-bench.json)")] = None,
    speed_reported: Annotated[bool, typer.Option("--speed-reported", help="With --bench: a slowdown is reported, not failed, and not read again (CI, on every push)")] = False,
) -> None:
    """The engine against its own last output on a fixed set of books: what a change does to each, paragraph by
    paragraph (bench/regress-books.json, and input/regress-books.json for books not public domain). With --bench, the
    full regression before a release: the OCR too, from the PDFs, scored against the books' checked texts."""
    import datetime

    from rtlbook import __version__
    from rtlbook import regress as rg
    from rtlbook.pipeline import cpus

    import tempfile

    jobs = jobs or cpus()
    benched: dict = {}
    fresh = Path(tempfile.mkdtemp(prefix="rtlbook-bench-")) if bench else None  # measured without a cached page
    for n in ("1", "2") if fresh else ():
        (fresh / n).mkdir()

    found = rg.books(only)
    if bench and not only:
        found = rg.from_scans(found)  # the full regression: every book with a public scan
    if not found:
        console.print(f"No books: list them in {rg.BOOKS} or {rg.LOCAL_BOOKS}")
        raise typer.Exit(2)
    results, failed = [], False
    for book in found:
        if fetch or bench:
            try:
                rg.fetch(book)
            except (OSError, RuntimeError) as e:
                console.print(f"{book.name}: [red]couldn't fetch its PDF: {e}[/]")
                failed = True
                continue
        if bench and not book.pdf.exists():
            console.print(f"{book.name}: skipped, the full regression reads PDFs and {book.pdf} isn't here")
            continue
        source = book.source()
        if save_pages and not (book.public and book.pdf.exists()):
            continue  # only public-domain books' pages are saved, from their PDFs
        if source is None:
            results.append(rg.Result(book, {}, 0, [], missing="its PDF isn't here, nor its saved pages"))
            console.print(f"{book.name}: skipped, neither {book.pdf} nor {book.saved} is here")
            continue
        console.print(f"{book.name}: converting {source} {book.pages or ''}…")
        measure: dict | None = {} if bench else None
        try:
            counts, paras = rg.convert(book, jobs, work=fresh / "1" if fresh else None, measure=measure)
        except RuntimeError as e:
            results.append(rg.Result(book, {}, 0, [], missing=str(e)))
            console.print(f"  [red]{e}[/]")
            failed = True
            continue
        if save_pages:
            console.print(f"  {rg.save_pages(book)} pages saved in {book.saved}")
            continue
        if save:
            rg.save(book, counts, paras)
            console.print(f"  baseline saved: {len(paras)} paragraphs, {book.baseline}")
            s = json.loads(book.baseline.read_text("utf-8")).get("score")
            if s:
                console.print(f"  against its checked text: letters wrong {s['cer']:.2%} ({s['char_errors']} of "
                              f"{s['ref_chars']}), words wrong {s['wer']:.1%}")
            continue
        if bench:
            benched[book.name] = rg.bench_record(book, paras, measure)
            b = benched[book.name]
            console.print(f"  {b['seconds_a_page']} s a page ({b['jobs']} at a time), peak {b['peak_mb']} MB, confidence "
                          f"{b['mean_confidence']}, {b['low_confidence_pages']} pages below 80"
                          + (f"; letters wrong {b['score']['cer']:.2%}, words wrong {b['score']['wer']:.1%}"
                             if b["score"] else ""))
        r = rg.compare(book, counts, paras)
        results.append(r)
        if bench:  # its text against its baseline: reported in the full regression, a person's call
            benched[book.name]["changed_paragraphs"] = (None if r.missing else
                                                        sum(max(len(c.old), len(c.new)) for c in r.changes))
        if r.missing:
            console.print(f"  {r.missing}")
        elif r.same:
            console.print(f"  the same as its baseline ({r.paragraphs} paragraphs)")
        else:
            changed = sum(max(len(c.old), len(c.new)) for c in r.changes)
            console.print(f"  [yellow]changed:[/] {changed} paragraphs in {len(r.changes)} places"
                          + "".join(f"; {k} {a} → {b}" for k, (a, b) in r.counts.items()))
        if r.score and r.score[1]:
            was, now = r.score
            colour = "red" if r.worse else "green"
            console.print(f"  [{colour}]against its checked text:[/] letters wrong "
                          + (f"{was['cer']:.2%} → " if was else "") + f"{now['cer']:.2%} ({now['char_errors']} of "
                          f"{now['ref_chars']}), words wrong " + (f"{was['wer']:.1%} → " if was else "")
                          + f"{now['wer']:.1%}")
    if save_pages or save:
        raise typer.Exit(1 if failed else 0)
    page = rg.WORK / "report.html"
    rg.write_page(results, page)
    console.print(f"What changed, old and new side by side: {page}")
    if bench:
        from rtlbook import __version__ as version

        if previous and previous.is_dir():
            releases = rg.release_results(previous, upto=version)
        else:
            releases = [json.loads(previous.read_text("utf-8"))] if previous and previous.exists() else []
        now = {"version": version, "commit": os.environ.get("GITHUB_SHA"), "date": datetime.date.today().isoformat(),
               "cpu": rg.cpu_model(), "cpus": cpus(), "books": benched}
        failures, slower, notes = rg.check(now, releases)
        if slower and not failures and not speed_reported:  # once more on the same machine: both readings must be slower
            console.print("[yellow]slower:[/] " + "; ".join(slower) + ". Reading again…")
            for name in list(benched):
                book = next(b for b in found if b.name == name)
                again: dict = {}
                _, paras2 = rg.convert(book, jobs, work=fresh / "2", measure=again)
                second = rg.bench_record(book, paras2, again)
                first = benched[name]
                first["readings"] = [{k: r[k] for k in ("seconds_a_page", "peak_mb")} for r in (first, second)]
                first["seconds_a_page"] = min(first["seconds_a_page"], second["seconds_a_page"])
                first["peak_mb"] = min(first["peak_mb"], second["peak_mb"])
            failures, slower, notes = rg.check(now, releases)
        failures += [] if benched else ["no book read"]
        now["total"] = rg.total(benched)
        last = releases[-1] if releases else None
        now.update(passed=not failures and not failed and (not slower or bool(accept_slower) or speed_reported),
                   failures=failures,
                   slower=slower, notes=notes, compared_with=(last or {}).get("version") or "the baselines")
        if slower and accept_slower:
            now["accepted_slower"] = accept_slower
        bench.parent.mkdir(parents=True, exist_ok=True)
        bench.write_text(json.dumps(now, ensure_ascii=False, indent=1) + "\n", "utf-8")
        for n in notes:
            console.print(f"note: {n}")
        for w in slower:
            console.print(f"[yellow]slower:[/] {w}" + (" (accepted)" if accept_slower else
                                                        " (reported only)" if speed_reported else ""))
        for f in failures:
            console.print(f"[red]worse:[/] {f}")
        console.print(f"{'Passed' if now['passed'] else 'Failed'} against {now['compared_with']} ({now['cpu']}, "
                      f"{now['cpus']} CPUs): {bench}")
        raise typer.Exit(0 if now["passed"] else 1)  # changed text alone doesn't fail it: its score decides
    if failed or any(not r.same and not r.missing for r in results):
        raise typer.Exit(1)


@app.command()
def lines(
    pdf_path: Annotated[Path, typer.Argument(exists=True, dir_okay=False, help=INPUT_HELP)],
    pages: Annotated[str, typer.Option(help="Pages to cut into lines, e.g. 12,20-24")],
    split: Annotated[str, typer.Option(help="train or test: test pages never go into training")],
    out: Annotated[Path, typer.Option(help="The set's folder: lines.json and the line images go here")],
    common: Annotated[Path, typer.Option(exists=True, dir_okay=False, help="Word list of common words, one per line")],
    more: Annotated[Optional[Path], typer.Option(exists=True, dir_okay=False, help="A larger word list")] = None,
    book: Annotated[Optional[Path], typer.Option(exists=True, file_okay=False, help="The book's convert work folder, for word counts")] = None,
    prefill: Annotated[Optional[str], typer.Option(help="Checked text per page to start from, e.g. 'gt/p{n}.txt'")] = None,
    dpi: int = 300,
    lang: str = "fas",
    psm: int = 4,
    source: Annotated[Optional[str], typer.Option(help="The edition, e.g. 'first printing, Tehran 1932' (kept once set)")] = None,
    public_domain: Annotated[Optional[str], typer.Option(help="yes or no: whether the source edition is public domain everywhere (kept once set)")] = None,
) -> None:
    """Cut pages into training lines for checking (docs/TRAINING-DATA.md): lines.json and an image per line."""
    from rtlbook import lines as training_lines

    if split not in ("train", "test") or public_domain not in (None, "yes", "no"):
        console.print("[red]--split is train or test, --public-domain yes or no[/]")
        raise typer.Exit(2)
    n = training_lines.prepare(pdf_path, pages, split, out, common, more, book, prefill, dpi, lang, psm, source,
                               None if public_domain is None else public_domain == "yes")
    console.print(f"{n} lines in {out / 'lines.json'}")
