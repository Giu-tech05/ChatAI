import pytest
from pydantic import SecretStr
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from backend.app.infrastructure.database import Base
from backend.app.infrastructure.models import (
    ContentDocument,
    DocumentRevision,
    User,
)
from backend.app.infrastructure.settings import settings
from backend.app.services.test_data import seed_test_data


def _make_seed_environment(tmp_path, monkeypatch):
    source_dir = tmp_path / "dati_test"
    source_dir.mkdir()
    storage_dir = tmp_path / "documents"
    storage_dir.mkdir()
    monkeypatch.setattr(settings, "test_data_dir", source_dir)
    monkeypatch.setattr(settings, "document_storage_dir", storage_dir)
    monkeypatch.setattr(
        settings,
        "demo_user_password",
        SecretStr("demo-user-password-123"),
    )
    monkeypatch.setattr(
        settings,
        "demo_content_manager_password",
        SecretStr("demo-manager-password-123"),
    )
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    return source_dir, storage_dir, engine


def test_test_data_seed_is_idempotent_and_updates_changed_source(
    tmp_path, monkeypatch
) -> None:
    source_dir, storage_dir, engine = _make_seed_environment(tmp_path, monkeypatch)
    source_file = source_dir / "policy.txt"
    source_file.write_text("Initial test policy.", encoding="utf-8")

    with Session(engine, expire_on_commit=False) as db:
        seed_test_data(db)
        first_document = db.scalar(select(ContentDocument))
        assert first_document is not None
        document_id = first_document.id
        original_storage_key = first_document.storage_key
        assert first_document.processing_status == "ready"
        assert first_document.content == "Initial test policy."

        seed_test_data(db)
        assert db.scalar(select(func.count(ContentDocument.id))) == 1
        assert db.scalar(select(func.count(User.id))) == 2
        unchanged_document = db.get(ContentDocument, document_id)
        assert unchanged_document is not None
        assert unchanged_document.version == 1

        source_file.write_text("Updated test policy.", encoding="utf-8")
        seed_test_data(db)
        updated_document = db.get(ContentDocument, document_id)
        assert updated_document is not None
        assert updated_document.content == "Updated test policy."
        assert updated_document.version == 2
        assert db.scalar(select(func.count(DocumentRevision.id))) == 1
        assert db.scalar(select(func.count(ContentDocument.id))) == 1
        assert original_storage_key is not None
        assert not (storage_dir / original_storage_key).exists()

    engine.dispose()


def test_test_data_seed_requires_passwords_before_creating_accounts(
    tmp_path, monkeypatch
) -> None:
    source_dir, _, engine = _make_seed_environment(tmp_path, monkeypatch)
    (source_dir / "policy.txt").write_text("Test policy.", encoding="utf-8")
    monkeypatch.setattr(settings, "demo_user_password", None)

    with Session(engine) as db:
        with pytest.raises(ValueError, match="CHATIA_DEMO_USER_PASSWORD"):
            seed_test_data(db)
        assert db.scalar(select(func.count(User.id))) == 0
        monkeypatch.setattr(
            settings,
            "demo_user_password",
            SecretStr("same-demo-password-123"),
        )
        monkeypatch.setattr(
            settings,
            "demo_content_manager_password",
            SecretStr("same-demo-password-123"),
        )
        seed_test_data(db)
        assert db.scalar(select(func.count(User.id))) == 2
        document = db.scalar(select(ContentDocument))
        assert document is not None
        assert document.processing_status == "ready"

    engine.dispose()
