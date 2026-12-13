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
