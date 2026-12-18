import io
import logging
import zipfile
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile, status
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from ..infrastructure.settings import settings


logger = logging.getLogger(__name__)

SUPPORTED_MIME_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".txt": "text/plain",
}


def safe_storage_path(storage_key: str) -> Path:
    key_path = Path(storage_key)
    if key_path.name != storage_key:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Riferimento interno al documento non valido.",
        )
    storage_root = settings.document_storage_dir.resolve()
    return storage_root / key_path


def _validate_file(filename: str, content_type: str, contents: bytes) -> tuple[str, str]:
    extension = Path(filename).suffix.lower()
    expected_mime = SUPPORTED_MIME_TYPES.get(extension)
    if expected_mime is None:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Formato non supportato. Usa PDF, DOCX, XLSX o TXT.",
        )
    declared_mime = content_type.partition(";")[0].strip().lower()
    if declared_mime not in {"", "application/octet-stream", expected_mime}:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Il tipo MIME non corrisponde al formato del file.",
        )

    try:
        if extension == ".pdf":
            reader = PdfReader(io.BytesIO(contents), strict=True)
            valid = contents.startswith(b"%PDF-") and not reader.is_encrypted
            valid = valid and len(reader.pages) > 0
        elif extension in {".docx", ".xlsx"}:
            with zipfile.ZipFile(io.BytesIO(contents)) as archive:
                names = set(archive.namelist())
                valid = archive.testzip() is None
            required_parts = (
                {"[Content_Types].xml", "word/document.xml"}
                if extension == ".docx"
                else {"[Content_Types].xml", "xl/workbook.xml"}
            )
            valid = valid and required_parts.issubset(names)
            if extension == ".xlsx":
                valid = valid and any(
                    name.startswith("xl/worksheets/") for name in names
                )
        else:
            contents.decode("utf-8-sig", errors="strict")
            valid = b"\x00" not in contents
    except (
        UnicodeDecodeError,
        zipfile.BadZipFile,
        PdfReadError,
        ValueError,
        EOFError,
    ):
        valid = False

    if not valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Il contenuto del file non è valido per il formato dichiarato.",
        )
    return extension, expected_mime


async def read_validated_upload(
    file: UploadFile,
) -> tuple[str, str, str, bytes]:
    original_name = (file.filename or "").replace("\\", "/").rsplit("/", 1)[-1]
    if not original_name or len(original_name) > 500:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Nome file mancante o troppo lungo.",
        )
    contents = await file.read(settings.max_upload_size_bytes + 1)
    if len(contents) > settings.max_upload_size_bytes:
        max_size_mib = settings.max_upload_size_bytes / (1024 * 1024)
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=(
                f"Il file supera il limite configurato di {max_size_mib:g} MiB."
            ),
        )
    extension, expected_mime = _validate_file(
        original_name, file.content_type or "", contents
    )
    return original_name, extension, expected_mime, contents


def store_upload(contents: bytes, extension: str) -> tuple[str, Path]:
    internal_name = f"{uuid4().hex}{extension}"
    storage_path = safe_storage_path(internal_name)
    storage_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        storage_path.write_bytes(contents)
    except OSError as exc:
        logger.exception("Could not save uploaded document")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Impossibile salvare il file nella directory configurata.",
        ) from exc
    return internal_name, storage_path
