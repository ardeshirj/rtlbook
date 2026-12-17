# The records here are made up, but for the repository's own (bench/releases/), which hold figures and no book text.
from pathlib import Path

from rtlbook import regress as rg, releases

KEPT = Path(__file__).parent.parent / "bench" / "releases"


def book(cer=None, ref=None, sha=None, **more):
    score = cer and {"cer": cer, "char_errors": 40, "ref_chars": 9000, "wer": 0.08, "word_errors": 200, "ref_words": 2400}
    return {"reference": ref, "reference_sha256": sha, "score": score, "seconds_a_page": 2.0, "peak_mb": 300,
            "paragraphs": 100, **more}


def record(version, cpu="A", **books):
    return {"version": version, "date": "2026-01-01", "cpu": cpu, "cpus": 2, "books": books, "passed": True,
            "failures": [], "slower": [], "notes": [], "compared_with": "the one before"}


def test_the_kept_records_make_a_page_with_nothing_fetched():
    records = rg.release_results(KEPT)
    assert records
    page = releases.page(records)
    for r in records:
        assert f">{r['version']}<" in page
        for name in r["books"]:
            assert name in page
    for s in releases.SERIES:
        assert f"<h2>{s.title}" in page
    assert " src=" not in page and "@import" not in page and "<link" not in page and "url(" not in page
    assert "http://" not in page and "xlink" not in page  # an address only as a record's own words


def test_a_record_with_fields_missing_is_left_out_of_what_it_lacks():
    old = {"version": "0.1.0", "books": {"a": {"score": None}}}  # no date, processor, speed, verdict
    bare = {"version": "0.2.0"}  # not even books
    new = record("0.3.0", a=book(0.004, "a.txt"), b=book())
    page = releases.page([new, bare, old])  # in any order
    assert page.index(">0.1.0<") < page.index(">0.2.0<") < page.index(">0.3.0<")
    assert "processor not recorded" in page and "0.40%" in page
    assert releases.page([]).count("No release records") == 1
    assert "Not recorded" in releases.page([bare]) and "no figures yet" in releases.page([bare])
    assert "<h2>0.1.0 against nothing" in releases.page([old])


def test_a_changed_checked_text_is_marked_and_breaks_the_line():
    a, b = record("1.0.0", a=book(0.004, "old.txt")), record("1.1.0", a=book(0.004, "old.txt"))
    c = record("1.2.0", a=book(0.005, "new.txt", "22"))
    d = record("1.3.0", a=book(0.005, "moved.txt", "22"))  # the same file by its content: moved, not changed
    e = record("1.4.0", a=book(0.005, "moved.txt", "33"))  # corrected in place
    page = releases.page([a, b, c, d, e])
    letters = page.split("<h2>Letters wrong")[1].split("<h2>")[0]
    assert letters.count('class="changed"') == 2
    assert "changed in 1.2.0" in letters and "changed in 1.4.0" in letters and "changed in 1.3.0" not in letters
    assert letters.count('<polyline class="line') == 2  # 1.0.0-1.1.0 and 1.2.0-1.3.0; 1.4.0 alone
    assert not releases.text_changed({"score": {"cer": 0.1}}, book(0.1, "a.txt"))  # before the path was kept
    paragraphs = page.split("<h2>Paragraphs")[1].split("<h2>")[0]
    assert 'class="changed"' not in paragraphs and paragraphs.count('<polyline class="line') == 1


def test_speed_is_joined_only_on_the_same_processor():
    recs = [record(f"1.{k}.0", cpu, a=book(seconds_a_page=2 + k / 10)) for k, cpu in enumerate("ABABC")]
    page = releases.page(recs)
    speed = page.split("<h2>Seconds a page")[1].split("<h2>")[0]
    assert speed.count('<polyline class="line') == 2  # A's three runs, B's two; C's one stands alone
    key = page.split("by processor</h2>")[1].split("</ul>")[0]  # a shape for each processor, named once
    assert key.count("<li>") == 3
    assert "do not compare" in page.split("<h2>1.4.0 against 1.3.0</h2>")[1]


def test_a_new_figure_is_one_more_series(monkeypatch):
    lines = releases.Series("Lines", "How many lines were read.", lambda b: b.get("lines"), "")
    monkeypatch.setattr(releases, "SERIES", releases.SERIES + [lines])
    page = releases.page([record("1.0.0", a=book()), record("1.1.0", a=book(lines=1234))])
    assert "<h2>Lines" in page and "Lines: 1,234" in page and "<th>Lines</th>" in page
