"""带操作日志记录的 ModelView 基类"""
import json
from sqladmin import ModelView
from starlette.requests import Request
from sqlalchemy import inspect as sa_inspect, select

from app.core.database import AsyncSessionLocal
from app.models.admin import AdminOperationLog

_SENSITIVE_FIELDS = {"hashed_password", "password"}


def _safe_val(key, val):
    if key in _SENSITIVE_FIELDS:
        return "******"
    if val is None:
        return None
    if isinstance(val, (str, int, float, bool)):
        return val
    if hasattr(val, "isoformat"):
        return val.isoformat()
    return str(val)


def _model_to_dict(model) -> dict:
    try:
        mapper = sa_inspect(type(model))
        return {col.key: _safe_val(col.key, getattr(model, col.key, None)) for col in mapper.columns}
    except Exception:
        return {"repr": str(model)}


class LoggingModelView(ModelView):

    async def _write_log(self, request: Request, action: str, resource: str, detail: str):
        log = AdminOperationLog(
            user_id=request.session.get("admin_user_id"),
            username=request.session.get("admin_username", ""),
            action=action,
            resource=resource,
            detail=detail[:4000],
            ip_address=request.client.host if request.client else "",
        )
        async with AsyncSessionLocal() as session:
            session.add(log)
            await session.commit()

    async def on_model_change(self, data: dict, model, is_created: bool, request: Request) -> None:
        """保存前：编辑时用独立 session 查询旧数据"""
        if not is_created:
            try:
                model_class = type(model)
                mapper = sa_inspect(model_class)
                pk_attr = mapper.primary_key[0].key
                pk_value = getattr(model, pk_attr, None)

                if pk_value is not None:
                    async with AsyncSessionLocal() as session:
                        stmt = select(model_class).where(
                            getattr(model_class, pk_attr) == pk_value
                        )
                        result = await session.execute(stmt)
                        old_obj = result.scalar_one_or_none()
                        if old_obj:
                            request.state._admin_old_data = _model_to_dict(old_obj)
                            return
            except Exception:
                pass
            request.state._admin_old_data = {}

    async def after_model_change(self, data: dict, model, is_created: bool, request: Request) -> None:
        resource = self.name
        try:
            if is_created:
                # 新增：用独立 session 重新查询完整数据
                new_data = await self._reload_model_data(model)
                detail = json.dumps({"action": "新增", "data": new_data}, ensure_ascii=False, default=str)
            else:
                # 编辑：对比旧数据和新数据，只记录变更字段
                old_data = getattr(request.state, "_admin_old_data", {})
                new_data = await self._reload_model_data(model)

                changes = {}
                for key in old_data:
                    old_val = old_data.get(key)
                    new_val = new_data.get(key)
                    if old_val != new_val:
                        changes[key] = {"old": old_val, "new": new_val}

                detail = json.dumps(
                    {"action": "编辑", "target": str(model), "changes": changes},
                    ensure_ascii=False, default=str,
                )
        except Exception as e:
            detail = json.dumps({"error": str(e), "target": str(model)}, ensure_ascii=False)

        await self._write_log(request, "create" if is_created else "update", resource, detail)

    async def after_model_delete(self, model, request: Request) -> None:
        resource = self.name
        try:
            model_data = _model_to_dict(model)
            detail = json.dumps({"action": "删除", "data": model_data}, ensure_ascii=False, default=str)
        except Exception as e:
            detail = json.dumps({"action": "delete", "error": str(e)}, ensure_ascii=False)
        await self._write_log(request, "delete", resource, detail)

    async def _reload_model_data(self, model) -> dict:
        """用独立 session 重新查询 model 的最新数据"""
        try:
            model_class = type(model)
            mapper = sa_inspect(model_class)
            pk_attr = mapper.primary_key[0].key
            pk_value = getattr(model, pk_attr, None)

            if pk_value is not None:
                async with AsyncSessionLocal() as session:
                    stmt = select(model_class).where(
                        getattr(model_class, pk_attr) == pk_value
                    )
                    result = await session.execute(stmt)
                    obj = result.scalar_one_or_none()
                    if obj:
                        return _model_to_dict(obj)
        except Exception:
            pass
        return _model_to_dict(model)
