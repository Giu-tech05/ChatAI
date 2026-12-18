from typing import Annotated
from urllib.parse import urlparse

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Response,
    UploadFile,
    status,
)
from fastapi.responses import StreamingResponse
from pydantic import SecretStr
from sqlalchemy.orm import Session

from ..ai.mistral import MistralAPIClient, quote_path_segment
from ..domain.schemas import (
    MistralChatCompletionRequest,
    MistralEmbeddingRequest,
    MistralFilePurpose,
    MistralModerationRequest,
)
from ..infrastructure.database import get_db
from ..infrastructure.models import User
from ..infrastructure.settings import settings
from ..security import get_current_user, require_roles
from ..services.app_settings import effective_ai_settings
from ..services.audit import add_audit_event


router = APIRouter(prefix="/mistral", tags=["mistral"])
file_manager = require_roles("content_manager", "administrator")
MAX_UPLOAD_BYTES = 25 * 1024 * 1024


def get_mistral_client(
    db: Session = Depends(get_db),
) -> MistralAPIClient:
    base_url, _, timeout_seconds, _, _ = effective_ai_settings(db)
    parsed_url = urlparse(base_url)
    if (
        parsed_url.scheme != "https"
        or parsed_url.hostname != "api.mistral.ai"
        or parsed_url.path.rstrip("/") not in {"", "/v1"}
    ):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Configura CHATIA_AI_BASE_URL su https://api.mistral.ai/v1.",
        )
    if settings.ai_api_key is None or not settings.ai_api_key.get_secret_value():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Configura CHATIA_AI_API_KEY per usare Mistral.",
        )
    return MistralAPIClient(
        base_url="https://api.mistral.ai/v1",
        api_key=settings.ai_api_key,
        timeout_seconds=timeout_seconds,
    )


def _record_mistral_operation(
    db: Session,
    actor: User,
    *,
    action: str,
    resource_id: str | None = None,
) -> None:
    add_audit_event(
        db,
        actor=actor,
        action=f"mistral.{action}",
        resource_type="mistral_api",
        resource_id=resource_id,
        details={"operation": action},
    )
    db.commit()


@router.post("/chat/completions", response_model=None)
async def create_chat_completion(
    data: MistralChatCompletionRequest,
    actor: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    client: Annotated[MistralAPIClient, Depends(get_mistral_client)],
) -> dict[str, object] | Response:
    payload = data.model_dump(exclude_none=True)
    if data.stream:
        stream, media_type = await client.stream("chat/completions", payload)
        _record_mistral_operation(
            db, actor, action="chat_completion", resource_id=data.model
        )
        return StreamingResponse(stream, media_type=media_type)

    result = await client.request("POST", "chat/completions", json=payload)
    _record_mistral_operation(
        db, actor, action="chat_completion", resource_id=data.model
    )
    return result


@router.post("/embeddings")
async def create_embeddings(
    data: MistralEmbeddingRequest,
    actor: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    client: Annotated[MistralAPIClient, Depends(get_mistral_client)],
) -> dict[str, object]:
    result = await client.request(
        "POST",
        "embeddings",
        json=data.model_dump(),
    )
    _record_mistral_operation(
        db, actor, action="embeddings_created", resource_id=data.model
    )
    return result


@router.get("/models")
async def list_models(
    actor: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    client: Annotated[MistralAPIClient, Depends(get_mistral_client)],
) -> dict[str, object]:
    result = await client.request("GET", "models")
    _record_mistral_operation(db, actor, action="models_listed")
    return result


@router.get("/models/{model_id}")
async def retrieve_model(
    model_id: str,
    actor: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    client: Annotated[MistralAPIClient, Depends(get_mistral_client)],
) -> dict[str, object]:
    result = await client.request(
        "GET",
        f"models/{quote_path_segment(model_id)}",
    )
    _record_mistral_operation(
        db, actor, action="model_retrieved", resource_id=model_id
    )
    return result


@router.post("/files")
async def upload_file(
    actor: Annotated[User, Depends(file_manager)],
    db: Annotated[Session, Depends(get_db)],
    client: Annotated[MistralAPIClient, Depends(get_mistral_client)],
    file: Annotated[UploadFile, File()],
    purpose: Annotated[MistralFilePurpose, Form()],
) -> dict[str, object]:
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Il file deve avere un nome.",
        )
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    await file.close()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Il file supera il limite di 25 MiB.",
        )

    result = await client.request(
        "POST",
        "files",
        data={"purpose": purpose},
        files={
            "file": (
                file.filename,
                content,
                file.content_type or "application/octet-stream",
            )
        },
    )
    _record_mistral_operation(db, actor, action="file_uploaded")
    return result


@router.get("/files/{file_id}")
async def retrieve_file(
    file_id: str,
    actor: Annotated[User, Depends(file_manager)],
    db: Annotated[Session, Depends(get_db)],
    client: Annotated[MistralAPIClient, Depends(get_mistral_client)],
) -> dict[str, object]:
    result = await client.request(
        "GET",
        f"files/{quote_path_segment(file_id)}",
    )
    _record_mistral_operation(
        db, actor, action="file_retrieved", resource_id=file_id
    )
    return result


@router.delete("/files/{file_id}")
async def delete_file(
    file_id: str,
    actor: Annotated[User, Depends(file_manager)],
    db: Annotated[Session, Depends(get_db)],
    client: Annotated[MistralAPIClient, Depends(get_mistral_client)],
) -> dict[str, object]:
    result = await client.request(
        "DELETE",
        f"files/{quote_path_segment(file_id)}",
    )
    _record_mistral_operation(
        db, actor, action="file_deleted", resource_id=file_id
    )
    return result


@router.post("/moderations")
async def create_moderation(
    data: MistralModerationRequest,
    actor: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    client: Annotated[MistralAPIClient, Depends(get_mistral_client)],
) -> dict[str, object]:
    result = await client.request(
        "POST",
        "moderations",
        json=data.model_dump(exclude_none=True),
    )
    _record_mistral_operation(db, actor, action="moderation_created")
    return result
