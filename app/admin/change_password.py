"""管理员修改密码"""
from starlette.requests import Request
from starlette.responses import HTMLResponse, RedirectResponse
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.security import verify_password, get_password_hash
from app.models.admin import AdminUser


async def change_password_page(request: Request):
    """修改密码页面（GET 显示表单，POST 处理提交）"""
    user_id = request.session.get("admin_user_id")
    if not user_id:
        return RedirectResponse(url="/admin/login", status_code=302)

    username = request.session.get("admin_username", "")
    error = ""
    success = ""

    if request.method == "POST":
        form = await request.form()
        old_password = form.get("old_password", "")
        new_password = form.get("new_password", "")
        confirm_password = form.get("confirm_password", "")

        if not old_password or not new_password:
            error = "请填写所有字段"
        elif new_password != confirm_password:
            error = "两次输入的新密码不一致"
        elif len(new_password) < 6:
            error = "新密码长度不能少于6位"
        else:
            async with AsyncSessionLocal() as session:
                result = await session.execute(
                    select(AdminUser).where(AdminUser.id == user_id)
                )
                user = result.scalar_one_or_none()

                if not user:
                    error = "用户不存在"
                elif not verify_password(old_password, user.hashed_password):
                    error = "原密码错误"
                else:
                    user.hashed_password = get_password_hash(new_password)
                    await session.commit()
                    success = "密码修改成功"

    html = f"""<!DOCTYPE html>
<html lang="zh">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>修改密码 - 管理后台</title>
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/@tabler/core@1.0.0-beta17/dist/css/tabler.min.css">
</head>
<body class="d-flex flex-column bg-white">
    <div class="page page-center">
        <div class="container container-tight py-4">
            <div class="text-center mb-4">
                <a href="/admin" class="navbar-brand"><h2>管理后台</h2></a>
            </div>
            <div class="card card-md">
                <div class="card-body">
                    <h2 class="h2 text-center mb-4">修改密码</h2>
                    <p class="text-muted text-center">当前用户: <strong>{username}</strong></p>
                    {'<div class="alert alert-danger">' + error + '</div>' if error else ''}
                    {'<div class="alert alert-success">' + success + '</div>' if success else ''}
                    <form method="post" autocomplete="off">
                        <div class="mb-3">
                            <label class="form-label">原密码</label>
                            <input type="password" name="old_password" class="form-control" required>
                        </div>
                        <div class="mb-3">
                            <label class="form-label">新密码</label>
                            <input type="password" name="new_password" class="form-control" required minlength="6">
                        </div>
                        <div class="mb-3">
                            <label class="form-label">确认新密码</label>
                            <input type="password" name="confirm_password" class="form-control" required minlength="6">
                        </div>
                        <div class="form-footer">
                            <button type="submit" class="btn btn-primary w-100">确认修改</button>
                        </div>
                    </form>
                </div>
            </div>
            <div class="text-center text-muted mt-3">
                <a href="/admin">← 返回管理后台</a>
            </div>
        </div>
    </div>
</body>
</html>"""
    return HTMLResponse(html)
