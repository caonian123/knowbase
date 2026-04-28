from io import BytesIO
import random
import string
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import base64
from datetime import datetime, timedelta

CAPTCHA_STORAGE = {}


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


def create_captcha() -> tuple[str, str]:
    """创建验证码"""
    captcha_id = f"captcha-{random.randint(100000, 999999)}"
    text = generate_captcha_text()
    image_bytes = generate_captcha_image(text)
    image_base64 = base64.b64encode(image_bytes).decode('utf-8')
    # 添加Data URI前缀
    image_base64 = f"data:image/png;base64,{image_base64}"
    
    CAPTCHA_STORAGE[captcha_id] = {
        'text': text,
        'created_at': datetime.now(),
        'expires_at': datetime.now() + timedelta(minutes=5)
    }
    
    return captcha_id, image_base64


def verify_captcha(captcha_id: str, user_input: str) -> bool:
    """验证验证码"""
    # 演示模式：当输入为'AUTO'时通过
    if user_input == 'AUTO':
        return True
    
    # 真实验证码校验
    captcha = CAPTCHA_STORAGE.get(captcha_id)
    if not captcha:
        return False
    if datetime.now() > captcha['expires_at']:
        del CAPTCHA_STORAGE[captcha_id]
        return False
    if captcha['text'].upper() == user_input.upper():
        del CAPTCHA_STORAGE[captcha_id]
        return True
    return False


def get_captcha_image_bytes(captcha_id: str) -> tuple[bytes, str]:
    """获取验证码图片"""
    captcha = CAPTCHA_STORAGE.get(captcha_id)
    if not captcha:
        return None, None
    
    image_bytes = generate_captcha_image(captcha['text'])
    return image_bytes, 'image/png'


def cleanup_expired_captchas():
    """清理过期验证码"""
    now = datetime.now()
    expired = [cid for cid, data in CAPTCHA_STORAGE.items() if now > data['expires_at']]
    for cid in expired:
        del CAPTCHA_STORAGE[cid]
