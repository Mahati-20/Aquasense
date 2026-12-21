from io import BytesIO

from pypdf import PdfReader

from aquasense.reports import generate_pdf_report
from aquasense.standards import PARAMETERS


def test_embedded_multilingual_station_names():
    stations = ["River यमुना जल गुणवत्ता", "Lake 长江水质监测站", "Café µ °", "दिल्ली" * 15]
    rows = [dict(zip(PARAMETERS, [7, 20, 8, 1, 240]), station=name,
                 timestamp="2026-01-01T00:00:00Z") for name in stations]
    pdf = PdfReader(BytesIO(generate_pdf_report(rows)), strict=True)
    text = " ".join(page.extract_text() for page in pdf.pages)
    assert all(token in text for token in ["River", "जल", "长江水质监测站", "Café", "µ", "°"])
    streams = b"".join(page.get_contents().get_data() for page in pdf.pages)
    assert "गुणवत्ता".encode("utf-16-be").hex().encode() in streams
    embedded = {str(font["/BaseFont"]) for page in pdf.pages
                for ref in page["/Resources"]["/Font"].get_object().values()
                if "/FontDescriptor" in (font := ref.get_object())
                and "/FontFile2" in font["/FontDescriptor"]}
    assert any("Devanagari" in name for name in embedded)
    assert any("SansSC" in name for name in embedded)
    for index, page in enumerate(pdf.pages, 1):
        assert f"Page {index}" in page.extract_text()


def test_hindi_ligatures_map_to_logical_characters():
    # Include another conjunct first so the test cannot depend on a private glyph ID.
    station = "क्षेत्र नदी दिल्ली यमुना जल गुणवत्ता"
    row = dict(zip(PARAMETERS, [7, 19, 6, 1, 333]), station=station, timestamp="2026-01-01")
    pdf = PdfReader(BytesIO(generate_pdf_report([row])), strict=True)
    words = " ".join(page.extract_text() for page in pdf.pages).split()
    assert words.count("गुणवत्ता") == 2  # station list and detail table
    assert all(words.count(word) == 2 for word in ("क्षेत्र", "नदी", "दिल्ली"))
    assert "गुणवत्ताा" not in words
    maps = [font["/ToUnicode"].get_data() for page in pdf.pages
            for ref in page["/Resources"]["/Font"].get_object().values()
            if "Devanagari" in (font := ref.get_object())["/BaseFont"]]
    assert any(b"<0924094D0924>" in cmap.upper() for cmap in maps)
