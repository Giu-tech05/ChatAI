import re
import unicodedata
from dataclasses import dataclass
from math import ceil
from uuid import UUID

from sqlalchemy import and_, false, or_, select, true
from sqlalchemy.orm import Session, selectinload

from ..infrastructure.models import ContentDocument, DocumentCategory, DocumentChunk
from .document_processing import CHUNK_SIZE, _split_text


_TOKEN_PATTERN = re.compile(r"[^\W_]+", re.UNICODE)
_STOP_WORDS = {
    "che", "chi", "come", "con", "cosa", "dal", "dalla", "dalle", "dallo",
    "dei", "del", "della", "delle", "dello", "dentro", "dopo", "e", "gli",
    "i", "il", "in", "la", "le", "lo", "ma", "nei", "nel", "nella", "nelle",
    "nello", "o", "per", "quale", "quali", "quando", "quanto", "questa",
    "queste", "questi", "questo", "senza", "sopra", "su", "tra", "un", "una",
}
_DOCUMENT_REFERENCE_TERMS = {
    "allegata", "allegato", "allegati", "allegate", "documento",
    "documenti", "excel", "file", "foglio", "fogli", "pdf", "docx",
    "xlsx", "spreadsheet", "sheet", "workbook", "tabella", "tabelle",
    "txt",
}


@dataclass(frozen=True)
class RetrievedChunk:
    document: ContentDocument
    text: str
    location: str
    score: float


def _normalize(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value.casefold())
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def _query_terms(query: str) -> list[str]:
    return list(
        dict.fromkeys(
            term
            for term in _TOKEN_PATTERN.findall(_normalize(query))
            if len(term) > 2 and term not in _STOP_WORDS
        )
    )


def _is_document_query(query: str, documents: list[ContentDocument]) -> bool:
    normalized_query = _normalize(query)
    query_tokens = set(_TOKEN_PATTERN.findall(normalized_query))
    if query_tokens & _DOCUMENT_REFERENCE_TERMS:
        return True
    return any(
        _normalize(name) in normalized_query
        for document in documents
        for name in (
            document.title,
            document.original_name or "",
            document.source_name,
        )
        if name.strip()
    )


def retrieve_relevant_chunks(
    db: Session,
    query: str,
    *,
    document_ids: list[UUID] | None = None,
    category_ids: list[UUID] | None = None,
    conversation_id: UUID | None = None,
    limit: int = 5,
) -> list[RetrievedChunk]:
    terms = _query_terms(query)
    requested_document_ids = set(document_ids or [])
    if not terms and not requested_document_ids:
        return []

    statement = (
        select(ContentDocument)
        .options(
            selectinload(ContentDocument.categories),
            selectinload(ContentDocument.chunks),
        )
        .where(
            ContentDocument.status == "active",
            ContentDocument.processing_status == "ready",
        )
    )

    global_document_filters = []
    if document_ids is not None:
        if not document_ids:
            global_document_filters.append(false())
        else:
            global_document_filters.append(ContentDocument.id.in_(document_ids))
    if category_ids is not None:
        if not category_ids:
            global_document_filters.append(false())
        else:
            global_document_filters.append(
                ContentDocument.categories.any(
                    DocumentCategory.id.in_(category_ids)
                )
            )

    global_document_filter = (
        and_(*global_document_filters) if global_document_filters else true()
    )
    if conversation_id is None:
        statement = statement.where(
            ContentDocument.conversation_id.is_(None),
            global_document_filter,
        )
    else:
        statement = statement.where(
            or_(
                ContentDocument.conversation_id == conversation_id,
                and_(
                    ContentDocument.conversation_id.is_(None),
                    global_document_filter,
                ),
            )
        )

    documents = db.scalars(statement).unique().all()
    is_document_query = _is_document_query(query, documents)
    required_match_count = (
        1 if len(terms) <= 2 else max(2, ceil(len(terms) * 0.2))
    )
    matches: list[RetrievedChunk] = []
    for document in documents:
        if document.id in requested_document_ids:
            matches.append(
                RetrievedChunk(
                    document=document,
                    text=document.content or "",
                    location="Documento completo",
                    score=1.0,
                )
            )
            continue
        chunks = [
            (chunk.text, chunk.location)
            for chunk in sorted(document.chunks, key=lambda item: item.ordinal)
        ]
        if not chunks and document.content:
            chunks = [
                (chunk.text, chunk.location)
                for chunk in _split_text(document.content, "Documento")
            ]
        normalized_title = _normalize(
            " ".join(
                filter(
                    None,
                    (
                        document.title,
                        document.original_name,
                        document.source_name,
                    ),
                )
            )
        )
        for text, location in chunks:
            normalized_text = _normalize(text)
            matched_terms = sum(
                term in normalized_text or term in normalized_title
                for term in terms
            )
            if matched_terms < required_match_count:
                continue
            matches.append(
                RetrievedChunk(
                    document=document,
                    text=text[:CHUNK_SIZE],
                    location=location,
                    score=matched_terms / len(terms),
                )
            )

    if is_document_query and conversation_id is not None:
        attachment_documents = [
            document
            for document in documents
            if document.conversation_id == conversation_id
        ]
        attachment_ids = {document.id for document in attachment_documents}
        matches = [
            match
            for match in matches
            if match.document.id not in attachment_ids
        ]
        matches.extend(
            RetrievedChunk(
                document=document,
                text=document.content or "",
                location="Documento completo",
                score=1.0,
            )
            for document in attachment_documents
        )

    matches.sort(
        key=lambda item: (
            is_document_query
            and item.document.conversation_id == conversation_id,
            item.score,
            item.document.updated_at,
            item.document.title.casefold(),
        ),
        reverse=True,
    )
    priority_matches = [
        match
        for match in matches
        if match.document.id in requested_document_ids
        or (
            is_document_query
            and conversation_id is not None
            and match.document.conversation_id == conversation_id
        )
    ]
    priority_document_ids = {
        match.document.id for match in priority_matches
    }
    other_matches = [
        match
        for match in matches
        if match.document.id not in priority_document_ids
    ]
    return priority_matches + other_matches[
        : max(0, limit - len(priority_matches))
    ]
