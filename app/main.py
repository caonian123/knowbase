from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from contextlib import asynccontextmanager

from app.core.config import settings
from app.core.database import engine
from app.core.elasticsearch import get_es_client, close_es_client, ensure_index_template
from app.api.v1.router import api_router
from app.middleware.access_log import AccessLogMiddleware
from app.admin.setup import setup_admin


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动时：初始化 ES 索引模板
    try:
        await ensure_index_template()
    except Exception as e:
        import logging
        logging.warning(f"Failed to create ES index template: {e}")
    yield
    # 关闭时：释放连接
    await close_es_client()
    await engine.dispose()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    openapi_url=f"{settings.API_PREFIX}/openapi.json",
    lifespan=lifespan
)

# Session 中间件（sqladmin 认证需要）
app.add_middleware(SessionMiddleware, secret_key=settings.SECRET_KEY)

# CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册中间件（注意顺序：后添加的先执行）
app.add_middleware(AccessLogMiddleware)

# 挂载静态文件
app.mount("/static/admin", StaticFiles(directory="app/static/admin"), name="admin-static")

# ES 日志页面（在 admin 之前注册，避免路由冲突）
from app.admin.es_log_view import es_log_page
app.add_api_route("/admin/es-logs", es_log_page, methods=["GET"], include_in_schema=False)

# 注册 Admin 后台
setup_admin(app)

# 注册路由
app.include_router(api_router, prefix=settings.API_PREFIX)


@app.get("/health")
async def health_check():
    return {"status": "healthy"}
