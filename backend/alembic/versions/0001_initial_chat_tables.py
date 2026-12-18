"""Initialize chat tables and add role-based access entities.

Revision ID: 0001_roles_and_history
Revises:
Create Date: 2026-11-19
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

from backend.app.infrastructure import models


revision = "0001_roles_and_history"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    models.Base.metadata.create_all(bind=bind, checkfirst=True)

    inspector = inspect(bind)
    conversation_columns = {
        column["name"] for column in inspector.get_columns("conversations")
    }
    if "owner_user_id" not in conversation_columns:
        owner_column = sa.Column(
            "owner_user_id",
            sa.Uuid(as_uuid=True),
            nullable=True,
        )
        if bind.dialect.name == "sqlite":
            with op.batch_alter_table("conversations") as batch_op:
                batch_op.add_column(owner_column)
                batch_op.create_foreign_key(
                    "fk_conversations_owner_user_id_users",
                    "users",
                    ["owner_user_id"],
                    ["id"],
                    ondelete="SET NULL",
                )
        else:
            op.add_column("conversations", owner_column)
            op.create_foreign_key(
                "fk_conversations_owner_user_id_users",
                "conversations",
                "users",
                ["owner_user_id"],
                ["id"],
                ondelete="SET NULL",
            )
    index_names = {
        index["name"] for index in inspect(bind).get_indexes("conversations")
    }
    if "ix_conversations_owner_user_id" not in index_names:
        op.create_index(
            "ix_conversations_owner_user_id",
            "conversations",
            ["owner_user_id"],
        )
    message_indexes = {
        index["name"] for index in inspect(bind).get_indexes("messages")
    }
    if "ix_messages_conversation_id" not in message_indexes:
        op.create_index(
            "ix_messages_conversation_id",
            "messages",
            ["conversation_id"],
        )


def downgrade() -> None:
    bind = op.get_bind()
    table_names = set(inspect(bind).get_table_names())
    if "conversations" in table_names:
        indexes = {
            index["name"] for index in inspect(bind).get_indexes("conversations")
        }
        if "ix_conversations_owner_user_id" in indexes:
            op.drop_index(
                "ix_conversations_owner_user_id",
                table_name="conversations",
            )
        if "owner_user_id" in {
            column["name"]
            for column in inspect(bind).get_columns("conversations")
        }:
            with op.batch_alter_table("conversations") as batch_op:
                batch_op.drop_column("owner_user_id")
    if "messages" in table_names:
        message_indexes = {
            index["name"] for index in inspect(bind).get_indexes("messages")
        }
        if "ix_messages_conversation_id" in message_indexes:
            op.drop_index(
                "ix_messages_conversation_id",
                table_name="messages",
            )
    for table_name in (
        "app_settings",
        "audit_logs",
        "message_feedback",
        "message_reports",
        "document_revisions",
        "content_documents",
        "users",
    ):
        if table_name in set(inspect(bind).get_table_names()):
            op.drop_table(table_name)
