from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.middleware.sessions import SessionMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException
from contextlib import asynccontextmanager

from app.core.config import settings
from app.core.database import engine
from app.core.elasticsearch import get_es_client, close_es_client, ensure_index_template
from app.api.v1.router import api_router
from app.middleware.access_log import AccessLogMiddleware
from app.middleware.response_wrapper import ResponseWrapperMiddleware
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
    lifespan=lifespan,
    redirect_slashes=False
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

# 注册中间件
app.add_middleware(AccessLogMiddleware)
app.add_middleware(ResponseWrapperMiddleware)

# 挂载静态文件
app.mount("/static/admin", StaticFiles(directory="app/static/admin"), name="admin-static")

# ES 日志页面（在 admin 之前注册，避免路由冲突）
from app.admin.es_log_view import es_log_page
app.add_api_route("/admin/es-logs", es_log_page, methods=["GET"], include_in_schema=False)

# 注册 Admin 后台
setup_admin(app)

# 注册路由
app.include_router(api_router, prefix=settings.API_PREFIX)


# ==================== 全局异常处理器 ====================

@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """统一 HTTP 异常响应格式为 {code, message, data}"""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "code": exc.status_code,
            "message": exc.detail,
            "data": None,
        },
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """统一未捕获异常响应格式"""
    import logging
    logging.getLogger(__name__).exception(f"Unhandled exception: {exc}")
    return JSONResponse(
        status_code=500,
        content={
            "code": 500,
            "message": "Internal Server Error",
            "data": None,
        },
    )


@app.exception_handler(ValueError)
async def value_error_handler(request: Request, exc: ValueError):
    """统一参数校验异常响应格式"""
    return JSONResponse(
        status_code=400,
        content={
            "code": 400,
            "message": str(exc),
            "data": None,
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """统一请求参数校验失败响应格式"""
    errors = exc.errors()
    # 拼接所有校验错误信息
    messages = []
    for err in errors:
        loc = " -> ".join(str(l) for l in err.get("loc", []))
        msg = err.get("msg", "")
        messages.append(f"{loc}: {msg}" if loc else msg)
    message = "; ".join(messages) if messages else "请求参数校验失败"
    return JSONResponse(
        status_code=422,
        content={
            "code": 422,
            "message": message,
            "data": errors,
        },
    )


@app.get("/health")
async def health_check():
    return {"status": "healthy"}
