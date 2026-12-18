import hashlib
import json
import logging
import mimetypes
from datetime import date
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from sqlalchemy import Text, cast, func, or_, select
from sqlalchemy.orm import Session, selectinload

from ..domain.schemas import (
    DocumentListRead,
    DocumentRead,
    DocumentUpdate,
)
from ..infrastructure.database import get_db
from ..infrastructure.models import (
    ContentDocument,
    DocumentCategory,
    DocumentRevision,
    Message,
    User,
    utc_now,
)
from ..security import require_roles
from ..services.audit import add_audit_event
from ..services.document_categories import resolve_document_categories
from ..services.document_files import (
    read_validated_upload,
    safe_storage_path,
    store_upload,
)
from ..services.document_processing import process_document
from ..services.document_search import retrieve_relevant_chunks


logger = logging.getLogger(__name__)
router = APIRouter(tags=["documents"])
document_manager = require_roles("content_manager", "administrator")
authenticated_user = require_roles(
    "user", "content_manager", "moderator", "administrator"
)

MAX_PAGE_SIZE = 200


def _visible_document(
    db: Session, document_id: UUID, actor: User
) -> ContentDocument:
    document = db.scalar(
        select(ContentDocument)
        .options(selectinload(ContentDocument.categories))
        .where(
            ContentDocument.id == document_id,
            ContentDocument.conversation_id.is_(None),
        )
    )
    if document is None or (
        document.status != "active"
        and actor.role not in {"content_manager", "administrator"}
    ):
        raise HTTPException(status_code=404, detail="Documento non trovato.")
    return document


def _document_response(
    document: ContentDocument, actor: User
) -> DocumentRead:
    response = DocumentRead.model_validate(document)
    if (
        response.error_detail
        and actor.role not in {"content_manager", "administrator"}
    ):
        return response.model_copy(
            update={"error_detail": "L'elaborazione del documento non è riuscita."}
        )
    return response


@router.get("/documents", response_model=DocumentListRead)
def list_documents(
    actor: Annotated[User, Depends(authenticated_user)],
    db: Annotated[Session, Depends(get_db)],
    search: str | None = Query(default=None, max_length=200),
    category_id: UUID | None = None,
    mime_type: str | None = None,
    processing_status: str | None = Query(
        default=None, pattern="^(uploaded|processing|ready|error)$"
    ),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=MAX_PAGE_SIZE),
) -> DocumentListRead:
    statement = (
        select(ContentDocument)
        .options(selectinload(ContentDocument.categories))
        .where(
            ContentDocument.status == "active",
            ContentDocument.conversation_id.is_(None),
        )
    )
    if search:
        pattern = f"%{search.strip()}%"
        statement = statement.where(
            or_(
                ContentDocument.title.ilike(pattern),
                ContentDocument.original_name.ilike(pattern),
                ContentDocument.description.ilike(pattern),
                ContentDocument.document_author.ilike(pattern),
                ContentDocument.category.ilike(pattern),
                cast(ContentDocument.tags, Text).ilike(pattern),
            )
        )
    if category_id is not None:
        statement = statement.join(ContentDocument.categories).where(
            DocumentCategory.id == category_id
        )
    if mime_type:
        statement = statement.where(ContentDocument.mime_type == mime_type)
    if processing_status:
        statement = statement.where(
            ContentDocument.processing_status == processing_status
        )

    count_statement = select(func.count()).select_from(statement.order_by(None).subquery())
    total = db.scalar(count_statement) or 0
    documents = list(
        db.scalars(
            statement.order_by(ContentDocument.updated_at.desc())
            .offset(offset)
            .limit(limit)
        ).unique().all()
    )
    return DocumentListRead(
        items=[_document_response(document, actor) for document in documents],
        total=total,
        offset=offset,
        limit=limit,
    )


@router.post(
    "/documents",
    response_model=DocumentRead,
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_document(
    background_tasks: BackgroundTasks,
    actor: Annotated[User, Depends(document_manager)],
    db: Annotated[Session, Depends(get_db)],
    file: Annotated[UploadFile, File()],
    title: Annotated[str | None, Form(max_length=240)] = None,
    description: Annotated[str | None, Form(max_length=5000)] = None,
    document_author: Annotated[str | None, Form(max_length=240)] = None,
    document_date: Annotated[date | None, Form()] = None,
    tags: Annotated[str, Form(max_length=6000)] = "[]",
    category_ids: Annotated[list[UUID] | None, Form()] = None,
) -> ContentDocument:
    original_name, extension, expected_mime, contents = (
        await read_validated_upload(file)
    )
    try:
        parsed_tags = json.loads(tags)
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Il campo tags deve contenere una lista JSON.",
        ) from exc
    if (
        not isinstance(parsed_tags, list)
        or len(parsed_tags) > 50
        or any(
            not isinstance(tag, str)
            or not tag.strip()
            or len(tag) > 100
            for tag in parsed_tags
        )
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Il campo tags deve contenere solo stringhe non vuote.",
        )

    categories = resolve_document_categories(db, category_ids)
    document_title = (title or Path(original_name).stem).strip()
    if not document_title:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Il titolo del documento non puo' essere vuoto.",
        )
    internal_name, storage_path = store_upload(contents, extension)

    document = ContentDocument(
        title=document_title,
        category=categories[0].name,
        source_name=original_name,
        content="",
        original_name=original_name,
        mime_type=expected_mime,
        size_bytes=len(contents),
        content_hash=hashlib.sha256(contents).hexdigest(),
        storage_key=internal_name,
        processing_status="uploaded",
        description=description.strip() if description else None,
        document_author=document_author.strip() if document_author else None,
        document_date=document_date,
        tags=list(dict.fromkeys(tag.strip() for tag in parsed_tags)),
        status="active",
        created_by_user_id=actor.id,
        updated_by_user_id=actor.id,
        categories=categories,
    )
    db.add(document)
    try:
        db.flush()
        add_audit_event(
            db,
            actor=actor,
            action="document.uploaded",
            resource_type="document",
            resource_id=document.id,
            details={
                "original_name": original_name,
                "mime_type": expected_mime,
                "size_bytes": len(contents),
            },
        )
        db.commit()
        db.refresh(document)
    except Exception:
        db.rollback()
        try:
            storage_path.unlink(missing_ok=True)
        except OSError:
            logger.exception("Could not remove uncommitted uploaded document")
        raise

    background_tasks.add_task(process_document, document.id, db.get_bind())
    return document


@router.get("/documents/{document_id}", response_model=DocumentRead)
def get_document(
    document_id: UUID,
    actor: Annotated[User, Depends(authenticated_user)],
    db: Annotated[Session, Depends(get_db)],
) -> DocumentRead:
    return _document_response(
        _visible_document(db, document_id, actor),
        actor,
    )


@router.patch("/documents/{document_id}", response_model=DocumentRead)
def update_document(
    document_id: UUID,
    data: DocumentUpdate,
    actor: Annotated[User, Depends(document_manager)],
    db: Annotated[Session, Depends(get_db)],
) -> ContentDocument:
    document = _visible_document(db, document_id, actor)
    if document.status != "active":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ripristina il documento prima di modificarlo.",
        )
    changes = data.model_dump(exclude_unset=True)
    category_ids = changes.pop("category_ids", None)
    if category_ids is not None:
        categories = resolve_document_categories(db, category_ids)
        document.categories = categories
        document.category = categories[0].name

    previous_revision = DocumentRevision(
        document_id=document.id,
        version=document.version,
        title=document.title,
        category=document.category,
        source_name=document.source_name,
        content=document.content,
        changed_by_user_id=actor.id,
    )
    db.add(previous_revision)
    for field, value in changes.items():
        setattr(document, field, value)
    document.version += 1
    document.updated_by_user_id = actor.id
    add_audit_event(
        db,
        actor=actor,
        action="document.metadata_updated",
        resource_type="document",
        resource_id=document.id,
        details={"fields": sorted(changes)},
    )
    db.commit()
    db.refresh(document)
    return document


@router.get("/documents/{document_id}/content")
def download_document(
    document_id: UUID,
    actor: Annotated[User, Depends(authenticated_user)],
    db: Annotated[Session, Depends(get_db)],
) -> FileResponse:
    document = _visible_document(db, document_id, actor)
    if document.storage_key is None or document.original_name is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Il file originale non è disponibile.",
        )
    storage_path = safe_storage_path(document.storage_key)
    if not storage_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Il file originale non è presente nello storage.",
        )
    return FileResponse(
        storage_path,
        media_type=document.mime_type or mimetypes.guess_type(document.original_name)[0],
        filename=document.original_name,
        content_disposition_type="attachment",
    )


@router.put(
    "/documents/{document_id}/file",
    response_model=DocumentRead,
    status_code=status.HTTP_202_ACCEPTED,
)
async def replace_document_file(
    document_id: UUID,
    background_tasks: BackgroundTasks,
    actor: Annotated[User, Depends(document_manager)],
    db: Annotated[Session, Depends(get_db)],
    file: Annotated[UploadFile, File()],
) -> ContentDocument:
    document = _visible_document(db, document_id, actor)
    if document.status != "active":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ripristina il documento prima di sostituire il file.",
        )

    original_name, extension, expected_mime, contents = (
        await read_validated_upload(file)
    )
    internal_name, new_storage_path = store_upload(contents, extension)
    old_storage_path = (
        safe_storage_path(document.storage_key)
        if document.storage_key is not None
        else None
    )
    db.add(
        DocumentRevision(
            document_id=document.id,
            version=document.version,
            title=document.title,
            category=document.category,
            source_name=document.source_name,
            content=document.content,
            changed_by_user_id=actor.id,
        )
    )
    document.original_name = original_name
    document.source_name = original_name
    document.mime_type = expected_mime
    document.size_bytes = len(contents)
    document.content_hash = hashlib.sha256(contents).hexdigest()
    document.storage_key = internal_name
    document.processing_status = "uploaded"
    document.error_detail = None
    document.content = ""
    document.version += 1
    document.updated_by_user_id = actor.id
    add_audit_event(
        db,
        actor=actor,
        action="document.file_replaced",
        resource_type="document",
        resource_id=document.id,
        details={
            "original_name": original_name,
            "mime_type": expected_mime,
            "size_bytes": len(contents),
        },
    )
    try:
        db.commit()
        db.refresh(document)
    except Exception:
        db.rollback()
        try:
            new_storage_path.unlink(missing_ok=True)
        except OSError:
            logger.exception("Could not remove uncommitted replacement file")
        raise

    if old_storage_path is not None and old_storage_path != new_storage_path:
        try:
            old_storage_path.unlink(missing_ok=True)
        except OSError as exc:
            logger.exception(
                "Replacement succeeded but old file cleanup failed for %s",
                document_id,
            )
            process_document(document.id, db.get_bind())
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="File sostituito ma il file precedente non è stato eliminato.",
            ) from exc
    background_tasks.add_task(process_document, document.id, db.get_bind())
    return document


@router.post(
    "/documents/{document_id}/reindex",
    response_model=DocumentRead,
    status_code=status.HTTP_202_ACCEPTED,
)
def reindex_document(
    document_id: UUID,
    background_tasks: BackgroundTasks,
    actor: Annotated[User, Depends(document_manager)],
    db: Annotated[Session, Depends(get_db)],
) -> ContentDocument:
    document = _visible_document(db, document_id, actor)
    if document.storage_key is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Il documento non ha un file originale da reindicizzare.",
        )
    document.processing_status = "uploaded"
    document.error_detail = None
    document.updated_by_user_id = actor.id
    add_audit_event(
        db,
        actor=actor,
        action="document.reindex_requested",
        resource_type="document",
        resource_id=document.id,
    )
    db.commit()
    db.refresh(document)
    background_tasks.add_task(process_document, document.id, db.get_bind())
    return document


@router.delete(
    "/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_document(
    document_id: UUID,
    actor: Annotated[User, Depends(document_manager)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    document = _visible_document(db, document_id, actor)
    storage_path = (
        safe_storage_path(document.storage_key)
        if document.storage_key is not None
        else None
    )
    add_audit_event(
        db,
        actor=actor,
        action="document.deleted",
        resource_type="document",
        resource_id=document.id,
        details={"original_name": document.original_name},
    )
    db.delete(document)
    db.commit()
    if storage_path is not None:
        try:
            storage_path.unlink(missing_ok=True)
        except OSError as exc:
            logger.exception(
                "Document row deleted but storage cleanup failed for %s",
                document_id,
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Documento rimosso dal database ma file non eliminato dallo storage.",
            ) from exc


@router.post(
    "/documents/{document_id}/revoke",
    response_model=DocumentRead,
)
def revoke_document(
    document_id: UUID,
    actor: Annotated[User, Depends(document_manager)],
    db: Annotated[Session, Depends(get_db)],
) -> ContentDocument:
    document = _visible_document(db, document_id, actor)
    document.status = "revoked"
    document.revoked_at = utc_now()
    document.updated_by_user_id = actor.id
    add_audit_event(
        db,
        actor=actor,
        action="document.revoked",
        resource_type="document",
        resource_id=document.id,
    )
    db.commit()
    db.refresh(document)
    return document


@router.post(
    "/documents/{document_id}/restore",
    response_model=DocumentRead,
)
def restore_document(
    document_id: UUID,
    actor: Annotated[User, Depends(document_manager)],
    db: Annotated[Session, Depends(get_db)],
) -> ContentDocument:
    document = _visible_document(db, document_id, actor)
    document.status = "active"
    document.revoked_at = None
    document.updated_by_user_id = actor.id
    add_audit_event(
        db,
        actor=actor,
        action="document.restored",
        resource_type="document",
        resource_id=document.id,
    )
    db.commit()
    db.refresh(document)
    return document


@router.get("/search")
def search_documents_and_conversations(
    query: Annotated[str, Query(min_length=2, max_length=200)],
    actor: Annotated[User, Depends(authenticated_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, list[dict[str, object]]]:
    document_matches = retrieve_relevant_chunks(db, query, limit=10)
    message_statement = (
        select(Message)
        .join(Message.conversation)
        .where(Message.content.ilike(f"%{query.strip()}%"))
        .order_by(Message.created_at.desc())
        .limit(50)
    )
    if actor.role != "administrator":
        message_statement = message_statement.where(
            Message.conversation.has(owner_user_id=actor.id)
        )
    messages = db.scalars(message_statement).all()
    return {
        "documents": [
            {
                "document_id": str(item.document.id),
                "title": item.document.title,
                "excerpt": item.text[:280],
                "location": item.location,
            }
            for item in document_matches
        ],
        "messages": [
            {
                "message_id": str(message.id),
                "conversation_id": str(message.conversation_id),
                "role": message.role,
                "content": message.content,
                "created_at": message.created_at.isoformat(),
            }
            for message in messages
        ],
    }
