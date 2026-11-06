from __future__ import annotations

import io

import pymupdf
from docx import Document as WordDocument

from app.services.document_processing import (
    extract_text,
    sanitize_filename,
    split_into_chunks,
)


def test_extracts_text_from_pdf_and_docx() -> None:
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_text((72, 72), "A handbook PDF contains searchable text.")
    pdf_bytes = pdf.tobytes()
    pdf.close()

    word = WordDocument()
    word.add_paragraph("A DOCX handbook contains searchable text.")
    docx_buffer = io.BytesIO()
    word.save(docx_buffer)

    assert "searchable text" in extract_text("handbook.pdf", pdf_bytes)
    assert "searchable text" in extract_text("handbook.docx", docx_buffer.getvalue())


def test_filename_and_chunks_are_safe_and_bounded() -> None:
    assert sanitize_filename(r"..\private\handbook.TXT") == "handbook.TXT"
    text = "alpha " * 800
    chunks = split_into_chunks(text)

    assert len(chunks) > 1
    assert all(len(chunk) <= 900 for chunk in chunks)
    assert chunks[0] in text
