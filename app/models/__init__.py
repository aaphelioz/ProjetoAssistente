"""Modelos ORM. Importar este módulo registra todas as tabelas no metadata."""

from app.models.conversation import Conversation, Message, message_attachments
from app.models.file import StoredFile
from app.models.memory import Memory
from app.models.usage import UsageLog
from app.models.user import AIConfiguration, EmailToken, Session, User, UserSettings

__all__ = [
    "AIConfiguration",
    "Conversation",
    "EmailToken",
    "Memory",
    "Message",
    "Session",
    "StoredFile",
    "UsageLog",
    "User",
    "UserSettings",
    "message_attachments",
]
