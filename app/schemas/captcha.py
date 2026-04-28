from pydantic import BaseModel


class CaptchaResponse(BaseModel):
    """验证码响应"""
    captcha_id: str
    image_base64: str
