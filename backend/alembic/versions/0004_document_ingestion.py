"""Add document files, categories, extracted chunks and answer citations.

Revision ID: 0004_document_ingestion
Revises: 0003_token_usage_logs
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

from backend.app.infrastructure.models import ContentDocument


revision = "0004_document_ingestion"
down_revision = "0003_token_usage_logs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    tables = set(inspector.get_table_names())

    if "content_documents" not in tables:
        ContentDocument.__table__.create(bind=bind, checkfirst=True)
        inspector = inspect(bind)
        tables = set(inspect(bind).get_table_names())

    if "content_documents" in tables:
        columns = {
            column["name"]
            for column in inspector.get_columns("content_documents")
        }
        additions = (
            ("original_name", sa.String(length=500), True, None),
            ("mime_type", sa.String(length=120), True, None),
            ("size_bytes", sa.Integer(), True, None),
            ("content_hash", sa.String(length=64), True, None),
            ("storage_key", sa.String(length=100), True, None),
            (
                "processing_status",
                sa.String(length=20),
                False,
                sa.text("'ready'"),
            ),
            ("error_detail", sa.Text(), True, None),
            ("description", sa.Text(), True, None),
            ("document_author", sa.String(length=240), True, None),
            ("document_date", sa.Date(), True, None),
            (
                "tags",
                sa.JSON(),
                False,
                sa.text("'[]'"),
            ),
        )
        for name, column_type, nullable, server_default in additions:
            if name not in columns:
                op.add_column(
                    "content_documents",
                    sa.Column(
                        name,
                        column_type,
                        nullable=nullable,
                        server_default=server_default,
                    ),
                )
        checks = {
            constraint["name"]
            for constraint in inspect(bind).get_check_constraints(
                "content_documents"
            )
        }
        if "ck_content_documents_processing_status" not in checks:
            if bind.dialect.name == "sqlite":
                with op.batch_alter_table("content_documents") as batch_op:
                    batch_op.create_check_constraint(
                        "ck_content_documents_processing_status",
                        "processing_status IN "
                        "('uploaded', 'processing', 'ready', 'error')",
                    )
            else:
                op.create_check_constraint(
                    "ck_content_documents_processing_status",
                    "content_documents",
                    "processing_status IN "
                    "('uploaded', 'processing', 'ready', 'error')",
                )

    if "messages" in tables:
        message_columns = {
            column["name"] for column in inspector.get_columns("messages")
        }
        if "citations" not in message_columns:
            op.add_column(
                "messages",
                sa.Column(
                    "citations",
                    sa.JSON(),
                    nullable=False,
                    server_default=sa.text("'[]'"),
                ),
            )

    if "document_categories" not in tables:
        op.create_table(
            "document_categories",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
            sa.Column("name", sa.String(length=120), nullable=False),
            sa.Column("description", sa.String(length=500), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
            sa.UniqueConstraint("name", name="uq_document_categories_name"),
        )

    inspector = inspect(bind)
    category_indexes = {
        index["name"] for index in inspector.get_indexes("document_categories")
    }
    if "ix_document_categories_name" not in category_indexes:
        op.create_index(
            "ix_document_categories_name",
            "document_categories",
            ["name"],
            unique=True,
        )

    tables = set(inspect(bind).get_table_names())
    if "content_document_categories" not in tables:
        op.create_table(
            "content_document_categories",
            sa.Column(
                "document_id",
                sa.Uuid(as_uuid=True),
                sa.ForeignKey("content_documents.id", ondelete="CASCADE"),
                primary_key=True,
            ),
            sa.Column(
                "category_id",
                sa.Uuid(as_uuid=True),
                sa.ForeignKey("document_categories.id", ondelete="CASCADE"),
                primary_key=True,
            ),
        )
    link_indexes = {
        index["name"]
        for index in inspect(bind).get_indexes("content_document_categories")
    }
    if "ix_content_document_categories_category_id" not in link_indexes:
        op.create_index(
            "ix_content_document_categories_category_id",
            "content_document_categories",
            ["category_id"],
        )

    tables = set(inspect(bind).get_table_names())
    if "document_chunks" not in tables:
        op.create_table(
            "document_chunks",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
            sa.Column(
                "document_id",
                sa.Uuid(as_uuid=True),
                sa.ForeignKey("content_documents.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("text", sa.Text(), nullable=False),
            sa.Column("location", sa.String(length=240), nullable=False),
            sa.Column("ordinal", sa.Integer(), nullable=False),
        )
    chunk_indexes = {
        index["name"] for index in inspect(bind).get_indexes("document_chunks")
    }
    if "ix_document_chunks_document_id" not in chunk_indexes:
        op.create_index(
            "ix_document_chunks_document_id",
            "document_chunks",
            ["document_id"],
        )

    if "content_documents" in set(inspect(bind).get_table_names()):
        document_indexes = {
            index["name"]
            for index in inspect(bind).get_indexes("content_documents")
        }
        if "ix_content_documents_content_hash" not in document_indexes:
            op.create_index(
                "ix_content_documents_content_hash",
                "content_documents",
                ["content_hash"],
            )


def downgrade() -> None:
    bind = op.get_bind()
    tables = set(inspect(bind).get_table_names())
    if "document_chunks" in tables:
        op.drop_table("document_chunks")
    if "content_document_categories" in tables:
        op.drop_table("content_document_categories")
    if "document_categories" in tables:
        op.drop_table("document_categories")

    tables = set(inspect(bind).get_table_names())
    if "content_documents" in tables:
        columns = {
            column["name"]
            for column in inspect(bind).get_columns("content_documents")
        }
        checks = {
            constraint["name"]
            for constraint in inspect(bind).get_check_constraints(
                "content_documents"
            )
        }
        indexes = {
            index["name"] for index in inspect(bind).get_indexes("content_documents")
        }
        if "ix_content_documents_content_hash" in indexes:
            op.drop_index(
                "ix_content_documents_content_hash",
                table_name="content_documents",
            )
        removable = [
            "original_name",
            "mime_type",
            "size_bytes",
            "content_hash",
            "storage_key",
            "processing_status",
            "error_detail",
            "description",
            "document_author",
            "document_date",
            "tags",
        ]
        existing = [column for column in removable if column in columns]
        if bind.dialect.name == "sqlite":
            with op.batch_alter_table("content_documents") as batch_op:
                if "ck_content_documents_processing_status" in checks:
                    batch_op.drop_constraint(
                        "ck_content_documents_processing_status",
                        type_="check",
                    )
                for column in existing:
                    batch_op.drop_column(column)
        else:
            if "ck_content_documents_processing_status" in checks:
                op.drop_constraint(
                    "ck_content_documents_processing_status",
                    "content_documents",
                    type_="check",
                )
            for column in existing:
                op.drop_column("content_documents", column)

    if "messages" in tables and "citations" in {
        column["name"] for column in inspect(bind).get_columns("messages")
    }:
        if bind.dialect.name == "sqlite":
            with op.batch_alter_table("messages") as batch_op:
                batch_op.drop_column("citations")
        else:
            op.drop_column("messages", "citations")
