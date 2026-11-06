from __future__ import annotations

import io
import re
import zipfile
from pathlib import PurePosixPath

import pymupdf
from docx import Document as WordDocument

from app.core.settings import get_settings

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}
MAX_EXTRACTED_CHARACTERS = 5_000_000
MAX_DOCX_UNCOMPRESSED_BYTES = 100 * 1024 * 1024


def sanitize_filename(filename: str | None) -> str:
    if not filename:
        raise ValueError("a filename is required")
    normalized = filename.replace("\\", "/")
    name = PurePosixPath(normalized).name
    name = "".join(char for char in name if char.isprintable()).strip()
    if not name or name in {".", ".."}:
        raise ValueError("invalid filename")
    name = name[:255]
    if PurePosixPath(name).suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise ValueError("supported file types are PDF, DOCX, TXT, and Markdown")
    return name


def _normalize_text(value: str) -> str:
    value = value.replace("\x00", " ")
    value = re.sub(r"[ \t]+\n", "\n", value)
    value = re.sub(r"\n{3,}", "\n\n", value)
    value = re.sub(r"[ \t]{2,}", " ", value)
    return value.strip()


def extract_text(filename: str, content: bytes) -> str:
    extension = PurePosixPath(filename).suffix.lower()
    if extension in {".txt", ".md"}:
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise ValueError("text documents must be valid UTF-8") from error
    elif extension == ".pdf":
        if not content.startswith(b"%PDF-"):
            raise ValueError("file content is not a valid PDF")
        try:
            with pymupdf.open(stream=content, filetype="pdf") as pdf:
                if pdf.is_encrypted:
                    raise ValueError("encrypted PDFs are not supported")
                if pdf.page_count > 1000:
                    raise ValueError("PDF documents cannot exceed 1000 pages")
                text = "\n\n".join(page.get_text() for page in pdf)
        except pymupdf.FileDataError as error:
            raise ValueError("file content is not a readable PDF") from error
    elif extension == ".docx":
        if not content.startswith(b"PK"):
            raise ValueError("file content is not a valid DOCX document")
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as archive:
                uncompressed_size = sum(item.file_size for item in archive.infolist())
                if uncompressed_size > MAX_DOCX_UNCOMPRESSED_BYTES:
                    raise ValueError("DOCX expands beyond the supported size")
                if "word/document.xml" not in archive.namelist():
                    raise ValueError("file content is not a valid DOCX document")
            document = WordDocument(io.BytesIO(content))
            paragraphs = [paragraph.text for paragraph in document.paragraphs]
            for table in document.tables:
                paragraphs.extend(
                    " | ".join(cell.text for cell in row.cells) for row in table.rows
                )
            text = "\n".join(paragraphs)
        except (zipfile.BadZipFile, KeyError) as error:
            raise ValueError("file content is not a readable DOCX document") from error
    else:
        raise ValueError("unsupported document type")

    text = _normalize_text(text)
    if not text:
        raise ValueError("document contains no extractable text")
    if len(text) > MAX_EXTRACTED_CHARACTERS:
        raise ValueError("extracted document text exceeds the supported size")
    return text


def split_into_chunks(text: str) -> list[str]:
    settings = get_settings()
    size = settings.chunk_size
    overlap = settings.chunk_overlap
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            boundary = text.rfind(" ", start + size // 2, end)
            if boundary > start:
                end = boundary
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(text):
            break
        start = max(start + 1, end - overlap)
    return chunks
