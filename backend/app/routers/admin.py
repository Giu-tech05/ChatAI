from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..domain.schemas import (
    AdminSettingsRead,
    AdminSettingsUpdate,
    AuditLogRead,
    ConversationOwnerUpdate,
    ConversationRead,
    UserRegister,
    UserRead,
    UserRoleUpdate,
)
from ..ai.network import is_private_ai_endpoint
from ..infrastructure.database import get_db
from ..infrastructure.models import AuditLog, Conversation, Message, User
from ..infrastructure.settings import settings
from ..security import hash_password, require_roles
from ..services.app_settings import read_setting, write_setting
from ..services.audit import add_audit_event


router = APIRouter(prefix="/admin", tags=["administration"])
admin_user = require_roles("administrator")


@router.post(
    "/users",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
)
def create_user(
    data: UserRegister,
    actor: Annotated[User, Depends(admin_user)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    user = User(
        email=data.email,
        display_name=data.display_name,
        password_hash=hash_password(data.password),
        role="user",
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Esiste gia' un account con questa email.",
        ) from exc
    add_audit_event(
        db,
        actor=actor,
        action="admin.user_created",
        resource_type="user",
        resource_id=user.id,
        details={"email": user.email},
    )
    db.commit()
    db.refresh(user)
    return user


@router.get("/users", response_model=list[UserRead])
def list_users(
    _: Annotated[User, Depends(admin_user)],
    db: Annotated[Session, Depends(get_db)],
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
) -> list[User]:
    return list(
        db.scalars(
            select(User).order_by(User.created_at).offset(offset).limit(limit)
        ).all()
    )


@router.patch("/users/{user_id}", response_model=UserRead)
def update_user(
    user_id: UUID,
    data: UserRoleUpdate,
    actor: Annotated[User, Depends(admin_user)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Utente non trovato.")
    if user.role == "administrator" and (
        data.role not in (None, "administrator") or data.is_active is False
    ):
        active_admins = db.scalar(
            select(func.count())
            .select_from(User)
            .where(User.role == "administrator", User.is_active.is_(True))
        )
        if active_admins is not None and active_admins <= 1:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Non puoi disattivare o declassare l'ultimo amministratore attivo.",
            )
    old_role = user.role
    old_active = user.is_active
    if data.role is not None:
        user.role = data.role
    if data.is_active is not None:
        user.is_active = data.is_active
    add_audit_event(
        db,
        actor=actor,
        action="admin.user_updated",
        resource_type="user",
        resource_id=user.id,
        details={
            "old_role": old_role,
            "new_role": user.role,
            "old_is_active": old_active,
            "new_is_active": user.is_active,
        },
    )
    db.commit()
    db.refresh(user)
    return user


@router.patch(
    "/conversations/{conversation_id}/owner",
    response_model=ConversationRead,
)
def transfer_conversation(
    conversation_id: UUID,
    data: ConversationOwnerUpdate,
    actor: Annotated[User, Depends(admin_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Conversation:
    conversation = db.get(Conversation, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversazione non trovata.")
    owner = db.get(User, data.owner_user_id)
    if owner is None or not owner.is_active:
        raise HTTPException(
            status_code=404,
            detail="Utente destinatario non trovato o disattivato.",
        )
    previous_owner_id = conversation.owner_user_id
    conversation.owner_user_id = owner.id
    add_audit_event(
        db,
        actor=actor,
        action="admin.conversation_owner_changed",
        resource_type="conversation",
        resource_id=conversation.id,
        details={
            "previous_owner_user_id": (
                str(previous_owner_id) if previous_owner_id else None
            ),
            "new_owner_user_id": str(owner.id),
        },
    )
    db.commit()
    db.refresh(conversation)
    return conversation


@router.get("/settings", response_model=AdminSettingsRead)
def get_settings(
    _: Annotated[User, Depends(admin_user)],
    db: Annotated[Session, Depends(get_db)],
) -> AdminSettingsRead:
    key = settings.ai_api_key
    return AdminSettingsRead(
        ai_base_url=read_setting(db, "ai_base_url", settings.ai_base_url),
        ai_model=read_setting(db, "ai_model", settings.ai_model),
        ai_timeout_seconds=float(
            read_setting(
                db, "ai_timeout_seconds", str(settings.ai_timeout_seconds)
            )
        ),
        ai_temperature=float(
            read_setting(db, "ai_temperature", str(settings.ai_temperature))
        ),
        ai_context_characters=int(
            read_setting(
                db,
                "ai_context_characters",
                str(settings.ai_context_characters),
            )
        ),
        history_retention_days=int(
            read_setting(db, "history_retention_days", "0")
        ),
        api_key_configured=(
            key is not None and bool(key.get_secret_value())
        ),
    )


@router.patch("/settings", response_model=AdminSettingsRead)
def update_settings(
    data: AdminSettingsUpdate,
    actor: Annotated[User, Depends(admin_user)],
    db: Annotated[Session, Depends(get_db)],
) -> AdminSettingsRead:
    if data.ai_base_url is not None:
        if not is_private_ai_endpoint(data.ai_base_url):
            raise HTTPException(
                status_code=422,
                detail=(
                    "Il provider AI deve essere un endpoint HTTP(S) locale "
                    "o nella rete privata."
                ),
            )
        write_setting(
            db,
            key="ai_base_url",
            value=data.ai_base_url.rstrip("/"),
            updated_by_user_id=actor.id,
        )
    if data.ai_model is not None:
        write_setting(
            db,
            key="ai_model",
            value=data.ai_model.strip(),
            updated_by_user_id=actor.id,
        )
    if data.ai_timeout_seconds is not None:
        write_setting(
            db,
            key="ai_timeout_seconds",
            value=str(data.ai_timeout_seconds),
            updated_by_user_id=actor.id,
        )
    if data.ai_temperature is not None:
        write_setting(
            db,
            key="ai_temperature",
            value=str(data.ai_temperature),
            updated_by_user_id=actor.id,
        )
    if data.ai_context_characters is not None:
        write_setting(
            db,
            key="ai_context_characters",
            value=str(data.ai_context_characters),
            updated_by_user_id=actor.id,
        )
    if data.history_retention_days is not None:
        write_setting(
            db,
            key="history_retention_days",
            value=str(data.history_retention_days),
            updated_by_user_id=actor.id,
        )
    add_audit_event(
        db,
        actor=actor,
        action="admin.settings_updated",
        resource_type="app_settings",
        details=data.model_dump(exclude_none=True),
    )
    db.commit()
    return get_settings(actor, db)


@router.get("/audit-logs", response_model=list[AuditLogRead])
def list_audit_logs(
    _: Annotated[User, Depends(admin_user)],
    db: Annotated[Session, Depends(get_db)],
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
) -> list[AuditLog]:
    return list(
        db.scalars(
            select(AuditLog)
            .order_by(AuditLog.created_at.desc())
            .offset(offset)
            .limit(limit)
        ).all()
    )


@router.post("/retention/purge")
def purge_expired_messages(
    actor: Annotated[User, Depends(admin_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, int]:
    retention_days = int(read_setting(db, "history_retention_days", "0"))
    if retention_days <= 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="La policy di retention e' disattivata (giorni impostati a 0).",
        )
    cutoff = datetime.now(UTC) - timedelta(days=retention_days)
    expired_messages = list(
        db.scalars(select(Message).where(Message.created_at < cutoff)).all()
    )
    for message in expired_messages:
        db.delete(message)
    add_audit_event(
        db,
        actor=actor,
        action="admin.retention_purge",
        resource_type="message",
        details={
            "deleted_messages": len(expired_messages),
            "retention_days": retention_days,
        },
    )
    db.commit()
    return {"deleted_messages": len(expired_messages)}
