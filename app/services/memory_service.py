"""Memória de longo prazo: CRUD, deduplicação e recuperação por relevância."""

from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import NotFound
from app.db.base import utcnow
from app.models.memory import Memory
from app.schemas.memory import MemoryCreate, MemoryUpdate

_STOPWORDS = {
    "a", "o", "e", "de", "do", "da", "em", "um", "uma", "que", "para", "com",
    "não", "mais", "como", "por", "se", "ao", "os", "as", "nos", "nas", "meu",
    "minha", "the", "and", "for", "with", "is", "are", "to", "of", "in",
}


def _tokens(text: str) -> set[str]:
    return {word for word in re.findall(r"[a-z0-9_]+", text.lower()) if word not in _STOPWORDS and len(word) > 1}


def list_memories(db: Session, user_id: int) -> list[Memory]:
    return list(
        db.execute(
            select(Memory)
            .where(Memory.user_id == user_id)
            .order_by(Memory.importance.desc(), Memory.updated_at.desc())
        ).scalars()
    )


def get_memory(db: Session, user_id: int, memory_id: int) -> Memory:
    memory = db.execute(
        select(Memory).where(Memory.id == memory_id, Memory.user_id == user_id)
    ).scalar_one_or_none()
    if memory is None:
        raise NotFound("Memória não encontrada")
    return memory


def _find_duplicate(db: Session, user_id: int, title: str, content: str) -> Memory | None:
    title_tokens = _tokens(title)
    content_tokens = _tokens(content)
    candidates = db.execute(
        select(Memory).where(Memory.user_id == user_id).order_by(Memory.updated_at.desc()).limit(200)
    ).scalars()
    for candidate in candidates:
        existing_title = _tokens(candidate.title)
        existing_content = _tokens(candidate.content)
        title_overlap = len(title_tokens & existing_title) / max(1, len(title_tokens | existing_title))
        content_overlap = len(content_tokens & existing_content) / max(1, len(content_tokens | existing_content))
        if title_overlap >= 0.7 or content_overlap >= 0.8:
            return candidate
    return None


def upsert_memory(
    db: Session,
    user_id: int,
    payload: MemoryCreate,
    *,
    source_conversation_id: int | None = None,
    commit: bool = True,
) -> tuple[Memory, bool]:
    """Cria ou reforça uma memória. Retorna (memória, foi_criada)."""
    existing = _find_duplicate(db, user_id, payload.title, payload.content)
    if existing:
        existing.content = payload.content
        existing.category = payload.category
        existing.importance = max(existing.importance, payload.importance)
        existing.last_reinforced_at = utcnow()
        if source_conversation_id:
            existing.source_conversation_id = source_conversation_id
        if commit:
            db.commit()
            db.refresh(existing)
        return existing, False

    memory = Memory(
        user_id=user_id,
        title=payload.title[:200],
        content=payload.content[:4000],
        category=payload.category[:40],
        importance=payload.importance,
        source_conversation_id=source_conversation_id,
        last_reinforced_at=utcnow(),
    )
    db.add(memory)
    if commit:
        db.commit()
        db.refresh(memory)
    else:
        db.flush()
    return memory, True


def update_memory(db: Session, memory: Memory, payload: MemoryUpdate) -> Memory:
    for field in ("title", "content", "category", "importance"):
        value = getattr(payload, field)
        if value is not None:
            setattr(memory, field, value)
    db.commit()
    db.refresh(memory)
    return memory


def delete_memory(db: Session, memory: Memory) -> None:
    db.delete(memory)
    db.commit()


def retrieve_relevant(
    db: Session,
    user_id: int,
    query: str,
    *,
    limit: int | None = None,
) -> list[Memory]:
    """Recupera apenas memórias potencialmente relevantes ao contexto atual."""
    limit = limit or settings.memory_max_items_in_prompt
    query_tokens = _tokens(query)
    if not query_tokens:
        return []

    candidates = db.execute(
        select(Memory).where(Memory.user_id == user_id)
    ).scalars()
    now = utcnow()
    scored: list[tuple[float, Memory]] = []
    for memory in candidates:
        title_tokens = _tokens(memory.title)
        content_tokens = _tokens(memory.content)
        overlap = 2 * len(query_tokens & title_tokens) + len(query_tokens & content_tokens)
        if overlap == 0:
            continue
        days = max(0.0, (now - (memory.updated_at or now)).total_seconds() / 86400)
        recency = 1.0 / (1.0 + days / 30.0)
        score = overlap + memory.importance * 0.4 + recency
        scored.append((score, memory))

    scored.sort(key=lambda item: item[0], reverse=True)
    selected = [memory for _, memory in scored[:limit]]
    for memory in selected:
        memory.access_count += 1
    if selected:
        db.commit()
    return selected


def format_memories_for_prompt(memories: list[Memory]) -> str:
    if not memories:
        return "Nenhuma memória relevante foi recuperada para esta conversa."
    lines = []
    for memory in memories:
        lines.append(
            f"- [{memory.category}; relevância {memory.importance}/10] "
            f"{memory.title}: {memory.content[:600]}"
        )
    return "\n".join(lines)
