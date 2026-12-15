"""Regras de geração agendada (apenas cria uma tabela nova; nada existente é alterado)

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-15
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "generation_rules",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("content_type", sa.String(50), nullable=False),
        sa.Column("input_data", sa.JSON(), nullable=False),
        sa.Column("frequency", sa.String(10), nullable=False),
        sa.Column("weekday", sa.Integer()),
        sa.Column("run_hour", sa.Integer(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("next_run_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_run_at", sa.DateTime(timezone=True)),
        sa.Column("last_status", sa.String(20)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_generation_rules_due", "generation_rules", ["active", "next_run_at"])
    op.create_index("ix_generation_rules_user", "generation_rules", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_generation_rules_user", table_name="generation_rules")
    op.drop_index("ix_generation_rules_due", table_name="generation_rules")
    op.drop_table("generation_rules")
