from pydantic import BaseModel, Field


class CaptchaResponse(BaseModel):
    """验证码响应（字段名与前端 LoginRequest.captchaId 保持一致）"""
    captchaId: str = Field(..., alias="captchaId", description="验证码ID")
    image: str = Field(..., alias="image", description="验证码图片 base64（含 data:image/png;base64, 前缀）")

    model_config = {"populate_by_name": True}
