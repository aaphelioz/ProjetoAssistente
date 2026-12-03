"""Upload e download de arquivos com verificação de propriedade."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse

from app.api.deps import CurrentUser, DbDep, require_csrf
from app.schemas.file import FileOut
from app.services import conversation_service, file_service

router = APIRouter(prefix="/api/files", tags=["arquivos"])


@router.post("/upload", status_code=201, response_model=FileOut, dependencies=[Depends(require_csrf)])
async def upload(
    db: DbDep,
    user: CurrentUser,
    file: UploadFile = File(...),
    conversation_id: int | None = Form(default=None),
) -> FileOut:
    if conversation_id is not None:
        conversation_service.get_conversation(db, user.id, conversation_id)
    record = await file_service.save_upload(
        db, user.id, file, conversation_id=conversation_id
    )
    return FileOut.model_validate(record)


@router.get("", response_model=list[FileOut])
async def list_uploads(db: DbDep, user: CurrentUser) -> list[FileOut]:
    return [FileOut.model_validate(item) for item in file_service.list_files(db, user.id)]


@router.get("/{file_id}/download")
async def download(file_id: int, db: DbDep, user: CurrentUser) -> FileResponse:
    record = file_service.get_file(db, user.id, file_id)
    return FileResponse(
        file_service._safe_path(record),
        filename=record.original_name,
        media_type=record.mime_type,
    )


@router.delete("/{file_id}", status_code=204, dependencies=[Depends(require_csrf)])
async def remove(file_id: int, db: DbDep, user: CurrentUser) -> None:
    file_service.delete_file(db, file_service.get_file(db, user.id, file_id))
