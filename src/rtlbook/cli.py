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
    corrections: Annotated[Optional[Path], typer.Option(exists=True, dir_okay=False, help="A person's corrections of lines the engine read: a JSON list of {page, bbox, text, was}, the PDF's page and the line's box as in the work folder's pages/NNNN.json; each replaces its line's text (empty text drops the line; heading: true makes it a heading that starts a section; add: true puts a line where none was found); a corrected line is final (no words split, no half-spaces made, no misreads fixed); an entry matching no line stops the run")] = None,
    verse: Annotated[bool, typer.Option(help="A book of verse set flush right, one half-line a line: each narrow line kept as a line, a stanza at each gap taller than a line or at a page's end, a short line set apart above a poem its title (a section); wider lines (a preface) stay prose")] = False,
    words: Annotated[Optional[Path], typer.Option(exists=True, dir_okay=False, help="A word list (COUNT<TAB>WORD or COUNT<TAB>WORD WORD a line): where ParisaOCR is unsure of a gap after a letter that never joins the next, the list decides between one word and two; none given, nothing changes (the engine ships none)")] = None,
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
    if words:  # before the OCR: a list that can't be read stops the run at once
        from rtlbook import gaps

        try:
            gaps.WordList.read(words)
        except (OSError, UnicodeDecodeError, ValueError) as e:
            console.print(f"[red]--words {e}[/]")
            raise typer.Exit(2)

    settings = conversion.Settings(
        pdf_path, output, work, title=title, author=author, lang=lang, pages=pages, dpi=dpi, psm=psm,
        binarize=binarize, crop=crop, jobs=jobs, cover=cover, no_cover=no_cover, drop_lines=drop_lines, digits=digits,
        embed_font=embed_font, min_line_conf=min_line_conf, chunk_pages=chunk_pages, check_script=check_script,
        reader=reader, scan_reader=scan_reader, finder=finder, split_joined=split_joined,
        half_spaces=half_spaces, back_page=back_page, corrections=corrections, words=words, verse=verse)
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
    if unsure := stats.get("half_spaces_unsure"):
        console.print(f"[yellow]{len(unsure)} half-space{'s' * (len(unsure) > 1)} before -tar/-tari/-tarin made, "
                      f"each perhaps the word tar (\"wet\"): listed in report.json (half_spaces_unsure); keep one "
                      f"apart with a correction of its line[/]")
    if skipped := stats.get("half_spaces_skipped"):
        console.print(f"[yellow]{len(skipped)} half-space{'s' * (len(skipped) > 1)} not made in corrected lines, "
                      f"which keep their spaces as given: listed in report.json (half_spaces_skipped)[/]")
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
def regress(
    save: Annotated[bool, typer.Option("--save", help="Make this run the books' baselines (after checking what changed)")] = False,
    save_pages: Annotated[bool, typer.Option("--save-pages", help="Save the public-domain books' pages, as read from their PDFs, into their folders in bench/regress/ (what CI converts from)")] = False,
    only: Annotated[Optional[list[str]], typer.Option("--book", help="Only this book (its name; can repeat)")] = None,
    jobs: Annotated[int, typer.Option("-j", "--jobs", help="Parallel pages (0: the CPUs it may use)")] = 4,
    fetch: Annotated[bool, typer.Option("--fetch", help="Download a book's PDF from its public address when it isn't here (checked by its SHA-256)")] = False,
    bench: Annotated[Optional[Path], typer.Option(help="The full regression: read each book from its PDF and write how right, fast and big to this file (ocr-bench.json); fails only if more letters or words are wrong than before")] = None,
    previous: Annotated[Optional[Path], typer.Option(help="With --bench: the releases' results to compare with, a folder of vX.Y.Z.json (bench/releases) or one ocr-bench.json (else each book's baseline score)")] = None,
    accept_slower: Annotated[Optional[str], typer.Option(help="With --bench: release although slower or bigger, and why (kept in ocr-bench.json)")] = None,
    speed_reported: Annotated[bool, typer.Option("--speed-reported", help="With --bench: a slowdown is reported, not failed, and not read again (CI, on every push)")] = False,
    readers: Annotated[Optional[str], typer.Option("--readers", help="Compare these scan readers (comma-separated, e.g. parisaocr,tesseract) on the books with a checked text and a scan address (or on --book): each in output/readers/<reader>/, its record in bench/readers/<reader>.json; no baseline or release record written")] = None,
    merge: Annotated[Optional[list[Path]], typer.Option("--merge", help="With --bench: no book read, these parts of the full regression (an ocr-bench.json each, CI's job a book) made one, written to --bench; can repeat")] = None,
    image_mb: Annotated[Optional[int], typer.Option(help="With --readers: the image's size, measured outside it")] = None,
    commit: Annotated[Optional[str], typer.Option(help="With --readers: the source's commit, recorded")] = None,
) -> None:
    """The engine against its own last output on a fixed set of books: what a change does to each, paragraph by
    paragraph (a folder each in bench/regress/, and input/regress-books.json for books not public domain). With --bench, the
    full regression before a release: the OCR too, from the PDFs, scored against the books' checked texts."""
    from rtlbook import regress as rg

    if merge:
        if not bench:
            console.print("[red]--merge: with --bench, the file to write[/]")
            raise typer.Exit(2)
        from rtlbook import __version__ as version

        now = rg.merge([json.loads(p.read_text("utf-8")) for p in merge], version, os.environ.get("GITHUB_SHA"))
        bench.parent.mkdir(parents=True, exist_ok=True)
        bench.write_text(json.dumps(now, ensure_ascii=False, indent=1) + "\n", "utf-8")
        for f in now["failures"]:
            console.print(f"[red]worse:[/] {f}")
        console.print(f"{'Passed' if now['passed'] else 'Failed'}: {len(merge)} parts, {len(now['books'])} books, "
                      f"against {now['compared_with']}: {bench}")
        raise typer.Exit(0 if now["passed"] else 1)
    if readers is not None:
        if save or save_pages or bench:
            console.print("[red]--readers: not with --save, --save-pages or --bench[/]")
            raise typer.Exit(2)
        code = rg.compare_readers([r for r in readers.split(",") if r], only, jobs, image_mb, commit, console.print)
        if code:
            raise typer.Exit(code)
        return
    code = rg.run(rg.Options(save, save_pages, only, jobs, fetch, bench, previous, accept_slower, speed_reported),
                  console.print)
    if code:
        raise typer.Exit(code)


@app.command()
def releases(
    records: Annotated[Path, typer.Option(file_okay=False, help="The releases' full-regression results, a folder of vX.Y.Z.json")] = Path("bench/releases"),
    readers: Annotated[Path, typer.Option(file_okay=False, help="The readers' records (regress --readers), a folder of <reader>.json")] = Path("bench/readers"),
    out: Annotated[Path, typer.Option(dir_okay=False, help="The page to write")] = DEFAULT_OUTPUT_DIR / "releases.html",
) -> None:
    """The releases' numbers as one page of graphs, a line per book: letters and words wrong, speed, memory, size;
    then the readers compared on the same books (regress --readers), a section a language."""
    from rtlbook import regress as rg, releases as page

    found = rg.release_results(records)
    out.parent.mkdir(parents=True, exist_ok=True)
    compared = rg.reader_records(readers)
    out.write_text(page.page(found, compared), encoding="utf-8")
    console.print(f"{len(found)} releases" + (f" and {len(compared)} readers" if compared else "") + f" in {out}")
