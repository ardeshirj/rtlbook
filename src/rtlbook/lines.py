"""Training lines from a book's pages (`rtlbook lines`): checked, they are ground truth to measure readers with and
lines to fine-tune the scan reader on.

For each page: render, OCR with word boxes, crop every text line from the unbinarized page, and flag words that
are uncertain (low confidence, or not in the word lists) with dot-aware suggestions. Writes <out>/lines.json and
<out>/<id>.png; a checking tool then writes <id>.gt.txt next to each image (the tesstrain layout). The format:
docs/TRAINING-DATA.md. Running it again for a page replaces its OCR and crops; checked text (.gt.txt, review.json)
is kept. lines.json records the rtlbook version that cut the lines last (`engine`).
"""

from __future__ import annotations

import json
import re
from difflib import SequenceMatcher
from pathlib import Path

from rtlbook import __version__, finders, ocr, pdf, preprocess
from rtlbook.suggest import Lexicon, normalize
from rtlbook.text import normalize_text, persian_digits

RULES = 3  # version of the transcription rules (docs/TRAINING-DATA.md); stored with every line
FLAG_CONF = 60  # words OCR'd below this confidence are flagged even when they are real words
GAP_SPLIT = 2.5  # a gap wider than this many word heights splits a line (page number and running title)
MIN_LINE_H = 12  # px at 300 dpi: shorter "lines" are specks
WORD_CHARS = re.compile(r"[\u0600-\u06ff0-9۰-۹]")


def page_numbers(spec: str) -> list[int]:
    out: list[int] = []
    for part in spec.split(","):
        a, _, b = part.partition("-")
        out += range(int(a), int(b or a) + 1)
    return out


def clean(word: str) -> str:
    return normalize_text(persian_digits(word))


def crop_box(words: list[ocr.Word], width: int, height: int) -> tuple[int, int, int, int]:
    x0, x1 = min(w.x0 for w in words), max(w.x1 for w in words)
    y0, y1 = min(w.y0 for w in words), max(w.y1 for w in words)
    pad_y, pad_x = max(8, (y1 - y0) // 6), 16
    return max(0, x0 - pad_x), max(0, y0 - pad_y), min(width, x1 + pad_x), min(height, y1 + pad_y)


def split_at_gaps(words: list[ocr.Word], ink=None) -> list[list[ocr.Word]]:
    """Words are in reading order (right to left): split where the gap to the next word is very wide. `ink` (the
    binarized page's dark pixels, an array of rows by columns): a gap is as wide as the page is blank there
    (`_blank`), so a word Tesseract found but read as nothing, no word here but its ink still in the line, doesn't
    part its line in two (a line its layout lost, found again: finders.raw_lines)."""
    height = sorted(w.y1 - w.y0 for w in words)[len(words) // 2]
    parts = [[words[0]]]
    for prev, w in zip(words, words[1:]):
        gap = prev.x0 - w.x1
        if gap > GAP_SPLIT * height and ink is not None:
            gap = _blank(ink[min(prev.y0, w.y0):max(prev.y1, w.y1), w.x1:prev.x0])
        if gap > GAP_SPLIT * height:
            parts.append([])
        parts[-1].append(w)
    return parts


def _blank(ink) -> int:
    """The widest run of columns without ink."""
    widest = run = 0
    for on in ink.any(axis=0):
        run = 0 if on else run + 1
        widest = max(widest, run)
    return widest


def match_key(text: str) -> str:
    return normalize(text) + "".join(c for c in persian_digits(text) if c.isdigit())


def prefill(lines: list[str], text: str) -> str | None:
    """The checked transcription line that best matches an OCR line, if one is close enough."""
    key = match_key(text)
    if not key:
        return None
    best = max(((SequenceMatcher(None, key, match_key(t), autojunk=False).ratio(), t) for t in lines),
               default=(0.0, None))
    return best[1] if best[0] >= 0.6 else None


def overlap(a, b) -> float:
    """Intersection over union of two boxes (x0, y0, x1, y1)."""
    w, h = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
    inter = max(0, w) * max(0, h)
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union else 0.0


def carry_over(out: Path, old: list[dict], new: list[dict], log=print) -> None:
    """Keep what was already checked on re-prepared pages. Lines are matched by position on the page (their
    numbers may change); a checked line whose crop changed must be checked again, starting from its saved text."""
    review_path = out / "review.json"
    review = json.loads(review_path.read_text(encoding="utf-8")) if review_path.exists() else {}
    saved_old = [o for o in old if o["id"] in review]
    for o in saved_old:  # take them all out, then put back under the new ids
        (out / f"{o['id']}.gt.txt").unlink(missing_ok=True)
    taken, kept, changed = set(), 0, 0
    entries = {o["id"]: review.pop(o["id"]) for o in saved_old}
    for ln in new:
        score, o = max(((overlap(o["box"], ln["box"]), o) for o in saved_old
                        if o["page"] == ln["page"] and o["id"] not in taken), default=(0.0, None), key=lambda t: t[0])
        if score < 0.5:
            continue
        taken.add(o["id"])
        saved = entries[o["id"]]
        if all(abs(a - b) <= 4 for a, b in zip(o["box"], ln["box"])):
            review[ln["id"]] = saved
            if saved["status"] == "done":
                (out / f"{ln['id']}.gt.txt").write_text(saved["text"] + "\n", encoding="utf-8")
            kept += 1
        else:
            ln["recheck"] = saved
            if saved["status"] == "done":
                ln["start"], ln["prefilled"] = saved["text"], False
            changed += 1
    lost = len(saved_old) - kept - changed
    if review or review_path.exists():  # no empty file in a new folder: push would take it for local checking
        review_path.write_text(json.dumps(review, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"checked lines: {kept} kept, {changed} to check again (new crop), {lost} with no matching line")


def prepare(pdf_path: Path, pages_spec: str, split: str, out: Path, common: Path, more_words: Path | None = None,
            book: Path | None = None, prefill_spec: str | None = None, dpi: int = 300, lang: str = "fas", psm: int = 4,
            source: str | None = None, public_domain: bool | None = None, log=print) -> int:
    """Cut the pages (pages_spec, e.g. "12,20-24") into lines in out, all in one split ("train" or "test").
    Returns the number of lines in the set."""
    book_words = []
    if book:
        for f in sorted((book / "pages").glob("*.json")):
            book_words += [w for ln in json.loads(f.read_text(encoding="utf-8"))["lines"] for w in ln["text"].split()]
    more = more_words.read_text(encoding="utf-8").split() if more_words else []
    lex = Lexicon.build(common.read_text(encoding="utf-8").split(), more, book_words)

    import numpy as np

    out.mkdir(parents=True, exist_ok=True)
    index_path = out / "lines.json"
    index = json.loads(index_path.read_text(encoding="utf-8")) if index_path.exists() else {"book": pdf_path.name, "lines": []}
    if source:
        index["source"] = source
    if public_domain is not None:
        index["public_domain"] = public_domain
    index["engine"] = __version__
    pages = page_numbers(pages_spec)
    kept = [ln for ln in index["lines"] if ln["page"] not in pages]
    doc = pdf.open_book(pdf_path)
    new = []
    for n in pages:
        img = pdf.render(doc, n - 1, dpi)
        for old_png in out.glob(f"p{n:03d}-*.png"):
            old_png.unlink()
        checked = []
        if prefill_spec and (p := Path(prefill_spec.format(n=n))).exists():
            checked = [t for t in p.read_text(encoding="utf-8").splitlines() if t.strip()]
        found = 0
        segments = []  # keep marks without letters (- « *) so the crop includes them; drop parts with no letters
        # Tesseract's lines with those its layout lost (finders.raw_lines, as convert finds them; no foot rule retry)
        page = preprocess.prepare(img)
        ink = np.asarray(page.convert("L")) < 128
        for line in finders.raw_lines(lambda im, p: ocr.ocr_words(im, lang, p or psm), page):
            segments += [part for part in split_at_gaps(line, ink) if any(WORD_CHARS.search(w.text) for w in part)]
        for words in segments:
            if max(w.y1 for w in words) - min(w.y0 for w in words) < MIN_LINE_H:
                continue
            found += 1
            line_id = f"p{n:03d}-{found:02d}"
            box = crop_box(words, img.width, img.height)
            img.crop(box).save(out / f"{line_id}.png")
            items = []
            for w in words:
                t = clean(w.text)
                flag = w.conf < FLAG_CONF or (bool(normalize(t)) and not lex.known(t))
                items.append({"t": t, "conf": round(w.conf), "x0": w.x0 - box[0], "x1": w.x1 - box[0],
                              "y0": w.y0 - box[1], "y1": w.y1 - box[1], "flag": flag,
                              "sugg": lex.suggest(t) if flag else []})
            text = " ".join(it["t"] for it in items)
            start, hint = prefill(checked, text) if checked else None, None
            if start:
                start = " ".join(clean(t) for t in start.split())
                if len(start.split()) != len(items):  # the checked line also covers words OCR missed: hint only
                    start, hint = None, start
            new.append({"id": line_id, "page": n, "split": split, "rules": RULES, "box": box,
                        "ocr": text, "start": start or text, "prefilled": bool(start), "hint": hint,
                        "words": items})
        log(f"page {n}: {found} lines, {sum(w['flag'] for ln in new if ln['page'] == n for w in ln['words'])} "
              f"flagged words")
    carry_over(out, [ln for ln in index["lines"] if ln["page"] in pages], new, log)
    index["lines"] = sorted(kept + new, key=lambda ln: (ln["split"] != "test", ln["page"], ln["id"]))
    index = {k: index[k] for k in ("book", "source", "public_domain", "engine") if k in index} | {"lines": index["lines"]}
    index_path.write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    return len(index["lines"])
