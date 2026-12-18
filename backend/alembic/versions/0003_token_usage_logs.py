"""Add privacy-preserving token usage metrics.

Revision ID: 0003_token_usage_logs
Revises: 0002_user_memory
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = "0003_token_usage_logs"
down_revision = "0002_user_memory"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if "token_usage_logs" not in inspect(bind).get_table_names():
        op.create_table(
            "token_usage_logs",
            sa.Column("id", sa.Integer(), autoincrement=True, primary_key=True),
            sa.Column("token_count", sa.Integer(), nullable=False),
            sa.Column("char_count", sa.Integer(), nullable=False),
            sa.Column("encoding", sa.String(length=50), nullable=False),
            sa.Column("client_id", sa.String(length=100), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
        )
        op.create_index(
            "ix_token_usage_logs_client_id",
            "token_usage_logs",
            ["client_id"],
        )


def downgrade() -> None:
    bind = op.get_bind()
    if "token_usage_logs" in inspect(bind).get_table_names():
        op.drop_table("token_usage_logs")
