"""The releases' numbers as one page of graphs: how the engine changed from release to release, a line per book.

Read from the full regression's records (bench/releases/vX.Y.Z.json, DESIGN.md 4.10), which grew over time: an older
record has fewer books and fewer fields, and whatever one lacks is left out of its graph. The page is one file with
nothing fetched: the graphs are SVG drawn here, the script only shows a point's figures under the pointer.

Another figure to graph is one more entry in SERIES.

Then the readers on the same books (regress.compare_readers' records, bench/readers/): a section a language, a bar a
reader, and the Farsi charts as SVG files for GitHub's pages (reader_charts)."""
from __future__ import annotations

import html
import math
import re
from dataclasses import dataclass
from typing import Callable

esc = html.escape


@dataclass(frozen=True)
class Series:
    """One figure of a book's record, graphed over the versions."""
    title: str
    note: str
    value: Callable[[dict], float | None]  # from a book's record; None: not in this record
    unit: str
    digits: int = 0
    checked: bool = False  # scored against the book's checked text: its line breaks where that text changed
    by_cpu: bool = False  # depends on the processor: a shape for each, and only a book's runs on the same one joined
    more: Callable[[dict], str | None] = lambda b: None  # a line more under the pointer

    def show(self, v: float) -> str:
        return f"{v:,.{self.digits}f}{self.unit}"


def _score(key: str) -> Callable[[dict], float | None]:
    def get(b: dict) -> float | None:
        v = (b.get("score") or {}).get(key)
        return None if v is None else 100 * v
    return get


def _errors(key: str, of: str, what: str) -> Callable[[dict], str | None]:
    def get(b: dict) -> str | None:
        s = b.get("score") or {}
        return f"{s[key]:,} of {s[of]:,} {what}" if key in s and of in s else None
    return get


def _one_thread(b: dict) -> str | None:
    v = b.get("seconds_a_page_one_thread")
    return None if v is None else f"{v:g} s a page on one thread"


SERIES = [
    Series("Letters wrong", "Of the letters of the book's checked text; only books that have one. Fewer is better.",
           _score("cer"), "%", 2, checked=True, more=_errors("char_errors", "ref_chars", "letters")),
    Series("Words wrong", "Of the words of the book's checked text. Fewer is better.",
           _score("wer"), "%", 1, checked=True, more=_errors("word_errors", "ref_words", "words")),
    Series("Word gaps wrong", "Spaces and half-spaces, against the checked text's; watched, never failed: its gaps are "
           "less sure than its letters. Fewer is better.", lambda b: _gaps(b), "%", 1, checked=True,
           more=lambda b: f"{b['spacing_errors']:,} of {b['spacing_gaps']:,} gaps" if "spacing_gaps" in b else None),
    Series("Half-spaces for spaces", "Of the word gaps wrong, a half-space where the checked text has a space: a word "
           "joined that is two, as a half-space rule can; watched, never failed. Fewer is better.",
           lambda b: b.get("half_for_space"), "", checked=True,
           more=lambda b: f"and {b['space_for_half']:,} spaces for half-spaces" if "space_for_half" in b else None),
    Series("Seconds a page", "The whole conversion, by the pages read. Fewer is better.", lambda b: b.get("seconds_a_page"), " s", 2, by_cpu=True, more=_one_thread),
    Series("Peak memory", "The most memory the conversion held at once.", lambda b: b.get("peak_mb"), " MB", by_cpu=True),
    Series("Paragraphs", "How many paragraphs the book came out as.", lambda b: b.get("paragraphs"), ""),
]

COLOURS = 8  # the page's book colours (--s1 to --s8); a ninth book is drawn in grey, still named
SHAPES = ("circle", "square", "up", "diamond", "down", "plus", "cross", "bar")


def version_key(d: dict) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", str(d.get("version", ""))))


def cpu_of(d: dict) -> tuple | None:
    """What a run's speed and memory compare by, as the full regression does: the processor and how many of it."""
    return (d["cpu"], d.get("cpus")) if d.get("cpu") else None


def cpu_name(cpu: tuple | None) -> str:
    if not cpu:
        return "processor not recorded"
    name = re.sub(r"\(R\)|\(TM\)| CPU @.*| \d+-Core Processor| Processor", "", cpu[0]).strip()
    return f"{name}, {cpu[1]} CPUs" if cpu[1] else name


def text_changed(prev: dict | None, now: dict) -> bool:
    """Whether a book was scored against another checked text than in the record before, as the full regression
    tells it (regress.check): another file by its content when both records have its SHA-256, else another path. A
    record from before the path was kept says nothing either way."""
    if not prev or "reference" not in prev or not prev.get("score") or not now.get("score"):
        return False
    by = "reference_sha256" if prev.get("reference_sha256") and now.get("reference_sha256") else "reference"
    return prev.get(by) != now.get(by)


def _before(records: list[dict], i: int, book: str) -> dict | None:
    """The book's record in the newest release before records[i] that has it"""
    return next((r["books"][book] for r in reversed(records[:i]) if book in (r.get("books") or {})), None)


def _nice(top: float) -> tuple[float, float]:
    """An axis from 0 to at least `top`: (its end, the step between its lines)"""
    if top <= 0:
        return 1.0, 0.5
    raw = top / 4
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)
    return step * math.ceil(top / step - 1e-9), step


def _mark(shape: int, x: float, y: float, cls: str) -> str:
    """A point's mark, about 9 px across; past the eight shapes the same ones again, hollow"""
    kind, hollow = SHAPES[shape % len(SHAPES)], " hollow" if shape >= len(SHAPES) else ""
    r = 4.5
    c = f'class="mark {cls}{hollow}"'
    if kind == "circle":
        return f'<circle {c} cx="{x:.1f}" cy="{y:.1f}" r="{r}"/>'
    if kind == "square":
        return f'<rect {c} x="{x - 4:.1f}" y="{y - 4:.1f}" width="8" height="8"/>'
    if kind == "bar":
        return f'<rect {c} x="{x - 5.5:.1f}" y="{y - 2.5:.1f}" width="11" height="5"/>'
    pts = {"up": [(0, -5.5), (5.2, 4), (-5.2, 4)], "down": [(0, 5.5), (5.2, -4), (-5.2, -4)],
           "diamond": [(0, -6), (5.2, 0), (0, 6), (-5.2, 0)],
           "plus": [(-1.8, -5.5), (1.8, -5.5), (1.8, -1.8), (5.5, -1.8), (5.5, 1.8), (1.8, 1.8), (1.8, 5.5),
                    (-1.8, 5.5), (-1.8, 1.8), (-5.5, 1.8), (-5.5, -1.8), (-1.8, -1.8)]}
    if kind == "cross":
        a = math.sqrt(0.5)
        pts["cross"] = [(a * (px - py), a * (px + py)) for px, py in pts["plus"]]
    return f'<polygon {c} points="{" ".join(f"{x + px:.1f},{y + py:.1f}" for px, py in pts[kind])}"/>'


@dataclass
class Point:
    i: int  # the version's place along the bottom
    v: float
    shape: int
    tip: str


@dataclass
class Line:
    cls: str  # the book's colour
    points: list[Point]
    runs: list[list[Point]]  # the points joined to each other


def _panel(title: str, versions: list[str], lines: list[Line], top: float, s: Series,
           marks: list[tuple[int, str]] = ()) -> str:
    """One graph: the versions along the bottom, from 0 up; `marks` are (version's place, what to say) where a
    book's checked text changed, drawn before that version."""
    n = max(len(versions), 1)
    W, H, L, T, B = 580, 250, 46, 18, 30
    R = 14
    end, step = _nice(top)
    x = lambda i: L + (i + 0.5) * (W - L - R) / n
    y = lambda v: T + (1 - v / end) * (H - T - B)
    out = [f'<figure class="panel"><svg viewBox="0 0 {W} {H}" role="img" aria-label="{esc(title)} by version, a line for each book">']
    k = 0
    while k * step <= end + 1e-9:
        v = k * step
        out.append(f'<line class="{"axis" if k == 0 else "grid"}" x1="{L}" x2="{W - R}" y1="{y(v):.1f}" y2="{y(v):.1f}"/>'
                   f'<text class="tick" x="{L - 6}" y="{y(v):.1f}" dy="0.32em" text-anchor="end">{v:g}</text>')
        k += 1
    every = math.ceil(n / ((W - L - R) / 46))
    for i, v in enumerate(versions):
        if (n - 1 - i) % every == 0:  # the newest always named
            out.append(f'<text class="tick" x="{x(i):.1f}" y="{H - B + 16}" text-anchor="middle">{esc(v)}</text>')
    for i, tip in marks:
        mx = x(i - 0.5)
        out.append(f'<g class="pt" tabindex="0" data-tip="{esc(tip)}"><line class="changed" x1="{mx:.1f}" x2="{mx:.1f}" '
                   f'y1="{T}" y2="{H - B}"/><rect class="hit" x="{mx - 8:.1f}" y="{T - 12}" width="16" height="{H - B - T + 12}"/>'
                   f'<text class="changed-label" x="{mx:.1f}" y="{T - 5}" text-anchor="middle">≠</text></g>')
    for line in lines:
        for run in line.runs:
            if len(run) > 1:
                out.append(f'<polyline class="line {line.cls}" points="'
                           + " ".join(f"{x(p.i):.1f},{y(p.v):.1f}" for p in run) + '"/>')
    for line in lines:
        for p in line.points:
            out.append(f'<g class="pt" tabindex="0" data-tip="{esc(p.tip)}">{_mark(p.shape, x(p.i), y(p.v), line.cls)}'
                       f'<circle class="hit" cx="{x(p.i):.1f}" cy="{y(p.v):.1f}" r="12"/></g>')
    if not any(l.points for l in lines):
        out.append(f'<text class="tick" x="{(L + W - R) / 2}" y="{(T + H - B) / 2}" text-anchor="middle">no figures yet</text>')
    return "\n".join(out) + "</svg></figure>"


def _section(s: Series, records: list[dict], books: list[str], cpus: list[tuple | None]) -> str:
    versions = [str(r.get("version", "?")) for r in records]
    cls = lambda name: f"s{books.index(name) + 1}" if books.index(name) < COLOURS else "s0"
    lines: dict[str, Line] = {}
    marks: list[tuple[int, str]] = []
    top = 0.0
    for name in books:
        line = lines[name] = Line(cls(name), [], [])
        run: list[Point] = []
        by_cpu: dict[tuple | None, list[Point]] = {}
        for i, r in enumerate(records):
            b = (r.get("books") or {}).get(name)
            v = s.value(b) if b else None
            if s.checked and b and text_changed(prev := _before(records, i, name), b):
                old, new = (prev.get("score") or {}).get("ref_chars"), (b.get("score") or {}).get("ref_chars")
                marks.append((i, "\n".join(filter(None, [
                    f"{name}: its checked text changed in {versions[i]}", f"{prev.get('reference')} → {b.get('reference')}",
                    f"{old:,} → {new:,} letters in it" if old and new else None,
                    "figures on either side do not compare"]))))
                run = []
            if v is None:
                run = []  # a release without the figure: no line across the gap
                continue
            cpu = cpu_of(r)
            p = Point(i, v, cpus.index(cpu) if s.by_cpu else 0, "\n".join(filter(None, [
                f"{versions[i]} · {r.get('date', 'no date')}", name, s.title + ": " + s.show(v), s.more(b),
                cpu_name(cpu) if s.by_cpu else None])))
            line.points.append(p)
            top = max(top, v)
            if s.by_cpu:
                by_cpu.setdefault(cpu, []).append(p)
            else:
                if not run:
                    line.runs.append(run)
                run.append(p)
        if s.by_cpu:
            line.runs = [ps for cpu, ps in by_cpu.items() if cpu]
    note = s.note + (" ≠ marks where a book's checked text changed: figures on either side of the line do not "
                     "compare." if marks else "")
    title = s.title + (", " + s.unit.strip() if s.unit.strip() else "")
    shown = [n for n in books if lines[n].points]
    key = '<ul class="legend">' + "".join(
        f'<li><svg viewBox="0 0 22 14" width="22" height="14"><line class="line {lines[n].cls}" x1="1" x2="21" y1="7" y2="7"/>'
        f'<circle class="mark {lines[n].cls}" cx="11" cy="7" r="4.5"/></svg>{esc(n)}</li>' for n in shown) + "</ul>"
    return (f"<section><h2>{esc(title)}</h2><p>{esc(note)}</p>{key if shown else ''}"
            + _panel(title, versions, [lines[n] for n in books if lines[n].points], top, s, marks) + "</section>")


def _processors(records: list[dict], cpus: list[tuple | None]) -> str:
    """The shapes' key: each processor and the versions read on it"""
    versions = [str(r.get("version", "?")) for r in records]
    return ('<section class="wide"><h2>Speed and memory, by processor</h2><p>The runner\'s processor changes from run '
            "to run, and only runs on the same processor compare: in the two graphs below a mark's shape is the "
            "processor, its colour the book, and a line joins only a book's runs on the same processor.</p>"
            '<ul class="legend">' + "".join(
                f'<li><svg viewBox="0 0 14 14" width="14" height="14">{_mark(k, 7, 7, "ink")}</svg>{esc(cpu_name(cpu))}'
                f' <span class="dim">({esc(", ".join(v for v, r in zip(versions, records) if cpu_of(r) == cpu))})</span></li>'
                for k, cpu in enumerate(cpus)) + "</ul></section>")


def _cell(s: Series, was: dict | None, now: dict | None) -> str:
    a, b = (s.value(was) if was else None), (s.value(now) if now else None)
    if b is None:
        return '<td class="dim">—</td>'
    if a is None:
        return f"<td>{esc(s.show(b))}</td>"
    d = b - a
    change = "same" if abs(d) < 0.5 * 10 ** -s.digits else f"{'+' if d > 0 else '−'}{s.show(abs(d))}"
    return f'<td><span class="dim">{esc(s.show(a))} →</span> {esc(s.show(b))} <span class="dim">({esc(change)})</span></td>'


def _newest(records: list[dict], books: list[str]) -> str:
    """The newest release against the one before, book by book, and the release's own verdict"""
    now = records[-1]
    was = records[-2] if len(records) > 1 else None
    v = esc(str(now.get("version", "?")))
    out = [f"<section><h2>{v} against " + (esc(str(was.get("version", "?"))) if was else "nothing: the first record") + "</h2>"]
    same_cpu = bool(was) and cpu_of(was) == cpu_of(now)
    if was and not same_cpu:
        out.append(f'<p>Read on another processor ({esc(cpu_name(cpu_of(was)))}, then {esc(cpu_name(cpu_of(now)))}): '
                   "the seconds and the memory of the two do not compare.</p>")
    out.append('<div class="scroll"><table><thead><tr><th>Book</th>' + "".join(
        f"<th>{esc(s.title)}{'' if same_cpu or not s.by_cpu or not was else ' *'}</th>" for s in SERIES) + "</tr></thead><tbody>")
    for name in books:
        b, a = (now.get("books") or {}).get(name), ((was or {}).get("books") or {}).get(name)
        if not b and not a:
            continue
        changed = bool(b) and text_changed(a, b)
        out.append(f"<tr><th>{esc(name)}{'' if b else ' <span class=dim>(not in ' + v + ')</span>'}"
                   + (' <span class="changed-key" title="its checked text changed">≠</span>' if changed else "") + "</th>"
                   + "".join(_cell(s, None if s.checked and changed else a, b) for s in SERIES) + "</tr>")
    out.append("</tbody></table></div>")
    if was and not same_cpu:
        out.append('<p class="dim">* on different processors</p>')
    failures, notes = now.get("failures") or [], now.get("notes") or []
    slower = now.get("slower") or now.get("warnings") or []  # "warnings" in the first record
    passed = now.get("passed")
    out.append(f'<h3>The release\'s own verdict</h3><p><strong>{"Passed" if passed else "Not recorded" if passed is None else "Failed"}</strong>'
               f', compared with {esc(str(now.get("compared_with", "nothing recorded")))}; read on '
               f'{esc(cpu_name(cpu_of(now)))}, {esc(str(now.get("date", "no date")))}.</p><dl>')
    for label, items in (("Worse", failures), ("Slower", slower)):
        out.append(f"<dt>{label}</dt><dd>" + ("<ul>" + "".join(f"<li>{esc(str(t))}</li>" for t in items) + "</ul>"
                                               if items else '<span class="dim">nothing</span>') + "</dd>")
    if now.get("accepted_slower"):
        out.append(f"<dt>Slower, accepted</dt><dd>{esc(str(now['accepted_slower']))}</dd>")
    out.append("<dt>Notes</dt><dd>" + ("<ul>" + "".join(f"<li>{esc(str(t))}</li>" for t in notes) + "</ul>"
                                       if notes else '<span class="dim">none</span>') + "</dd></dl></section>")
    return "\n".join(out)



STAGES = [("prepare", "Preparing the page"), ("find", "Finding the lines"), ("read", "Reading them"),
          ("after_ocr", "After the OCR")]  # a stacked bar's parts, left to right (report.json's stage_seconds_per_page)


def _stages(b: dict | None) -> dict | None:
    st = (b or {}).get("stage_seconds_a_page")
    return st if st and any(st.get(k) for k, _ in STAGES) else None


def _stacked(rows: list[tuple[str, dict, str]], strong: set[int] = frozenset()) -> str:
    """Stacked bars, a row each (label, its stage seconds a page, a line more under the pointer): the stages in
    STAGES' order, each part named under the pointer and in the key, the total written at the bar's end"""
    W, row, L, R, T = 1160, 26, 250, 90, 6
    top = max(sum(st.get(k) or 0 for k, _ in STAGES) for _, st, _ in rows) or 1
    H = T + row * len(rows) + 4
    out = ['<figure class="panel"><svg viewBox="0 0 %d %d" role="img" aria-label="Seconds a page by stage">' % (W, H)]
    for i, (label, st, more) in enumerate(rows):
        y, x = T + row * i, float(L)
        out.append(f'<text class="tick{" strong" if i in strong else ""}" x="{L - 8}" y="{y + row / 2:.1f}" dy="0.32em" '
                   f'text-anchor="end">{esc(label)}</text>')
        for k, (key, name) in enumerate(STAGES):
            v = st.get(key)
            if not v:
                continue
            w = (W - L - R) * v / top
            tip = "\n".join(filter(None, [label, f"{name}: {v:g} s a page", more]))
            out.append(f'<g class="pt" tabindex="0" data-tip="{esc(tip)}"><rect class="bar s{k + 1}" x="{x:.1f}" '
                       f'y="{y + 5}" width="{w:.1f}" height="{row - 10}"/></g>')
            x += w
        total = sum(st.get(k) or 0 for k, _ in STAGES)
        out.append(f'<text class="tick" x="{x + 6:.1f}" y="{y + row / 2:.1f}" dy="0.32em">{total:.2f} s</text>')
    out.append(f'<line class="axis" x1="{L}" x2="{L}" y1="{T}" y2="{H - 4}"/>')
    return "\n".join(out) + "</svg></figure>"


STAGES_NOTE = ("Seconds a page in each step, to place a slowdown. The first three are the page workers' time summed "
               "over the pages read in that run and divided by them (with several workers, more than the wall "
               "clock's); after the OCR is the wall clock, divided by every page. Bars compare only on the same "
               "processor, named on each.")


def _stage_key() -> str:
    return '<ul class="legend">' + "".join(
        f'<li><svg viewBox="0 0 14 14" width="14" height="14"><rect class="bar s{k + 1}" x="1" y="1" width="12" '
        f'height="12"/></svg>{k + 1}. {esc(name)}</li>' for k, (_, name) in enumerate(STAGES)) + "</ul>"


def _where_time_goes(records: list[dict], books: list[str]) -> str:
    """A stacked bar per release and book (newest first), from the records that have the stages (since 0.22.0)"""
    parts = []
    for name in books:
        rows = [(f"{r.get('version', '?')} · {cpu_name(cpu_of(r))}", st, f"{name}, read {r.get('date', 'no date')}")
                for r in reversed(records) if (st := _stages((r.get("books") or {}).get(name)))]
        if rows:
            parts.append(f"<h3>{esc(name)}</h3>" + _stacked(rows))
    if not parts:
        return ""
    return ("<section><h2>Where the time goes</h2><p>" + esc(STAGES_NOTE) + "</p>" + _stage_key() + "".join(parts)
            + "</section>")


def _all(records: list[dict]) -> str:
    """Every figure of every record, the graphs' numbers as a table"""
    extra = [("Pages below 80", lambda b: b.get("low_confidence_pages")), ("Pages", lambda b: b.get("page_count")),
             ("Lines", lambda b: b.get("lines")), ("Words", lambda b: b.get("words")),
             *((f"{name}, s a page", (lambda k: lambda b: (_stages(b) or {}).get(k))(key)) for key, name in STAGES),
             ("Read by", lambda b: b.get("read_by"))]
    rows = []
    for r in reversed(records):
        for name, b in (r.get("books") or {}).items():
            cells = [(s.show(v) if (v := s.value(b)) is not None else "—") for s in SERIES]
            cells += ["—" if (v := get(b)) is None else str(v) for _, get in extra]
            rows.append(f"<tr><th>{esc(str(r.get('version', '?')))}</th><td>{esc(str(r.get('date', '—')))}</td><td>{esc(name)}</td>"
                        + "".join(f"<td>{esc(c)}</td>" for c in cells) + f"<td>{esc(cpu_name(cpu_of(r)))}</td></tr>")
    head = ["Version", "Date", "Book"] + [s.title for s in SERIES] + [t for t, _ in extra] + ["Processor"]
    return ('<section><details><summary>Every figure, as a table</summary><div class="scroll"><table><thead><tr>'
            + "".join(f"<th>{esc(h)}</th>" for h in head) + "</tr></thead><tbody>" + "\n".join(rows)
            + "</tbody></table></div></details></section>")


STYLE = """
:root { color-scheme: light; --surface: #ffffff; --ink: #191919; --dim: #666666; --grid: #e6e6e6; --axis: #b3b3b3;
  --s1: #257de0; --s2: #f47230; --s3: #00b894; --s4: #f2a600; --s5: #ee7fac; --s6: #008a17; --s7: #6a4ce2;
  --s8: #ec4647; --s0: #8a8a8a; }
@media (prefers-color-scheme: dark) { :root { color-scheme: dark; --surface: #191919; --ink: #efefef; --dim: #9c9c9c;
  --grid: #2e2e2e; --axis: #5c5c5c; --s1: #338ced; --s2: #e76624; --s3: #00a888; --s4: #d28e05; --s5: #e24d8b;
  --s6: #0aac23; --s7: #9887ef; --s8: #eb6263; --s0: #8a8a8a; } }
body { margin: 0; background: var(--surface); color: var(--ink); font: 15px/1.5 -apple-system, "Segoe UI", Helvetica, Arial, sans-serif; }
main { max-width: 1240px; margin: 0 auto; padding: 24px 20px 64px; }
h1 { font-size: 24px; margin: 0 0 4px; } h2 { font-size: 18px; margin: 0 0 2px; } h3 { font-size: 15px; margin: 20px 0 4px; }
section { margin-top: 40px; } p { margin: 4px 0 10px; max-width: 78ch; } .dim { color: var(--dim); }
.panels { display: grid; grid-template-columns: repeat(auto-fit, minmax(440px, 1fr)); gap: 0 32px; }
.panels section { min-width: 0; display: flex; flex-direction: column; } .panels .wide { grid-column: 1 / -1; }
.panel { margin: 0; padding-top: 12px; margin-top: auto; } svg { display: block; width: 100%; height: auto; overflow: visible; }
.grid { stroke: var(--grid); stroke-width: 1; } .axis { stroke: var(--axis); stroke-width: 1; }
.tick { fill: var(--dim); font-size: 11px; font-variant-numeric: tabular-nums; }
.line { fill: none; stroke-width: 2; stroke-linejoin: round; stroke-linecap: round; }
.mark { stroke: var(--surface); stroke-width: 1.5; paint-order: stroke; }
.s0 { --c: var(--s0); } .s1 { --c: var(--s1); } .s2 { --c: var(--s2); } .s3 { --c: var(--s3); } .s4 { --c: var(--s4); }
.s5 { --c: var(--s5); } .s6 { --c: var(--s6); } .s7 { --c: var(--s7); } .s8 { --c: var(--s8); } .ink { --c: var(--ink); }
.line { stroke: var(--c); } .mark { fill: var(--c); } .bar { fill: var(--c); }
.s0.bar { fill: var(--axis); } .strong { fill: var(--ink); font-weight: 600; } h1.part { margin-top: 56px; }
.mark.hollow { fill: var(--surface); stroke: var(--c); paint-order: normal; }
.hit { fill: transparent; stroke: none; } .pt { outline: none; cursor: default; }
.pt:hover .mark, .pt:focus-visible .mark { stroke: var(--ink); }
.changed { stroke: var(--dim); stroke-width: 1.5; stroke-dasharray: 4 4; }
.changed-label { fill: var(--ink); font-size: 13px; font-weight: 700; } .changed-key { font-weight: 700; }
.pt:hover .changed, .pt:focus-visible .changed { stroke: var(--ink); }
.legend { list-style: none; padding: 0; margin: 6px 0 12px; display: flex; flex-wrap: wrap; gap: 4px 22px; font-size: 13px; }
.legend svg { display: inline-block; width: auto; vertical-align: -2px; margin-right: 6px; }
.scroll { overflow-x: auto; } table { border-collapse: collapse; font-size: 13px; font-variant-numeric: tabular-nums; }
th, td { text-align: left; padding: 5px 14px 5px 0; border-bottom: 1px solid var(--grid); white-space: nowrap; vertical-align: top; }
thead th { color: var(--dim); font-weight: 500; } tbody th { font-weight: 600; }
dl { display: grid; grid-template-columns: max-content 1fr; gap: 4px 16px; margin: 8px 0; } dt { color: var(--dim); } dd { margin: 0; }
dd ul { margin: 0; padding-left: 18px; } summary { cursor: pointer; font-weight: 600; margin-bottom: 8px; }
#tip { position: fixed; z-index: 2; pointer-events: none; background: var(--ink); color: var(--surface); padding: 7px 10px;
  border-radius: 6px; font-size: 12px; line-height: 1.45; max-width: 340px; overflow-wrap: anywhere; }
#tip div:first-child { font-weight: 600; }
"""

SCRIPT = """
const tip = document.getElementById('tip');
function show(el) {
  tip.replaceChildren(...el.dataset.tip.split('\\n').map(t => Object.assign(document.createElement('div'), {textContent: t})));
  tip.hidden = false;
  const r = el.getBoundingClientRect(), w = tip.offsetWidth, h = tip.offsetHeight;
  const x = Math.min(Math.max(8, r.left + r.width / 2 - w / 2), innerWidth - w - 8);
  const mark = el.querySelector('.mark'), m = mark ? mark.getBoundingClientRect() : r;
  tip.style.left = x + 'px';
  tip.style.top = (m.top - h - 8 < 8 ? m.bottom + 8 : m.top - h - 8) + 'px';
}
for (const el of document.querySelectorAll('[data-tip]')) {
  el.addEventListener('pointerenter', () => show(el));
  el.addEventListener('focus', () => show(el));
  el.addEventListener('pointerleave', () => tip.hidden = true);
  el.addEventListener('blur', () => tip.hidden = true);
}
"""


def page(records: list[dict], readers: list[dict] = ()) -> str:
    """The page for these records (each a release's vX.Y.Z.json, in any order), then the readers' (each a
    bench/readers/<reader>.json), when there are any"""
    records = sorted((r for r in records if isinstance(r, dict)), key=version_key)
    books = list(dict.fromkeys(name for r in records for name in (r.get("books") or {})))
    cpus = list(dict.fromkeys(cpu_of(r) for r in records))
    out = ['<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8">'
           '<meta name="viewport" content="width=device-width, initial-scale=1">'
           f"<title>RTLBook, release by release</title><style>{STYLE}</style></head><body><main>"
           "<h1>RTLBook, release by release</h1>"]
    if not records:
        return ("\n".join(out) + "<p>No release records found.</p>" + readers_part(list(readers))
                + f'</main><div id="tip" hidden></div><script>{SCRIPT}</script></body></html>\n')
    first, last = records[0], records[-1]
    out.append(f'<p class="dim">The full regression\'s figures for each release, {esc(str(first.get("version", "?")))} '
               f'({esc(str(first.get("date", "no date")))}) to {esc(str(last.get("version", "?")))} '
               f'({esc(str(last.get("date", "no date")))}): {len(records)} releases, {len(books)} books, a line for each '
               "book. There are no totals: the list of books grew, so a total would not compare from one release to "
               "the next. Point at a mark for its figures.</p>")
    out.append('<div class="panels">')
    for k, s in enumerate(SERIES):
        if s.by_cpu and not any(t.by_cpu for t in SERIES[:k]):
            out.append(_processors(records, cpus))
        out.append(_section(s, records, books, cpus))
    out.append("</div>")
    out += [_where_time_goes(records, books), _newest(records, books), _all(records), readers_part(list(readers))]
    out.append(f'</main><div id="tip" hidden></div><script>{SCRIPT}</script></body></html>\n')
    return "\n".join(out)


# Readers on the same books (regress.compare_readers' records, bench/readers/<reader>.json), a section a language

DEFAULT_READER = "parisaocr"  # convert's own scan reader (--scan-reader), marked in the bars
LANGUAGES = {"fa": "Farsi", "ar": "Arabic"}  # a section's name; another code is shown as it is
_gaps = lambda b: None if b.get("spacing_wrong") is None else 100 * b["spacing_wrong"]
BARS = [
    Series("Letters wrong", "", _score("cer"), "%", 2, checked=True, more=_errors("char_errors", "ref_chars", "letters")),
    Series("Words wrong", "", _score("wer"), "%", 1, checked=True, more=_errors("word_errors", "ref_words", "words")),
    Series("Word gaps wrong", "", _gaps, "%", 1, checked=True,
           more=lambda b: f"{b['spacing_errors']:,} of {b['spacing_gaps']:,} gaps" if "spacing_gaps" in b else None),
    Series("Seconds a page", "", lambda b: b.get("seconds_a_page"), " s", 2, by_cpu=True),
    Series("Peak memory", "", lambda b: b.get("peak_mb"), " MB", by_cpu=True),
]


def reader_label(rec: dict) -> str:
    """A reader's name in the bars: its model as `convert` names it, and whether it is the default"""
    name = rec.get("model") or rec.get("reader", "?")
    return name + (" (default)" if rec.get("reader") == DEFAULT_READER else "")


def by_language(records: list[dict]) -> dict[str, list[dict]]:
    """The readers' records by the language they read, Farsi first, then the others by code, each list sorted by the
    reader's name; only languages with at least one book read"""
    out: dict[str, list[dict]] = {}
    for r in sorted((r for r in records if isinstance(r, dict) and r.get("books")), key=lambda r: str(r.get("reader"))):
        out.setdefault(r.get("language") or "fa", []).append(r)
    return dict(sorted(out.items(), key=lambda kv: (kv[0] != "fa", kv[0])))


def _ranked(recs: list[dict], book: str) -> list[dict]:
    """The readers that read `book`, fewest letters wrong first (unscored last), so a reader keeps its row in every
    panel"""
    key = lambda r: (lambda v: (v is None, v or 0, str(r.get("reader"))))(_score("cer")(r["books"][book]))
    return sorted((r for r in recs if book in r["books"]), key=key)


def _bars(s: Series, recs: list[dict], book: str) -> str:
    """One panel: a bar a reader, its figure written at the bar's end; the default reader in colour, the others grey, and named so"""
    W, row, L, R, T = 580, 26, 250, 70, 6
    values = [s.value(r["books"][book]) for r in recs]
    top = max([v for v in values if v is not None] + [0]) or 1
    H = T + row * len(recs) + 4
    out = [f'<figure class="panel"><svg viewBox="0 0 {W} {H}" role="img" aria-label="{esc(s.title)}, a bar for each reader">']
    for k, (r, v) in enumerate(zip(recs, values)):
        y = T + row * k
        default = r.get("reader") == DEFAULT_READER
        tip = "\n".join(filter(None, [reader_label(r), f"{s.title}: " + (s.show(v) if v is not None else "not measured"),
                                      s.more(r["books"][book]), cpu_name(cpu_of(r)) if s.by_cpu else None]))
        out.append(f'<g class="pt" tabindex="0" data-tip="{esc(tip)}">'
                   f'<text class="tick{" strong" if default else ""}" x="{L - 8}" y="{y + row / 2:.1f}" dy="0.32em" '
                   f'text-anchor="end">{esc(reader_label(r))}</text>')
        if v is not None:
            w = (W - L - R) * v / top
            out.append(f'<rect class="bar {"s1" if default else "s0"}" x="{L}" y="{y + 5}" width="{w:.1f}" '
                       f'height="{row - 10}" rx="2"/><text class="tick" x="{L + w + 6:.1f}" y="{y + row / 2:.1f}" '
                       f'dy="0.32em">{esc(s.show(v))}</text>')
        else:
            out.append(f'<text class="tick" x="{L + 6}" y="{y + row / 2:.1f}" dy="0.32em">—</text>')
        out.append(f'<rect class="hit" x="0" y="{y}" width="{W}" height="{row}"/></g>')
    out.append(f'<line class="axis" x1="{L}" x2="{L}" y1="{T}" y2="{H - 4}"/>')
    return "\n".join(out) + "</svg></figure>"


def _book_line(recs: list[dict], book: str) -> str:
    """Which book and checked text the figures are from"""
    b = next(r["books"][book] for r in recs if book in r["books"])
    s = next(((r["books"][book].get("score") or {}) for r in recs if (r["books"][book].get("score"))), {})
    texts = {r["books"][book].get("reference_sha256") for r in recs if r["books"][book].get("score")}
    pages = f"pages {b['pages']}" if b.get("pages") else "every page"
    what = (f"against its checked text, <code>{esc(str(b.get('reference')))}</code>"
            + (f" ({s['ref_chars']:,} letters, {s['ref_words']:,} words)" if s.get("ref_chars") else "")
            if b.get("reference") else "with no checked text: speed and memory only")
    out = f"<p><strong>{esc(book)}</strong>, {esc(pages)} of <code>{esc(str(b.get('pdf')))}</code>, {what}.</p>"
    if len(texts) > 1:
        out += ("<p><strong>Not the same checked text for every reader</strong> (another file by its SHA-256): "
                "their errors do not compare. Run them again.</p>")
    return out


def readers_part(records: list[dict]) -> str:
    """'Readers on the same books': a section a language that has records, empty when none has"""
    langs = by_language(records)
    if not langs:
        return ""
    out = ['<h1 class="part">Readers on the same books</h1><p class="dim">Each scan reader converts the same books '
           "from their scans (<code>make compare-readers</code>), scored against the same checked texts; its "
           "latest run (<code>bench/readers/</code>). Fewer is better in every panel. The default reader, the one "
           "<code>convert</code> uses, is drawn in colour, the others grey, and named &ldquo;(default)&rdquo;. Point at a bar for its figures.</p>"]
    for code, recs in langs.items():
        out.append(f'<section><h2>{esc(LANGUAGES.get(code, code))}</h2>')
        note = next((r.get("note") for r in recs if r.get("note")), None)
        if note:
            out.append(f"<p>{esc(note)}</p>")
        cpus = {cpu_of(r) for r in recs}
        dates = sorted({str(r.get("date")) for r in recs})
        out.append(f'<p class="dim">Read {esc(dates[0])}' + (f" to {esc(dates[-1])}" if len(dates) > 1 else "") + " on "
                   + esc("; ".join(sorted(cpu_name(c) for c in cpus))) + "."
                   + (" <strong>Not one processor:</strong> seconds and memory do not compare between readers read on "
                      "different ones." if len(cpus) > 1 else "") + "</p>")
        for book in dict.fromkeys(name for r in recs for name in r["books"]):
            ranked = _ranked(recs, book)
            out.append(_book_line(ranked, book) + '<div class="panels">')
            for s in BARS:
                if any(s.value(r["books"][book]) is not None for r in ranked):
                    out.append(f"<section><h3>{esc(s.title + (', ' + s.unit.strip() if s.unit.strip() else ''))}</h3>"
                               + _bars(s, ranked, book) + "</section>")
            out.append("</div>")
            staged = [(reader_label(r), st, cpu_name(cpu_of(r))) for r in ranked if (st := _stages(r["books"][book]))]
            if staged:
                out.append("<h3>Where the time goes</h3><p>" + esc(STAGES_NOTE) + "</p>" + _stage_key()
                           + _stacked(staged, {i for i, (label, _, _) in enumerate(staged) if label.endswith("(default)")}))
        out.append("</section>")
    return "\n".join(out)


DEFAULT_BAR, OTHER_BAR = "#2f6fb0", "#8c959f"  # the default reader's bar and the others': legible on light and dark


def chart(title: str, rows: list[tuple[str, float, bool]], show: Callable[[float], str], caption: list[str]) -> str:
    """A static horizontal bar chart as SVG, for GitHub's pages (no script, no page around it): a bar a row (label,
    value, whether it is the default reader's: drawn in colour, the others grey, its label in bold), the value at the
    bar's end, the caption's lines under it. Its text follows the viewer's light or dark scheme."""
    width, left, row, top = 680, 250, 28, 32
    span = (width - left - 80) / (max([v for _, v, _ in rows] + [0]) or 1)
    bottom = top + row * len(rows)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{bottom + 10 + 18 * len(caption)}" '
           'font-family="-apple-system, Segoe UI, Helvetica, Arial, sans-serif" font-size="13">',
           "<style>text { fill: #1f2328 } .label, .caption { fill: #59636e } @media (prefers-color-scheme: dark) "
           "{ text { fill: #e6edf3 } .label, .caption { fill: #9198a1 } }</style>",
           f'<text x="0" y="18" font-size="14" font-weight="600">{esc(title)}</text>']
    for k, (label, v, default) in enumerate(rows):
        y, w = top + row * k, round(v * span, 1)
        weight = ' font-weight="600"' if default else ""
        out += [f'<text class="label" x="{left - 10}" y="{y + row / 2}" dy="0.35em" text-anchor="end"{weight}>'
                f"{esc(label)}</text>",
                f'<rect x="{left}" y="{y + 5}" width="{w}" height="{row - 10}" rx="2" '
                f'fill="{DEFAULT_BAR if default else OTHER_BAR}"/>',
                f'<text x="{left + w + 6}" y="{y + row / 2}" dy="0.35em"{weight}>{esc(show(v))}</text>']
    out.append(f'<line x1="{left}" x2="{left}" y1="{top}" y2="{bottom}" stroke="#8c959f"/>')
    out += [f'<text class="caption" x="0" y="{bottom + 22 + 18 * k}" font-size="12">{esc(line)}</text>'
            for k, line in enumerate(caption)]
    return "\n".join(out + ["</svg>"]) + "\n"


CHARTS = [(0, "letters-wrong", lambda v: f"{v:.2f}%"), (1, "words-wrong", lambda v: f"{v:.1f}%"),
          (2, "word-gaps-wrong", lambda v: f"{v:.1f}%"), (3, "seconds-a-page", lambda v: f"{v:.2f} s")]  # BARS' index


def reader_charts(records: list[dict]) -> dict[str, str]:
    """The Farsi readers' figures as static SVG, for GitHub's pages: charts/fa-<figure>.svg for letters, words and
    word gaps wrong and seconds a page, a bar per reader (and book, when there are several), in the same order in
    each (fewest letters wrong first), each captioned with its book and checked text, and speeds with their machine.
    Only from records there are: none without them."""
    out = {}
    recs = by_language(records).get("fa")
    if not recs:
        return out
    books = list(dict.fromkeys(name for r in recs for name in r["books"]))
    about = []
    for name in books:
        b = next(r["books"][name] for r in recs if name in r["books"])
        pages = f", pages {b['pages'].replace('-', '–')}" if b.get("pages") else ""
        about.append(f"{name}{pages}, against {b['reference']}" if b.get("reference") else f"{name}{pages}")
    machines = sorted({f"{cpu_name(cpu_of(r))}, {r.get('jobs')} pages at a time" for r in recs})
    for i, file, show in CHARTS:
        s = BARS[i]
        rows = [(reader_label(r) + ("" if len(books) == 1 else f", {book}"), v, r.get("reader") == DEFAULT_READER)
                for book in books for r in _ranked(recs, book) if (v := s.value(r["books"][book])) is not None]
        if not rows:
            continue
        caption = [f"{LANGUAGES['fa']}: " + "; ".join(about) + ". Fewer is better."]
        if s.by_cpu:
            caption.append(f"One machine ({'; '.join(machines)}), {max(str(r.get('date')) for r in recs)}: "
                           "compare the readers with each other, not with other machines.")
        out[f"charts/fa-{file}.svg"] = chart(f"{s.title}, {LANGUAGES['fa']}", rows, show, caption)
    return out
