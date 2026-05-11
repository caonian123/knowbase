import os
import uuid
from datetime import datetime, timedelta
from typing import Optional
from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """验证密码"""
    try:
        return pwd_context.verify(plain_password, hashed_password)
    except Exception:
        return False


def get_password_hash(password: str) -> str:
    """生成密码哈希"""
    return pwd_context.hash(password)


def _get_jwt_key(algorithm: str = None) -> str:
    """获取JWT签名密钥，支持 RS256 和 HS256"""
    algo = algorithm or settings.ALGORITHM
    if algo == "RS256":
        private_key_path = settings.JWT_PRIVATE_KEY_PATH
        if private_key_path and os.path.exists(private_key_path):
            with open(private_key_path, "r") as f:
                return f.read()
        # RS256 配置了但密钥文件不存在，尝试自动生成
        _ensure_rs256_key_pair()
        if os.path.exists(settings.JWT_PRIVATE_KEY_PATH):
            with open(settings.JWT_PRIVATE_KEY_PATH, "r") as f:
                return f.read()
    return settings.SECRET_KEY


def _get_jwt_public_key() -> str:
    """获取JWT公钥（用于验证 RS256 Token）"""
    public_key_path = settings.JWT_PUBLIC_KEY_PATH
    if public_key_path and os.path.exists(public_key_path):
        with open(public_key_path, "r") as f:
            return f.read()
    # 如果公钥文件不存在但配置了RS256，尝试自动生成
    if settings.ALGORITHM == "RS256":
        _ensure_rs256_key_pair()
        if os.path.exists(settings.JWT_PUBLIC_KEY_PATH):
            with open(settings.JWT_PUBLIC_KEY_PATH, "r") as f:
                return f.read()
    return settings.SECRET_KEY


def _ensure_rs256_key_pair():
    """确保 RS256 密钥对存在，不存在则自动生成
    
    密钥文件默认路径：
    - 私钥: keys/jwt_private.pem
    - 公钥: keys/jwt_public.pem
    
    可通过环境变量 JWT_PRIVATE_KEY_PATH / JWT_PUBLIC_KEY_PATH 覆盖
    """
    private_key_path = settings.JWT_PRIVATE_KEY_PATH or "keys/jwt_private.pem"
    public_key_path = settings.JWT_PUBLIC_KEY_PATH or "keys/jwt_public.pem"

    if os.path.exists(private_key_path) and os.path.exists(public_key_path):
        return

    # 自动生成密钥对
    try:
        from cryptography.hazmat.primitives.asymmetric import rsa
        from cryptography.hazmat.primitives import serialization

        # 生成 RSA 密钥对
        private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048,
        )

        # 确保目录存在
        os.makedirs(os.path.dirname(private_key_path), exist_ok=True)

        # 写入私钥
        private_pem = private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption(),
        )
        with open(private_key_path, "wb") as f:
            f.write(private_pem)
        os.chmod(private_key_path, 0o600)  # 仅 owner 可读写

        # 写入公钥
        public_key = private_key.public_key()
        public_pem = public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        with open(public_key_path, "wb") as f:
            f.write(public_pem)
        os.chmod(public_key_path, 0o644)

        import logging
        logging.getLogger(__name__).info(
            f"RS256 key pair auto-generated: private={private_key_path}, public={public_key_path}"
        )
    except ImportError:
        import logging
        logging.getLogger(__name__).warning(
            "cryptography package not installed, cannot auto-generate RS256 key pair. "
            "Install with: pip install cryptography"
        )
    except Exception as e:
        import logging
        logging.getLogger(__name__).error(f"Failed to generate RS256 key pair: {e}")


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """创建访问令牌（支持 HS256 / RS256），包含 jti 用于黑名单"""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({
        "exp": expire,
        "jti": str(uuid.uuid4()),  # JWT ID，用于黑名单
    })
    # 仅在非空时添加 iss/aud 声明，避免空字符串导致解码验证失败
    if settings.JWT_ISSUER:
        to_encode["iss"] = settings.JWT_ISSUER
    if settings.JWT_AUDIENCE:
        to_encode["aud"] = settings.JWT_AUDIENCE
    key = _get_jwt_key()
    encoded_jwt = jwt.encode(to_encode, key, algorithm=settings.ALGORITHM)
    return encoded_jwt


def create_refresh_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """创建刷新令牌"""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    to_encode.update({
        "exp": expire,
        "type": "refresh",
        "jti": str(uuid.uuid4()),
    })
    # 仅在非空时添加 iss 声明
    if settings.JWT_ISSUER:
        to_encode["iss"] = settings.JWT_ISSUER
    key = _get_jwt_key()
    encoded_jwt = jwt.encode(to_encode, key, algorithm=settings.ALGORITHM)
    return encoded_jwt


def decode_access_token(token: str) -> Optional[dict]:
    """解码访问令牌（自动识别 HS256 / RS256）"""
    import logging
    _logger = logging.getLogger(__name__)

    algorithms = [settings.ALGORITHM]
    # 同时支持两种算法验证
    if settings.ALGORITHM == "RS256":
        key = _get_jwt_public_key()
    else:
        key = settings.SECRET_KEY

    try:
        options = {}
        audience = settings.JWT_AUDIENCE
        issuer = settings.JWT_ISSUER
        # 当 issuer/audience 未配置时，禁用对应验证，避免空字符串导致解码失败
        if not audience:
            options["verify_aud"] = False
        if not issuer:
            options["verify_iss"] = False
        kwargs = {"algorithms": algorithms}
        if audience:
            kwargs["audience"] = audience
        if issuer:
            kwargs["issuer"] = issuer
        payload = jwt.decode(token, key, options=options, **kwargs)
        return payload
    except JWTError as e:
        _logger.warning(f"JWT decode failed (algo={settings.ALGORITHM}): {type(e).__name__}: {e}")
        # 如果 RS256 失败，尝试 HS256
        if settings.ALGORITHM == "RS256":
            try:
                payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
                return payload
            except JWTError as e2:
                _logger.warning(f"JWT decode fallback HS256 also failed: {type(e2).__name__}: {e2}")
        return None


# ==================== JWT 黑名单 ====================

async def is_token_blacklisted(token: str) -> bool:
    """检查 JWT 是否在黑名单中（仅提取 jti，避免完整解码开销）"""
    try:
        # 仅解码 payload 部分，不验证签名，提取 jti
        unverified_payload = jwt.get_unverified_claims(token)
        jti = unverified_payload.get("jti")
    except Exception:
        return False

    if not jti:
        return False

    from app.core.redis_client import get_redis
    redis = await get_redis()
    return await redis.exists(f"auth:jwt_blacklist:{jti}")


async def blacklist_token(token: str) -> None:
    """将 JWT 加入黑名单（TTL = Token 剩余有效期）"""
    payload = decode_access_token(token)
    if not payload:
        return

    jti = payload.get("jti")
    exp = payload.get("exp")

    if not jti:
        return

    from app.core.redis_client import get_redis
    redis = await get_redis()

    # 计算剩余有效期
    if exp:
        now = datetime.utcnow().timestamp()
        ttl = max(1, int(exp - now))
    else:
        ttl = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60

    await redis.setex(f"auth:jwt_blacklist:{jti}", ttl, "1")


# ==================== Refresh Token Redis 存储 ====================

async def store_refresh_token(refresh_token: str, user_id: str, username: str) -> None:
    """存储 Refresh Token 到 Redis"""
    import json
    from app.core.redis_client import get_redis
    redis = await get_redis()

    payload = decode_access_token(refresh_token)
    ttl = settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400  # 天转秒

    data = json.dumps({
        "user_id": user_id,
        "username": username,
        "created_at": datetime.now().isoformat(),
    })

    await redis.setex(f"auth:refresh_token:{refresh_token}", ttl, data)


async def verify_refresh_token(refresh_token: str) -> Optional[dict]:
    """验证 Refresh Token 是否有效"""
    import json
    from app.core.redis_client import get_redis
    redis = await get_redis()

    data = await redis.get(f"auth:refresh_token:{refresh_token}")
    if not data:
        return None

    try:
        return json.loads(data)
    except (json.JSONDecodeError, TypeError):
        return None


async def remove_refresh_token(refresh_token: str) -> None:
    """删除 Refresh Token"""
    from app.core.redis_client import get_redis
    redis = await get_redis()
    await redis.delete(f"auth:refresh_token:{refresh_token}")


async def rotate_refresh_token(old_token: str, new_token: str, user_id: str, username: str) -> None:
    """轮换 Refresh Token（删除旧的，存储新的）"""
    await remove_refresh_token(old_token)
    await store_refresh_token(new_token, user_id, username)
