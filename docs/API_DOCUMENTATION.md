# KL-AI-FastAPI 项目技术栈与接口文档

> 生成日期：2026/04/27

---

## 一、技术栈

### 1.1 核心框架

| 技术 | 版本 | 说明 |
|------|------|------|
| Python | 3.9+ | 编程语言 |
| FastAPI | 0.109.0 | 高性能异步 Web 框架，基于 Starlette 和 Pydantic |
| Uvicorn | 0.27.0 | ASGI 服务器，支持 HTTP/1.1 和 WebSocket |
| Pydantic | 2.5.3 | 数据校验与序列化 |
| Pydantic-Settings | 2.1.0 | 基于环境变量的配置管理 |

### 1.2 数据库与 ORM

| 技术 | 版本 | 说明 |
|------|------|------|
| SQLAlchemy | 2.0.25 | 异步 ORM，支持连接池 |
| PyMySQL | 1.1.0 | MySQL 数据库驱动 |
| cryptography | 42.0.0 | MySQL 8.0+ 认证依赖 |
| Alembic | 1.13.1 | 数据库迁移工具 |

### 1.3 缓存与消息队列

| 技术 | 版本 | 说明 |
|------|------|------|
| Redis | 5.0.1 | 缓存、Session 存储、消息代理 |
| Celery | 5.3.6 | 分布式异步任务队列 |

### 1.4 搜索与日志

| 技术 | 版本 | 说明 |
|------|------|------|
| Elasticsearch | 8.12.0 (async) | 日志存储、检索与分析 |

### 1.5 安全与认证

| 技术 | 版本 | 说明 |
|------|------|------|
| python-jose | 3.3.0 | JWT Token 生成与校验 |
| passlib + bcrypt | 1.7.4 / 4.0.1 | 密码哈希加密 |
| python-multipart | 0.0.6 | OAuth2 表单数据解析 |
| itsdangerous | 2.1.2 | Session 签名安全 |

### 1.6 其他工具

| 技术 | 版本 | 说明 |
|------|------|------|
| HTTPX | 0.26.0 | 异步 HTTP 客户端（远程代理转发） |
| SQLAdmin | 0.23.0 | 基于 SQLAlchemy 的后台管理界面 |
| openpyxl | 3.1.2 | Excel 文件读写（通讯录导入/导出） |
| email-validator | 2.1.0 | 邮箱格式校验 |

### 1.7 基础设施

| 技术 | 说明 |
|------|------|
| MySQL | 主数据库 |
| Redis | 缓存与消息队列 |
| Elasticsearch | 日志与检索引擎 |
| Docker & Docker Compose | 容器化部署 |

---

## 二、项目架构

```
kl-ai-fastapi/
├── app/
│   ├── main.py                 # FastAPI 应用入口
│   ├── api/v1/                 # API 路由（版本化）
│   │   ├── router.py           # 路由聚合
│   │   └── endpoints/          # 各模块接口
│   ├── core/                   # 核心配置
│   │   ├── config.py           # 环境变量配置
│   │   ├── database.py         # 异步数据库引擎
│   │   ├── elasticsearch.py    # ES 客户端与索引模板
│   │   └── security.py         # JWT / 密码工具
│   ├── models/                 # SQLAlchemy 数据模型
│   ├── schemas/                # Pydantic 请求/响应模型
│   ├── services/               # 业务逻辑层
│   ├── repositories/           # 数据访问层（Repository 模式）
│   ├── dependencies/           # FastAPI 依赖注入
│   ├── middleware/             # 自定义中间件
│   ├── admin/                  # SQLAdmin 后台配置
│   └── utils/                  # 工具函数
├── alembic/                    # 数据库迁移
├── tests/                      # 单元测试
├── scripts/                    # 辅助脚本
├── Dockerfile                  # Docker 构建
├── docker-compose.yml          # 编排配置
├── requirements.txt            # Python 依赖
└── .env / .env.example         # 环境变量
```

**设计模式**：
- **分层架构**：Controller (Endpoints) → Service → Repository → Model
- **依赖注入**：FastAPI `Depends` 实现数据库会话、认证、权限校验
- **异步全链路**：`async/await` 覆盖数据库、HTTP 请求、ES 查询

---

## 三、全局配置

### 3.1 环境变量（.env）

| 变量名 | 默认值 | 说明 |
|--------|--------|------|
| `DATABASE_URL` | - | MySQL 连接串，如 `mysql+pymysql://user:pass@host/db` |
| `REDIS_URL` | `redis://10.32.8.192:6379/0` | Redis 连接地址 |
| `SECRET_KEY` | - | JWT / Session 签名密钥 |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | Token 有效期（分钟） |
| `ELASTICSEARCH_URL` | `http://10.32.8.192:9200` | ES 地址 |
| `ELASTICSEARCH_INDEX_PREFIX` | `api-logs` | 日志索引前缀 |
| `ALLOWED_ORIGINS` | `*` | CORS 允许的源 |

### 3.2 全局端点

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/health` | 健康检查 |
| GET | `/api/v1/openapi.json` | OpenAPI 规范 JSON |
| GET | `/admin/` | SQLAdmin 管理后台 |
| GET | `/admin/es-logs` | ES 日志可视化页面 |

---

## 四、接口详细梳理

**全局前缀**：`/api/v1`

---

### 4.1 认证模块（/api/v1/auth）

#### 4.1.1 用户注册
- **方法**：`POST`
- **路径**：`/api/v1/auth/register`
- **标签**：`auth`
- **说明**：注册新用户，密码使用 bcrypt 哈希存储
- **请求体**：

```json
{
  "email": "user@example.com",
  "username": "username",
  "password": "123456"
}
```

- **响应**：`201 Created`

```json
{
  "id": 1,
  "email": "user@example.com",
  "username": "username",
  "is_active": true,
  "is_superuser": false,
  "created_at": "2026-04-27T10:00:00"
}
```

#### 4.1.2 用户登录
- **方法**：`POST`
- **路径**：`/api/v1/auth/login`
- **标签**：`auth`
- **说明**：OAuth2 Password Flow，返回 JWT Bearer Token
- **请求体**：`application/x-www-form-urlencoded`

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| username | string | 是 | 用户名或邮箱 |
| password | string | 是 | 密码 |

- **响应**：`200 OK`

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer"
}
```

---

### 4.2 用户模块（/api/v1/users）

> 所有接口需携带 `Authorization: Bearer <token>` 请求头

#### 4.2.1 获取当前用户信息
- **方法**：`GET`
- **路径**：`/api/v1/users/me`
- **标签**：`users`
- **响应**：`200 OK` → `UserResponse`

#### 4.2.2 获取用户列表
- **方法**：`GET`
- **路径**：`/api/v1/users/`
- **标签**：`users`
- **查询参数**：

| 字段 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| skip | int | 否 | 0 | 分页偏移 |
| limit | int | 否 | 100 | 每页数量 |

- **响应**：`200 OK` → `UserResponse[]`

#### 4.2.3 获取指定用户
- **方法**：`GET`
- **路径**：`/api/v1/users/{user_id}`
- **标签**：`users`
- **路径参数**：`user_id: int`
- **响应**：`200 OK` → `UserResponse`

---

### 4.3 日志模块（/api/v1/logs）

> 依赖 Elasticsearch，数据由 `AccessLogMiddleware` 自动写入

#### 4.3.1 查询接口访问日志
- **方法**：`GET`
- **路径**：`/api/v1/logs/`
- **标签**：`logs`
- **查询参数**：

| 字段 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| keyword | string | 否 | - | 关键词搜索（路径/请求体/响应体） |
| method | string | 否 | - | HTTP 方法：GET, POST, PUT, DELETE |
| path | string | 否 | - | 接口路径，模糊匹配 |
| status_code | int | 否 | - | HTTP 状态码 |
| start_date | date | 否 | - | 开始日期（YYYY-MM-DD） |
| end_date | date | 否 | - | 结束日期（YYYY-MM-DD） |
| client_ip | string | 否 | - | 客户端 IP |
| min_duration | float | 否 | - | 最小耗时（毫秒） |
| page | int | 否 | 1 | 页码 |
| size | int | 否 | 20 | 每页条数（1-100） |
| sort | string | 否 | desc | 时间排序：asc / desc |

- **响应**：`200 OK`

```json
{
  "total": 100,
  "page": 1,
  "size": 20,
  "items": [
    {
      "id": "abc123",
      "timestamp": "2026-04-27T10:00:00Z",
      "method": "POST",
      "path": "/api/v1/auth/login",
      "status_code": 200,
      "duration_ms": 45.2,
      "client_ip": "192.168.1.1",
      "request_body": "...",
      "response_body": "...",
      "user_agent": "Mozilla/5.0..."
    }
  ]
}
```

#### 4.3.2 日志统计
- **方法**：`GET`
- **路径**：`/api/v1/logs/stats`
- **标签**：`logs`
- **查询参数**：

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| start_date | date | 否 | 开始日期 |
| end_date | date | 否 | 结束日期 |

- **响应**：`200 OK`

```json
{
  "total_requests": 1000,
  "avg_duration_ms": 32.5,
  "status_codes": [
    {"code": 200, "count": 950},
    {"code": 500, "count": 50}
  ],
  "methods": [
    {"method": "GET", "count": 600},
    {"method": "POST", "count": 400}
  ],
  "slow_apis_top10": [
    {"path": "/api/v1/contact/import", "count": 10, "avg_duration_ms": 1200}
  ],
  "requests_over_time": [
    {"time": "2026-04-27T10:00:00", "count": 50}
  ]
}
```

#### 4.3.3 获取单条日志详情
- **方法**：`GET`
- **路径**：`/api/v1/logs/{log_id}`
- **标签**：`logs`
- **路径参数**：`log_id: string`
- **响应**：`200 OK` → 单条日志对象（含完整请求/响应体）

---

### 4.4 远程代理模块（/api/v1/remote）

#### 4.4.1 获取所有远程地址配置
- **方法**：`GET`
- **路径**：`/api/v1/remote/config`
- **标签**：`remote`
- **查询参数**：`skip`, `limit`
- **响应**：`200 OK` → `RemoteUrlResponse[]`

#### 4.4.2 新增远程地址配置
- **方法**：`POST`
- **路径**：`/api/v1/remote/config`
- **标签**：`remote`
- **请求体**：

```json
{
  "route_key": "openai",
  "target_url": "https://api.openai.com/v1/chat/completions",
  "description": "OpenAI API",
  "headers": "{\"Authorization\": \"Bearer sk-xxx\"}",
  "timeout": 30,
  "is_active": true
}
```

- **响应**：`201 Created` → `RemoteUrlResponse`

#### 4.4.3 更新远程地址配置
- **方法**：`PUT`
- **路径**：`/api/v1/remote/config/{remote_id}`
- **标签**：`remote`
- **路径参数**：`remote_id: int`
- **请求体**：`RemoteUrlUpdate`（字段同创建，均为可选）
- **响应**：`200 OK` → `RemoteUrlResponse`

#### 4.4.4 删除远程地址配置
- **方法**：`DELETE`
- **路径**：`/api/v1/remote/config/{remote_id}`
- **标签**：`remote`
- **路径参数**：`remote_id: int`
- **响应**：`204 No Content`

#### 4.4.5 代理转发请求
- **方法**：`GET | POST | PUT | DELETE | PATCH | HEAD | OPTIONS`
- **路径**：`/api/v1/remote/proxy/{route_key}`
- **标签**：`remote`
- **说明**：透传请求体与头信息（除 Host / Content-Length / Transfer-Encoding）到配置的 `target_url`，并透传响应。支持附加自定义 Header（JSON 格式配置）
- **路径参数**：`route_key: string`
- **响应**：目标服务返回的原始响应（状态码、头、体均透传）

---

### 4.5 智能体/工作流模块（/api/v1/workflow）

#### 4.5.1 获取所有智能体配置
- **方法**：`GET`
- **路径**：`/api/v1/workflow/`
- **标签**：`workflow`
- **查询参数**：`skip`, `limit`
- **响应**：`200 OK` → `ApiWorkflowResponse[]`

#### 4.5.2 获取当前用户有权限的智能体列表
- **方法**：`GET`
- **路径**：`/api/v1/workflow/my-workflows`
- **标签**：`workflow`
- **说明**：需登录。根据用户 → 业务角色 → 智能体关联返回；超级用户返回所有启用的智能体
- **响应**：`200 OK` → `ApiWorkflowResponse[]`

#### 4.5.3 校验智能体访问权限
- **方法**：`GET`
- **路径**：`/api/v1/workflow/access/{flow_id}`
- **标签**：`workflow`
- **说明**：需登录。有权限返回配置，无权限返回 `403`
- **路径参数**：`flow_id: string`
- **响应**：`200 OK` → `ApiWorkflowResponse`

#### 4.5.4 根据 flow_id 获取智能体配置
- **方法**：`GET`
- **路径**：`/api/v1/workflow/{flow_id}`
- **标签**：`workflow`
- **路径参数**：`flow_id: string`
- **响应**：`200 OK` → `ApiWorkflowResponse`

#### 4.5.5 新增智能体配置
- **方法**：`POST`
- **路径**：`/api/v1/workflow/`
- **标签**：`workflow`
- **请求体**：

```json
{
  "flow_name": "智能客服",
  "flow_id": "customer_service_01",
  "flow_desc": "用于处理客户咨询",
  "bsflow_key": "bisheng_workflow_key",
  "icon": "https://example.com/icon.png",
  "is_active": true
}
```

- **响应**：`201 Created` → `ApiWorkflowResponse`

#### 4.5.6 更新智能体配置
- **方法**：`PUT`
- **路径**：`/api/v1/workflow/{wf_id}`
- **标签**：`workflow`
- **路径参数**：`wf_id: int`
- **请求体**：`ApiWorkflowUpdate`（字段可选）
- **响应**：`200 OK` → `ApiWorkflowResponse`

#### 4.5.7 删除智能体配置
- **方法**：`DELETE`
- **路径**：`/api/v1/workflow/{wf_id}`
- **标签**：`workflow`
- **路径参数**：`wf_id: int`
- **响应**：`204 No Content`

---

### 4.6 部门模块（/api/v1/department）

#### 4.6.1 获取部门树形结构
- **方法**：`GET`
- **路径**：`/api/v1/department/tree`
- **标签**：`department`
- **响应**：`200 OK` → `DepartmentTreeNode[]`（嵌套子部门）

#### 4.6.2 获取所有部门（平铺）
- **方法**：`GET`
- **路径**：`/api/v1/department/`
- **标签**：`department`
- **响应**：`200 OK` → `DepartmentResponse[]`

#### 4.6.3 获取指定部门
- **方法**：`GET`
- **路径**：`/api/v1/department/{dept_id}`
- **标签**：`department`
- **路径参数**：`dept_id: int`
- **响应**：`200 OK` → `DepartmentResponse`

#### 4.6.4 创建部门
- **方法**：`POST`
- **路径**：`/api/v1/department/`
- **标签**：`department`
- **请求体**：

```json
{
  "name": "技术部",
  "parent_id": null,
  "company_id": 0,
  "sort": 0,
  "leader": "张三",
  "status": true
}
```

- **响应**：`201 Created` → `DepartmentResponse`

#### 4.6.5 更新部门
- **方法**：`PUT`
- **路径**：`/api/v1/department/{dept_id}`
- **标签**：`department`
- **路径参数**：`dept_id: int`
- **请求体**：`DepartmentUpdate`（字段可选）
- **响应**：`200 OK` → `DepartmentResponse`

#### 4.6.6 删除部门
- **方法**：`DELETE`
- **路径**：`/api/v1/department/{dept_id}`
- **标签**：`department`
- **路径参数**：`dept_id: int`
- **响应**：`204 No Content`

---

### 4.7 通讯录模块（/api/v1/contact）

#### 4.7.1 搜索通讯录
- **方法**：`GET`
- **路径**：`/api/v1/contact/`
- **标签**：`contact`
- **查询参数**：

| 字段 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| name | string | 否 | - | 姓名模糊搜索 |
| no | string | 否 | - | 工号搜索 |
| mobile_no | string | 否 | - | 手机号搜索 |
| department_id | int | 否 | - | 部门筛选 |
| is_available | int | 否 | - | 状态：1 在职，0 离职 |
| page | int | 否 | 1 | 页码 |
| size | int | 否 | 20 | 每页条数（1-100） |

- **响应**：`200 OK`

```json
{
  "total": 50,
  "page": 1,
  "size": 20,
  "items": [
    {
      "uid": 1,
      "staff_id": "S001",
      "name": "张三",
      "staff_type": "正式",
      "no": "EMP001",
      "position": "工程师",
      "mobile_no": "13800138000",
      "email": "zhangsan@example.com",
      "is_available": 1,
      "parent_dept": "总部",
      "parse_dept": "技术部",
      "department_id": 2,
      "login_name": "zhangsan",
      "memo": "",
      "ctime": "2026-04-01T09:00:00",
      "utime": "2026-04-10T10:00:00"
    }
  ]
}
```

#### 4.7.2 下载导入模板
- **方法**：`GET`
- **路径**：`/api/v1/contact/export/template`
- **标签**：`contact`
- **响应**：Excel 文件下载（`contact_template.xlsx`）

#### 4.7.3 导出通讯录
- **方法**：`GET`
- **路径**：`/api/v1/contact/export/all`
- **标签**：`contact`
- **查询参数**：`department_id`（可选，按部门导出）
- **响应**：Excel 文件下载（`contacts_YYYYMMDDhhmmss.xlsx`）

#### 4.7.4 批量导入通讯录
- **方法**：`POST`
- **路径**：`/api/v1/contact/import`
- **标签**：`contact`
- **Content-Type**：`multipart/form-data`
- **请求参数**：`file: UploadFile`（Excel 文件，首行表头：姓名、工号、职务、手机号、邮箱、部门名称、备注）
- **响应**：`200 OK`

```json
{
  "imported": 25
}
```

#### 4.7.5 创建员工
- **方法**：`POST`
- **路径**：`/api/v1/contact/`
- **标签**：`contact`
- **请求体**：

```json
{
  "name": "李四",
  "no": "EMP002",
  "position": "产品经理",
  "mobile_no": "13900139000",
  "email": "lisi@example.com",
  "department_id": 2,
  "login_name": "lisi",
  "memo": ""
}
```

- **响应**：`201 Created` → `ContactResponse`

#### 4.7.6 获取员工详情
- **方法**：`GET`
- **路径**：`/api/v1/contact/{uid}`
- **标签**：`contact`
- **路径参数**：`uid: int`
- **响应**：`200 OK` → `ContactResponse`

#### 4.7.7 更新员工信息
- **方法**：`PUT`
- **路径**：`/api/v1/contact/{uid}`
- **标签**：`contact`
- **路径参数**：`uid: int`
- **请求体**：`ContactUpdate`（字段可选）
- **响应**：`200 OK` → `ContactResponse`

#### 4.7.8 禁用员工（离职）
- **方法**：`PUT`
- **路径**：`/api/v1/contact/{uid}/disable`
- **标签**：`contact`
- **说明**：标记员工为离职状态（`is_available = 0`）
- **路径参数**：`uid: int`
- **响应**：`200 OK` → `ContactResponse`

#### 4.7.9 删除员工
- **方法**：`DELETE`
- **路径**：`/api/v1/contact/{uid}`
- **标签**：`contact`
- **说明**：软删除
- **路径参数**：`uid: int`
- **响应**：`204 No Content`

---

## 五、数据模型速查

### 5.1 User（用户）

| 字段 | 类型 | 说明 |
|------|------|------|
| id | int | 主键 |
| email | string | 邮箱（唯一） |
| username | string | 用户名 |
| is_active | bool | 是否激活 |
| is_superuser | bool | 是否超级用户 |
| created_at | datetime | 创建时间 |

### 5.2 RemoteUrl（远程代理配置）

| 字段 | 类型 | 说明 |
|------|------|------|
| id | int | 主键 |
| route_key | string | 路由标识（如 `openai`） |
| target_url | string | 目标地址 |
| description | string | 描述 |
| headers | string | 附加请求头（JSON 格式） |
| timeout | int | 超时时间（秒） |
| is_active | bool | 是否启用 |
| created_at | datetime | 创建时间 |
| updated_at | datetime | 更新时间 |

### 5.3 ApiWorkflow（智能体配置）

| 字段 | 类型 | 说明 |
|------|------|------|
| id | int | 主键 |
| flow_name | string | 应用名称 |
| flow_id | string | 应用 ID（唯一） |
| flow_desc | string | 描述 |
| bsflow_key | string | Bisheng 工作流 Key |
| icon | string | 图标 URL |
| is_active | bool | 是否启用 |
| created_at | datetime | 创建时间 |
| updated_at | datetime | 更新时间 |

### 5.4 Department（部门）

| 字段 | 类型 | 说明 |
|------|------|------|
| id | int | 主键 |
| name | string | 部门名称 |
| parent_id | int | 父部门 ID（支持树形） |
| company_id | int | 公司 ID |
| sort | int | 排序权重 |
| leader | string | 负责人 |
| status | bool | 状态 |
| created_at | datetime | 创建时间 |

### 5.5 Contact（通讯录/员工）

| 字段 | 类型 | 说明 |
|------|------|------|
| uid | int | 主键 |
| staff_id | string | 员工系统 ID |
| name | string | 姓名 |
| staff_type | string | 员工类型 |
| no | string | 工号 |
| position | string | 职务 |
| mobile_no | string | 手机号 |
| email | string | 邮箱 |
| is_available | int | 1 在职 / 0 离职 |
| parent_dept | string | 父部门名称 |
| parse_dept | string | 解析后的部门路径 |
| department_id | int | 所属部门 ID |
| login_name | string | 登录名 |
| memo | string | 备注 |
| ctime | datetime | 创建时间 |
| utime | datetime | 更新时间 |

---

## 六、认证与权限说明

### 6.1 JWT Token
- 登录成功后获取 `access_token`
- 在后续请求中通过 Header 传递：`Authorization: Bearer <token>`
- Token 有效期：30 分钟（可通过 `ACCESS_TOKEN_EXPIRE_MINUTES` 调整）

### 6.2 智能体权限
- 通过 `BizRole`（业务角色）与 `biz_role_workflow` 关联表控制智能体访问
- `my-workflows` 接口根据当前用户的角色返回有权限的智能体列表
- `access/{flow_id}` 接口用于前端调用前校验权限

---

## 七、中间件与日志

### 7.1 AccessLogMiddleware
- 自动记录所有 API 请求的：方法、路径、状态码、耗时、客户端 IP、请求/响应体
- 数据异步写入 Elasticsearch，索引名格式：`api-logs-YYYY.MM.DD`

### 7.2 CORS
- 默认允许所有来源（`*`），可通过 `ALLOWED_ORIGINS` 环境变量限制

### 7.3 Session
- 基于 `starlette.middleware.sessions.SessionMiddleware`
- 主要用于 SQLAdmin 后台的认证状态保持

---

## 八、后台管理（SQLAdmin）

| 访问地址 | 说明 |
|----------|------|
| `/admin/` | SQLAdmin 后台，可管理所有数据库模型 |
| `/admin/es-logs` | Elasticsearch 日志查看页面 |

---

*本文档基于项目源码自动生成，如有更新请以实际代码为准。*
