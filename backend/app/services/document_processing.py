import logging
import zipfile
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from uuid import UUID

from docx import Document as WordDocument
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from pypdf import PdfReader
from sqlalchemy import delete, Engine
from sqlalchemy.orm import sessionmaker

from ..infrastructure.database import SessionLocal
from ..infrastructure.models import ContentDocument, DocumentChunk
from ..infrastructure.settings import settings


logger = logging.getLogger(__name__)
CHUNK_SIZE = 1200
CHUNK_OVERLAP = 120


@dataclass(frozen=True)
class ExtractedChunk:
    text: str
    location: str


def _split_text(text: str, location: str) -> list[ExtractedChunk]:
    normalized = " ".join(text.split())
    if not normalized:
        return []

    chunks: list[ExtractedChunk] = []
    start = 0
    while start < len(normalized):
        end = min(start + CHUNK_SIZE, len(normalized))
        if end < len(normalized):
            boundary = normalized.rfind(" ", start, end)
            if boundary > start:
                end = boundary
        chunks.append(ExtractedChunk(normalized[start:end], location))
        if end == len(normalized):
            break
        start = max(start + 1, end - CHUNK_OVERLAP)
    return chunks


def extract_document(
    contents: bytes,
    extension: str,
    *,
    max_characters: int | None = None,
) -> tuple[str, list[ExtractedChunk]]:
    source_segments: list[tuple[str, str]] = []
    extracted_characters = 0

    def add_segment(text: str, location: str) -> None:
        nonlocal extracted_characters
        normalized = " ".join(text.split())
        if not normalized:
            return
        segment_size = len(normalized) + (2 if source_segments else 0)
        if (
            max_characters is not None
            and extracted_characters + segment_size > max_characters
        ):
            raise ValueError(
                "Il testo estratto supera il limite di "
                f"{max_characters} caratteri. Dividi il documento in file più piccoli."
            )
        source_segments.append((text, location))
        extracted_characters += segment_size

    if extension == ".pdf":
        reader = PdfReader(BytesIO(contents), strict=True)
        for page_number, page in enumerate(reader.pages, start=1):
            add_segment(page.extract_text() or "", f"Pagina {page_number}")
    elif extension == ".docx":
        with zipfile.ZipFile(BytesIO(contents)) as archive:
            if "[Content_Types].xml" not in archive.namelist():
                raise ValueError("Il file DOCX non contiene i metadati OOXML richiesti.")
        document = WordDocument(BytesIO(contents))
        for index, paragraph in enumerate(document.paragraphs, start=1):
            add_segment(paragraph.text, f"Paragrafo {index}")
        for table_index, table in enumerate(document.tables, start=1):
            for row_index, row in enumerate(table.rows, start=1):
                row_text = " | ".join(
                    cell.text.strip() for cell in row.cells if cell.text.strip()
                )
                add_segment(row_text, f"Tabella {table_index}, riga {row_index}")
    elif extension == ".xlsx":
        with zipfile.ZipFile(BytesIO(contents)) as archive:
            names = archive.namelist()
            if "xl/workbook.xml" not in names or not any(
                name.startswith("xl/worksheets/") for name in names
            ):
                raise ValueError("Il file XLSX non contiene una cartella di lavoro valida.")
        workbook = load_workbook(BytesIO(contents), read_only=True, data_only=True)
        try:
            for worksheet in workbook.worksheets:
                for row_index, row in enumerate(
                    worksheet.iter_rows(values_only=False), start=1
                ):
                    values = [
                        (cell.column, str(cell.value).strip())
                        for cell in row
                        if cell.value is not None and str(cell.value).strip()
                    ]
                    if not values:
                        continue
                    row_text = " | ".join(
                        f"{get_column_letter(column)}: {value}"
                        for column, value in values
                    )
                    add_segment(
                        row_text,
                        f"Foglio {worksheet.title}, celle "
                        f"{get_column_letter(values[0][0])}{row_index}:"
                        f"{get_column_letter(values[-1][0])}{row_index}",
                    )
        finally:
            workbook.close()
    elif extension == ".txt":
        text = contents.decode("utf-8-sig", errors="strict")
        for line_number, line in enumerate(text.splitlines(), start=1):
            add_segment(line, f"Riga {line_number}")
    else:
        raise ValueError("Formato documento non supportato.")

    chunks = [
        chunk
        for text, location in source_segments
        for chunk in _split_text(text, location)
    ]
    if not chunks:
        raise ValueError("Non è stato possibile estrarre testo dal documento.")
    full_text = "\n\n".join(
        " ".join(text.split()) for text, _ in source_segments if text.strip()
    )
    return full_text, chunks


def process_document(document_id: UUID, bind: Engine | None = None) -> None:
    factory = (
        sessionmaker(bind=bind, expire_on_commit=False)
        if bind is not None
        else SessionLocal
    )
    with factory() as db:
        document = db.get(ContentDocument, document_id)
        if document is None or document.storage_key is None:
            return

        document.processing_status = "processing"
        document.error_detail = None
        db.commit()
        try:
            storage_key = Path(document.storage_key)
            if storage_key.name != str(storage_key):
                raise ValueError("Il riferimento interno al file non è valido.")
            storage_path = settings.document_storage_dir.resolve() / storage_key
            contents = storage_path.read_bytes()
            extension = Path(document.original_name or "").suffix.lower()
            full_text, chunks = extract_document(
                contents,
                extension,
                max_characters=settings.max_document_text_characters,
            )
            db.execute(
                delete(DocumentChunk).where(
                    DocumentChunk.document_id == document.id
                )
            )
            db.add_all(
                [
                    DocumentChunk(
                        document_id=document.id,
                        text=chunk.text,
                        location=chunk.location,
                        ordinal=index,
                    )
                    for index, chunk in enumerate(chunks)
                ]
            )
            document.content = full_text
            document.processing_status = "ready"
            document.error_detail = None
            db.commit()
        except Exception as exc:
            logger.exception("Document processing failed for %s", document_id)
            db.rollback()
            failed_document = db.get(ContentDocument, document_id)
            if failed_document is not None:
                failed_document.processing_status = "error"
                failed_document.error_detail = (
                    f"{type(exc).__name__}: {exc}"
                )[:1000]
                db.commit()
