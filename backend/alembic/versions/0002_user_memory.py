"""Add user-owned persistent memories.

Revision ID: 0002_user_memory
Revises: 0001_roles_and_history
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = "0002_user_memory"
down_revision = "0001_roles_and_history"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if "user_memories" not in inspect(bind).get_table_names():
        op.create_table(
            "user_memories",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
            sa.Column(
                "owner_user_id",
                sa.Uuid(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("category", sa.String(length=24), nullable=False),
            sa.Column("title", sa.String(length=160), nullable=False),
            sa.Column("content", sa.String(length=1200), nullable=False),
            sa.Column("source_type", sa.String(length=24), nullable=False),
            sa.Column(
                "source_conversation_id",
                sa.Uuid(as_uuid=True),
                sa.ForeignKey("conversations.id", ondelete="CASCADE"),
                nullable=True,
            ),
            sa.Column(
                "source_conversation_title",
                sa.String(length=200),
                nullable=True,
            ),
            sa.Column(
                "source_message_id",
                sa.Uuid(as_uuid=True),
                sa.ForeignKey("messages.id", ondelete="CASCADE"),
                nullable=True,
            ),
            sa.Column(
                "valid_from",
                sa.DateTime(timezone=True),
                nullable=False,
            ),
            sa.Column(
                "expires_at",
                sa.DateTime(timezone=True),
                nullable=False,
            ),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
            ),
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                nullable=False,
            ),
            sa.CheckConstraint(
                "category IN ('preference', 'project', 'decision', 'fact')",
                name="ck_user_memories_category",
            ),
            sa.CheckConstraint(
                "source_type IN ('manual', 'ai_suggestion')",
                name="ck_user_memories_source_type",
            ),
        )

    indexes = {
        index["name"] for index in inspect(bind).get_indexes("user_memories")
    }
    if "ix_user_memories_owner_user_id" not in indexes:
        op.create_index(
            "ix_user_memories_owner_user_id",
            "user_memories",
            ["owner_user_id"],
        )


def downgrade() -> None:
    bind = op.get_bind()
    if "user_memories" in inspect(bind).get_table_names():
        op.drop_table("user_memories")
