from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from ..ai.contracts import AIProvider, AIProviderError
from ..ai.openai_compatible import get_ai_provider
from ..domain.schemas import (
    MemorySuggestionRead,
    UserMemoryCreate,
    UserMemoryRead,
    UserMemorySuggestionAccept,
    UserMemoryUpdate,
)
from ..infrastructure.database import get_db
from ..infrastructure.models import User
from ..security import get_current_user
from ..services.memory_service import MemoryService


router = APIRouter(tags=["user-memory"])


def get_memory_service(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    ai_provider: Annotated[AIProvider, Depends(get_ai_provider)],
) -> MemoryService:
    return MemoryService(db, user, ai_provider)


@router.get("/memories", response_model=list[UserMemoryRead])
def list_memories(
    service: Annotated[MemoryService, Depends(get_memory_service)],
) -> list[UserMemoryRead]:
    return service.list_memories()


@router.post(
    "/memories",
    response_model=UserMemoryRead,
    status_code=status.HTTP_201_CREATED,
)
def create_memory(
    data: UserMemoryCreate,
    service: Annotated[MemoryService, Depends(get_memory_service)],
) -> UserMemoryRead:
    return service.create_manual(data)


@router.post(
    "/memories/from-suggestion",
    response_model=UserMemoryRead,
    status_code=status.HTTP_201_CREATED,
)
def accept_memory_suggestion(
    data: UserMemorySuggestionAccept,
    service: Annotated[MemoryService, Depends(get_memory_service)],
) -> UserMemoryRead:
    return service.create_from_suggestion(data.conversation_id, data)


@router.patch("/memories/{memory_id}", response_model=UserMemoryRead)
def update_memory(
    memory_id: UUID,
    data: UserMemoryUpdate,
    service: Annotated[MemoryService, Depends(get_memory_service)],
) -> UserMemoryRead:
    return service.update(memory_id, data)


@router.delete(
    "/memories/{memory_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_memory(
    memory_id: UUID,
    service: Annotated[MemoryService, Depends(get_memory_service)],
) -> Response:
    service.delete(memory_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/conversations/{conversation_id}/memory-suggestions",
    response_model=list[MemorySuggestionRead],
)
def suggest_memories(
    conversation_id: UUID,
    service: Annotated[MemoryService, Depends(get_memory_service)],
) -> list[MemorySuggestionRead]:
    try:
        return service.suggest_from_conversation(conversation_id)
    except AIProviderError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.detail,
        ) from exc
