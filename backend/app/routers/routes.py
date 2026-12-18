from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ..domain.schemas import (
    ConversationCreate,
    ConversationRead,
    ConversationTitleUpdate,
    MessageCreate,
    MessageRead,
    SendMessageResponse,
)
from ..ai.contracts import AIProviderError
from ..infrastructure.database import get_db
from ..services.chat_service import ChatService, get_chat_service


health_router = APIRouter(tags=["health"])
api_router = APIRouter(tags=["conversations"])


@health_router.get("/health", include_in_schema=False)
@health_router.get("/api/v1/health", operation_id="health_check")
def health() -> dict[str, str]:
    return {"status": "ok"}


@health_router.get("/health/ready", include_in_schema=False)
@health_router.get("/api/v1/health/ready", operation_id="readiness_check")
def readiness(db: Annotated[Session, Depends(get_db)]) -> dict[str, str]:
    try:
        db.execute(select(1))
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is not available.",
        ) from exc
    return {"status": "ready"}


@api_router.post(
    "/conversations",
    response_model=ConversationRead,
    status_code=status.HTTP_201_CREATED,
)
def create_conversation(
    data: ConversationCreate,
    service: Annotated[ChatService, Depends(get_chat_service)],
) -> ConversationRead:
    return service.create_conversation(data)


@api_router.get("/conversations", response_model=list[ConversationRead])
def list_conversations(
    service: Annotated[ChatService, Depends(get_chat_service)],
    include_archived: bool = Query(default=False),
) -> list[ConversationRead]:
    return service.list_conversations(include_archived=include_archived)


@api_router.get(
    "/conversations/{conversation_id}",
    response_model=ConversationRead,
)
def get_conversation(
    conversation_id: UUID,
    service: Annotated[ChatService, Depends(get_chat_service)],
) -> ConversationRead:
    return service.get_conversation(conversation_id)


@api_router.patch(
    "/conversations/{conversation_id}",
    response_model=ConversationRead,
)
def rename_conversation(
    conversation_id: UUID,
    data: ConversationTitleUpdate,
    service: Annotated[ChatService, Depends(get_chat_service)],
) -> ConversationRead:
    return service.rename_conversation(conversation_id, data)


@api_router.post(
    "/conversations/{conversation_id}/archive",
    response_model=ConversationRead,
)
def archive_conversation(
    conversation_id: UUID,
    service: Annotated[ChatService, Depends(get_chat_service)],
) -> ConversationRead:
    return service.archive_conversation(conversation_id)


@api_router.post(
    "/conversations/{conversation_id}/restore",
    response_model=ConversationRead,
)
def restore_conversation(
    conversation_id: UUID,
    service: Annotated[ChatService, Depends(get_chat_service)],
) -> ConversationRead:
    return service.restore_conversation(conversation_id)


@api_router.delete(
    "/conversations/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_conversation(
    conversation_id: UUID,
    service: Annotated[ChatService, Depends(get_chat_service)],
) -> Response:
    service.delete_conversation(conversation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@api_router.post(
    "/conversations/{conversation_id}/messages",
    response_model=SendMessageResponse,
    status_code=status.HTTP_201_CREATED,
)
def send_message(
    conversation_id: UUID,
    data: MessageCreate,
    service: Annotated[ChatService, Depends(get_chat_service)],
) -> SendMessageResponse:
    try:
        return service.send_message(conversation_id, data)
    except AIProviderError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.detail,
        ) from exc


@api_router.get(
    "/conversations/{conversation_id}/messages",
    response_model=list[MessageRead],
)
def list_messages(
    conversation_id: UUID,
    service: Annotated[ChatService, Depends(get_chat_service)],
) -> list[MessageRead]:
    return service.list_messages(conversation_id)
