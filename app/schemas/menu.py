from typing import Optional, List
from pydantic import BaseModel


class MenuCreate(BaseModel):
    menu_key: str
    parent_id: Optional[int] = None
    path: str = ""
    name: str
    icon: str = ""
    component: str = ""
    permission: str = ""
    group: str = ""
    sort_order: int = 0
    enabled: bool = True
    is_visible: bool = True
    description: str = ""


class MenuUpdate(BaseModel):
    parent_id: Optional[int] = None
    path: Optional[str] = None
    name: Optional[str] = None
    icon: Optional[str] = None
    component: Optional[str] = None
    permission: Optional[str] = None
    group: Optional[str] = None
    sort_order: Optional[int] = None
    enabled: Optional[bool] = None
    is_visible: Optional[bool] = None
    description: Optional[str] = None


class MenuResponse(BaseModel):
    id: int
    menu_key: str
    parent_id: Optional[int] = None
    path: str
    name: str
    icon: str
    component: str
    permission: str
    group: str
    sort_order: int
    enabled: bool
    is_visible: bool
    description: str

    model_config = {"from_attributes": True}


class MenuTreeItem(MenuResponse):
    children: List["MenuTreeItem"] = []


class MenuBatchImport(BaseModel):
    menus: List[MenuCreate]
    overwrite: bool = False


class MenuMoveRequest(BaseModel):
    new_parent_id: Optional[int] = None
    new_sort_order: int = 0
