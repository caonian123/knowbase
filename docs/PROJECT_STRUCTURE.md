# 昆仑智能体管理平台 - 项目结构文档

## 技术栈

| 组件 | 技术 | 版本 |
|------|------|------|
| Web 框架 | FastAPI | 0.109.0 |
| ORM | SQLAlchemy 2.0 (async) | 2.0.25 |
| 数据库 | MySQL + aiomysql | 8.0 |
| 搜索引擎 | Elasticsearch (async) | 8.12.0 |
| 管理后台 | sqladmin (Tabler UI) | 0.23.0 |
| 缓存 | Redis | 7.x |
| 认证 | JWT (python-jose + passlib) | - |
| 数据库迁移 | Alembic | 1.13.1 |
| 容器化 | Docker + docker-compose | - |

## 架构设计

```
请求 → 中间件层 → API 路由层 → Service 业务层 → Repository 数据层 → 数据库
                                    ↑
                              Schema 验证层
```

采用四层架构，职责分离：
- API 层：处理 HTTP 请求/响应，参数校验
- Service 层：业务逻辑，权限判断
- Repository 层：数据访问抽象，SQL 查询
- Model 层：数据库表映射

## 目录结构

```
├── app/                          # 应用主目录
│   ├── main.py                   # 应用入口，中间件注册，路由挂载
│   │
│   ├── core/                     # 核心配置
│   │   ├── config.py             # 环境变量配置（Pydantic Settings）
│   │   ├── database.py           # 异步数据库引擎 + 会话管理
│   │   ├── elasticsearch.py      # ES 客户端单例 + 索引模板
│   │   └── security.py           # 密码哈希 + JWT 令牌
│   │
│   ├── models/                   # SQLAlchemy 数据模型
│   │   ├── user.py               # 业务用户表 (account)
│   │   ├── admin.py              # 管理员、角色、权限、菜单、操作日志
│   │   ├── biz_role.py           # 业务角色 + 用户角色/角色智能体关联表
│   │   ├── api_workflow.py       # 智能体配置表 (api_workflow)
│   │   ├── remote_url.py         # 远程代理地址表 (remote_url)
│   │   ├── department.py         # 部门表 (department)
│   │   └── contact.py            # 通讯录表 (staff_oa)
│   │
│   ├── schemas/                  # Pydantic 请求/响应模型
│   │   ├── user.py               # 用户注册、登录、响应
│   │   ├── api_workflow.py       # 智能体 CRUD
│   │   ├── remote_url.py         # 远程地址 CRUD
│   │   ├── department.py         # 部门 CRUD + 树形结构
│   │   └── contact.py            # 通讯录 CRUD + 导入导出
│   │
│   ├── repositories/             # 数据访问层
│   │   ├── user_repository.py
│   │   ├── api_workflow_repository.py
│   │   ├── remote_url_repository.py
│   │   ├── department_repository.py
│   │   └── contact_repository.py
│   │
│   ├── services/                 # 业务逻辑层
│   │   ├── user_service.py       # 用户注册、认证
│   │   ├── api_workflow_service.py
│   │   ├── remote_service.py
│   │   ├── department_service.py # 部门树构建
│   │   └── contact_service.py    # 通讯录搜索、批量导入
│   │
│   ├── api/v1/                   # API 路由
│   │   ├── router.py             # 路由聚合
│   │   └── endpoints/
│   │       ├── auth.py           # 注册、登录
│   │       ├── users.py          # 用户管理
│   │       ├── workflow.py       # 智能体配置 + 权限校验
│   │       ├── remote.py         # 远程代理配置 + 请求转发
│   │       ├── logs.py           # ES 日志查询 + 统计
│   │       ├── department.py     # 部门 CRUD + 树形
│   │       └── contact.py        # 通讯录 CRUD + 导入导出
│   │
│   ├── dependencies/             # FastAPI 依赖注入
│   │   ├── auth.py               # JWT 认证依赖
│   │   └── workflow_permission.py # 智能体权限校验
│   │
│   ├── middleware/               # 中间件
│   │   ├── access_log.py         # 接口日志 → ES
│   │   └── admin_css.py          # 管理后台 UI 注入
│   │
│   ├── admin/                    # sqladmin 管理后台
│   │   ├── setup.py              # Admin 初始化 + 视图注册
│   │   ├── auth.py               # 管理后台登录认证
│   │   ├── base_view.py          # ModelView 基类（操作日志记录）
│   │   ├── views.py              # 所有 ModelView 定义
│   │   ├── es_log_view.py        # ES 日志自定义页面
│   │   ├── change_password.py    # 修改密码页面
│   │   └── templates/            # 自定义模板
│   │       └── es_logs.html
│   │
│   └── static/admin/             # 管理后台静态资源
│       ├── custom.css
│       └── custom.js
│
├── scripts/                      # 工具脚本
│   ├── init_db.py                # 初始化数据库表
│   ├── create_admin.py           # 创建管理员账号
│   └── admin_tables.sql          # 管理后台建表 DDL
│
├── alembic/                      # 数据库迁移
│   ├── env.py
│   └── versions/
│
├── tests/                        # 测试
│   └── conftest.py
│
├── .env.example                  # 环境变量示例
├── requirements.txt              # Python 依赖
├── Dockerfile                    # Docker 构建
├── docker-compose.yml            # 容器编排
├── Makefile                      # 常用命令
└── alembic.ini                   # Alembic 配置
```

## 数据库表

### 业务表

| 表名 | 说明 | 模型文件 |
|------|------|---------|
| `account` | 业务用户 | `models/user.py` |
| `api_workflow` | 智能体配置 | `models/api_workflow.py` |
| `remote_url` | 远程代理地址 | `models/remote_url.py` |
| `department` | 部门（树形） | `models/department.py` |
| `staff_oa` | 通讯录/员工 | `models/contact.py` |
| `biz_role` | 业务角色 | `models/biz_role.py` |
| `biz_user_role` | 业务用户↔角色关联 | `models/biz_role.py` |
| `biz_role_workflow` | 业务角色↔智能体关联 | `models/biz_role.py` |

### 管理后台表

| 表名 | 说明 | 模型文件 |
|------|------|---------|
| `admin_user` | 管理员 | `models/admin.py` |
| `admin_role` | 管理角色 | `models/admin.py` |
| `admin_permission` | 权限 | `models/admin.py` |
| `admin_menu` | 菜单（树形） | `models/admin.py` |
| `admin_operation_log` | 操作日志 | `models/admin.py` |
| `admin_user_role` | 管理员↔角色关联 | `models/admin.py` |
| `role_permission` | 角色↔权限关联 | `models/admin.py` |
| `role_menu` | 角色↔菜单关联 | `models/admin.py` |

## 权限模型

```
管理后台权限：
  AdminUser ←多对多→ AdminRole ←多对多→ AdminPermission
                         ↕ 多对多
                     AdminMenu

业务权限（控制智能体访问）：
  User(account) ←多对多→ BizRole ←多对多→ ApiWorkflow
```

## API 接口一览

### 认证模块 `/api/v1/auth`
| 方法 | 路径 | 说明 | 认证 |
|------|------|------|------|
| POST | `/register` | 用户注册 | 否 |
| POST | `/login` | 用户登录（返回 JWT） | 否 |

### 用户模块 `/api/v1/users`
| 方法 | 路径 | 说明 | 认证 |
|------|------|------|------|
| GET | `/me` | 当前用户信息 | JWT |
| GET | `/` | 用户列表 | JWT |
| GET | `/{user_id}` | 用户详情 | JWT |

### 智能体模块 `/api/v1/workflow`
| 方法 | 路径 | 说明 | 认证 |
|------|------|------|------|
| GET | `/` | 所有智能体列表 | 否 |
| GET | `/my-workflows` | 当前用户可用智能体 | JWT |
| GET | `/access/{flow_id}` | 校验智能体权限 | JWT |
| GET | `/{flow_id}` | 智能体详情 | 否 |
| POST | `/` | 新增 | 否 |
| PUT | `/{wf_id}` | 编辑 | 否 |
| DELETE | `/{wf_id}` | 删除 | 否 |

### 远程代理模块 `/api/v1/remote`
| 方法 | 路径 | 说明 | 认证 |
|------|------|------|------|
| GET | `/config` | 配置列表 | 否 |
| POST | `/config` | 新增配置 | 否 |
| PUT | `/config/{id}` | 编辑配置 | 否 |
| DELETE | `/config/{id}` | 删除配置 | 否 |
| ALL | `/proxy/{route_key}` | 代理转发 | 否 |

### ES 日志模块 `/api/v1/logs`
| 方法 | 路径 | 说明 | 认证 |
|------|------|------|------|
| GET | `/` | 日志搜索（关键词/方法/状态码/日期/IP） | 否 |
| GET | `/stats` | 日志统计 | 否 |
| GET | `/{log_id}` | 日志详情 | 否 |

### 部门模块 `/api/v1/department`
| 方法 | 路径 | 说明 | 认证 |
|------|------|------|------|
| GET | `/tree` | 部门树形结构 | 否 |
| GET | `/` | 部门列表 | 否 |
| POST | `/` | 新增 | 否 |
| PUT | `/{dept_id}` | 编辑 | 否 |
| DELETE | `/{dept_id}` | 删除 | 否 |

### 通讯录模块 `/api/v1/contact`
| 方法 | 路径 | 说明 | 认证 |
|------|------|------|------|
| GET | `/` | 搜索（姓名/工号/手机/部门/状态） | 否 |
| GET | `/export/template` | 下载导入模板 | 否 |
| GET | `/export/all` | 导出 Excel | 否 |
| POST | `/import` | 批量导入 Excel | 否 |
| POST | `/` | 新增 | 否 |
| GET | `/{uid}` | 详情 | 否 |
| PUT | `/{uid}` | 编辑 | 否 |
| PUT | `/{uid}/disable` | 禁用 | 否 |
| DELETE | `/{uid}` | 软删除 | 否 |

## 管理后台菜单

### 系统管理
| 菜单 | 路径 | 功能 |
|------|------|------|
| 管理员 | `/admin/admin-user/list` | 管理员 CRUD，密码自动 bcrypt |
| 角色 | `/admin/admin-role/list` | 角色 CRUD，关联管理员/权限/菜单 |
| 权限 | `/admin/admin-permission/list` | 权限编码管理 |
| 菜单 | `/admin/admin-menu/list` | 树形菜单管理 |
| 操作日志 | `/admin/admin-operation-log/list` | 只读，记录增删改详情 |
| 远程地址 | `/admin/remote-url/list` | 代理地址配置 |

### 业务管理
| 菜单 | 路径 | 功能 |
|------|------|------|
| 业务用户 | `/admin/user/list` | 用户管理，关联业务角色 |
| 业务角色 | `/admin/biz-role/list` | 角色 CRUD，关联用户/智能体 |
| 智能体配置 | `/admin/api-workflow/list` | 智能体 CRUD，图标，关联角色 |
| 组织架构 | `/admin/department/list` | 部门树管理 |
| 通讯录 | `/admin/contact/list` | 员工管理 |

### 其他页面
| 页面 | 路径 |
|------|------|
| ES 接口日志 | `/admin/es-logs` |
| 修改密码 | `/admin/change-password` |
| 登录 | `/admin/login` |

## 中间件

| 中间件 | 文件 | 功能 |
|--------|------|------|
| SessionMiddleware | starlette 内置 | sqladmin 登录 session |
| CORSMiddleware | starlette 内置 | 跨域 |
| AccessLogMiddleware | `middleware/access_log.py` | 接口日志写入 ES |
| AdminCSSMiddleware | `middleware/admin_css.py` | 管理后台 UI 增强 |

## 快速启动

```bash
# 1. 安装依赖
pip install -r requirements.txt
pip install aiomysql

# 2. 配置环境变量
cp .env.example .env
# 编辑 .env 配置数据库、ES、Redis、JWT 密钥

# 3. 初始化数据库
python scripts/init_db.py

# 4. 创建管理员
python scripts/create_admin.py admin admin123

# 5. 启动服务
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# 6. 访问
# API 文档: http://localhost:8000/docs
# 管理后台: http://localhost:8000/admin
```

## Docker 启动

```bash
docker-compose up -d
```

包含 app、MySQL、Redis、Elasticsearch 四个服务。
