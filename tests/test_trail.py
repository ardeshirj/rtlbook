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
