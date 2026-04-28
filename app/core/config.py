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
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    # Elasticsearch 配置
    ELASTICSEARCH_URL: str = "http://10.32.8.192:9200"
    ELASTICSEARCH_USERNAME: str = ""
    ELASTICSEARCH_PASSWORD: str = ""
    ELASTICSEARCH_INDEX_PREFIX: str = "api-logs"
    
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
