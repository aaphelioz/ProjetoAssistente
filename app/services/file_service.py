"""Upload, armazenamento e leitura segura de arquivos por usuário."""

from __future__ import annotations

import hashlib
import uuid
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import BadRequest, NotFound
from app.core.security import safe_filename
from app.models.file import StoredFile

_TEXT_MIMES = {
    "text/plain", "text/markdown", "text/csv", "text/html", "text/css",
    "application/json", "application/xml", "application/javascript",
    "application/x-python-code", "application/x-javascript",
}
_TEXT_EXTENSIONS = {".txt", ".md", ".py", ".js", ".ts", ".jsx", ".tsx", ".json", ".csv", ".css", ".html", ".cpp", ".c", ".h", ".java", ".sql", ".yml", ".yaml", ".xml"}
_BLOCKED_EXTENSIONS = {".exe", ".dll", ".bat", ".cmd", ".ps1", ".sh", ".msi", ".scr", ".php", ".phtml"}
_MAX_TEXT_CHARS = 20000


def _safe_path(file: StoredFile) -> Path:
    root = settings.upload_path.resolve()
    path = (root / str(file.user_id) / file.stored_name).resolve()
    if root not in path.parents:
        raise BadRequest("Caminho de arquivo inválido")
    return path


async def save_upload(
    db: Session,
    user_id: int,
    upload: UploadFile,
    *,
    conversation_id: int | None = None,
) -> StoredFile:
    original = safe_filename(upload.filename or "arquivo")
    suffix = Path(original).suffix.lower()
    if suffix in _BLOCKED_EXTENSIONS:
        raise BadRequest("Tipo de arquivo não permitido")

    content = await upload.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(content) > settings.max_upload_mb * 1024 * 1024:
        raise BadRequest(f"Arquivo excede o limite de {settings.max_upload_mb} MB")
    if not content:
        raise BadRequest("Arquivo vazio")

    mime = upload.content_type or "application/octet-stream"
    digest = hashlib.sha256(content).hexdigest()
    stored_name = f"{uuid.uuid4().hex}_{original}"
    directory = settings.upload_path / str(user_id)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / stored_name).write_bytes(content)

    excerpt = None
    if mime.startswith("text/") or suffix in _TEXT_EXTENSIONS or mime in _TEXT_MIMES:
        try:
            excerpt = content.decode("utf-8")[:_MAX_TEXT_CHARS]
        except UnicodeDecodeError:
            excerpt = None

    record = StoredFile(
        user_id=user_id,
        conversation_id=conversation_id,
        original_name=original,
        stored_name=stored_name,
        mime_type=mime,
        size_bytes=len(content),
        sha256=digest,
        text_excerpt=excerpt,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def list_files(db: Session, user_id: int) -> list[StoredFile]:
    return list(
        db.execute(
            select(StoredFile)
            .where(StoredFile.user_id == user_id)
            .order_by(StoredFile.created_at.desc())
            .limit(200)
        ).scalars()
    )


def get_file(db: Session, user_id: int, file_id: int) -> StoredFile:
    file = db.execute(
        select(StoredFile).where(StoredFile.id == file_id, StoredFile.user_id == user_id)
    ).scalar_one_or_none()
    if file is None:
        raise NotFound("Arquivo não encontrado")
    return file


def get_files_by_ids(db: Session, user_id: int, ids: list[int]) -> list[StoredFile]:
    if not ids:
        return []
    unique_ids = list(dict.fromkeys(ids))
    files = list(
        db.execute(
            select(StoredFile).where(
                StoredFile.user_id == user_id, StoredFile.id.in_(unique_ids)
            )
        ).scalars()
    )
    if len(files) != len(unique_ids):
        raise NotFound("Um ou mais arquivos não pertencem a esta conta")
    return files


def delete_file(db: Session, file: StoredFile) -> None:
    path = _safe_path(file)
    db.delete(file)
    db.commit()
    if path.exists():
        path.unlink(missing_ok=True)
