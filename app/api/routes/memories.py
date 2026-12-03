"""Gerenciamento das memórias de longo prazo da conta."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status

from app.api.deps import CurrentUser, DbDep, require_csrf
from app.schemas.memory import MemoryCreate, MemoryList, MemoryOut, MemoryUpdate
from app.services.memory_service import (
    delete_memory,
    get_memory,
    list_memories,
    update_memory,
    upsert_memory,
)

router = APIRouter(prefix="/api/memories", tags=["memórias"])


@router.get("", response_model=MemoryList)
async def list_all(db: DbDep, user: CurrentUser) -> MemoryList:
    return MemoryList(memories=[MemoryOut.model_validate(m) for m in list_memories(db, user.id)])


@router.post("", status_code=status.HTTP_201_CREATED, response_model=MemoryOut, dependencies=[Depends(require_csrf)])
async def create(payload: MemoryCreate, db: DbDep, user: CurrentUser) -> MemoryOut:
    memory, _ = upsert_memory(db, user.id, payload)
    return MemoryOut.model_validate(memory)


@router.patch("/{memory_id}", response_model=MemoryOut, dependencies=[Depends(require_csrf)])
async def update(
    memory_id: int, payload: MemoryUpdate, db: DbDep, user: CurrentUser
) -> MemoryOut:
    memory = get_memory(db, user.id, memory_id)
    return MemoryOut.model_validate(update_memory(db, memory, payload))


@router.delete("/{memory_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_csrf)])
async def remove(memory_id: int, db: DbDep, user: CurrentUser) -> None:
    delete_memory(db, get_memory(db, user.id, memory_id))
