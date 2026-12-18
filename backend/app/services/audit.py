from uuid import UUID

from sqlalchemy.orm import Session

from ..infrastructure.models import AuditLog, User


def add_audit_event(
    db: Session,
    *,
    actor: User | None,
    action: str,
    resource_type: str,
    resource_id: UUID | str | None = None,
    details: dict[str, object] | None = None,
    system_actor: str = "ai-agent",
) -> None:
    db.add(
        AuditLog(
            actor_type="user" if actor is not None else "system",
            actor_user_id=actor.id if actor is not None else None,
            actor_name=actor.email if actor is not None else system_actor,
            action=action,
            resource_type=resource_type,
            resource_id=str(resource_id) if resource_id is not None else None,
            details=details or {},
        )
    )
