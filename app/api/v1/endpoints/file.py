from fastapi import APIRouter, Depends, UploadFile, File, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.dependencies.auth import get_current_active_user
from app.models.user import User
from app.schemas.file import FileResponse
from app.repositories.file_repository import FileRepository
from app.services.file_service import FileService

router = APIRouter()


@router.post("/file/upload", response_model=FileResponse, status_code=status.HTTP_201_CREATED)
async def upload_file(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """上传文件"""
    file_repo = FileRepository(db)
    service = FileService(file_repo)

    uploaded = await service.upload(current_user.id, file)
    return FileResponse.model_validate(uploaded)


@router.delete("/file/{file_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_file(
    file_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """删除文件（软删除）"""
    file_repo = FileRepository(db)
    service = FileService(file_repo)

    await service.delete_file(file_id, current_user.id)
