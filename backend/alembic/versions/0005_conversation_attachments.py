"""Scope uploaded documents to a conversation.

Revision ID: 0005_conversation_attachments
Revises: 0004_document_ingestion
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = "0005_conversation_attachments"
down_revision = "0004_document_ingestion"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    columns = {
        column["name"]
        for column in inspect(bind).get_columns("content_documents")
    }
    if "conversation_id" not in columns:
        op.add_column(
            "content_documents",
            sa.Column(
                "conversation_id",
                sa.Uuid(as_uuid=True),
                sa.ForeignKey("conversations.id", ondelete="CASCADE"),
                nullable=True,
            ),
        )

    indexes = {
        index["name"] for index in inspect(bind).get_indexes("content_documents")
    }
    if "ix_content_documents_conversation_id" not in indexes:
        op.create_index(
            "ix_content_documents_conversation_id",
            "content_documents",
            ["conversation_id"],
        )


def downgrade() -> None:
    bind = op.get_bind()
    indexes = {
        index["name"] for index in inspect(bind).get_indexes("content_documents")
    }
    if "ix_content_documents_conversation_id" in indexes:
        op.drop_index(
            "ix_content_documents_conversation_id",
            table_name="content_documents",
        )

    columns = {
        column["name"]
        for column in inspect(bind).get_columns("content_documents")
    }
    if "conversation_id" in columns:
        if bind.dialect.name == "sqlite":
            with op.batch_alter_table("content_documents") as batch_op:
                batch_op.drop_column("conversation_id")
        else:
            op.drop_column("content_documents", "conversation_id")
