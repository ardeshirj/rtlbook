"""Draws docs/diagrams/pipeline.svg (DESIGN.md §3), in FarsiEPUB's diagram style: white or
tinted boxes with a coloured edge, left to right. Only a viewBox, so it fits the window. Edit this, never the SVG,
then `make diagrams`. No Persian in them (a mixed run is reordered by bidi) and no book's text (a public repo)."""
import sys
from html import escape
from pathlib import Path

FONT = 'system-ui, -apple-system, &quot;Segoe UI&quot;, Roboto, Arial, sans-serif'
INK, MUTED = "#1f1d1a", "#6b665e"
KIND = {  # fill, edge
    "engine": ("#f1efea", "#8f887d"),
    "slot": ("#f1efea", "#8f887d"),  # dashed
    "person": ("#fdf3dc", "#a5741a"),
    "file": ("#e3f2f0", "#0b7a75"),
    "input": ("#ffffff", "#8f887d"),
}
W, H, GAP = 150, 84, 40


def text(x, y, s, size=11.5, weight=400, fill=MUTED, anchor="middle", spacing=None):
    ls = f' letter-spacing="{spacing}"' if spacing else ""
    return (f'  <text x="{x}" y="{y}" text-anchor="{anchor}" font-family="{FONT}" font-size="{size}" '
            f'font-weight="{weight}" fill="{fill}"{ls}>{escape(s)}</text>')


def box(x, y, kind, title, lines, w=W, h=H):
    fill, edge = KIND[kind]
    dash = ' stroke-dasharray="6 4"' if kind == "slot" else ""
    out = [f'  <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="{edge}" stroke-width="1.6"{dash}/>']
    top = y + h / 2 - (len(lines) * 16) / 2 + 4
    out.append(text(x + w / 2, top, title, 14, 600, INK))
    out += [text(x + w / 2, top + 19 + 16 * i, s) for i, s in enumerate(lines)]
    return out


def arrow(d, colour="#1f1d1a", dashed=False, marker="a"):
    dash = ' stroke-dasharray="6 4"' if dashed else ""
    return [f'  <path d="{d}" fill="none" stroke="{colour}" stroke-width="1.5"{dash} marker-end="url(#{marker})"/>']


def svg(w, h, label, comment, body):
    defs = "".join(
        f'    <marker id="{i}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
        f'orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 z" fill="{c}"/></marker>\n'
        for i, c in (("a", INK), ("g", "#8f887d"), ("o", "#a5741a"), ("t", "#0b7a75")))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img"\n     aria-label="{escape(label)}">\n'
            f'  <!-- {comment} -->\n  <defs>\n{defs}  </defs>\n  <rect x="0" y="0" width="{w}" height="{h}" fill="#ffffff"/>\n'
            + "\n".join(body) + "\n</svg>\n")


def col(i):
    return 40 + i * (W + GAP)


def row(xs, y):  # arrows between neighbouring boxes of a row
    return [l for a, b in zip(xs, xs[1:]) for l in arrow(f"M{a + W} {y + H / 2} H{b - 2}")]


def legend(y):
    """The key under the diagram: what each colour, edge and arrow means, two rows."""
    b = [f'  <line x1="24" x2="1156" y1="{y}" y2="{y}" stroke="#e3ddd0"/>']
    swatch = lambda x, yy, kind, label: [
        f'  <rect x="{x}" y="{yy - 11}" width="26" height="16" rx="4" fill="{KIND[kind][0]}" stroke="{KIND[kind][1]}" '
        f'stroke-width="1.4"{" stroke-dasharray=\"4 3\"" if kind == "slot" else ""}/>', text(x + 36, yy + 1, label, 12, anchor="start")]
    line = lambda x, yy, colour, dashed, marker, label: arrow(f"M{x} {yy - 3} H{x + 30}", colour, dashed, marker) + [
        text(x + 42, yy + 1, label, 12, anchor="start")]
    r1, r2 = y + 28, y + 54
    b += swatch(24, r1, "engine", "the engine's step")
    b += swatch(224, r1, "slot", "a slot: the part can be swapped")
    b += swatch(494, r1, "person", "a person's (optional)")
    b += swatch(704, r1, "file", "a file in the work folder")
    b += swatch(944, r1, "input", "the input")
    b += line(24, r2, INK, False, "a", "the next step")
    b += line(224, r2, "#a5741a", True, "o", "corrected lines' way")
    b += line(494, r2, "#0b7a75", True, "t", "writes a file")
    return b


def pipeline():
    b = [text(24, 34, "How RTLBook makes a book", 20, 600, INK, "start"),
         text(24, 56, "What convert does, in its order: each page read once and cached, then the book made from "
                      "the cached reading.", 13, anchor="start")]
    y1, y2, y3 = 110, 300, 450
    b.append(text(40, y1 - 14, "EACH PAGE · IN PARALLEL · CACHED", 11.5, 600, MUTED, "start", 1))
    steps = [("input", "PDF", ["a scan, or exported", "from a word processor"]),
             ("engine", "Inspect", ["scan or exported,", "the script checked"]),
             ("engine", "Render", ["300 DPI, a scan", "cleaned up"]),
             ("slot", "Find lines", ["the finder slot:", "each line's box"]),
             ("slot", "Read lines", ["the reader slot:", "ParisaOCR, Tesseract"]),
             ("file", "pages/", ["each line: box, text,", "confidence (cache)"])]
    for i, s in enumerate(steps):
        b += box(col(i), y1, *s)
    b += row([col(i) for i in range(6)], y1)
    b.append(text(40, y2 - 48, "THE BOOK", 11.5, 600, MUTED, "start", 1))
    steps = [("person", "Corrections", ["optional: a person's", "lines, by their boxes"]),
             ("engine", "Layout", ["reading order,", "footnotes set apart"]),
             ("engine", "Words", ["joined words split,", "half-spaces made"]),
             ("engine", "Paragraphs", ["headings, verse,", "end lines, notes,", "punctuation, digits"]),
             ("engine", "EPUB 3", ["TOC, page list,", "checked by epubcheck"])]
    for i, s in enumerate(steps):
        b += box(col(i), y2, *s)
    b += row([col(i) for i in range(5)], y2)
    mid = y1 + H + 24
    b += arrow(f"M{col(5) + W / 2} {y1 + H} V{mid} H{col(0) + W - 30} V{y2 - 2}")
    over = y2 - 22  # corrected lines: final, past the word steps
    b += arrow(f"M{col(1) + W / 2} {y2} V{over} H{col(3) + W / 2} V{y2 - 2}", "#a5741a", True, "o")
    b.append(text(col(2) + W / 2, over - 8, "corrected lines: final, no split or half-spaces", 12, 600, "#a5741a"))
    outs = [(2, "lines.json", ["each line, step", "by step, to its text"]),
            (3, "paragraphs.txt", ["the text, for", "eval and regress"]),
            (4, "book.epub", ["the book"]),
            (5, "report.json", ["counts, warnings,", "what to check"])]
    for c, name, lines in outs:
        b += box(col(c), y3, "file", name, lines)
    gx = lambda c: col(c) + W / 2
    b += arrow(f"M{gx(3) - 20} {y2 + H} V{y2 + H + 22} H{gx(2)} V{y3 - 2}", "#0b7a75", True, "t")
    b += arrow(f"M{gx(3)} {y2 + H} V{y3 - 2}", "#0b7a75", True, "t")
    b += arrow(f"M{gx(4)} {y2 + H} V{y3 - 2}", "#0b7a75", True, "t")
    b += arrow(f"M{gx(4) + 20} {y2 + H} V{y2 + H + 22} H{gx(5)} V{y3 - 2}", "#0b7a75", True, "t")
    b += legend(y3 + H + 40)
    b.append(text(24, y3 + H + 130, "A corrections file is applied to the cached reading, so a run with another one needs "
                                     "no OCR. Each stage in a few lines: DESIGN.md §4.", 13, anchor="start"))
    return svg(1180, y3 + H + 150, "How RTLBook makes a book: each page is inspected, rendered, its lines found and read, "
               "and cached; then a person's corrections, layout, words, paragraphs and the EPUB, with lines.json, "
               "paragraphs.txt and report.json in the work folder; corrected lines skip the word steps.", "How RTLBook makes a book (DESIGN.md §3). Drawn "
               "by diagrams.py (make diagrams), FarsiEPUB's style; only a viewBox, so it fits the window.", b)


out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent
(out / "pipeline.svg").write_text(pipeline())
