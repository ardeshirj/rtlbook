"""Minimal EPUB 3 writer with correct RTL settings (hand-rolled to avoid AGPL dependencies)."""

from __future__ import annotations

import uuid
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from html import escape
from pathlib import Path

from rtlbook.chars import TO_PERSIAN_DIGITS
from rtlbook.model import Paragraph, Section
from rtlbook.notes import NOTEREF, BookNote, is_ref


@dataclass
class BookMeta:
    title: str
    author: str
    lang: str = "fa"
    identifier: str = ""  # stable id, e.g. derived from the source PDF hash
    cover: tuple[bytes, str] | None = None  # (bytes, media type)
    fonts: tuple[Path, ...] = ()
    engine: dict[str, str] | None = None  # how the book was made (report.json's "engine"), kept in the package


ENGINE_VOCAB = "https://github.com/ardeshirj/rtlbook#"  # the rtlbook: prefix of the engine's metadata; a name, not
# a link: it keeps the owner the repository had when books first carried it (moved to farsiepub 2026-12-20), so every book
# reads the same.

CSS = """\
@namespace epub "http://www.idpf.org/2007/ops";
{font_faces}
body {{
  font-family: {font_family}serif;
  line-height: 1.9;
  text-align: justify;
  margin: 0 0.5em;
}}
p {{ margin: 0 0 0.5em 0; text-indent: 0; }}
p.verse {{ text-align: start; margin-inline-start: 2em; hyphens: none; }}
p.end {{ text-align: end; hyphens: none; }}  /* a line set against the end side: a poem's place and date, a signature */
/* couplets: one to a line, two columns as wide as the poem's longest half-line, each half filling its column as
   printed; on a narrow screen stacked, the halves together and a gap between couplets */
div.poem {{ display: grid; grid-template-columns: fit-content(48%) fit-content(48%); column-gap: 3em;
  justify-content: center; margin: 1em 0; }}
div.poem p.b {{ display: contents; }}
div.poem .m1, div.poem .m2 {{ display: block; margin: 0 0 0.3em 0; text-align: justify; text-align-last: justify;
  hyphens: none; }}
div.poem .m1 {{ grid-column: 1; }}
div.poem .m2 {{ grid-column: 2; }}
@media (max-width: 36em) {{
  div.poem {{ display: block; }}
  div.poem p.b {{ display: block; margin: 0 0 0.9em 0; }}
  div.poem .m1, div.poem .m2 {{ margin: 0; text-align: start; text-align-last: auto; }}
}}
h1, h2 {{ text-align: center; font-weight: bold; margin: 1.5em 0 1em 0; }}
h1 {{ font-size: 1.5em; }}
h2 {{ font-size: 1.25em; }}
.title-page {{ text-align: center; margin-top: 30%; }}
a[epub|type~="noteref"] {{ font-size: 0.7em; vertical-align: super; line-height: 0; text-decoration: none; }}
section.footnotes {{ margin-top: 2em; border-top: 1px solid currentColor; padding-top: 0.5em; font-size: 0.85em; }}
aside.footnote p {{ margin: 0 0 0.3em 0; }}
"""


def _xhtml(title: str, body: str, lang: str, css: str = "css/book.css") -> str:
    return f"""<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="{lang}" xml:lang="{lang}" dir="rtl">
<head>
<meta charset="utf-8"/>
<title>{escape(title)}</title>
<link rel="stylesheet" type="text/css" href="{css}"/>
</head>
<body dir="rtl">
{body}
</body>
</html>
"""


def _label(note: BookNote) -> str:
    return str(note.number).translate(TO_PERSIAN_DIGITS) if note.number is not None else ""


def _text_html(text: str, notes: list[BookNote]) -> str:
    """Text, its note marks (notes.NOTEREF) as links to their notes."""
    out = []
    for ch in text:
        if is_ref(ch) and (k := ord(ch) - NOTEREF) < len(notes):
            out.append(f'<a epub:type="noteref" role="doc-noteref" id="ref{k + 1}" href="#note{k + 1}">'
                       f"{_label(notes[k])}</a>")
        elif not is_ref(ch):
            out.append(escape(ch, quote=False))
    return "".join(out)


def _notes_html(found: list[int], notes: list[BookNote]) -> str:
    """A chapter's notes at its end, each linked back to its mark (if it has one)."""
    out = []
    for k in found:
        note = notes[k]
        label = _label(note)
        if note.referenced and label:
            label = f'<a href="#ref{k + 1}" role="doc-backlink">{label}</a>'
        out.append(f'<aside epub:type="footnote" role="doc-footnote" id="note{k + 1}" class="footnote">'
                   f"<p>{label + ' - ' if label else ''}{escape(note.text, quote=False)}</p></aside>")
    return '<section class="footnotes">\n' + "\n".join(out) + "\n</section>" if out else ""


def _section_notes(sec: Section, notes: list[BookNote]) -> list[int]:
    """The notes a chapter ends with: those whose marks are in it, and those with no mark found that were on its
    pages (a page's notes stay with the chapter it starts in); in the order they were found."""
    marked = {ord(ch) - NOTEREF for p in sec.paragraphs for ch in p.text if is_ref(ch)}
    pages = {seg for p in sec.paragraphs for seg in p.segments if isinstance(seg, int)}
    return [k for k, n in enumerate(notes) if k in marked or not n.referenced and n.page in pages]


def _pagebreak(n: int) -> str:
    return f'<span epub:type="pagebreak" role="doc-pagebreak" id="page{n}" aria-label="{n}"></span>'


def _poem_html(p: Paragraph, notes: list[BookNote] = ()) -> str:
    """A poem: each couplet a <p class="b">, its half-lines <span class="m1"> and <span class="m2"> (a space between
    them, so a reader without the CSS shows the couplet on one line)."""
    ident = f' id="{p.id}"' if p.id else ""
    out = []
    for m1, m2 in p.couplets():
        halves = [f'<span class="{cls}">' + "".join(_pagebreak(s) if isinstance(s, int) else _text_html(s, notes)
                                                     for s in segs) + "</span>"
                  for cls, segs in (("m1", m1), ("m2", m2)) if segs]
        if halves:
            out.append('<p class="b">' + " ".join(halves) + "</p>")
    return f'<div{ident} class="poem">' + "\n".join(out) + "</div>"


def _para_html(p: Paragraph, notes: list[BookNote] = (), files: dict[str, str] | None = None) -> str:
    """`files`: the file each paragraph is in, by its id (what a contents entry's link needs)."""
    if p.poem and not p.heading:
        return _poem_html(p, notes)
    out = []
    target, linked = p.link if p.link and p.link[0] in (files or {}) else ("", None)
    for k, seg in enumerate(p.segments):
        if isinstance(seg, int):
            out.append(_pagebreak(seg))
        elif k == linked and not any(map(is_ref, seg)):  # a note's mark is a link itself
            out.append(f'<a href="{files[target]}#{target}">{_text_html(seg, notes)}</a>')
        else:
            out.append("<br/>" if seg == "\n" else _text_html(seg, notes))  # "\n": a verse line's end
    tag = "h2" if p.heading else "p"
    ident = f' id="{p.id}"' if p.id else ""  # what a link, a correction or a narration's timings point at
    cls = "" if p.heading else ' class="verse"' if p.verse else ' class="end"' if p.end else ""
    return f"<{tag}{ident}{cls}>{''.join(out)}</{tag}>"


def write_epub(path: Path, meta: BookMeta, sections: list[Section], notes: list[BookNote] = ()) -> None:
    """notes: the book's footnotes (notes.mark_refs), which the text's note marks point at; each chapter ends with
    its own."""
    lang = meta.lang
    book_id = meta.identifier or f"urn:uuid:{uuid.uuid4()}"
    modified = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    files: dict[str, str | bytes] = {}
    manifest: list[str] = []
    spine: list[str] = []

    # Fonts + CSS
    faces, family = [], ""
    for i, f in enumerate(meta.fonts):
        weight = "bold" if "bold" in f.name.lower() else "normal"
        files[f"OEBPS/fonts/{f.name}"] = f.read_bytes()
        manifest.append(f'<item id="font{i}" href="fonts/{f.name}" media-type="font/ttf"/>')
        faces.append(
            f'@font-face {{ font-family: "BookFont"; font-weight: {weight}; font-style: normal;'
            f' src: url("../fonts/{f.name}"); }}'
        )
        family = '"BookFont", '
    files["OEBPS/css/book.css"] = CSS.format(font_faces="\n".join(faces), font_family=family)
    manifest.append('<item id="css" href="css/book.css" media-type="text/css"/>')

    # Cover
    if meta.cover:
        data, media = meta.cover
        ext = "jpg" if media == "image/jpeg" else "png"
        files[f"OEBPS/images/cover.{ext}"] = data
        manifest.append(f'<item id="cover-image" href="images/cover.{ext}" media-type="{media}" properties="cover-image"/>')
        # No cover page in the spine: reading systems take the cover from cover-image, and an SVG cover page shows
        # blank in some of them; the book opens on its title page.

    # Title page
    files["OEBPS/title.xhtml"] = _xhtml(
        meta.title, f'<div class="title-page"><h1>{escape(meta.title)}</h1><p>{escape(meta.author)}</p></div>', lang
    )
    manifest.append('<item id="titlepage" href="title.xhtml" media-type="application/xhtml+xml"/>')
    spine.append('<itemref idref="titlepage"/>')

    # Content sections
    toc_items, page_items = [], []
    in_file = {p.id: f"sec{i:03d}.xhtml" for i, sec in enumerate(sections, 1) for p in sec.paragraphs if p.id}
    for i, sec in enumerate(sections, 1):
        name = f"text/sec{i:03d}.xhtml"
        body = "\n".join(_para_html(p, notes, in_file) for p in sec.paragraphs)
        if notes and (found := _section_notes(sec, notes)):
            body += "\n" + _notes_html(found, notes)
        files[f"OEBPS/{name}"] = _xhtml(sec.title, body, lang, "../css/book.css")
        manifest.append(f'<item id="sec{i:03d}" href="{name}" media-type="application/xhtml+xml"/>')
        spine.append(f'<itemref idref="sec{i:03d}"/>')
        toc_items.append((sec.title, name))
        for p in sec.paragraphs:
            page_items += [(seg, f"{name}#page{seg}") for seg in p.segments if isinstance(seg, int)]

    # Navigation document (TOC + page list + landmarks)
    toc_li = "\n".join(f'<li><a href="{h}">{escape(t)}</a></li>' for t, h in toc_items)
    page_li = "\n".join(f'<li><a href="{h}">{str(n).translate(TO_PERSIAN_DIGITS)}</a></li>' for n, h in page_items)
    first = toc_items[0][1] if toc_items else "title.xhtml"
    # No page list when the book has no printed pages (a translation, say): an empty list fails epubcheck
    page_nav = f'<nav epub:type="page-list" hidden=""><ol>\n{page_li}\n</ol></nav>\n' if page_items else ""
    nav_body = f"""<nav epub:type="toc" id="toc"><h1>فهرست</h1><ol>
{toc_li}
</ol></nav>
{page_nav}<nav epub:type="landmarks" hidden=""><ol>
<li><a epub:type="bodymatter" href="{first}">متن</a></li>
</ol></nav>"""
    files["OEBPS/nav.xhtml"] = _xhtml("فهرست", nav_body, lang)
    manifest.append('<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>')

    # NCX for EPUB 2 reading systems
    ncx_points = "\n".join(
        f'<navPoint id="np{i}" playOrder="{i}"><navLabel><text>{escape(t)}</text></navLabel><content src="{h}"/></navPoint>'
        for i, (t, h) in enumerate(toc_items, 1)
    )
    files["OEBPS/toc.ncx"] = f"""<?xml version="1.0" encoding="utf-8"?>
<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1" xml:lang="{lang}">
<head><meta name="dtb:uid" content="{escape(book_id)}"/></head>
<docTitle><text>{escape(meta.title)}</text></docTitle>
<navMap>
{ncx_points}
</navMap>
</ncx>
"""
    manifest.append('<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>')

    creator = f"<dc:creator>{escape(meta.author)}</dc:creator>\n" if meta.author.strip() else ""
    cover_meta = '<meta name="cover" content="cover-image"/>' if meta.cover else ""
    # How the book was made, so a copy that comes back says which engine and readers made it (DESIGN.md §4.9)
    engine_meta = "".join(f'<meta property="rtlbook:{k.replace("_", "-")}">{escape(v)}</meta>\n'
                          for k, v in (meta.engine or {}).items())
    prefix = f' prefix="rtlbook: {ENGINE_VOCAB}"' if meta.engine else ""
    files["OEBPS/content.opf"] = f"""<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid" xml:lang="{lang}" dir="rtl"{prefix}>
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
<dc:identifier id="bookid">{escape(book_id)}</dc:identifier>
<dc:title>{escape(meta.title)}</dc:title>
{creator}<dc:language>{lang}</dc:language>
<meta property="dcterms:modified">{modified}</meta>
{engine_meta}{cover_meta}
</metadata>
<manifest>
{chr(10).join(manifest)}
</manifest>
<spine toc="ncx" page-progression-direction="rtl">
{chr(10).join(spine)}
</spine>
</package>
"""
    files["META-INF/container.xml"] = """<?xml version="1.0" encoding="utf-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles>
</container>
"""

    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(zipfile.ZipInfo("mimetype"), "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        for name, data in files.items():
            z.writestr(name, data, compress_type=zipfile.ZIP_DEFLATED)
