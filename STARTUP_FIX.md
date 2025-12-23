# 🔧 启动卡住问题修复说明

## 问题描述

服务启动后显示：
```
INFO:     Started server process [5004]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:5002
```

然后就不继续了，没有看到初始化日志。

---

## 问题原因

使用了 `lifespan` 上下文管理器，但函数定义顺序有问题，导致引用了尚未定义的函数。

---

## 修复方案

改用 `app.add_event_handler()` 方法注册启动/关闭事件：

```python
def startup_event():
    """应用启动时执行"""
    logging.info("🚀 启动 FastAPI 应用...")
    # ... 初始化代码 ...

# 注册事件（不会产生弃用警告）
app.add_event_handler("startup", startup_event)
app.add_event_handler("shutdown", shutdown_event)
```

---

## 现在启动服务

在Windows服务器上重新启动：

```powershell
# 停止当前进程（Ctrl+C）

# 重新启动
cd C:\Users\Administrator\Desktop\back
python fastapi_app.py
```

---

## 预期输出

现在应该看到完整的启动日志：

```
INFO:     Started server process [XXXX]
INFO:     Waiting for application startup.
🚀 启动 FastAPI 应用...
开始创建数据库表...
✅ 数据库表创建成功
管理员用户已存在
✅ 数据库初始化成功
📥 首次加载飞书数据...
✅ 定时任务已启动：每6.0小时更新一次数据
======================================================================
✅ 服务已完全启动！
📊 数据更新策略: 每6.0小时自动更新
📚 API文档: http://0.0.0.0:5002/docs
======================================================================
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:5002 (Press CTRL+C to quit)

🔄 开始更新飞书数据...
📄 正在获取第 1 页数据...
✅ 第 1 页获取到 XXX 条记录
✅ 所有数据获取完成，共 XXX 条记录
💾 开始将数据写入数据库...
✅ 成功写入数据库 XXX 条记录
✅ 数据更新完成！总计 XXX 条记录，更新时间: 2025-XX-XX XX:XX:XX
```

---

## 验证服务

### 1. 测试API

```powershell
# 测试根路径
curl http://localhost:5002/

# 测试职位API
curl http://localhost:5002/api/jobs

# 测试缓存统计
curl http://localhost:5002/api/cache/stats

# 测试健康检查
curl http://localhost:5002/api/health
```

### 2. 访问API文档

打开浏览器访问：
```
http://你的服务器IP:5002/docs
```

你会看到完整的API交互式文档（Swagger UI）。

---

## 常见问题

### Q: 启动后还是没有看到额外日志？

**A:** 可能是日志级别问题，检查：
```python
# 在 fastapi_app.py 开头
logging.basicConfig(level=logging.INFO, ...)
```

### Q: 数据库初始化失败？

**A:** 检查 `instance` 目录是否存在：
```powershell
# 创建目录
mkdir instance
```

### Q: 飞书数据获取失败？

**A:** 检查飞书配置，在 `.env` 文件中：
```ini
FEISHU_APP_ID=your_app_id
FEISHU_APP_SECRET=your_app_secret
FEISHU_APP_TOKEN=your_app_token
FEISHU_TABLE_ID=your_table_id
```

### Q: 端口被占用？

**A:** 查看并停止占用端口的进程：
```powershell
# 查看端口占用
netstat -ano | findstr :5002

# 停止进程（替换 PID）
taskkill /PID XXXX /F
```

---

## 技术说明

### 为什么不用 lifespan？

`lifespan` 是最新的推荐方式，但需要：
1. 使用 `@asynccontextmanager` 装饰器
2. 函数定义在所有依赖函数之后
3. 可能在某些部署环境中有兼容性问题

`app.add_event_handler()` 更简单直接：
- ✅ 不产生弃用警告
- ✅ 代码更清晰
- ✅ 兼容性好
- ✅ 易于调试

---

## 修改的文件

- ✅ `back/fastapi_app.py` - 改用事件处理器

---

**修复完成！** 🎉

现在重启服务，你应该能看到完整的启动日志了。

