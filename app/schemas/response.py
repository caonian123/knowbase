from typing import Any, Optional

from pydantic import BaseModel


class APIResponse(BaseModel):
    """统一响应模型"""
    code: int = 0
    message: str = "success"
    data: Optional[Any] = None

    model_config = {
        "arbitrary_types_allowed": True,
    }


def success(data: Any = None, message: str = "success") -> dict:
    """快速构造成功响应"""
    return {"code": 0, "message": message, "data": data}


def error(code: int = -1, message: str = "error", data: Any = None) -> dict:
    """快速构造错误响应"""
    return {"code": code, "message": message, "data": data}
