# FastAPI 项目

规范、可维护的 FastAPI 项目结构，适配小型到中大型微服务开发。

## 项目结构

```
fastapi-project/
├── app/
│   ├── api/              # API 路由层
│   │   └── v1/           # API 版本 1
│   │       ├── endpoints/    # 具体端点
│   │       └── router.py     # 路由聚合
│   ├── core/             # 核心配置
│   │   ├── config.py         # 配置管理
│   │   ├── database.py       # 数据库连接
│   │   └── security.py       # 安全相关
│   ├── models/           # SQLAlchemy 数据模型
│   ├── schemas/          # Pydantic 模型（请求/响应）
│   ├── services/         # 业务逻辑层
│   ├── repositories/     # 数据访问层
│   ├── dependencies/     # 依赖注入
│   ├── utils/            # 工具函数
│   └── main.py           # 应用入口
├── alembic/              # 数据库迁移
├── tests/                # 测试
├── requirements.txt      # 依赖
└── .env.example          # 环境变量示例
```

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
pip install aiomysql  # 异步 MySQL 驱动
```

### 2. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env 文件，配置数据库等信息
```

### 3. 初始化数据库

```bash
# 初始化 Alembic
alembic init alembic

# 创建迁移
alembic revision --autogenerate -m "Initial migration"

# 执行迁移
alembic upgrade head
```

### 4. 运行项目

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

访问 http://localhost:8000/docs 查看 API 文档

## 核心设计原则

### 1. 分层架构
- API 层：处理 HTTP 请求/响应
- Service 层：业务逻辑
- Repository 层：数据访问
- Model 层：数据模型

### 2. 依赖注入
使用 FastAPI 的依赖注入系统，便于测试和解耦

### 3. 异步优先
全面使用异步数据库操作，提升性能

### 4. 类型安全
使用 Pydantic 进行数据验证和序列化

## API 示例

### 注册用户
```bash
curl -X POST "http://localhost:8000/api/v1/auth/register" \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","username":"testuser","password":"password123"}'
```

### 登录
```bash
curl -X POST "http://localhost:8000/api/v1/auth/login" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=testuser&password=password123"
```

### 获取当前用户
```bash
curl -X GET "http://localhost:8000/api/v1/users/me" \
  -H "Authorization: Bearer <your_token>"
```

## 扩展建议

### 添加新功能模块
1. 在 `models/` 创建数据模型
2. 在 `schemas/` 创建 Pydantic 模型
3. 在 `repositories/` 创建数据访问层
4. 在 `services/` 创建业务逻辑
5. 在 `api/v1/endpoints/` 创建路由
6. 在 `api/v1/router.py` 注册路由

### 中间件
在 `app/main.py` 添加自定义中间件

### 后台任务
使用 Celery 处理异步任务（已包含在依赖中）

### 缓存
使用 Redis 进行缓存（已包含在依赖中）


# 1. 查看后端日志（关键日志点已添加）
tail -f logs/app.log | grep "Stream chat request\|prepare_stream\|SSE generation"

# 2. 直接测试后端接口（绕过前端代理）
curl -X POST http://localhost:8000/api/v1/chat/stream \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <token>" \
  -d '{"model":"test","message":"hello"}'

# 3. 检查 DB 连接池状态
# 查看 pool_size / overflow 是否耗尽

# 4. 启动服务
 source venv/bin/activate && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000