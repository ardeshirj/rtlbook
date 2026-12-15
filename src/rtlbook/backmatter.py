"""Pages added after a book's text (an "About this book" page, say), into a new EPUB or an existing one.

The page is an XHTML file: a whole document, or only what goes in its body. It goes in back/<name>.xhtml beside the
package document, its CSS (if any) in back/<name>.css, linked from that page only; it is added to the manifest, last
in the spine, and to the table of contents (the nav, and the NCX if there is one) under its first heading. Nothing
else in the book changes: the zip's other entries are copied as they are (text, ids, page list, media overlays).
A page appended again under the same name replaces the one before.
"""

from __future__ import annotations

import posixpath
import re
import shutil
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from html import escape
from pathlib import Path

XHTML = "http://www.w3.org/1999/xhtml"
EPUB = "http://www.idpf.org/2007/ops"
NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_-]*$")


class BackMatterError(ValueError):
    pass


@dataclass
class BackPage:
    name: str  # the file's stem: its file names, and its ids in the package
    xhtml: str
    css: str | None = None

    @classmethod
    def read(cls, page: Path, css: Path | None = None) -> BackPage:
        if not NAME.match(page.stem):
            raise BackMatterError(f"{page.name}: a name of letters, digits, - and _, starting with a letter")
        return cls(page.stem, page.read_text(encoding="utf-8"), css.read_text(encoding="utf-8") if css else None)

    @property
    def id(self) -> str:
        return f"back-{self.name}"

    def is_document(self) -> bool:
        return re.search(r"<html[\s>]", self.xhtml) is not None

    def label(self) -> str:
        """Its table of contents entry: its first heading's text, else its <title>, else its name."""
        root = _parse(self.xhtml if self.is_document() else
                      f'<div xmlns="{XHTML}" xmlns:epub="{EPUB}">{self.xhtml}</div>', self.name)
        for tag in ("h1", "h2", "h3", "title"):
            if (el := root.find(f".//{{{XHTML}}}{tag}")) is not None and (text := " ".join("".join(el.itertext()).split())):
                return text
        return self.name

    def document(self, lang: str, book_css: str | None) -> str:
        """The page's XHTML document, its CSS linked (book_css: the book's own stylesheet, for a body only)."""
        links = [book_css] if book_css and not self.is_document() else []
        links += [f"{self.name}.css"] if self.css is not None else []
        tags = "".join(f'<link rel="stylesheet" type="text/css" href="{h}"/>\n' for h in links)
        if self.is_document():
            if not tags:
                return self.xhtml
            if "</head>" not in self.xhtml:
                raise BackMatterError(f"{self.name}: a whole document needs a <head> to link its CSS from")
            return self.xhtml.replace("</head>", tags + "</head>", 1)
        return f"""<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="{XHTML}" xmlns:epub="{EPUB}" lang="{lang}" xml:lang="{lang}" dir="rtl">
<head>
<meta charset="utf-8"/>
<title>{escape(self.label())}</title>
{tags}</head>
<body dir="rtl">
{self.xhtml.strip()}
</body>
</html>
"""


def _parse(text: str, name: str) -> ET.Element:
    try:
        return ET.fromstring(re.sub(r"^\s*<\?xml[^>]*\?>", "", text).replace("<!DOCTYPE html>", ""))
    except ET.ParseError as e:
        raise BackMatterError(f"{name}: not well-formed XHTML ({e})") from e


def _rel(target: str, start_file: str) -> str:
    return posixpath.relpath(target, posixpath.dirname(start_file) or ".")


def _attr(tag: str, name: str) -> str | None:
    m = re.search(rf'\s{name}\s*=\s*"([^"]*)"', tag) or re.search(rf"\s{name}\s*=\s*'([^']*)'", tag)
    return m.group(1) if m else None


def _items(opf: str) -> list[str]:
    return re.findall(r"<item\s[^>]*>", opf)


def _insert_before(text: str, closing: str, add: str, what: str) -> str:
    k = text.rfind(closing)
    if k < 0:
        raise BackMatterError(f"no {closing} in the {what}")
    return text[:k] + add + text[k:]


def _toc_insert(nav: str, li: str) -> str:
    """Adds an entry at the end of the toc nav's own list (the last </ol> before its </nav>)."""
    m = re.search(r"<nav\s[^>]*epub:type\s*=\s*\"[^\"]*\btoc\b[^\"]*\"[^>]*>", nav)
    if not m:
        raise BackMatterError("no toc nav in the navigation document")
    end = nav.find("</nav>", m.end())
    k = nav.rfind("</ol>", m.end(), end)
    if k < 0:
        raise BackMatterError("the toc nav has no list")
    return nav[:k] + li + "\n" + nav[k:]


def append(epub: Path, pages: list[BackPage], output: Path | None = None) -> None:
    """Adds the pages, in order, after the text of the EPUB (written to output, else in place)."""
    with zipfile.ZipFile(epub) as z:
        entries = {i.filename: z.read(i) for i in z.infolist()}
        infos = {i.filename: i for i in z.infolist()}
    container = entries["META-INF/container.xml"].decode("utf-8")
    opf_path = _attr(re.search(r"<rootfile\s[^>]*>", container).group(0), "full-path")
    opf = entries[opf_path].decode("utf-8")
    base = posixpath.dirname(opf_path)
    item_of = {_attr(t, "id"): t for t in _items(opf)}
    nav_tag = next((t for t in _items(opf) if "nav" in (_attr(t, "properties") or "").split()), None)
    if nav_tag is None:
        raise BackMatterError("no navigation document (an EPUB 3 nav) in the package")
    nav_path = posixpath.join(base, _attr(nav_tag, "href"))
    nav = entries[nav_path].decode("utf-8")
    ncx_id = _attr(re.search(r"<spine\b[^>]*>", opf).group(0), "toc")
    ncx_path = posixpath.join(base, _attr(item_of[ncx_id], "href")) if ncx_id in item_of else None
    ncx = entries[ncx_path].decode("utf-8") if ncx_path else None
    lang = (re.search(r"<dc:language[^>]*>([^<]+)</dc:language>", opf) or [None, "fa"])[1].strip()
    book_css = next((posixpath.join(base, _attr(t, "href")) for t in _items(opf)
                     if _attr(t, "media-type") == "text/css" and not (_attr(t, "id") or "").startswith("back-")), None)

    removed: set[str] = set()
    for page in pages:
        href, css_href = f"back/{page.name}.xhtml", f"back/{page.name}.css"
        path, css_path = posixpath.join(base, href), posixpath.join(base, css_href)
        if any(_attr(t, "href") == href for t in _items(opf)) and page.id not in item_of:
            raise BackMatterError(f"{href} is already in the book, not as an appended page")
        # The same page appended before: its entries out, then in again as new
        for pid in (page.id, page.id + "-css"):
            opf = re.sub(rf'<item\s[^>]*id="{pid}"[^>]*/>\n?', "", opf)
        opf = re.sub(rf'<itemref\s[^>]*idref="{page.id}"[^>]*/>\n?', "", opf)
        nav = re.sub(rf'<li id="toc-{page.id}">.*?</li>\n?', "", nav, flags=re.S)
        if ncx:
            ncx = re.sub(rf'<navPoint id="{page.id}"[^>]*>.*?</navPoint>\n?', "", ncx, flags=re.S)
        removed |= {path, css_path}

        own_css = _rel(book_css, path) if book_css else None
        doc = page.document(lang, own_css)
        _parse(doc, page.name)
        entries[path] = doc.encode("utf-8")
        items = f'<item id="{page.id}" href="{href}" media-type="application/xhtml+xml"/>\n'
        if page.css is not None:
            entries[css_path] = page.css.encode("utf-8")
            items += f'<item id="{page.id}-css" href="{css_href}" media-type="text/css"/>\n'
        opf = _insert_before(opf, "</manifest>", items, "package's manifest")
        opf = _insert_before(opf, "</spine>", f'<itemref idref="{page.id}"/>\n', "package's spine")
        label = escape(page.label())
        nav = _toc_insert(nav, f'<li id="toc-{page.id}"><a href="{_rel(path, nav_path)}">{label}</a></li>')
        if ncx:
            order = max(map(int, re.findall(r'playOrder="(\d+)"', ncx)), default=0) + 1
            point = (f'<navPoint id="{page.id}" playOrder="{order}"><navLabel><text>{label}</text></navLabel>'
                     f'<content src="{_rel(path, ncx_path)}"/></navPoint>\n')
            ncx = _insert_before(ncx, "</navMap>", point, "NCX")

    modified = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    opf = re.sub(r'(<meta\s[^>]*property="dcterms:modified"[^>]*>)[^<]*(</meta>)', rf"\g<1>{modified}\g<2>", opf)
    entries[opf_path], entries[nav_path] = opf.encode("utf-8"), nav.encode("utf-8")
    if ncx:
        entries[ncx_path] = ncx.encode("utf-8")
    kept = {p.name for p in pages if p.css is not None}
    for page in pages:  # a page appended again without CSS: its old CSS goes
        if page.name not in kept:
            entries.pop(posixpath.join(base, f"back/{page.name}.css"), None)

    out = output or epub
    with tempfile.NamedTemporaryFile(dir=out.parent, suffix=".epub", delete=False) as tmp:
        with zipfile.ZipFile(tmp, "w") as z:
            z.writestr(zipfile.ZipInfo("mimetype"), "application/epub+zip", compress_type=zipfile.ZIP_STORED)
            for name, data in entries.items():
                if name == "mimetype":
                    continue
                info = infos.get(name)
                if info is not None and name not in removed and name not in (opf_path, nav_path, ncx_path):
                    z.writestr(info, data)  # as it was
                else:
                    z.writestr(name, data, compress_type=zipfile.ZIP_DEFLATED)
    if out.exists():
        shutil.copymode(out, tmp.name)
    shutil.move(tmp.name, out)
