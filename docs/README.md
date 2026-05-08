# 智能问答系统 - 人大金仓数据库

## 📋 目录说明

```
sino-api/database/
├── schema.sql        # 数据库表结构定义
├── init_data.sql     # 初始化数据
└── README.md         # 本文档
```

## 🗄️ 数据库表结构

### 1. users（用户表）
存储用户基本信息，包括用户名、密码、邮箱、角色等。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | VARCHAR(64) | 主键，用户ID |
| username | VARCHAR(50) | 用户名（唯一） |
| password | VARCHAR(255) | 密码（加密存储） |
| email | VARCHAR(100) | 邮箱（唯一） |
| avatar | TEXT | 头像URL |
| role | VARCHAR(20) | 角色：user/admin/editor |
| permissions | TEXT[] | 权限列表 |
| created_at | TIMESTAMP | 创建时间 |
| last_login_at | TIMESTAMP | 最后登录时间 |
| is_active | BOOLEAN | 是否激活 |
| is_deleted | BOOLEAN | 是否删除 |
| updated_at | TIMESTAMP | 更新时间 |

### 2. conversations（会话表）
存储对话会话信息。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | VARCHAR(64) | 主键，会话ID |
| user_id | VARCHAR(64) | 外键，用户ID |
| title | VARCHAR(200) | 会话标题 |
| preview | TEXT | 预览内容 |
| created_at | TIMESTAMP | 创建时间 |
| updated_at | TIMESTAMP | 更新时间 |
| is_deleted | BOOLEAN | 是否删除 |

### 3. messages（消息表）
存储对话消息内容。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | VARCHAR(64) | 主键，消息ID |
| conversation_id | VARCHAR(64) | 外键，会话ID |
| role | VARCHAR(20) | 角色：user/assistant/system |
| content | TEXT | 消息内容 |
| model_name | VARCHAR(100) | 使用的模型 |
| knowledge_base_ids | VARCHAR(64)[] | 使用的知识库ID列表 |
| created_at | TIMESTAMP | 创建时间 |
| is_deleted | BOOLEAN | 是否删除 |

### 4. files（文件表）
存储上传文件信息。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | VARCHAR(64) | 主键，文件ID |
| user_id | VARCHAR(64) | 外键，用户ID |
| message_id | VARCHAR(64) | 外键，消息ID |
| original_name | VARCHAR(255) | 原始文件名 |
| file_name | VARCHAR(255) | 保存的文件名 |
| file_path | TEXT | 文件路径 |
| file_size | BIGINT | 文件大小（字节） |
| mime_type | VARCHAR(100) | MIME类型 |
| file_type | VARCHAR(50) | 文件类型 |
| created_at | TIMESTAMP | 创建时间 |
| is_deleted | BOOLEAN | 是否删除 |

### 5. models（模型表）
存储可用的大语言模型信息。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | VARCHAR(64) | 主键，模型ID |
| name | VARCHAR(100) | 模型名称 |
| description | TEXT | 描述 |
| icon | TEXT | 图标URL |
| max_tokens | INTEGER | 最大Token数 |
| is_active | BOOLEAN | 是否激活 |
| sort_order | INTEGER | 排序 |
| created_at | TIMESTAMP | 创建时间 |
| updated_at | TIMESTAMP | 更新时间 |

### 6. knowledge_bases（知识库表）
存储知识库信息。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | VARCHAR(64) | 主键，知识库ID |
| name | VARCHAR(200) | 知识库名称 |
| description | TEXT | 描述 |
| icon | TEXT | 图标URL |
| document_count | INTEGER | 文档数量 |
| created_by | VARCHAR(64) | 创建者ID |
| created_at | TIMESTAMP | 创建时间 |
| updated_at | TIMESTAMP | 更新时间 |
| is_deleted | BOOLEAN | 是否删除 |

### 7. captchas（验证码表）
存储验证码信息（可选）。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | VARCHAR(64) | 主键，验证码ID |
| code | VARCHAR(10) | 验证码文本 |
| image_data | TEXT | Base64编码的图片数据 |
| created_at | TIMESTAMP | 创建时间 |
| expires_at | TIMESTAMP | 过期时间 |
| is_used | BOOLEAN | 是否已使用 |

### 8. refresh_tokens（刷新令牌表）
存储JWT刷新令牌。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | VARCHAR(64) | 主键 |
| user_id | VARCHAR(64) | 外键，用户ID |
| token | VARCHAR(255) | 刷新令牌 |
| created_at | TIMESTAMP | 创建时间 |
| expires_at | TIMESTAMP | 过期时间 |
| is_revoked | BOOLEAN | 是否吊销 |

### 9. message_feedbacks（消息反馈表）
存储用户对消息的点赞/踩反馈（可选）。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | VARCHAR(64) | 主键，反馈ID |
| message_id | VARCHAR(64) | 外键，消息ID |
| user_id | VARCHAR(64) | 外键，用户ID |
| is_like | BOOLEAN | 是否点赞 |
| feedback_text | TEXT | 反馈文本 |
| created_at | TIMESTAMP | 创建时间 |

### 视图（Views）
- `v_user_conversations`: 用户会话视图
- `v_conversation_stats`: 会话统计视图

## 🚀 快速开始

### 1. 创建数据库

```sql
-- 1. 连接到人大金仓数据库
-- ksql -U SYSTEM -W

-- 2. 创建数据库
CREATE DATABASE sino_chat;

-- 3. 连接到新数据库
\c sino_chat;
```

### 2. 执行表结构

```bash
# 方式一：命令行执行
ksql -U SYSTEM -d sino_chat -f schema.sql

# 方式二：在数据库客户端中直接执行 schema.sql 的内容
```

### 3. 导入初始化数据

```bash
ksql -U SYSTEM -d sino_chat -f init_data.sql
```

## 📝 默认账户

| 用户名 | 密码 | 角色 | 说明 |
|--------|------|------|------|
| demo | 123456 | user | 演示用户 |
| admin | admin123 | admin | 管理员用户 |

⚠️ **重要提示**：
- 生产环境必须修改默认密码
- 密码应该使用哈希加密（如 bcrypt、Argon2 等）
- 不要直接在代码中暴露密码

## 🔧 数据库配置示例

### 使用 psycopg2 (Python)

```python
import psycopg2

conn = psycopg2.connect(
    host='localhost',
    port=54321,
    database='sino_chat',
    user='SYSTEM',
    password='your_password'
)
```

### 使用 SQLAlchemy (Python)

```python
from sqlalchemy import create_engine

DATABASE_URL = "postgresql+psycopg2://SYSTEM:your_password@localhost:54321/sino_chat"
engine = create_engine(DATABASE_URL)
```

## 📊 常用查询示例

### 查询用户会话

```sql
SELECT 
    c.id,
    c.title,
    c.preview,
    c.created_at,
    c.updated_at,
    COUNT(m.id) AS message_count
FROM conversations c
LEFT JOIN messages m ON c.id = m.conversation_id AND m.is_deleted = FALSE
WHERE c.user_id = 'user-001' 
    AND c.is_deleted = FALSE
GROUP BY c.id, c.title, c.preview, c.created_at, c.updated_at
ORDER BY c.updated_at DESC;
```

### 查询会话消息

```sql
SELECT 
    id,
    role,
    content,
    model_name,
    created_at
FROM messages
WHERE conversation_id = 'conv-test1'
    AND is_deleted = FALSE
ORDER BY created_at ASC;
```

### 统计用户使用情况

```sql
SELECT 
    u.username,
    u.email,
    COUNT(DISTINCT c.id) AS conversation_count,
    COUNT(DISTINCT m.id) AS message_count,
    MAX(m.created_at) AS last_active_time
FROM sys_user u
LEFT JOIN conversations c ON u.id = c.user_id AND c.is_deleted = FALSE
LEFT JOIN messages m ON c.id = m.conversation_id AND m.is_deleted = FALSE
WHERE u.is_deleted = FALSE
GROUP BY u.id, u.username, u.email
ORDER BY conversation_count DESC;
```

## 🛠️ 维护操作

### 清理过期验证码

```sql
DELETE FROM captchas 
WHERE expires_at < CURRENT_TIMESTAMP 
   OR is_used = TRUE;
```

### 归档旧会话（可选）

```sql
-- 将30天前的会话标记为已删除
UPDATE conversations 
SET is_deleted = TRUE
WHERE updated_at < CURRENT_TIMESTAMP - INTERVAL '30 days';
```

### 数据库备份

```bash
# 备份
kbackup -U SYSTEM -d sino_chat -f sino_chat_backup.sql

# 恢复
ksql -U SYSTEM -d sino_chat -f sino_chat_backup.sql
```

## 📌 注意事项

1. **人大金仓兼容性**：
   - 本SQL使用标准PostgreSQL语法
   - 人大金仓兼容这些语法
   - 如遇问题，请参考人大金仓官方文档

2. **密码安全**：
   - 生产环境必须使用密码哈希
   - 推荐使用bcrypt或Argon2
   - 示例：`$2b$12$...`

3. **性能优化**：
   - 已创建必要的索引
   - 大表可考虑分区
   - 定期VACUUM和ANALYZE

4. **备份策略**：
   - 定期备份（建议每日）
   - 保留多个历史版本
   - 测试备份恢复流程

5. **权限管理**：
   - 最小权限原则
   - 定期审查用户权限
   - 记录敏感操作

## 📞 技术支持

如有问题，请联系开发团队。

