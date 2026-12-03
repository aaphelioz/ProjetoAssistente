"""Schema inicial: contas, conversas, mensagens, memórias, arquivos e uso.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-02
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.mysql import BIGINT

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


BIG = BIGINT(unsigned=True)


def _base_columns() -> list[sa.Column]:
    return [
        sa.Column("id", BIG, autoincrement=True, primary_key=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    ]


def _fk(
    owner: str, column: str, table: str, ondelete: str = "CASCADE"
) -> sa.ForeignKeyConstraint:
    """Nomes de FK são globais por schema no MySQL: incluir a tabela dona."""
    return sa.ForeignKeyConstraint(
        [column], [f"{table}.id"], name=f"fk_{owner}_{column}_{table}", ondelete=ondelete
    )


def upgrade() -> None:
    op.create_table(
        "users",
        *_base_columns(),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("display_name", sa.String(80), nullable=True),
        sa.Column("email_verified", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("last_login_at", sa.DateTime(), nullable=True),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )

    op.create_table(
        "user_settings",
        *_base_columns(),
        sa.Column("user_id", BIG, nullable=False),
        sa.Column("theme", sa.String(30), server_default="noir", nullable=False),
        sa.Column("language", sa.String(20), server_default="pt-BR", nullable=False),
        sa.Column(
            "timezone", sa.String(64), server_default="America/Sao_Paulo", nullable=False
        ),
        sa.Column("model_id", sa.String(160), nullable=False),
        sa.Column("temperature", sa.Float(), server_default="0.7", nullable=False),
        sa.Column("max_tokens", sa.Integer(), server_default="2048", nullable=False),
        sa.Column(
            "auto_save_memories", sa.Boolean(), server_default=sa.true(), nullable=False
        ),
        sa.Column("search_provider", sa.String(20), server_default="duckduckgo", nullable=False),
        sa.Column("personal_context", sa.Text(), nullable=True),
        _fk("user_settings", "user_id", "users"),
        sa.UniqueConstraint("user_id", name="uq_user_settings_user_id"),
    )

    op.create_table(
        "ai_configurations",
        *_base_columns(),
        sa.Column("user_id", BIG, nullable=False),
        sa.Column("assistant_name", sa.String(60), nullable=True),
        sa.Column(
            "onboarding_completed", sa.Boolean(), server_default=sa.false(), nullable=False
        ),
        sa.Column("persona_version", sa.String(30), server_default="core-v1", nullable=False),
        _fk("ai_configurations", "user_id", "users"),
        sa.UniqueConstraint("user_id", name="uq_ai_configurations_user_id"),
    )

    op.create_table(
        "sessions",
        *_base_columns(),
        sa.Column("user_id", BIG, nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
        sa.Column("user_agent", sa.String(512), nullable=True),
        sa.Column("ip_address", sa.String(64), nullable=True),
        _fk("sessions", "user_id", "users"),
        sa.UniqueConstraint("token_hash", name="uq_sessions_token_hash"),
    )
    op.create_index("ix_sessions_user_id", "sessions", ["user_id"], unique=False)

    op.create_table(
        "email_tokens",
        *_base_columns(),
        sa.Column("user_id", BIG, nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("purpose", sa.String(20), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("consumed_at", sa.DateTime(), nullable=True),
        _fk("email_tokens", "user_id", "users"),
        sa.UniqueConstraint("token_hash", name="uq_email_tokens_token_hash"),
    )
    op.create_index("ix_email_tokens_user_id", "email_tokens", ["user_id"], unique=False)

    op.create_table(
        "conversations",
        *_base_columns(),
        sa.Column("user_id", BIG, nullable=False),
        sa.Column("title", sa.String(200), server_default="Nova conversa", nullable=False),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        _fk("conversations", "user_id", "users"),
    )
    op.create_index("ix_conversations_user_id", "conversations", ["user_id"], unique=False)
    op.create_index(
        "ix_conversations_user_active", "conversations", ["user_id", "deleted_at"], unique=False
    )

    op.create_table(
        "messages",
        *_base_columns(),
        sa.Column("conversation_id", BIG, nullable=False),
        sa.Column("user_id", BIG, nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("model_id", sa.String(160), nullable=True),
        sa.Column("prompt_tokens", sa.Integer(), nullable=True),
        sa.Column("completion_tokens", sa.Integer(), nullable=True),
        sa.Column("meta_json", sa.JSON(), nullable=True),
        _fk("messages", "conversation_id", "conversations"),
        _fk("messages", "user_id", "users"),
    )
    op.create_index("ix_messages_conversation_id", "messages", ["conversation_id"], unique=False)
    op.create_index("ix_messages_user_id", "messages", ["user_id"], unique=False)
    op.create_index(
        "ix_messages_conversation_created",
        "messages",
        ["conversation_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_messages_user_created", "messages", ["user_id", "created_at"], unique=False
    )

    op.create_table(
        "files",
        *_base_columns(),
        sa.Column("user_id", BIG, nullable=False),
        sa.Column("conversation_id", BIG, nullable=True),
        sa.Column("original_name", sa.String(255), nullable=False),
        sa.Column("stored_name", sa.String(255), nullable=False),
        sa.Column("mime_type", sa.String(150), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("text_excerpt", sa.Text(), nullable=True),
        _fk("files", "user_id", "users"),
        _fk("files", "conversation_id", "conversations", ondelete="SET NULL"),
        sa.UniqueConstraint("stored_name", name="uq_files_stored_name"),
    )
    op.create_index("ix_files_user_id", "files", ["user_id"], unique=False)
    op.create_index("ix_files_conversation_id", "files", ["conversation_id"], unique=False)

    op.create_table(
        "message_attachments",
        sa.Column(
            "message_id",
            BIG,
            sa.ForeignKey("messages.id", name="fk_message_attachments_message_id_messages", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "file_id",
            BIG,
            sa.ForeignKey("files.id", name="fk_message_attachments_file_id_files", ondelete="CASCADE"),
            primary_key=True,
        ),
    )

    op.create_table(
        "memories",
        *_base_columns(),
        sa.Column("user_id", BIG, nullable=False),
        sa.Column("source_conversation_id", BIG, nullable=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("category", sa.String(40), server_default="geral", nullable=False),
        sa.Column("importance", sa.SmallInteger(), server_default="5", nullable=False),
        sa.Column("access_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("last_reinforced_at", sa.DateTime(), nullable=True),
        _fk("memories", "user_id", "users"),
        _fk("memories", "source_conversation_id", "conversations", ondelete="SET NULL"),
    )
    op.create_index("ix_memories_user_id", "memories", ["user_id"], unique=False)
    op.create_index(
        "ix_memories_user_importance", "memories", ["user_id", "importance"], unique=False
    )
    op.create_index(
        "ix_memories_user_updated", "memories", ["user_id", "updated_at"], unique=False
    )

    op.create_table(
        "usage_logs",
        *_base_columns(),
        sa.Column("user_id", BIG, nullable=False),
        sa.Column("conversation_id", BIG, nullable=True),
        sa.Column("message_id", BIG, nullable=True),
        sa.Column("model_id", sa.String(160), nullable=False),
        sa.Column("prompt_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("completion_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("total_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("estimated_cost_usd", sa.Float(), nullable=True),
        sa.Column(
            "is_memory_extraction", sa.Boolean(), server_default=sa.false(), nullable=False
        ),
        _fk("usage_logs", "user_id", "users"),
        sa.ForeignKeyConstraint(
            ["conversation_id"],
            ["conversations.id"],
            name="fk_conversation_id_conversations",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["message_id"],
            ["messages.id"],
            name="fk_message_id_messages",
            ondelete="SET NULL",
        ),
    )
    op.create_index("ix_usage_logs_user_id", "usage_logs", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_table("usage_logs")
    op.drop_table("memories")
    op.drop_table("message_attachments")
    op.drop_table("files")
    op.drop_table("messages")
    op.drop_table("conversations")
    op.drop_table("email_tokens")
    op.drop_table("sessions")
    op.drop_table("ai_configurations")
    op.drop_table("user_settings")
    op.drop_table("users")
