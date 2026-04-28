import os
import uuid

from fastapi import HTTPException, status, UploadFile

from app.models.file import File
from app.repositories.file_repository import FileRepository


class FileService:
    def __init__(self, file_repo: FileRepository):
        self.file_repo = file_repo

    @property
    def upload_dir(self) -> str:
        return os.getenv("UPLOAD_DIR", "./uploads")

    def _ensure_upload_dir(self) -> None:
        os.makedirs(self.upload_dir, exist_ok=True)

    async def upload(self, user_id: str, file: UploadFile, message_id: str = None) -> File:
        """上传文件"""
        self._ensure_upload_dir()

        file_ext = file.filename.split(".")[-1] if "." in file.filename else ""
        file_id = uuid.uuid4().hex[:16]
        saved_filename = f"{file_id}.{file_ext}" if file_ext else file_id
        file_path = os.path.join(self.upload_dir, saved_filename)

        content = await file.read()
        with open(file_path, "wb") as f:
            f.write(content)

        file_size = len(content)
        mime_type = file.content_type or "application/octet-stream"
        file_type = mime_type.split("/")[0] if file.content_type else "other"

        upload_file = File(
            id=file_id,
            user_id=user_id,
            message_id=message_id,
            original_name=file.filename,
            file_name=saved_filename,
            file_path=file_path,
            file_size=file_size,
            mime_type=mime_type,
            file_type=file_type,
            is_deleted=False,
        )
        return await self.file_repo.create(upload_file)

    async def delete_file(self, file_id: str, user_id: str) -> bool:
        """删除文件（软删除）"""
        upload_file = await self.file_repo.get_by_id(file_id)
        if not upload_file:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="文件不存在",
            )
        if upload_file.user_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="无权删除此文件",
            )

        # 软删除数据库记录
        await self.file_repo.soft_delete(file_id)
        return True
