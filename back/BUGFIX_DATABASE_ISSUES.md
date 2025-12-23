# 数据库问题修复说明

## 修复日期
2025-10-30

## 问题描述

### 1. SQLite 数据库错误
- **错误**: `sqlite3.OperationalError: unable to open database file`
- **现象**: 在保存到第1100+条记录时数据库无法打开
- **原因**: 批量操作时长时间持有数据库连接，导致连接池耗尽或文件锁定问题

### 2. FastAPI 弃用警告
- **警告1**: `on_event is deprecated, use lifespan event handlers instead`
- **警告2**: `datetime.datetime.utcnow() is deprecated`

## 修复方案

### ✅ 1. 重构数据库批量保存逻辑 (`save_jobs_to_database`)

**原始问题**:
- 使用单个数据库会话处理所有1153条记录
- 每100条提交一次，但持续持有连接
- 在大量数据时容易导致数据库文件锁定

**修复方案**:
```python
# 分为两个阶段：
# 阶段1: 删除过期记录（独立会话）
db = SessionLocal()
try:
    # 删除过期记录
    db.commit()
finally:
    db.close()

# 阶段2: 分批处理插入和更新
batch_size = 50  # 减小批次大小
for i in range(0, total_records, batch_size):
    db = SessionLocal()  # 为每批创建新会话
    try:
        # 处理当前批次
        db.commit()
    except Exception as batch_error:
        db.rollback()
        # 即使失败也继续处理下一批
    finally:
        db.close()
        time.sleep(0.05)  # 短暂休息，避免连接过于频繁
```

**优势**:
- ✅ 每批使用独立的数据库会话，避免长时间锁定
- ✅ 批次大小从100降至50，减少单次事务压力
- ✅ 每批处理后立即关闭连接，释放资源
- ✅ 批次间添加短暂延迟，避免连接池耗尽
- ✅ 错误隔离：单批失败不影响其他批次

### ✅ 2. 替换 `on_event` 为 `lifespan` 事件处理器

**原始代码**:
```python
@app.on_event("startup")
async def startup_event():
    # 启动逻辑
    pass

@app.on_event("shutdown")
async def shutdown_event():
    # 关闭逻辑
    pass
```

**修复后**:
```python
from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时执行
    logging.info("🚀 启动 FastAPI 应用...")
    # ... 初始化逻辑
    
    yield  # 应用运行中
    
    # 关闭时执行
    logging.info("应用正在关闭...")
    if scheduler:
        scheduler.shutdown()

app = FastAPI(
    title="JobSeek API",
    version="2.0.0",
    lifespan=lifespan  # 使用 lifespan 参数
)
```

### ✅ 3. 修复 `datetime.utcnow()` 弃用警告

**原始代码**:
```python
existing_job.updated_at = datetime.utcnow()
user.last_login = datetime.utcnow()
```

**修复后**:
```python
from datetime import datetime, timezone

existing_job.updated_at = datetime.now(timezone.utc)
user.last_login = datetime.now(timezone.utc)
```

### ✅ 4. 确保数据库目录存在

在 lifespan 启动阶段添加：
```python
from pathlib import Path

# 确保数据库目录存在
db_dir = Path("instance")
db_dir.mkdir(exist_ok=True)
logging.info(f"✅ 确保数据库目录存在: {db_dir.absolute()}")
```

## 测试建议

### 1. 验证数据完整性
```bash
# 启动应用后，检查日志确认所有数据已保存
# 应该看到类似输出：
✅ 数据库更新完成：新增 X 条，更新 Y 条，删除 Z 条
```

### 2. 验证无弃用警告
启动应用时不应再看到：
- ✅ 没有 `on_event is deprecated` 警告
- ✅ 没有 `datetime.utcnow() is deprecated` 警告

### 3. 验证数据库操作
```bash
# 查询数据库确认记录数
sqlite3 instance/jobseek.db "SELECT COUNT(*) FROM job_postings;"
# 应该返回 1153 或接近的数量
```

### 4. 监控日志
观察数据更新日志，确保没有：
- ❌ `unable to open database file` 错误
- ❌ 批次处理失败的错误

## 预期结果

启动应用后应该看到：
```
2025-10-30 XX:XX:XX - INFO - 🚀 启动 FastAPI 应用...
2025-10-30 XX:XX:XX - INFO - ✅ 确保数据库目录存在: /path/to/instance
2025-10-30 XX:XX:XX - INFO - 开始创建数据库表...
2025-10-30 XX:XX:XX - INFO - ✅ 数据库表创建成功
2025-10-30 XX:XX:XX - INFO - 📥 首次加载飞书数据...
2025-10-30 XX:XX:XX - INFO - 🔄 开始更新飞书数据...
2025-10-30 XX:XX:XX - INFO - 📄 正在获取第 1 页数据...
2025-10-30 XX:XX:XX - INFO - ✅ 第 1 页获取到 500 条记录
...
2025-10-30 XX:XX:XX - INFO - 💾 已处理 50/1153 条记录
2025-10-30 XX:XX:XX - INFO - 💾 已处理 100/1153 条记录
...
2025-10-30 XX:XX:XX - INFO - 💾 已处理 1150/1153 条记录
2025-10-30 XX:XX:XX - INFO - ✅ 数据库更新完成：新增 1153 条，更新 0 条，删除 0 条
2025-10-30 XX:XX:XX - INFO - ✅ 成功写入数据库 1153 条记录
2025-10-30 XX:XX:XX - INFO - ======================================================================
2025-10-30 XX:XX:XX - INFO - 服务已启动！
2025-10-30 XX:XX:XX - INFO - 数据更新策略: 每6.0小时自动更新
2025-10-30 XX:XX:XX - INFO - ======================================================================
```

## 技术细节

### 批量处理优化
- **批次大小**: 50条/批（原100条）
- **会话管理**: 每批独立会话
- **错误处理**: 批次级别隔离
- **连接池**: 避免耗尽，添加延迟
- **事务粒度**: 更细粒度的提交

### 性能影响
- 处理时间可能略有增加（由于更多的提交操作）
- 内存使用更稳定（不累积大量未提交对象）
- 数据库锁定时间更短
- 更好的容错性（部分失败不影响全局）

## 相关文件
- `/Users/macbook/Documents/jobseek.chat/back/fastapi_app.py` - 主要修复文件
- `/Users/macbook/Documents/jobseek.chat/back/instance/jobseek.db` - SQLite 数据库文件

## 参考文档
- [FastAPI Lifespan Events](https://fastapi.tiangolo.com/advanced/events/)
- [Python datetime.now() Documentation](https://docs.python.org/3/library/datetime.html#datetime.datetime.now)
- [SQLAlchemy Session Management](https://docs.sqlalchemy.org/en/20/orm/session_basics.html)

