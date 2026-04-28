# MySQL → 人大金仓（KingbaseES）数据库迁移执行方案

> 制定日期：2026/04/27  
> 目标版本：KingbaseES V8/V9（基于 PostgreSQL 内核）  
> 迁移方式：驱动层切换 + 模型适配 + 数据迁移

---

## 一、技术可行性分析

### 1.1 人大金仓兼容性说明

人大金仓（KingbaseES）是基于 **PostgreSQL 内核** 开发的国产关系型数据库，与 PostgreSQL 协议高度兼容。因此：

- **SQLAlchemy 支持**：可直接使用 SQLAlchemy 的 `postgresql` 方言
- **异步驱动**：推荐使用 `asyncpg`（PostgreSQL 原生异步驱动），KingbaseES 可无缝兼容
- **SQL 语法**：KingbaseES 支持标准 PostgreSQL SQL 语法，项目中的 ORM 查询无需重写

### 1.2 当前技术栈依赖评估

| 组件 | 当前 MySQL 方案 | KingbaseES 替换方案 | 兼容性 |
|------|----------------|---------------------|--------|
| SQLAlchemy ORM | `mysql+aiomysql` | `postgresql+asyncpg` | ✅ 完全兼容 |
| Alembic 迁移 | `mysql+pymysql` | `postgresql+psycopg2` / `asyncpg` | ✅ 完全兼容 |
| 数据类型 `Boolean` | MySQL `TINYINT(1)` | Kingbase `BOOLEAN` | ✅ SQLAlchemy 自动映射 |
| 数据类型 `DateTime` | MySQL `DATETIME` | Kingbase `TIMESTAMP WITH TIME ZONE` | ✅ SQLAlchemy 自动映射 |
| 自增主键 | `AUTO_INCREMENT` | `SERIAL` / `GENERATED ALWAYS AS IDENTITY` | ✅ SQLAlchemy 自动处理 |
| 字符串 `String(n)` | `VARCHAR(n)` | `VARCHAR(n)` | ✅ 完全兼容 |

**结论**：本项目使用 SQLAlchemy 2.0 通用抽象层，未使用任何 MySQL 专有语法，迁移技术风险较低。

---

## 二、迁移范围与影响面

### 2.1 需修改的文件清单（共 7 个）

| # | 文件路径 | 修改内容 | 影响等级 |
|---|----------|----------|----------|
| 1 | `requirements.txt` | 移除 `pymysql`，新增 `asyncpg` | 🔴 高 |
| 2 | `app/core/database.py` | 引擎驱动从 `mysql+aiomysql` 改为 `postgresql+asyncpg` | 🔴 高 |
| 3 | `app/core/config.py` | 默认 `DATABASE_URL` 示例值更新 | 🟡 中 |
| 4 | `.env` / `.env.example` | 连接串格式从 `mysql+pymysql` 改为 `postgresql+asyncpg` | 🟡 中 |
| 5 | `alembic/env.py` | 迁移引擎驱动适配 | 🟡 中 |
| 6 | `docker-compose.yml` | MySQL 服务替换为 KingbaseES 镜像 | 🟢 低 |
| 7 | `Makefile` | 移除 `aiomysql` 安装命令 | 🟢 低 |

### 2.2 模型层兼容性确认

经全面扫描，所有模型文件均未使用 MySQL 专有特性：

- ✅ `Boolean` 类型：SQLAlchemy 通用类型，自动映射为 Kingbase `BOOLEAN`
- ✅ `DateTime(timezone=True)`：自动映射为 `TIMESTAMP WITH TIME ZONE`
- ✅ `autoincrement=True`：SQLAlchemy 跨方言自动处理
- ✅ 无外键级联语法差异
- ✅ 无原生 SQL / `text()` 查询

---

## 三、迁移执行步骤（建议顺序）

### Step 1：环境准备（预计 10 分钟）

#### 1.1 安装 KingbaseES 数据库
选择以下任一方式：

**方式 A：本地安装 KingbaseES**
- 从人大金仓官网下载对应 OS 版本的安装包
- 安装并创建数据库实例，记住管理员账号密码
- 创建应用数据库（如 `bisheng`）
- 开启远程访问（修改 `kingbase.conf` 和 `sys_hba.conf`）

**方式 B：Docker 运行（开发测试）**
```bash
# 拉取人大金仓官方镜像（如有）或使用兼容的 PostgreSQL 镜像临时测试
docker run -d --name kingbase \
  -e POSTGRES_USER=root \
  -e POSTGRES_PASSWORD=1234 \
  -e POSTGRES_DB=bisheng \
  -p 54321:54321 \
  kingbase:v8
```
> ⚠️ 注意：人大金仓默认端口通常为 `54321`，而非 PostgreSQL 的 `5432`。

#### 1.2 确认连接信息
获取以下信息用于配置：
- 主机地址：`localhost` 或远程 IP
- 端口：默认 `54321`
- 数据库名：`bisheng`
- 用户名 / 密码

---

### Step 2：代码层改造（预计 20 分钟）

#### 2.1 更新依赖（`requirements.txt`）

```diff
  fastapi==0.109.0
  uvicorn[standard]==0.27.0
  sqlalchemy==2.0.25
- pymysql==1.1.0
- cryptography==42.0.0
  alembic==1.13.1
  pydantic==2.5.3
  pydantic-settings==2.1.0
  email-validator==2.1.0
  python-jose[cryptography]==3.3.0
  passlib[bcrypt]==1.7.4
  bcrypt==4.0.1
  python-multipart==0.0.6
  redis==5.0.1
  celery==5.3.6
  httpx==0.26.0
  elasticsearch[async]==8.12.0
  sqladmin[full]==0.23.0
  itsdangerous==2.1.2
  openpyxl==3.1.2
+ asyncpg==0.29.0
```

> 说明：`pymysql` 和 `cryptography`（MySQL 驱动相关）可移除；新增 `asyncpg` 作为 KingbaseES 异步驱动。

#### 2.2 更新数据库引擎（`app/core/database.py`）

```python
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import declarative_base

from app.core.config import settings

# KingbaseES 基于 PostgreSQL，使用 postgresql+asyncpg 驱动
# 自动将 pymysql 协议头替换为 asyncpg
DATABASE_URL = settings.DATABASE_URL.replace("mysql+pymysql", "postgresql+asyncpg")

engine = create_async_engine(
    DATABASE_URL,
    echo=settings.DB_ECHO,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20
)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False
)

Base = declarative_base()


async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
```

#### 2.3 更新配置默认值（`app/core/config.py`）

```python
# 数据库配置
DATABASE_URL: str = "postgresql+asyncpg://root:1234@localhost:54321/bisheng"
```

#### 2.4 更新环境变量模板（`.env.example`）

```bash
# 数据库配置
DATABASE_URL=postgresql+asyncpg://root:1234@localhost:54321/bisheng
DB_ECHO=False
```

#### 2.5 更新 Alembic 迁移配置（`alembic/env.py`）

定位到数据库 URL 解析和引擎创建逻辑，修改驱动前缀：

```python
# 在 config.py 读取 url 后，替换驱动前缀
url = config.get_main_option("sqlalchemy.url")
if url and url.startswith("mysql+pymysql"):
    url = url.replace("mysql+pymysql", "postgresql+asyncpg")
    config.set_main_option("sqlalchemy.url", url)
```

#### 2.6 更新 Makefile

```diff
  install:
      pip install -r requirements.txt
-     pip install aiomysql
```

#### 2.7 更新 docker-compose.yml（可选）

如需在 Docker 中使用 KingbaseES：

```yaml
  db:
    image: kingbase:v8  # 替换为实际镜像名
    environment:
      - POSTGRES_USER=root
      - POSTGRES_PASSWORD=1234
      - POSTGRES_DB=bisheng
    ports:
      - "54321:54321"
```

---

### Step 3：重建数据库迁移（预计 15 分钟）

由于数据库方言变更，Alembic 迁移历史无法直接复用，建议**重建迁移基线**。

#### 3.1 清理旧迁移（可选）

```bash
# 删除旧的 MySQL 迁移脚本（保留 alembic 目录结构）
rm -rf alembic/versions/*.py
```

#### 3.2 重新生成迁移

```bash
# 确保已安装新依赖
pip install -r requirements.txt

# 生成初始迁移
alembic revision --autogenerate -m "Initial migration for KingbaseES"

# 执行迁移到 KingbaseES
alembic upgrade head
```

> ⚠️ **重要**：执行前确保 KingbaseES 数据库已创建且为空。

---

### Step 4：数据迁移（预计 30~60 分钟，视数据量）

#### 4.1 方案 A：使用 KingbaseES 数据迁移工具（推荐）

人大金仓官方提供 **KDTS（Kingbase Data Transfer Service）** 或 **数据库迁移工具**，支持从 MySQL 一键迁移：

1. 打开 Kingbase 迁移工具
2. 源数据库选择 MySQL（填写 10.32.8.192:3306 / bisheng）
3. 目标数据库选择 KingbaseES（填写 localhost:54321 / bisheng）
4. 选择需要迁移的表（共 16 张）
5. 执行结构迁移 + 数据迁移
6. 验证数据一致性

#### 4.2 方案 B：手动导出导入（数据量较小时）

**MySQL 端导出**：
```bash
mysqldump -h 10.32.8.192 -u root -p1234 --compatible=postgresql --no-create-info bisheng > data.sql
```

> 注意：`--compatible=postgresql` 仅格式化部分语法，INSERT 语句基本通用。

**KingbaseES 端导入**：
```bash
# 先通过 Alembic 创建表结构
alembic upgrade head

# 然后导入数据
psql -h localhost -p 54321 -U root -d bisheng -f data.sql
```

#### 4.3 方案 C：编写 Python 同步脚本（定制化）

适用于需要做数据转换的场景（如布尔值、时间格式调整）：

```python
# 双数据源读取写入脚本（伪代码）
# 1. 使用 pymysql 连接 MySQL 读取数据
# 2. 使用 asyncpg 连接 KingbaseES 写入数据
# 3. 逐表迁移，打印进度
```

---

### Step 5：验证与测试（预计 20 分钟）

#### 5.1 连接验证

```bash
curl http://localhost:8000/health
# 期望返回 {"status":"healthy"}
```

#### 5.2 功能验证清单

| 模块 | 验证接口 | 通过标准 |
|------|----------|----------|
| 认证 | `POST /api/v1/auth/register` | 用户写入 Kingbase 成功 |
| 用户 | `GET /api/v1/users/me` | 能读取用户信息 |
| 部门 | `POST /api/v1/department/` | 树形结构正常 |
| 通讯录 | `GET /api/v1/contact/` | 数据完整，分页正常 |
| 智能体 | `GET /api/v1/workflow/` | 列表返回正常 |
| 远程代理 | `GET /api/v1/remote/config` | CRUD 正常 |
| 后台管理 | `/admin/` | SQLAdmin 能正常操作 |

#### 5.3 数据一致性校验

```sql
-- 在 KingbaseES 中执行，核对记录数
SELECT 'account' as tbl, COUNT(*) FROM account
UNION ALL SELECT 'department', COUNT(*) FROM department
UNION ALL SELECT 'staff_oa', COUNT(*) FROM staff_oa
UNION ALL SELECT 'api_workflow', COUNT(*) FROM api_workflow;
```

与原 MySQL 数据库记录数逐一比对。

---

## 四、风险点与应对措施

| 风险 | 概率 | 影响 | 应对措施 |
|------|------|------|----------|
| KingbaseES 与 PostgreSQL 存在细微方言差异 | 中 | 高 | 迁移后全量接口测试；准备 KDTS 官方工具辅助 |
| 布尔类型数据迁移后值异常 | 低 | 中 | MySQL 的 `TINYINT(1)` 0/1 映射为 Kingbase `BOOLEAN` 是安全的 |
| 时间戳时区处理差异 | 低 | 中 | 统一使用 `DateTime(timezone=True)`，确认 Kingbase 时区配置 |
| 自增主键起始值不一致 | 低 | 低 | Kingbase `SERIAL` 从 1 开始，与 MySQL 行为一致 |
| 索引名长度限制 | 低 | 低 | PostgreSQL/Kingbase 索引名限制 63 字节，当前模型无超长索引名 |
| 中文排序规则差异 | 低 | 低 | KingbaseES 支持 UTF-8，中文排序正常 |

---

## 五、回滚方案

若迁移过程中出现无法解决的问题，按以下步骤回滚：

1. **代码回滚**：`git checkout -- .` 或从 Git 恢复迁移前的提交
2. **配置回滚**：恢复 `.env` 中的 MySQL 连接地址
3. **服务重启**：使用原 MySQL 数据库重新启动服务
4. **数据库状态**：MySQL 原库在迁移期间**只读或不操作**，确保数据不被破坏

> 💡 **建议**：正式迁移前，先在测试环境完整走一遍流程，确认无误后再操作生产环境。

---

## 六、执行检查清单（Checklist）

- [ ] KingbaseES 数据库已安装并运行
- [ ] 已创建 `bisheng` 数据库及用户
- [ ] 已备份 MySQL 生产数据
- [ ] `requirements.txt` 已替换依赖
- [ ] `app/core/database.py` 已更新驱动
- [ ] `app/core/config.py` 已更新默认值
- [ ] `.env` 已更新连接串
- [ ] `alembic/env.py` 已更新驱动前缀
- [ ] Alembic 迁移已重新生成并执行成功
- [ ] 数据已从 MySQL 迁移到 KingbaseES
- [ ] 各模块接口测试全部通过
- [ ] 数据一致性校验通过

---

## 七、后续优化建议（可选）

1. **KingbaseES 专属优化**：
   - 利用 KingbaseES 的并行查询、分区表等特性优化大表性能
   - 配置连接池参数适配 KingbaseES 最大连接数

2. **监控对接**：
   - 将 KingbaseES 慢查询日志接入 ELK
   - 配置数据库连接池监控

3. **双写过渡期（高可用场景）**：
   - 若需零停机迁移，可先搭建 MySQL → Kingbase 的主从同步
   - 切换读流量到 Kingbase，再切换写流量

---

*本方案基于项目当前代码状态（SQLAlchemy 2.0 + 通用 ORM 抽象层）制定，未使用任何 MySQL 专有特性，迁移难度可控。*
