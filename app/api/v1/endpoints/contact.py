import io
from typing import Optional
from datetime import datetime

from fastapi import APIRouter, Depends, Query, UploadFile, File
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.repositories.contact_repository import ContactRepository
from app.repositories.department_repository import DepartmentRepository
from app.schemas.contact import ContactResponse, ContactImportRow, ContactCreate, ContactUpdate
from app.services.contact_service import ContactService

router = APIRouter()


@router.get("/contact/")
async def search_contacts(
    name: Optional[str] = Query(None, description="姓名模糊搜索"),
    no: Optional[str] = Query(None, description="工号搜索"),
    mobile_no: Optional[str] = Query(None, description="手机号搜索"),
    department_id: Optional[int] = Query(None, description="部门筛选"),
    is_available: Optional[int] = Query(None, description="状态: 1在职 0离职"),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """搜索通讯录"""
    svc = ContactService(ContactRepository(db))
    contacts, total = await svc.search(
        name=name, no=no, mobile_no=mobile_no,
        department_id=department_id, is_available=is_available,
        skip=(page - 1) * size, limit=size,
    )
    return {"total": total, "page": page, "size": size, "items": contacts}


# ==================== 固定路径（必须在 /{uid} 之前） ====================

@router.get("/contact/export/template")
async def download_template():
    """下载导入模板"""
    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "通讯录导入模板"
    ws.append(["姓名", "工号", "职务", "手机号", "邮箱", "部门名称", "备注"])
    ws.append(["张三", "EMP001", "工程师", "13800138000", "zhangsan@example.com", "技术部", ""])

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=contact_template.xlsx"},
    )


@router.get("/contact/export/all")
async def export_contacts(
    department_id: Optional[int] = Query(None, description="按部门导出"),
    db: AsyncSession = Depends(get_db),
):
    """导出通讯录为 Excel"""
    import openpyxl

    svc = ContactService(ContactRepository(db))
    contacts, _ = await svc.search(department_id=department_id, skip=0, limit=100000)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "通讯录"
    ws.append(["UID", "姓名", "工号", "职务", "手机号", "邮箱", "部门", "状态", "创建时间"])

    for c in contacts:
        ws.append([
            c.uid, c.name, c.no or "", c.position or "",
            c.mobile_no or "", c.email or "",
            c.parse_dept or "", "在职" if c.is_available else "离职",
            c.ctime.strftime("%Y-%m-%d %H:%M") if c.ctime else "",
        ])

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    filename = f"contacts_{datetime.now().strftime('%Y%m%d%H%M%S')}.xlsx"
    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.post("/contact/import")
async def import_contacts(
    file: UploadFile = File(..., description="Excel 文件"),
    db: AsyncSession = Depends(get_db),
):
    """批量导入通讯录"""
    import openpyxl

    content = await file.read()
    wb = openpyxl.load_workbook(io.BytesIO(content))
    ws = wb.active

    rows = []
    for i, row in enumerate(ws.iter_rows(min_row=2, values_only=True)):
        if not row[0]:
            continue
        rows.append(ContactImportRow(
            name=str(row[0]).strip(),
            no=str(row[1]).strip() if row[1] else None,
            position=str(row[2]).strip() if row[2] else None,
            mobile_no=str(row[3]).strip() if row[3] else None,
            email=str(row[4]).strip() if row[4] else None,
            department_name=str(row[5]).strip() if row[5] else None,
            memo=str(row[6]).strip() if row[6] else None,
        ))

    svc = ContactService(ContactRepository(db), DepartmentRepository(db))
    count = await svc.bulk_import(rows)
    return {"imported": count}


@router.post("/contact/", response_model=ContactResponse, status_code=201)
async def create_contact(data: ContactCreate, db: AsyncSession = Depends(get_db)):
    svc = ContactService(ContactRepository(db))
    return await svc.create(data)


# ==================== 参数化路径（放最后） ====================

@router.get("/contact/{uid}", response_model=ContactResponse)
async def get_contact(uid: int, db: AsyncSession = Depends(get_db)):
    svc = ContactService(ContactRepository(db))
    return await svc.get_by_uid(uid)


@router.put("/contact/{uid}", response_model=ContactResponse)
async def update_contact(uid: int, data: ContactUpdate, db: AsyncSession = Depends(get_db)):
    svc = ContactService(ContactRepository(db))
    return await svc.update(uid, data)


@router.put("/contact/{uid}/disable", response_model=ContactResponse)
async def disable_contact(uid: int, db: AsyncSession = Depends(get_db)):
    """禁用员工"""
    svc = ContactService(ContactRepository(db))
    return await svc.disable(uid)


@router.delete("/contact/{uid}", status_code=204)
async def delete_contact(uid: int, db: AsyncSession = Depends(get_db)):
    """软删除员工"""
    svc = ContactService(ContactRepository(db))
    await svc.soft_delete(uid)
