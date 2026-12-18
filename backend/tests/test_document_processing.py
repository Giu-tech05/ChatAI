from io import BytesIO

from docx import Document
from openpyxl import Workbook
import pytest

from backend.app.services.document_processing import extract_document


def _text_pdf(contents: str) -> bytes:
    stream = (
        f"BT /F1 12 Tf 10 100 Td ({contents}) Tj ET".encode("ascii")
    )
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 300] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>"
        ),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        (
            f"<< /Length {len(stream)} >>\nstream\n".encode("ascii")
            + stream
            + b"\nendstream"
        ),
    ]
    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, object_data in enumerate(objects, start=1):
        offsets.append(len(output))
        output.extend(f"{index} 0 obj\n".encode("ascii"))
        output.extend(object_data)
        output.extend(b"\nendobj\n")
    xref_offset = len(output)
    output.extend(b"xref\n0 6\n0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    output.extend(
        (
            "trailer\n<< /Size 6 /Root 1 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n"
        ).encode("ascii")
    )
    return bytes(output)


def test_extracts_supported_document_formats_and_locations() -> None:
    pdf_text, pdf_chunks = extract_document(
        _text_pdf("certificate policy details"), ".pdf"
    )
    assert "certificate policy details" in pdf_text
    assert pdf_chunks[0].location == "Pagina 1"

    word = Document()
    word.add_paragraph("DOCX policy details")
    word_buffer = BytesIO()
    word.save(word_buffer)
    word_text, word_chunks = extract_document(word_buffer.getvalue(), ".docx")
    assert "DOCX policy details" in word_text
    assert word_chunks[0].location == "Paragrafo 1"

    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "Policy"
    worksheet["A1"] = "XLSX certificate details"
    workbook_buffer = BytesIO()
    workbook.save(workbook_buffer)
    workbook.close()
    sheet_text, sheet_chunks = extract_document(
        workbook_buffer.getvalue(), ".xlsx"
    )
    assert "XLSX certificate details" in sheet_text
    assert sheet_chunks[0].location == "Foglio Policy, celle A1:A1"

    text, text_chunks = extract_document(b"Plain text details\nSecond line", ".txt")
    assert "Plain text details" in text
    assert text_chunks[0].location == "Riga 1"


def test_extraction_rejects_text_over_the_configured_limit() -> None:
    with pytest.raises(ValueError, match="supera il limite di 4 caratteri"):
        extract_document(b"troppo lungo", ".txt", max_characters=4)
