import uuid
import base64
import random
import string
from io import BytesIO
from datetime import datetime, timedelta
from PIL import Image, ImageDraw, ImageFont, ImageFilter

from app.models.captcha import Captcha
from app.repositories.captcha_repository import CaptchaRepository


def generate_captcha_text(length: int = 4) -> str:
    """生成验证码文本"""
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=length))


def generate_captcha_image(text: str, width: int = 120, height: int = 40) -> bytes:
    """生成验证码图片"""
    image = Image.new('RGB', (width, height), color='white')
    draw = ImageDraw.Draw(image)

    try:
        font = ImageFont.truetype('/System/Library/Fonts/Arial.ttf', 28)
    except:
        try:
            font = ImageFont.truetype('arial.ttf', 28)
        except:
            font = ImageFont.load_default()

    for i, char in enumerate(text):
        x = 20 + i * 25
        y = random.randint(0, 5)
        color = (random.randint(0, 100), random.randint(0, 100), random.randint(0, 100))
        draw.text((x, y), char, font=font, fill=color)

    for _ in range(30):
        x1 = random.randint(0, width)
        y1 = random.randint(0, height)
        x2 = random.randint(0, width)
        y2 = random.randint(0, height)
        draw.line([(x1, y1), (x2, y2)], fill=(random.randint(150, 200), random.randint(150, 200), random.randint(150, 200)), width=1)

    for _ in range(80):
        x = random.randint(0, width)
        y = random.randint(0, height)
        draw.point((x, y), fill=(random.randint(0, 255), random.randint(0, 255), random.randint(0, 255)))

    image = image.filter(ImageFilter.SMOOTH)

    buffer = BytesIO()
    image.save(buffer, format='PNG')
    return buffer.getvalue()


class CaptchaService:
    def __init__(self, captcha_repo: CaptchaRepository):
        self.captcha_repo = captcha_repo

    async def create_captcha(self) -> tuple[str, str]:
        """创建验证码，存入数据库，返回 (captcha_id, image_base64)"""
        text = generate_captcha_text()
        image_bytes = generate_captcha_image(text)
        image_base64 = base64.b64encode(image_bytes).decode('utf-8')
        image_base64 = f"data:image/png;base64,{image_base64}"

        captcha_id = uuid.uuid4().hex[:16]
        captcha = Captcha(
            id=captcha_id,
            code=text,
            image_data=image_base64,
            expires_at=datetime.now() + timedelta(minutes=5),
            is_used=False,
        )
        await self.captcha_repo.create(captcha)
        return captcha_id, image_base64

    async def verify_captcha(self, captcha_id: str, user_input: str) -> bool:
        """验证验证码"""
        captcha = await self.captcha_repo.get_by_id(captcha_id)
        if not captcha:
            return False
        if captcha.is_used:
            return False
        if datetime.now() > captcha.expires_at:
            return False
        if captcha.code.upper() == user_input.upper():
            await self.captcha_repo.mark_used(captcha_id)
            return True
        return False

    async def get_captcha_image(self, captcha_id: str) -> tuple[bytes, str]:
        """获取验证码图片"""
        captcha = await self.captcha_repo.get_by_id(captcha_id)
        if not captcha:
            return None, None
        # 重新生成图片（因为 image_data 是 base64）
        image_bytes = generate_captcha_image(captcha.code)
        return image_bytes, 'image/png'

    async def cleanup_expired(self) -> int:
        """清理过期和已使用的验证码"""
        return await self.captcha_repo.cleanup_expired()
