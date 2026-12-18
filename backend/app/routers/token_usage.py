from typing import Annotated

import tiktoken
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..domain.schemas import TokenCountCreate, TokenCountRead, TokenUsageSummary
from ..infrastructure.database import get_db
from ..infrastructure.models import TokenUsageLog


router = APIRouter(tags=["token usage"])
_encoding = tiktoken.get_encoding("cl100k_base")
_encoding_name = "cl100k_base"


@router.post("/api/count", response_model=TokenCountRead)
def count_tokens(
    payload: TokenCountCreate,
    db: Annotated[Session, Depends(get_db)],
) -> TokenCountRead:
    log = TokenUsageLog(
        token_count=len(_encoding.encode_ordinary(payload.text)),
        char_count=len(payload.text),
        encoding=_encoding_name,
        client_id=payload.client_id,
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return TokenCountRead.model_validate(log)


@router.get("/api/count/{log_id}", response_model=TokenCountRead)
def get_token_count(
    log_id: int,
    db: Annotated[Session, Depends(get_db)],
) -> TokenCountRead:
    log = db.get(TokenUsageLog, log_id)
    if log is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Registrazione non trovata.",
        )
    return TokenCountRead.model_validate(log)


@router.get("/api/usage", response_model=TokenUsageSummary)
def get_usage(
    db: Annotated[Session, Depends(get_db)],
    client_id: Annotated[str | None, Query(max_length=100)] = None,
) -> TokenUsageSummary:
    statement = select(
        func.count(TokenUsageLog.id),
        func.coalesce(func.sum(TokenUsageLog.token_count), 0),
        func.coalesce(func.avg(TokenUsageLog.token_count), 0.0),
        func.coalesce(func.max(TokenUsageLog.token_count), 0),
    )
    if client_id is not None:
        statement = statement.where(TokenUsageLog.client_id == client_id)

    total_requests, total_tokens, avg_tokens, max_tokens = db.execute(
        statement
    ).one()
    return TokenUsageSummary(
        total_requests=total_requests,
        total_tokens=int(total_tokens),
        avg_tokens=round(float(avg_tokens), 2),
        max_tokens=int(max_tokens),
    )


@router.get("/api/usage/{client_id}/tokens")
def get_client_total(
    client_id: str,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, int | str]:
    total_tokens = db.execute(
        select(func.coalesce(func.sum(TokenUsageLog.token_count), 0)).where(
            TokenUsageLog.client_id == client_id
        )
    ).scalar_one()
    return {"client_id": client_id, "total_tokens": int(total_tokens)}


@router.get("/api/health")
def api_health() -> dict[str, str]:
    return {"status": "ok", "encoding": _encoding_name}
