"""work/lines.json: each line's way through convert (trail.py)."""
import json
import re

from rtlbook import trail
from rtlbook.model import Line, Page
from rtlbook.text import apply_digits, build_paragraphs, persian_digits
from test_corrections import BOX, _convert, _file, _scan

Z = "\u200c"
BROKEN = "و آنها به خانه ها می-"  # an ending to half-space, and a verb broken after its prefix at the line's end


def test_each_line_from_its_reading_to_its_final_text(tmp_path):
    """Each step that changed a line's words is kept (the split, the half-spaces, a correction); its text is its
    share of the paragraph once the book is done: the paragraph's punctuation repairs (a » nothing opened, made a
    comma), a broken می- joined to the next line. A corrected line goes straight from the correction to its paragraph;
    a line a correction dropped, or added, is listed too."""
    scan = _scan(tmp_path / "scan", second=BROKEN)
    fixes = _file(tmp_path, [{"page": 2, "bbox": BOX, "text": "و آنها به خانه ها رفتند و"},  # final: no half-space
                             {"page": 2, "bbox": [300, 560, 1700, 620], "text": ""},  # dropped
                             {"page": 2, "bbox": [300, 900, 1700, 960], "text": "خط تازه", "add": True}])
    _convert(tmp_path, "b", source=scan, corrections=fixes)
    rows = json.loads((tmp_path / "b.work" / "lines.json").read_text("utf-8"))
    assert [(r["page"], r["bbox"][1]) for r in rows] == [(1, 400), (1, 480), (1, 560), (1, 640),
                                                         (2, 400), (2, 480), (2, 640), (2, 900), (2, 560)]
    split, broken = rows[0], rows[1]
    assert split == {"page": 1, "bbox": [300, 400, 1700, 460], "read": "من آن کتاب رادیدم, هوا» سرد بود و",
                     "split": "من آن کتاب را دیدم, هوا» سرد بود و", "text": "من آن کتاب را دیدم، هوا، سرد بود و",
                     "paragraph": "p001-01"}
    assert broken["half_spaces"] == f"و آنها به خانه{Z}ها می-" and broken["text"] == f"و آنها به خانه{Z}ها می{Z}"
    assert rows[5] == {"page": 2, "bbox": list(BOX), "read": BROKEN, "corrected": "و آنها به خانه ها رفتند و",
                       "text": "و آنها به خانه ها رفتند و", "paragraph": "p002-01"}  # no split, no half-spaces
    assert rows[7] == {"page": 2, "bbox": [300, 900, 1700, 960], "read": None, "corrected": "خط تازه",
                       "text": "خط تازه", "paragraph": "p002-04"}
    assert rows[8]["text"] is None and rows[8]["dropped"] == "a correction" and "paragraph" not in rows[8]
    paragraphs = (tmp_path / "b.work" / "paragraphs.txt").read_text("utf-8")
    for p in {r["paragraph"] for r in rows if "paragraph" in r}:  # a paragraph is its lines' texts, joined
        assert " ".join(r["text"] for r in rows if r.get("paragraph") == p).replace(f"{Z} ", Z) in paragraphs
    text = (tmp_path / "b.work" / "lines.json").read_text("utf-8")
    assert text.startswith("[\n{") and text.count("\n") == len(rows) + 2  # a line of the file each: diffs read well


def test_digits_and_why_a_line_was_left_out(tmp_path):
    """Lines left out by the paragraphs' steps say why; a line's text has the book's digits, as its paragraph."""
    lines = ["...", "سطر ۱۲ حذف شود", "سطر یک کتاب 12 بود."]
    page = Page(1, "ocr", 2000, 3000, [Line(t, (300, 400 + 80 * i, 1700, 460 + 80 * i), 95.0)
                                       for i, t in enumerate(lines)])
    every = trail.start([page])
    paras = build_paragraphs([page], re.compile("حذف"))
    apply_digits(paras, "fa")
    path = tmp_path / "lines.json"
    trail.write(path, [page], every, lambda c: c, persian_digits)
    rows = json.loads(path.read_text("utf-8"))
    assert [r.get("dropped") for r in rows] == ["debris", "--drop-lines", None]
    assert rows[2]["text"] == "سطر یک کتاب ۱۲ بود." and rows[2]["paragraph"] == "p001-03"


def test_a_page_is_cached_without_its_lines_trail():
    line = Line("خط", (0, 0, 10, 10), None)
    trail.start([Page(1, "ocr", lines=[line])])
    assert line.trail and "trail" not in json.dumps(Page(1, "ocr", lines=[line]).to_dict())


# Lines each of the engine's drop rules leaves out of the text, on page 3 of _book(): (box, text, confidence)
LEFT_OUT = {
    "a running head": ((700, 150, 1300, 210), "سرگذشت یک شهر", 95.0),
    "a margin line read badly": ((300, 2700, 1700, 2760), "پایان داستان کوتاه", 20.0),
    "a page number": ((980, 2850, 1020, 2910), "۱۲", 95.0),
    "debris": ((900, 1500, 1100, 1560), "...", 95.0),
    "a sliver": ((1000, 742, 1040, 756), "ن", 10.0),
    "an ornament (--verse)": ((990, 1420, 1010, 1440), "ب", 95.0),
}


def _book(tmp_path, fixes=()):
    """Six pages of a book, in convert's steps (book.py's, with the trail and the corrections), page 3 holding a line
    for each drop rule; with --verse, so the ornament rule runs too: lines.json's rows."""
    from rtlbook import book, corrections

    body = "روز بعد همه به باغ رفتند و تا عصر آنجا ماندند."
    pages = [Page(n, "ocr", 2000, 3000, [Line(LEFT_OUT["a running head"][1], LEFT_OUT["a running head"][0], 95.0)]
                  + [Line(body, (300, 600 + 80 * i, 1700, 660 + 80 * i), 95.0) for i in range(8)]) for n in range(1, 7)]
    pages[2].lines += [Line(t, box, c) for k, (box, t, c) in LEFT_OUT.items() if k != "a running head"]
    every = trail.start(pages)
    corrections.apply(pages, [{"page": 3, "bbox": list(box), "text": t} for box, t, _ in fixes])
    trail.corrected(pages, every)
    book.lay_out(pages)
    trail.left_out(pages, every, "a sliver or speck (layout)")
    book.fix_words(pages, split_joined=False, half_spaces=True)
    book.build(pages, verse=True)
    trail.write(tmp_path / "lines.json", pages, every, lambda c: c, str)
    return json.loads((tmp_path / "lines.json").read_text("utf-8"))


def test_a_corrected_line_is_never_left_out_by_a_drop_rule(tmp_path):
    """Every rule that leaves a line out (running heads, junk in the margin, page numbers, debris, slivers, --verse's
    ornaments) leaves a corrected line alone: a person gave its text, so it is text. Checked on the outcome (lines.json),
    not rule by rule, so a drop rule added later that forgets corrected lines fails here too. Each line is first shown
    to be left out uncorrected, so every rule is reached."""
    on_page_3 = lambda rows: {tuple(r["bbox"]): r for r in rows if r["page"] == 3}
    rows = _book(tmp_path)
    for why, (box, _, _) in LEFT_OUT.items():
        assert on_page_3(rows)[box].get("dropped"), f"{why}: not left out uncorrected, so the test misses its rule"
    rows = _book(tmp_path, LEFT_OUT.values())
    kept = on_page_3(rows)
    for why, (box, text, _) in LEFT_OUT.items():
        assert "dropped" not in kept[box] and kept[box]["text"], f"{why}: a corrected line left out ({kept[box]})"
    assert not [r for r in rows if "corrected" in r and r.get("dropped")]
