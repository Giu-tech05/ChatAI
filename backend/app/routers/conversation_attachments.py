import hashlib
import logging
import mimetypes
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    HTTPException,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..domain.schemas import DocumentRead
from ..infrastructure.database import get_db
from ..infrastructure.models import ContentDocument, Conversation, User, utc_now
from ..security import require_roles
from ..services.audit import add_audit_event
from ..services.document_files import (
    read_validated_upload,
    safe_storage_path,
    store_upload,
)
from ..services.document_processing import process_document


logger = logging.getLogger(__name__)
router = APIRouter(tags=["conversation attachments"])
authenticated_user = require_roles(
    "user", "content_manager", "moderator", "administrator"
)


def _get_conversation(
    db: Session, conversation_id: UUID, actor: User, *, allow_archived: bool = True
) -> Conversation:
    conversation = db.get(Conversation, conversation_id)
    if conversation is None or (
        conversation.owner_user_id != actor.id
        and actor.role != "administrator"
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )
    if not allow_archived and conversation.archived_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot modify attachments in an archived conversation.",
        )
    return conversation


def _get_attachment(
    db: Session, conversation_id: UUID, document_id: UUID
) -> ContentDocument:
    document = db.scalar(
        select(ContentDocument)
        .options(selectinload(ContentDocument.categories))
        .where(
            ContentDocument.id == document_id,
            ContentDocument.conversation_id == conversation_id,
        )
    )
    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Allegato non trovato.",
        )
    return document


def _attachment_response(document: ContentDocument) -> DocumentRead:
    response = DocumentRead.model_validate(document)
    if response.error_detail:
        return response.model_copy(
            update={
                "error_detail": (
                    "Il file non è stato elaborato. Verifica che il formato sia "
                    "valido e, se il testo è lungo, dividilo in file più piccoli."
                )
            }
        )
    return response


@router.get(
    "/conversations/{conversation_id}/attachments",
    response_model=list[DocumentRead],
)
def list_conversation_attachments(
    conversation_id: UUID,
    actor: Annotated[User, Depends(authenticated_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[DocumentRead]:
    _get_conversation(db, conversation_id, actor)
    documents = db.scalars(
        select(ContentDocument)
        .options(selectinload(ContentDocument.categories))
        .where(ContentDocument.conversation_id == conversation_id)
        .order_by(ContentDocument.created_at.desc())
    ).all()
    return [_attachment_response(document) for document in documents]


@router.post(
    "/conversations/{conversation_id}/attachments",
    response_model=DocumentRead,
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_conversation_attachment(
    conversation_id: UUID,
    background_tasks: BackgroundTasks,
    actor: Annotated[User, Depends(authenticated_user)],
    db: Annotated[Session, Depends(get_db)],
    file: Annotated[UploadFile, File()],
) -> DocumentRead:
    _get_conversation(db, conversation_id, actor, allow_archived=False)
    original_name, extension, expected_mime, contents = (
        await read_validated_upload(file)
    )
    internal_name, storage_path = store_upload(contents, extension)
    now = utc_now()
    document = ContentDocument(
        title=Path(original_name).stem.strip() or original_name,
        category="Allegato chat",
        source_name=original_name,
        content="",
        original_name=original_name,
        mime_type=expected_mime,
        size_bytes=len(contents),
        content_hash=hashlib.sha256(contents).hexdigest(),
        storage_key=internal_name,
        conversation_id=conversation_id,
        processing_status="uploaded",
        status="active",
        created_by_user_id=actor.id,
        updated_by_user_id=actor.id,
        created_at=now,
        updated_at=now,
    )
    db.add(document)
    try:
        db.flush()
        add_audit_event(
            db,
            actor=actor,
            action="chat.attachment_uploaded",
            resource_type="document",
            resource_id=document.id,
            details={
                "conversation_id": str(conversation_id),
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
            logger.exception("Could not remove uncommitted chat attachment")
        raise

    background_tasks.add_task(process_document, document.id, db.get_bind())
    return _attachment_response(document)


@router.get(
    "/conversations/{conversation_id}/attachments/{document_id}/content"
)
def download_conversation_attachment(
    conversation_id: UUID,
    document_id: UUID,
    actor: Annotated[User, Depends(authenticated_user)],
    db: Annotated[Session, Depends(get_db)],
) -> FileResponse:
    _get_conversation(db, conversation_id, actor)
    document = _get_attachment(db, conversation_id, document_id)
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
        media_type=document.mime_type
        or mimetypes.guess_type(document.original_name)[0],
        filename=document.original_name,
        content_disposition_type="attachment",
    )


@router.delete(
    "/conversations/{conversation_id}/attachments/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_conversation_attachment(
    conversation_id: UUID,
    document_id: UUID,
    actor: Annotated[User, Depends(authenticated_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    _get_conversation(db, conversation_id, actor, allow_archived=False)
    document = _get_attachment(db, conversation_id, document_id)
    storage_path = (
        safe_storage_path(document.storage_key)
        if document.storage_key is not None
        else None
    )
    add_audit_event(
        db,
        actor=actor,
        action="chat.attachment_deleted",
        resource_type="document",
        resource_id=document.id,
        details={"conversation_id": str(conversation_id)},
    )
    db.delete(document)
    db.commit()
    if storage_path is not None:
        try:
            storage_path.unlink(missing_ok=True)
        except OSError as exc:
            logger.exception(
                "Attachment row deleted but storage cleanup failed for %s",
                document_id,
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Allegato rimosso dal database ma file non eliminato dallo storage.",
            ) from exc
