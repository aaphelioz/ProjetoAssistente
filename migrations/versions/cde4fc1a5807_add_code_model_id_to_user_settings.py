"""add_code_model_id_to_user_settings

Revision ID: cde4fc1a5807
Revises: 0001_initial_schema
Create Date: 2026-12-03 07:26:02.980038

"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = 'cde4fc1a5807'
down_revision = '0001_initial_schema'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "user_settings",
        sa.Column("code_model_id", sa.String(160), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("user_settings", "code_model_id")
