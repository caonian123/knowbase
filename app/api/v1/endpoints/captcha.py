from fastapi import APIRouter, Depends, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.captcha import CaptchaResponse
from app.schemas.response import success, error
from app.repositories.captcha_repository import CaptchaRepository
from app.services.captcha_service import CaptchaService

router = APIRouter()


@router.get("")
async def get_captcha(db: AsyncSession = Depends(get_db)):
    """获取验证码（base64格式），返回统一响应格式"""
    captcha_repo = CaptchaRepository(db)
    service = CaptchaService(captcha_repo)

    captcha_id, image_base64 = await service.create_captcha()
    captcha_data = CaptchaResponse(captchaId=captcha_id, image=image_base64)
    return JSONResponse(content=success(data=captcha_data.model_dump(by_alias=True)))


@router.get("/image")
async def get_captcha_image(captcha_id: str, db: AsyncSession = Depends(get_db)):
    """获取验证码图片（直接返回图片二进制流）"""
    captcha_repo = CaptchaRepository(db)
    service = CaptchaService(captcha_repo)

    image_bytes, content_type = await service.get_captcha_image(captcha_id)

    if not image_bytes:
        from fastapi import HTTPException
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="生成验证码失败",
        )

    return Response(
        content=image_bytes,
        media_type=content_type,
        headers={"X-Captcha-Id": captcha_id},
    )


@router.post("/verify")
async def verify_captcha_code(captcha_id: str, code: str, db: AsyncSession = Depends(get_db)):
    """验证验证码，返回统一响应格式"""
    captcha_repo = CaptchaRepository(db)
    service = CaptchaService(captcha_repo)

    if await service.verify_captcha(captcha_id, code):
        return JSONResponse(content=success(data={"verified": True}))
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content=error(code=400, message="验证码错误或已过期"),
    )
