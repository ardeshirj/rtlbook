from rtlbook.pipeline import PAGE, reader_for


def test_reader_by_document_type():
    assert reader_for("auto", "scan") == "parisaocr"  # a scan's lines cut and read one by one
    assert reader_for("auto", "exported") == PAGE  # an exported PDF's whole pages in one call
    assert reader_for(PAGE, "scan") == PAGE  # a choice given is kept
    assert reader_for("tesseract", "exported") == "tesseract"
    assert reader_for("auto", "scan", "tesseract") == "tesseract"  # --scan-reader: scans only
    assert reader_for("auto", "exported", "tesseract") == PAGE


def test_a_cover_in_strips_is_the_whole_scan():
    import pypdfium2 as pdfium
    from PIL import Image

    from rtlbook import pdf

    doc = pdfium.PdfDocument.new()
    page = doc.new_page(200, 400)  # the scan in strips fills its top 300 points, white paper under it
    for y, colour in ((100, "red"), (250, "blue")):  # two strips, each half the scan
        img = pdfium.PdfImage.new(doc)
        img.set_bitmap(pdfium.PdfBitmap.from_pil(Image.new("RGB", (200, 150), colour)))
        img.set_matrix(pdfium.PdfMatrix().scale(200, 150).translate(0, y))
        page.insert_obj(img)
    page.gen_content()
    data, kind = pdf.largest_image(doc, 0)
    cover = Image.open(__import__("io").BytesIO(data))
    assert kind == "image/jpeg" and cover.size == (round(200 * pdf.COVER_DPI / 72), round(300 * pdf.COVER_DPI / 72))
    assert cover.getpixel((10, 10))[2] > 200 and cover.getpixel((10, cover.height - 10))[0] > 200  # blue on top (PDF y counts up)


def test_a_cache_read_from_another_pdf_is_emptied(tmp_path):
    from rtlbook.pipeline import claim_cache

    cache = tmp_path / "pages"
    assert claim_cache(cache, "aaa") == 0  # a new cache: its PDF kept
    (cache / "0001.json").write_text("{}", encoding="utf-8")
    assert claim_cache(cache, "aaa") == 0 and (cache / "0001.json").exists()  # the same PDF: pages kept
    assert claim_cache(cache, "bbb") == 1 and not (cache / "0001.json").exists()  # another PDF: pages gone
    assert (cache / ".pdf-digest").read_text(encoding="utf-8").strip() == "bbb"


def test_a_cache_from_before_the_check_is_kept(tmp_path):
    from rtlbook.pipeline import claim_cache

    (tmp_path / "0001.json").write_text("{}", encoding="utf-8")
    assert claim_cache(tmp_path, "aaa") == 0 and (tmp_path / "0001.json").exists()


def test_an_unreadable_cached_page_is_read_again(tmp_path):
    from rtlbook.pipeline import _cached_page

    (tmp_path / "0001.json").write_text('{"number": 1,', encoding="utf-8")  # cut short by an interrupted run
    assert _cached_page(tmp_path / "0001.json") is None
    (tmp_path / "0002.json").write_text('{"number": 2, "route": "ocr", "lines": [], "new_field": 1}', encoding="utf-8")
    assert _cached_page(tmp_path / "0002.json") is None  # written by another version
    assert _cached_page(tmp_path / "0003.json") is None  # none
    (tmp_path / "0004.json").write_text('{"number": 4, "route": "ocr", "lines": []}', encoding="utf-8")
    assert _cached_page(tmp_path / "0004.json").number == 4


class Inline:  # the process pool, run in this process so a fake _process_page is used
    def __init__(self, *a, **k): pass
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def submit(self, fn, *args):
        from concurrent.futures import Future
        f = Future()
        try:
            f.set_result(fn(*args))
        except Exception as e:
            f.set_exception(e)
        return f


def test_extract_pages_caches_each_page_once(tmp_path, monkeypatch):
    import rtlbook.pipeline as pl
    from rtlbook.model import Page

    calls = []

    def fake(number, settings):
        calls.append(number)
        return Page(number, "ocr", settings=settings).to_dict()

    monkeypatch.setattr(pl, "_process_page", fake)
    monkeypatch.setattr(pl, "ProcessPoolExecutor", Inline)
    settings = pl.OcrSettings()
    pl.extract_pages(tmp_path / "x.pdf", [1, 2], tmp_path, settings, 1)
    assert calls == [1, 2] and not list(tmp_path.glob("*.tmp"))
    (tmp_path / "0002.json").write_text('{"number": 2,', encoding="utf-8")
    pl.extract_pages(tmp_path / "x.pdf", [1, 2], tmp_path, settings, 1)
    assert calls == [1, 2, 2]  # only the damaged page read again
    pl.extract_pages(tmp_path / "x.pdf", [1, 2], tmp_path, pl.OcrSettings(psm=6), 1)
    assert calls == [1, 2, 2, 1, 2]  # other settings: both


def test_a_failing_page_loses_no_other_page(tmp_path, monkeypatch):
    import pytest

    import rtlbook.pipeline as pl
    from rtlbook.model import Page

    def fake(number, settings):
        if number == 1:
            raise RuntimeError("page 1 can't be read")
        return Page(number, "ocr", settings=settings).to_dict()

    monkeypatch.setattr(pl, "_process_page", fake)
    monkeypatch.setattr(pl, "ProcessPoolExecutor", Inline)
    with pytest.raises(RuntimeError, match="page 1"):
        pl.extract_pages(tmp_path / "x.pdf", [1, 2, 3], tmp_path, pl.OcrSettings(), 1)
    assert sorted(f.name for f in tmp_path.glob("*.json")) == ["0002.json", "0003.json"]  # finished after it, kept


def test_a_container_s_cpu_quota_sets_the_pages_read_side_by_side(tmp_path, monkeypatch):
    """docker --cpus 2 on an 8-core machine: 2 pages at a time, not 8 crowding 2 CPUs; no quota: every CPU."""
    from rtlbook import pipeline

    quota = tmp_path / "cpu.max"
    monkeypatch.setattr(pipeline, "CPU_MAX", quota)
    monkeypatch.setattr(pipeline.os, "sched_getaffinity", lambda pid: set(range(8)), raising=False)
    quota.write_text("200000 100000\n")
    assert pipeline.cpus() == 2
    quota.write_text("max 100000\n")
    assert pipeline.cpus() == 8
    quota.write_text("50000 100000\n")  # half a CPU: still one page at a time
    assert pipeline.cpus() == 1
    quota.unlink()  # no cgroup v2 file (macOS, cgroup v1): the affinity alone
    assert pipeline.cpus() == 8


def test_a_page_is_read_through_a_finder_registered_in_the_slot(monkeypatch):
    """The finder slot: a finder made up here gives two lines (and a speck, dropped); each is cut out and read by the
    line reader (with LINE_PAD, the page's edge cutting it, or the finder's own `pad`), the finder named in the cache
    key and report.json; it gets the page binarized and as it was."""
    from PIL import Image

    import rtlbook.pipeline as pl
    from rtlbook import finders, readers

    class Boxes:
        name = "boxes 1.0"

        def __init__(self, lang, psm): pass

        def find(self, image, rule, gray=None):
            seen.append((image, gray))
            return [finders.FoundLine((10, 10, 200, 50)), finders.FoundLine((10, 60, 20, 62)),
                    finders.FoundLine((10, 100, 300, 140), ((150, 100, 300, 140), (10, 100, 140, 140)))]

    class Sizes:
        name = "sizes"

        def read(self, image):
            return f"{image.width}x{image.height}", 90.0

    monkeypatch.setitem(finders.FINDERS, "boxes", Boxes)
    monkeypatch.setitem(readers.READERS, "sizes", lambda lang: Sizes())
    monkeypatch.setattr(pl, "_READERS", {})
    monkeypatch.setattr(pl, "_FINDERS", {})
    settings = pl.OcrSettings(reader="sizes", finder="boxes")
    key = pl.cache_key(settings)
    assert key["finder"] == "boxes" and key["lines_found_by"] == "boxes 1.0" and key["read_by"] == "sizes"
    gray, binarized, seen = Image.new("L", (400, 200), 255), Image.new("L", (400, 200), 255), []
    stages: dict = {}
    lines = pl.read_lines(gray, binarized, key, stages=stages)
    assert [(ln.text, ln.bbox) for ln in lines] == [("212x56", (10, 10, 200, 50)), ("312x56", (10, 100, 300, 140))]
    assert set(stages) == {"find", "read"} and all(v >= 0 for v in stages.values())  # the finder and the reader apart
    assert seen[0][0] is binarized and seen[0][1] is gray  # the finder sees both pages; a detector, the unbinarized

    Boxes.pad = (0, 0)  # a finder's own margin around a cut line (its boxes already grown): none here
    monkeypatch.setattr(pl, "_FINDERS", {})
    assert [ln.text for ln in pl.read_lines(gray, binarized, key)] == ["190x40", "290x40"]


def test_the_default_finder_keeps_the_cache_keys_of_before(monkeypatch):
    """The default finder adds no key to the cache's, and the engine's names come out as they did before the finder
    slot (v0.19.0); only the OCR's revision changed since (2: the lines Tesseract's layout lost found again)."""
    import rtlbook.pipeline as pl
    from rtlbook import ocr, readers

    monkeypatch.setattr(ocr, "tesseract_version", lambda: "tesseract 5.3.0")
    monkeypatch.setattr(ocr, "models_digest", lambda lang: "7bad54865291")
    monkeypatch.setattr(readers.ParisaOCR, "model_name", classmethod(lambda cls, folder=None: cls.NAME))
    before = {"route": "ocr", "dpi": 300, "lang": "fas", "psm": 4, "binarize": True, "crop": 0.0, "revision": 2,
              "lines_found_by": "tesseract 5.3.0 fas", "tesseract_models": "7bad54865291"}
    assert pl.cache_key(pl.OcrSettings()) == {**before, "reader": "page",
                                               "read_by": "tesseract 5.3.0 fas, whole pages"}
    assert pl.cache_key(pl.OcrSettings(reader="tesseract")) == {**before, "reader": "tesseract",
                                                                "read_by": "tesseract 5.3.0 fas"}
    assert pl.cache_key(pl.OcrSettings(reader="parisaocr")) == {**before, "reader": "parisaocr",
                                                                "read_by": "parisaocr fa-0.1 onnx"}
    assert pl.cache_key(pl.OcrSettings(reader="page", finder="other")) == pl.cache_key(pl.OcrSettings())


def test_a_page_s_steps_are_timed_but_not_saved_and_not_in_its_cache_key():
    from rtlbook import conversion, regress as rg
    from rtlbook.model import Page

    page = Page(1, "ocr", 100, 100, settings={"reader": "x"}, seconds=1.5,
                stages={"prepare": 0.2, "find": 0.3, "read": 1.0})
    assert Page.from_dict(page.to_dict()).stages == page.stages  # kept in the cached page, beside its seconds
    assert Page.from_dict({k: v for k, v in page.to_dict().items() if k != "stages"}).stages == {}  # an older cache
    assert "stages" not in rg._page_json(page.to_dict())  # a saved page: no time, it differs every reading

    st = conversion.stage_seconds([{"prepare": 0.2, "find": 0.3, "read": 1.0}, {"prepare": 0.4, "find": 0.5, "read": 2.0}],
                                  after_ocr=8.0, pages=4)
    assert st == {"pages_timed": 2, "prepare": 0.3, "find": 0.4, "read": 1.5, "after_ocr": 2.0}  # two read, two cached
    assert conversion.stage_seconds([{"prepare": 0.2, "read": 1.0}], 1.0, 1)["find"] is None  # Tesseract's whole page
    assert conversion.stage_seconds([], 3.0, 3) == {"pages_timed": 0, "prepare": None, "find": None, "read": None,
                                                     "after_ocr": 1.0}  # every page from the cache
