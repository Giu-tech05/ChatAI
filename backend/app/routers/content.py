from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..domain.schemas import (
    ContentDocumentCreate,
    ContentDocumentRead,
    ContentDocumentUpdate,
    ConversationRead,
    DocumentRevisionRead,
    MessageRead,
)
from ..infrastructure.database import get_db
from ..infrastructure.models import (
    ContentDocument,
    Conversation,
    DocumentRevision,
    Message,
    MessageReport,
    User,
)
from ..security import require_roles
from ..services.audit import add_audit_event


router = APIRouter(prefix="/content", tags=["content-management"])
content_manager = require_roles("content_manager", "administrator")


@router.get("/documents", response_model=list[ContentDocumentRead])
def list_documents(
    actor: Annotated[User, Depends(content_manager)],
    db: Annotated[Session, Depends(get_db)],
    include_revoked: bool = Query(default=False),
) -> list[ContentDocument]:
    statement = select(ContentDocument).order_by(ContentDocument.updated_at.desc())
    if not include_revoked:
        statement = statement.where(ContentDocument.status == "active")
    documents = list(db.scalars(statement).all())
    add_audit_event(
        db,
        actor=actor,
        action="content.documents_listed",
        resource_type="content_documents",
        details={"include_revoked": include_revoked},
    )
    db.commit()
    return documents


@router.post(
    "/documents",
    response_model=ContentDocumentRead,
    status_code=status.HTTP_201_CREATED,
)
def create_document(
    data: ContentDocumentCreate,
    actor: Annotated[User, Depends(content_manager)],
    db: Annotated[Session, Depends(get_db)],
) -> ContentDocument:
    document = ContentDocument(
        title=data.title.strip(),
        category=data.category.strip(),
        source_name=data.source_name.strip(),
        content=data.content,
        created_by_user_id=actor.id,
        updated_by_user_id=actor.id,
    )
    db.add(document)
    db.flush()
    add_audit_event(
        db,
        actor=actor,
        action="content.document_created",
        resource_type="content_document",
        resource_id=document.id,
        details={"title": document.title, "category": document.category},
    )
    db.commit()
    db.refresh(document)
    return document


@router.get("/documents/{document_id}", response_model=ContentDocumentRead)
def get_document(
    document_id: UUID,
    actor: Annotated[User, Depends(content_manager)],
    db: Annotated[Session, Depends(get_db)],
) -> ContentDocument:
    document = db.get(ContentDocument, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Documento non trovato.")
    add_audit_event(
        db,
        actor=actor,
        action="content.document_read",
        resource_type="content_document",
        resource_id=document.id,
    )
    db.commit()
    return document


@router.patch("/documents/{document_id}", response_model=ContentDocumentRead)
def update_document(
    document_id: UUID,
    data: ContentDocumentUpdate,
    actor: Annotated[User, Depends(content_manager)],
    db: Annotated[Session, Depends(get_db)],
) -> ContentDocument:
    document = db.get(ContentDocument, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Documento non trovato.")
    if document.status != "active":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ripristina il documento prima di modificarlo.",
        )
    previous_version = DocumentRevision(
        document_id=document.id,
        version=document.version,
        title=document.title,
        category=document.category,
        source_name=document.source_name,
        content=document.content,
        changed_by_user_id=actor.id,
    )
    db.add(previous_version)
    for field in ("title", "category", "source_name", "content"):
        value = getattr(data, field)
        if value is not None:
            setattr(document, field, value.strip() if field != "content" else value)
    document.version += 1
    document.updated_by_user_id = actor.id
    add_audit_event(
        db,
        actor=actor,
        action="content.document_updated",
        resource_type="content_document",
        resource_id=document.id,
        details={"version": document.version},
    )
    db.commit()
    db.refresh(document)
    return document


@router.post(
    "/documents/{document_id}/revoke",
    response_model=ContentDocumentRead,
)
def revoke_document(
    document_id: UUID,
    actor: Annotated[User, Depends(content_manager)],
    db: Annotated[Session, Depends(get_db)],
) -> ContentDocument:
    document = db.get(ContentDocument, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Documento non trovato.")
    document.status = "revoked"
    document.revoked_at = document.revoked_at or datetime.now(UTC)
    document.updated_by_user_id = actor.id
    add_audit_event(
        db,
        actor=actor,
        action="content.document_revoked",
        resource_type="content_document",
        resource_id=document.id,
    )
    db.commit()
    db.refresh(document)
    return document


@router.post(
    "/documents/{document_id}/restore",
    response_model=ContentDocumentRead,
)
def restore_document(
    document_id: UUID,
    actor: Annotated[User, Depends(content_manager)],
    db: Annotated[Session, Depends(get_db)],
) -> ContentDocument:
    document = db.get(ContentDocument, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Documento non trovato.")
    document.status = "active"
    document.revoked_at = None
    document.updated_by_user_id = actor.id
    add_audit_event(
        db,
        actor=actor,
        action="content.document_restored",
        resource_type="content_document",
        resource_id=document.id,
    )
    db.commit()
    db.refresh(document)
    return document


@router.get(
    "/documents/{document_id}/revisions",
    response_model=list[DocumentRevisionRead],
)
def list_document_revisions(
    document_id: UUID,
    actor: Annotated[User, Depends(content_manager)],
    db: Annotated[Session, Depends(get_db)],
) -> list[DocumentRevision]:
    if db.get(ContentDocument, document_id) is None:
        raise HTTPException(status_code=404, detail="Documento non trovato.")
    revisions = list(
        db.scalars(
            select(DocumentRevision)
            .where(DocumentRevision.document_id == document_id)
            .order_by(DocumentRevision.version.desc())
        ).all()
    )
    add_audit_event(
        db,
        actor=actor,
        action="content.document_revisions_read",
        resource_type="content_document",
        resource_id=document_id,
    )
    db.commit()
    return revisions


@router.get(
    "/flagged-conversations",
    response_model=list[ConversationRead],
)
def list_flagged_conversations(
    actor: Annotated[User, Depends(content_manager)],
    db: Annotated[Session, Depends(get_db)],
) -> list[Conversation]:
    conversations = list(
        db.scalars(
            select(Conversation)
            .join(Message, Message.conversation_id == Conversation.id)
            .join(MessageReport, MessageReport.message_id == Message.id)
            .where(MessageReport.status.in_(("open", "reviewing")))
            .distinct()
            .order_by(Conversation.updated_at.desc())
        ).all()
    )
    add_audit_event(
        db,
        actor=actor,
        action="content.flagged_conversations_listed",
        resource_type="conversation",
    )
    db.commit()
    return conversations


@router.get(
    "/flagged-conversations/{conversation_id}/messages",
    response_model=list[MessageRead],
)
def read_flagged_conversation_history(
    conversation_id: UUID,
    actor: Annotated[User, Depends(content_manager)],
    db: Annotated[Session, Depends(get_db)],
) -> list[Message]:
    conversation = db.get(Conversation, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversazione non trovata.")
    has_open_report = db.scalar(
        select(MessageReport.id)
        .join(Message, Message.id == MessageReport.message_id)
        .where(
            Message.conversation_id == conversation_id,
            MessageReport.status.in_(("open", "reviewing")),
        )
        .limit(1)
    )
    if has_open_report is None:
        raise HTTPException(
            status_code=404,
            detail="Cronologia non disponibile: la conversazione non ha segnalazioni aperte.",
        )
    messages = list(
        db.scalars(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at, Message.id)
        ).all()
    )
    add_audit_event(
        db,
        actor=actor,
        action="content.flagged_history_read",
        resource_type="conversation",
        resource_id=conversation_id,
    )
    db.commit()
    return messages
