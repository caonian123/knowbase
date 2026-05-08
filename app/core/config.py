from pydantic_settings import BaseSettings
from typing import List, Union


class Settings(BaseSettings):
    # 应用配置
    APP_NAME: str = "FastAPI Project"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    API_PREFIX: str = "/api/v1"
    
    # 数据库配置 (KingbaseES / PostgreSQL)
    DATABASE_URL: str
    DB_ECHO: bool = False
    DB_SCHEMA: str = "newybt"

    # Redis 配置
    REDIS_URL: str = "redis://10.32.8.192:6379/0"
    
    # JWT 配置
    SECRET_KEY: str
    ALGORITHM: str = "RS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30
    JWT_PRIVATE_KEY_PATH: str = "keys/jwt_private.pem"
    JWT_PUBLIC_KEY_PATH: str = "keys/jwt_public.pem"
    JWT_ISSUER: str = ""
    JWT_AUDIENCE: str = ""
    
    # Elasticsearch 配置
    ELASTICSEARCH_URL: str = "http://10.32.8.192:9200"
    ELASTICSEARCH_USERNAME: str = ""
    ELASTICSEARCH_PASSWORD: str = ""
    ELASTICSEARCH_INDEX_PREFIX: str = "api-logs"

    # 中间件开关
    AUDIT_LOG_ENABLED: bool = True
    AUTH_ENABLED: bool = True
    RATE_LIMIT_ENABLED: bool = True
    ROUTING_ENABLED: bool = True
    IP_WHITELIST_ENABLED: bool = False

    # Prometheus 监控配置
    METRICS_ENABLED: bool = True

    # CORS 配置
    ALLOWED_ORIGINS: Union[List[str], str] = "*"
    
    @property
    def cors_origins(self) -> List[str]:
        """处理 CORS 配置"""
        if isinstance(self.ALLOWED_ORIGINS, str):
            if self.ALLOWED_ORIGINS == "*":
                return ["*"]
            return [origin.strip() for origin in self.ALLOWED_ORIGINS.split(",")]
        return self.ALLOWED_ORIGINS
    
    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
