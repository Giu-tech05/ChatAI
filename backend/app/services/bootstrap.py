from sqlalchemy import select
from sqlalchemy.orm import Session

from ..infrastructure.models import User
from ..infrastructure.settings import settings
from ..security import hash_password
from .audit import add_audit_event


def create_bootstrap_admin(db: Session) -> None:
    email = (
        settings.bootstrap_admin_email.strip().lower()
        if settings.bootstrap_admin_email
        else None
    )
    password = (
        settings.bootstrap_admin_password.get_secret_value()
        if settings.bootstrap_admin_password
        else None
    )
    password = password or None
    if (email is None) != (password is None):
        raise ValueError(
            "CHATIA_ADMIN_EMAIL e CHATIA_ADMIN_PASSWORD devono essere impostate insieme."
        )
    if email is None or password is None:
        return
    if len(password) < 12:
        raise ValueError("CHATIA_ADMIN_PASSWORD deve avere almeno 12 caratteri.")

    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        if existing.role != "administrator":
            raise ValueError(
                "L'email di bootstrap esiste gia' ma non ha il ruolo administrator."
            )
        return

    admin = User(
        email=email,
        display_name="Amministratore",
        password_hash=hash_password(password),
        role="administrator",
    )
    db.add(admin)
    db.flush()
    add_audit_event(
        db,
        actor=admin,
        action="admin.bootstrap_created",
        resource_type="user",
        resource_id=admin.id,
    )
    db.commit()
