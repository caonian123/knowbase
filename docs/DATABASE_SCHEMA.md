# KL-AI-FastAPI 数据库表结构文档

> 生成日期：2026/04/27  
> 数据库：MySQL  
> ORM：SQLAlchemy 2.0  
> 总表数：16 张

---

## 目录

1. [业务表](#一业务表)
   - [account](#1-account)
   - [remote_url](#2-remote_url)
   - [api_workflow](#3-api_workflow)
   - [biz_role](#4-biz_role)
   - [biz_user_role](#5-biz_user_role)
   - [biz_role_workflow](#6-biz_role_workflow)
   - [department](#7-department)
   - [staff_oa](#8-staff_oa)
2. [后台管理表](#二后台管理表)
   - [admin_user](#1-admin_user)
   - [admin_role](#2-admin_role)
   - [admin_permission](#3-admin_permission)
   - [role_permission](#4-role_permission)
   - [admin_user_role](#5-admin_user_role)
   - [admin_menu](#6-admin_menu)
   - [role_menu](#7-role_menu)
   - [admin_operation_log](#8-admin_operation_log)
3. [表关系图](#三表关系图)

---

## 一、业务表

### 1. account

**说明**：业务用户表（系统终端用户，用于注册/登录）  
**模型**：`app.models.user.User`

| 字段名 | 类型 | 长度/精度 | 可空 | 默认值 | 约束 | 说明 |
|--------|------|-----------|------|--------|------|------|
| id | INTEGER | - | NO | auto | PK, Index, AutoIncrement | 主键 |
| email | VARCHAR | 255 | NO | - | Unique, Index | 邮箱 |
| username | VARCHAR | 100 | NO | - | Unique, Index | 用户名 |
| hashed_password | VARCHAR | 255 | NO | - | - | 密码哈希（bcrypt） |
| is_active | BOOLEAN | - | NO | TRUE | - | 是否激活 |
| is_superuser | BOOLEAN | - | NO | FALSE | - | 是否超级用户 |
| created_at | DATETIME | - | NO | CURRENT_TIMESTAMP | timezone=True | 创建时间 |
| updated_at | DATETIME | - | YES | - | timezone=True, onupdate | 更新时间 |

**关联关系**：
- 多对多 → `biz_role`（通过 `biz_user_role` 关联表）

---

### 2. remote_url

**说明**：远程代理地址配置表  
**模型**：`app.models.remote_url.RemoteUrl`

| 字段名 | 类型 | 长度/精度 | 可空 | 默认值 | 约束 | 说明 |
|--------|------|-----------|------|--------|------|------|
| id | INTEGER | - | NO | auto | PK, Index, AutoIncrement | 主键 |
| route_key | VARCHAR | 100 | NO | - | Unique, Index | 路由标识，如 `openai` |
| target_url | VARCHAR | 500 | NO | - | - | 目标第三方地址 |
| description | VARCHAR | 255 | NO | "" | - | 描述 |
| headers | TEXT | - | YES | NULL | - | 附加请求头（JSON 格式） |
| timeout | INTEGER | - | NO | 30 | - | 超时时间（秒） |
| is_active | BOOLEAN | - | NO | TRUE | - | 是否启用 |
| created_at | DATETIME | - | NO | CURRENT_TIMESTAMP | timezone=True | 创建时间 |
| updated_at | DATETIME | - | YES | - | timezone=True, onupdate | 更新时间 |

---

### 3. api_workflow

**说明**：智能体/工作流配置表  
**模型**：`app.models.api_workflow.ApiWorkflow`

| 字段名 | 类型 | 长度/精度 | 可空 | 默认值 | 约束 | 说明 |
|--------|------|-----------|------|--------|------|------|
| id | INTEGER | - | NO | auto | PK, Index, AutoIncrement | 主键 |
| flow_name | VARCHAR | 100 | NO | - | - | 应用名称 |
| flow_id | VARCHAR | 100 | NO | - | Unique, Index | 应用ID |
| flow_desc | VARCHAR | 500 | NO | "" | - | 描述 |
| bsflow_key | VARCHAR | 200 | NO | - | - | Bisheng 工作流 Key |
| icon | VARCHAR | 500 | NO | "" | - | 图标 URL |
| is_active | BOOLEAN | - | NO | TRUE | - | 是否启用 |
| created_at | DATETIME | - | NO | CURRENT_TIMESTAMP | timezone=True | 创建时间 |
| updated_at | DATETIME | - | YES | - | timezone=True, onupdate | 更新时间 |

**关联关系**：
- 多对多 → `biz_role`（通过 `biz_role_workflow` 关联表）

---

### 4. biz_role

**说明**：业务角色表（控制智能体访问权限）  
**模型**：`app.models.biz_role.BizRole`

| 字段名 | 类型 | 长度/精度 | 可空 | 默认值 | 约束 | 说明 |
|--------|------|-----------|------|--------|------|------|
| id | INTEGER | - | NO | auto | PK, Index, AutoIncrement | 主键 |
| name | VARCHAR | 100 | NO | - | Unique | 角色名称 |
| code | VARCHAR | 100 | NO | - | Unique | 角色编码 |
| description | VARCHAR | 255 | NO | "" | - | 描述 |
| is_active | BOOLEAN | - | NO | TRUE | - | 是否启用 |
| created_at | DATETIME | - | NO | CURRENT_TIMESTAMP | timezone=True | 创建时间 |
| updated_at | DATETIME | - | YES | - | timezone=True, onupdate | 更新时间 |

**关联关系**：
- 多对多 → `account`（通过 `biz_user_role`）
- 多对多 → `api_workflow`（通过 `biz_role_workflow`）

---

### 5. biz_user_role

**说明**：业务用户-角色 多对多关联表  
**模型**：`app.models.biz_role.biz_user_role`

| 字段名 | 类型 | 长度/精度 | 可空 | 默认值 | 约束 | 说明 |
|--------|------|-----------|------|--------|------|------|
| user_id | INTEGER | - | NO | - | PK, FK → account.id, ON DELETE CASCADE | 用户ID |
| role_id | INTEGER | - | NO | - | PK, FK → biz_role.id, ON DELETE CASCADE | 角色ID |

---

### 6. biz_role_workflow

**说明**：业务角色-智能体 多对多关联表  
**模型**：`app.models.biz_role.biz_role_workflow`

| 字段名 | 类型 | 长度/精度 | 可空 | 默认值 | 约束 | 说明 |
|--------|------|-----------|------|--------|------|------|
| role_id | INTEGER | - | NO | - | PK, FK → biz_role.id, ON DELETE CASCADE | 角色ID |
| workflow_id | INTEGER | - | NO | - | PK, FK → api_workflow.id, ON DELETE CASCADE | 智能体ID |

---

### 7. department

**说明**：部门表（自关联树形结构）  
**模型**：`app.models.department.Department`

| 字段名 | 类型 | 长度/精度 | 可空 | 默认值 | 约束 | 说明 |
|--------|------|-----------|------|--------|------|------|
| id | INTEGER | - | NO | auto | PK, Index, AutoIncrement | 主键 |
| name | VARCHAR | 100 | NO | - | - | 部门名称 |
| parent_id | INTEGER | - | YES | NULL | FK → department.id | 上级部门ID |
| company_id | INTEGER | - | NO | 0 | - | 所属公司ID |
| sort | INTEGER | - | NO | 0 | - | 排序号 |
| leader | VARCHAR | 100 | NO | "" | - | 部门负责人 |
| status | BOOLEAN | - | NO | TRUE | - | 状态：启用/停用 |
| created_at | DATETIME | - | NO | CURRENT_TIMESTAMP | timezone=True | 创建时间 |
| updated_at | DATETIME | - | YES | - | timezone=True, onupdate | 更新时间 |

**关联关系**：
- 自关联 → `department`（`parent_id` 指向本表 `id`，形成树形）
- 一对多 → `staff_oa`（`contacts` 反向引用）

---

### 8. staff_oa

**说明**：通讯录/员工表（映射已有外部表）  
**模型**：`app.models.contact.Contact`

| 字段名 | 类型 | 长度/精度 | 可空 | 默认值 | 约束 | 说明 |
|--------|------|-----------|------|--------|------|------|
| uid | INTEGER | - | NO | auto | PK, AutoIncrement | 主键（自增） |
| id | VARCHAR | 32 | NO | - | - | 员工唯一标识（映射原表字段） |
| lunid | VARCHAR | 32 | NO | - | - | 数据主键标识 |
| name | VARCHAR | 30 | NO | - | - | 姓名 |
| type | VARCHAR | 10 | NO | - | - | 类型：org/dept/group/post/person |
| no | VARCHAR | 32 | YES | NULL | - | 工号 |
| position | VARCHAR | 32 | YES | NULL | - | 公司职务 |
| order_by | VARCHAR | 10 | YES | NULL | - | 排序号 |
| keyword | VARCHAR | 32 | YES | NULL | - | 关键字 |
| memo | VARCHAR | 256 | YES | NULL | - | 说明/备注 |
| is_available | INTEGER | - | NO | 1 | - | 是否有效：1在职 0离职 |
| parent | VARCHAR | 32 | YES | NULL | - | 父部门标识 |
| this_leader | VARCHAR | 32 | YES | NULL | - | 部门领导 |
| super_leader | VARCHAR | 32 | YES | NULL | - | 上级领导 |
| persons | VARCHAR | 4096 | YES | NULL | - | 包含人员 |
| posts | VARCHAR | 4096 | YES | NULL | - | 所属岗位 |
| login_name | VARCHAR | 30 | YES | NULL | - | 登录名 |
| mobile_no | VARCHAR | 11 | NO | "" | - | 手机号 |
| email | VARCHAR | 50 | YES | NULL | - | 邮箱 |
| attendance_cardNumber | VARCHAR | 20 | YES | NULL | - | 考勤号 |
| custom_props | VARCHAR | 255 | YES | NULL | - | 自定义属性JSON |
| ctime | DATETIME | - | YES | NULL | - | 创建时间 |
| utime | DATETIME | - | YES | NULL | - | 更新时间 |
| hierarchy_id | VARCHAR | 255 | YES | NULL | - | 层级ID |
| lang_props | VARCHAR | 255 | YES | NULL | - | 语言属性 |
| is_del | INTEGER | - | NO | 0 | - | 是否删除：0否 1是 |
| parse_dept | VARCHAR | 256 | NO | "" | - | 解析后的组织架构路径 |
| department_id | INTEGER | - | YES | NULL | FK → department.id | 所属部门ID |

**关联关系**：
- 多对一 → `department`（`department` 反向引用）

---

## 二、后台管理表

### 1. admin_user

**说明**：后台管理员用户表（SQLAdmin 使用）  
**模型**：`app.models.admin.AdminUser`

| 字段名 | 类型 | 长度/精度 | 可空 | 默认值 | 约束 | 说明 |
|--------|------|-----------|------|--------|------|------|
| id | INTEGER | - | NO | auto | PK, Index, AutoIncrement | 主键 |
| username | VARCHAR | 100 | NO | - | Unique, Index | 用户名 |
| hashed_password | VARCHAR | 255 | NO | - | - | 密码哈希 |
| email | VARCHAR | 255 | NO | "" | - | 邮箱 |
| is_active | BOOLEAN | - | NO | TRUE | - | 是否激活 |
| is_superuser | BOOLEAN | - | NO | FALSE | - | 是否超级管理员 |
| avatar | VARCHAR | 500 | NO | "" | - | 头像URL |
| created_at | DATETIME | - | NO | CURRENT_TIMESTAMP | timezone=True | 创建时间 |
| updated_at | DATETIME | - | YES | - | timezone=True, onupdate | 更新时间 |

**关联关系**：
- 多对多 → `admin_role`（通过 `admin_user_role` 关联表）

---

### 2. admin_role

**说明**：后台角色表  
**模型**：`app.models.admin.AdminRole`

| 字段名 | 类型 | 长度/精度 | 可空 | 默认值 | 约束 | 说明 |
|--------|------|-----------|------|--------|------|------|
| id | INTEGER | - | NO | auto | PK, Index, AutoIncrement | 主键 |
| name | VARCHAR | 100 | NO | - | Unique | 角色名称 |
| code | VARCHAR | 100 | NO | - | Unique | 角色编码 |
| description | VARCHAR | 255 | NO | "" | - | 描述 |
| is_active | BOOLEAN | - | NO | TRUE | - | 是否启用 |
| created_at | DATETIME | - | NO | CURRENT_TIMESTAMP | timezone=True | 创建时间 |

**关联关系**：
- 多对多 → `admin_user`（通过 `admin_user_role`）
- 多对多 → `admin_permission`（通过 `role_permission`）
- 多对多 → `admin_menu`（通过 `role_menu`）

---

### 3. admin_permission

**说明**：后台权限表（RBAC 权限编码）  
**模型**：`app.models.admin.AdminPermission`

| 字段名 | 类型 | 长度/精度 | 可空 | 默认值 | 约束 | 说明 |
|--------|------|-----------|------|--------|------|------|
| id | INTEGER | - | NO | auto | PK, Index, AutoIncrement | 主键 |
| name | VARCHAR | 100 | NO | - | - | 权限名称 |
| code | VARCHAR | 100 | NO | - | Unique | 权限编码，如 `user:read` |
| description | VARCHAR | 255 | NO | "" | - | 描述 |
| created_at | DATETIME | - | NO | CURRENT_TIMESTAMP | timezone=True | 创建时间 |

**关联关系**：
- 多对多 → `admin_role`（通过 `role_permission`）

---

### 4. role_permission

**说明**：后台角色-权限 多对多关联表  
**模型**：`app.models.admin.role_permission`

| 字段名 | 类型 | 长度/精度 | 可空 | 默认值 | 约束 | 说明 |
|--------|------|-----------|------|--------|------|------|
| role_id | INTEGER | - | NO | - | PK, FK → admin_role.id, ON DELETE CASCADE | 角色ID |
| permission_id | INTEGER | - | NO | - | PK, FK → admin_permission.id, ON DELETE CASCADE | 权限ID |

---

### 5. admin_user_role

**说明**：后台用户-角色 多对多关联表  
**模型**：`app.models.admin.admin_user_role`

| 字段名 | 类型 | 长度/精度 | 可空 | 默认值 | 约束 | 说明 |
|--------|------|-----------|------|--------|------|------|
| user_id | INTEGER | - | NO | - | PK, FK → admin_user.id, ON DELETE CASCADE | 用户ID |
| role_id | INTEGER | - | NO | - | PK, FK → admin_role.id, ON DELETE CASCADE | 角色ID |

---

### 6. admin_menu

**说明**：后台菜单表（自关联树形结构）  
**模型**：`app.models.admin.AdminMenu`

| 字段名 | 类型 | 长度/精度 | 可空 | 默认值 | 约束 | 说明 |
|--------|------|-----------|------|--------|------|------|
| id | INTEGER | - | NO | auto | PK, Index, AutoIncrement | 主键 |
| name | VARCHAR | 100 | NO | - | - | 菜单名称 |
| icon | VARCHAR | 100 | NO | "" | - | 图标 |
| path | VARCHAR | 255 | NO | "" | - | 路由路径 |
| parent_id | INTEGER | - | YES | NULL | FK → admin_menu.id | 父菜单ID |
| sort_order | INTEGER | - | NO | 0 | - | 排序 |
| is_visible | BOOLEAN | - | NO | TRUE | - | 是否可见 |
| created_at | DATETIME | - | NO | CURRENT_TIMESTAMP | timezone=True | 创建时间 |

**关联关系**：
- 自关联 → `admin_menu`（`parent_id` 指向本表 `id`，形成树形）
- 多对多 → `admin_role`（通过 `role_menu`）

---

### 7. role_menu

**说明**：后台角色-菜单 多对多关联表  
**模型**：`app.models.admin.role_menu`

| 字段名 | 类型 | 长度/精度 | 可空 | 默认值 | 约束 | 说明 |
|--------|------|-----------|------|--------|------|------|
| role_id | INTEGER | - | NO | - | PK, FK → admin_role.id, ON DELETE CASCADE | 角色ID |
| menu_id | INTEGER | - | NO | - | PK, FK → admin_menu.id, ON DELETE CASCADE | 菜单ID |

---

### 8. admin_operation_log

**说明**：后台操作日志表（记录 SQLAdmin 后台的增删改操作）  
**模型**：`app.models.admin.AdminOperationLog`

| 字段名 | 类型 | 长度/精度 | 可空 | 默认值 | 约束 | 说明 |
|--------|------|-----------|------|--------|------|------|
| id | INTEGER | - | NO | auto | PK, Index, AutoIncrement | 主键 |
| user_id | INTEGER | - | YES | NULL | FK → admin_user.id | 操作用户ID |
| username | VARCHAR | 100 | NO | "" | - | 操作人用户名 |
| action | VARCHAR | 50 | YES | NULL | - | 操作类型：create/update/delete |
| resource | VARCHAR | 100 | YES | NULL | - | 操作资源 |
| detail | TEXT | - | NO | "" | - | 操作详情 |
| ip_address | VARCHAR | 50 | NO | "" | - | IP 地址 |
| created_at | DATETIME | - | NO | CURRENT_TIMESTAMP | timezone=True | 操作时间 |

**关联关系**：
- 多对一 → `admin_user`

---

## 三、表关系图

```text
┌─────────────────────────────────────────────────────────────────────────────┐
│                              业务模块                                         │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────┐     ┌─────────────────┐     ┌─────────────────┐           │
│  │   account   │◄────┤  biz_user_role  ├────►│   biz_role      │           │
│  │  (用户)     │     │  (用户-角色关联) │     │  (业务角色)      │           │
│  └─────────────┘     └─────────────────┘     └───────┬─────────┘           │
│                                                      │                       │
│                                                      │                       │
│                                             ┌────────▼─────────┐           │
│                                             │ biz_role_workflow│           │
│                                             │(角色-智能体关联)  │           │
│                                             └────────┬─────────┘           │
│                                                      │                       │
│  ┌─────────────────┐                        ┌────────▼─────────┐           │
│  │   remote_url    │                        │   api_workflow   │           │
│  │  (远程代理配置)  │                        │   (智能体配置)    │           │
│  └─────────────────┘                        └──────────────────┘           │
│                                                                             │
│  ┌─────────────┐     ┌─────────────────────────────────────────┐           │
│  │  department │◄────┤              staff_oa                    │           │
│  │  (部门树)   │     │            (通讯录/员工)                  │           │
│  └─────────────┘     └─────────────────────────────────────────┘           │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│                             后台管理模块 (SQLAdmin)                          │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌───────────────┐     ┌───────────────────┐     ┌─────────────────────┐   │
│  │  admin_user   │◄────┤  admin_user_role  ├────►│    admin_role       │   │
│  │  (管理员)      │     │  (用户-角色关联)   │     │    (后台角色)        │   │
│  └───────┬───────┘     └───────────────────┘     └──────────┬──────────┘   │
│          │                                                   │              │
│          │         ┌───────────────────┐                     │              │
│          │         │  role_permission  │                     │              │
│          │         │(角色-权限关联)     │                     │              │
│          │         └─────────┬─────────┘                     │              │
│          │                   │                               │              │
│          │         ┌─────────▼─────────┐                     │              │
│          │         │  admin_permission  │                     │              │
│          │         │   (后台权限)        │                     │              │
│          │         └───────────────────┘                     │              │
│          │                                                   │              │
│          │         ┌───────────────────┐                     │              │
│          │         │    role_menu      │                     │              │
│          │         │ (角色-菜单关联)    │                     │              │
│          │         └─────────┬─────────┘                     │              │
│          │                   │                               │              │
│          │         ┌─────────▼─────────┐                     │              │
│          └────────►│    admin_menu     │                     │              │
│                    │   (后台菜单树)     │◄────────────────────┘              │
│                    └───────────────────┘                                    │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                     admin_operation_log                              │   │
│  │                    (后台操作日志)                                     │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 四、字段类型对照说明

| SQLAlchemy 类型 | MySQL 映射 | 备注 |
|-----------------|------------|------|
| `Integer` | `INT` | 主键默认 `AUTO_INCREMENT` |
| `String(n)` | `VARCHAR(n)` | 变长字符串 |
| `Text` | `TEXT` | 长文本 |
| `Boolean` | `TINYINT(1)` | MySQL 中用 0/1 表示 |
| `DateTime(timezone=True)` | `DATETIME` | 带时区信息 |

---

*本文档基于项目模型源码自动生成，如有变更请以最新代码为准。*
