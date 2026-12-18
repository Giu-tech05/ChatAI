import hashlib
import logging
from pathlib import Path

from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..infrastructure.models import (
    ContentDocument,
    DocumentCategory,
    DocumentRevision,
    User,
)
from ..infrastructure.settings import settings
from ..security import hash_password
from .audit import add_audit_event
from .document_files import SUPPORTED_MIME_TYPES, safe_storage_path, store_upload
from .document_processing import process_document


logger = logging.getLogger(__name__)
TEST_DATA_CATEGORY = "Dati di test"
TEST_DATA_SOURCE_PREFIX = "dati_test/"


def seed_test_data(db: Session) -> None:
    seed_files = _list_seed_files(settings.test_data_dir)
    demo_user_password = _required_password(
        settings.demo_user_password, "CHATIA_DEMO_USER_PASSWORD"
    )
    demo_manager_password = _required_password(
        settings.demo_content_manager_password,
        "CHATIA_DEMO_CONTENT_MANAGER_PASSWORD",
    )

    _ensure_user(
        db,
        email="demo.user@example.test",
        display_name="Utente demo",
        role="user",
        password=demo_user_password,
    )
    demo_manager = _ensure_user(
        db,
        email="demo.manager@example.test",
        display_name="Gestore demo",
        role="content_manager",
        password=demo_manager_password,
    )
    category = db.scalar(
        select(DocumentCategory).where(
            DocumentCategory.name == TEST_DATA_CATEGORY
        )
    )
    if category is None:
        category = DocumentCategory(
            name=TEST_DATA_CATEGORY,
            description="Documenti importati automaticamente dalla cartella dati_test.",
        )
        db.add(category)
        db.flush()
        add_audit_event(
            db,
            actor=demo_manager,
            action="category.test_data_seeded",
            resource_type="document_category",
            resource_id=category.id,
        )
    db.commit()

    for path, relative_path in seed_files:
        _seed_document(
            db,
            path=path,
            relative_path=relative_path,
            category=category,
            actor=demo_manager,
        )


def _required_password(password: SecretStr | None, setting_name: str) -> str:
    if password is None:
        raise ValueError(
            f"{setting_name} e' obbligatoria quando "
            "CHATIA_SEED_TEST_DATA e' attivo."
        )
    secret = password.get_secret_value()
    if len(secret) < 12:
        raise ValueError(f"{setting_name} deve avere almeno 12 caratteri.")
    return secret


def _ensure_user(
    db: Session,
    *,
    email: str,
    display_name: str,
    role: str,
    password: str,
) -> User:
    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        if existing.role != role:
            raise ValueError(
                f"L'account demo {email} esiste gia' con un ruolo diverso."
            )
        return existing

    user = User(
        email=email,
        display_name=display_name,
        password_hash=hash_password(password),
        role=role,
    )
    db.add(user)
    db.flush()
    add_audit_event(
        db,
        actor=user,
        action="user.test_data_seeded",
        resource_type="user",
        resource_id=user.id,
        details={"role": role},
    )
    return user


def _list_seed_files(test_data_dir: Path) -> list[tuple[Path, str]]:
    if test_data_dir.is_symlink() or not test_data_dir.is_dir():
        raise ValueError(
            f"La directory dei dati di test non esiste o non e' valida: "
            f"{test_data_dir}"
        )

    root = test_data_dir.resolve(strict=True)
    files: list[tuple[Path, str]] = []
    for path in sorted(root.rglob("*"), key=lambda item: item.as_posix().lower()):
        if path.is_symlink():
            raise ValueError(f"I collegamenti simbolici non sono ammessi: {path}")
        if not path.is_file():
            continue

        extension = path.suffix.lower()
        if extension not in SUPPORTED_MIME_TYPES:
            raise ValueError(
                f"Formato non supportato in {path}; usa PDF, DOCX, XLSX o TXT."
            )
        if path.stat().st_size > settings.max_upload_size_bytes:
            raise ValueError(
                f"Il file {path.name} supera il limite di "
                f"{settings.max_upload_size_bytes} byte."
            )

        relative_path = path.relative_to(root).as_posix()
        if (
            len(path.stem) > 240
            or len(relative_path) + len(TEST_DATA_SOURCE_PREFIX) > 500
        ):
            raise ValueError(f"Il nome del file non e' valido: {path.name}")
        files.append((path, relative_path))

    if not files:
        raise ValueError(f"Nessun documento trovato in {root}.")
    return files


def _seed_document(
    db: Session,
    *,
    path: Path,
    relative_path: str,
    category: DocumentCategory,
    actor: User,
) -> None:
    with path.open("rb") as source:
        contents = source.read(settings.max_upload_size_bytes + 1)
    if len(contents) > settings.max_upload_size_bytes:
        raise ValueError(
            f"Il file {path.name} supera il limite di "
            f"{settings.max_upload_size_bytes} byte."
        )

    content_hash = hashlib.sha256(contents).hexdigest()
    source_name = f"{TEST_DATA_SOURCE_PREFIX}{relative_path}"
    matches = list(
        db.scalars(
            select(ContentDocument).where(
                ContentDocument.conversation_id.is_(None),
                ContentDocument.source_name == source_name,
            )
        ).all()
    )
    if len(matches) > 1:
        raise RuntimeError(
            f"Esistono piu' documenti seed associati a {source_name}."
        )

    document = matches[0] if matches else None
    old_storage_path = (
        safe_storage_path(document.storage_key)
        if document is not None and document.storage_key
        else None
    )
    storage_exists = old_storage_path is not None and old_storage_path.is_file()
    same_content = document is not None and document.content_hash == content_hash
    if same_content and storage_exists:
        changed = False
        if document.status != "active":
            document.status = "active"
            document.revoked_at = None
            changed = True
        if document.categories != [category]:
            document.categories = [category]
            document.category = category.name
            changed = True
        if changed:
            document.updated_by_user_id = actor.id
            add_audit_event(
                db,
                actor=actor,
                action="document.test_data_restored",
                resource_type="document",
                resource_id=document.id,
                details={"source_name": source_name},
            )
            db.commit()
        if document.processing_status == "ready":
            return

    extension = path.suffix.lower()
    internal_name, new_storage_path = store_upload(contents, extension)
    previous_storage_path = old_storage_path
    try:
        if document is None:
            document = ContentDocument(
                title=path.stem,
                category=category.name,
                source_name=source_name,
                content="",
                original_name=path.name,
                mime_type=SUPPORTED_MIME_TYPES[extension],
                size_bytes=len(contents),
                content_hash=content_hash,
                storage_key=internal_name,
                processing_status="uploaded",
                tags=["test-data"],
                status="active",
                created_by_user_id=actor.id,
                updated_by_user_id=actor.id,
                categories=[category],
            )
            db.add(document)
            action = "document.test_data_seeded"
        else:
            content_changed = document.content_hash != content_hash
            if content_changed:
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
                document.version += 1
            document.title = path.stem
            document.category = category.name
            document.source_name = source_name
            document.original_name = path.name
            document.mime_type = SUPPORTED_MIME_TYPES[extension]
            document.size_bytes = len(contents)
            document.content_hash = content_hash
            document.storage_key = internal_name
            document.content = ""
            document.processing_status = "uploaded"
            document.error_detail = None
            document.status = "active"
            document.revoked_at = None
            document.categories = [category]
            document.updated_by_user_id = actor.id
            action = "document.test_data_updated"

        db.flush()
        add_audit_event(
            db,
            actor=actor,
            action=action,
            resource_type="document",
            resource_id=document.id,
            details={
                "source_name": source_name,
                "content_hash": content_hash,
                "size_bytes": len(contents),
            },
        )
        db.commit()
    except Exception:
        db.rollback()
        try:
            new_storage_path.unlink(missing_ok=True)
        except OSError:
            logger.exception(
                "Could not remove uncommitted storage file for seeded document %s",
                path.name,
            )
        raise

    process_document(document.id, db.get_bind())
    db.expire(document)
    db.refresh(document)
    if document.processing_status != "ready":
        raise RuntimeError(
            f"Indicizzazione fallita per {source_name}: "
            f"{document.error_detail or 'stato non pronto'}"
        )

    if (
        previous_storage_path is not None
        and previous_storage_path != new_storage_path
    ):
        try:
            previous_storage_path.unlink(missing_ok=True)
        except OSError:
            logger.exception(
                "Could not remove previous storage file for seeded document %s",
                document.id,
            )
