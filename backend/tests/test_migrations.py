import sqlite3
import uuid

from sqlalchemy import inspect

from backend.app.infrastructure.migrations import upgrade_database
from backend.app.infrastructure.settings import settings


def test_upgrade_adds_role_schema_to_existing_chat_database(
    tmp_path,
    monkeypatch,
) -> None:
    database_path = tmp_path / "existing-chat.db"
    connection = sqlite3.connect(database_path)
    conversation_id = uuid.uuid4().hex
    connection.executescript(
        """
        CREATE TABLE conversations (
            id CHAR(32) PRIMARY KEY,
            title VARCHAR(200) NOT NULL,
            created_at DATETIME NOT NULL,
            updated_at DATETIME NOT NULL,
            archived_at DATETIME
        );
        CREATE TABLE messages (
            id CHAR(32) PRIMARY KEY,
            conversation_id CHAR(32) NOT NULL,
            role VARCHAR(20) NOT NULL,
            content TEXT NOT NULL,
            created_at DATETIME NOT NULL
        );
        """
    )
    connection.execute(
        "INSERT INTO conversations VALUES (?, ?, ?, ?, NULL)",
        (conversation_id, "Chat esistente", "2026-01-01", "2026-01-01"),
    )
    connection.execute(
        "INSERT INTO messages VALUES (?, ?, ?, ?, ?)",
        (uuid.uuid4().hex, conversation_id, "user", "Da mantenere", "2026-01-01"),
    )
    connection.commit()
    connection.close()

    monkeypatch.setattr(
        settings,
        "database_url",
        f"sqlite:///{database_path.as_posix()}",
    )
    upgrade_database()

    connection = sqlite3.connect(database_path)
    try:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        conversation_columns = {
            row[1]
            for row in connection.execute("PRAGMA table_info(conversations)")
        }
        assert {
            "users",
            "audit_logs",
            "content_documents",
            "user_memories",
            "document_categories",
            "document_chunks",
            "content_document_categories",
        } <= tables
        assert "owner_user_id" in conversation_columns
        assert connection.execute(
            "SELECT content FROM messages"
        ).fetchone()[0] == "Da mantenere"
    finally:
        connection.close()


def test_migrations_upgrade_database_already_at_revision_one(
    tmp_path,
    monkeypatch,
) -> None:
    database_path = tmp_path / "revision-one.db"
    connection = sqlite3.connect(database_path)
    connection.executescript(
        """
        CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL);
        INSERT INTO alembic_version VALUES ('0001_roles_and_history');
        CREATE TABLE users (id CHAR(32) PRIMARY KEY);
        CREATE TABLE conversations (id CHAR(32) PRIMARY KEY);
        CREATE TABLE messages (id CHAR(32) PRIMARY KEY);
        """
    )
    connection.commit()
    connection.close()

    monkeypatch.setattr(
        settings,
        "database_url",
        f"sqlite:///{database_path.as_posix()}",
    )
    upgrade_database()

    connection = sqlite3.connect(database_path)
    try:
        memory_columns = {
            row[1]
            for row in connection.execute("PRAGMA table_info(user_memories)")
        }
        assert {
            "owner_user_id",
            "source_conversation_id",
            "source_conversation_title",
            "source_message_id",
            "valid_from",
            "expires_at",
        } <= memory_columns
        token_usage_columns = {
            row[1]
            for row in connection.execute("PRAGMA table_info(token_usage_logs)")
        }
        assert {
            "token_count",
            "char_count",
            "encoding",
            "client_id",
            "created_at",
        } <= token_usage_columns
        document_columns = {
            row[1]
            for row in connection.execute(
                "PRAGMA table_info(content_documents)"
            )
        }
        assert {
            "original_name",
            "mime_type",
            "size_bytes",
            "content_hash",
            "storage_key",
            "processing_status",
            "error_detail",
            "document_date",
            "tags",
            "conversation_id",
        } <= document_columns
        message_columns = {
            row[1] for row in connection.execute("PRAGMA table_info(messages)")
        }
        assert "citations" in message_columns
        assert connection.execute(
            "SELECT version_num FROM alembic_version"
        ).fetchone()[0] == "0005_conversation_attachments"
    finally:
        connection.close()
