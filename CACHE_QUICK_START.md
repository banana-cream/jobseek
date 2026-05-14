# ⚡ 缓存系统快速启动指南

> 5分钟快速部署 JobSeek.chat 缓存系统

---

## 🚀 一键安装（推荐）

```bash
# 1. 运行安装脚本
sudo bash setup-cache.sh

# 2. 按提示选择：
#    - 安装 Redis? → y (推荐)
#    - 配置 Nginx 缓存? → y
#    - 安装 Python 依赖? → y
```

---

## 📝 手动安装

### 步骤 1: 安装 Redis（可选）

```bash
# Ubuntu/Debian
sudo apt update && sudo apt install -y redis-server
sudo systemctl start redis
redis-cli ping  # 应该返回 PONG

# macOS
brew install redis
brew services start redis
```

### 步骤 2: 配置环境变量

```bash
cd back
nano .env
```

添加以下配置：
```bash
REDIS_ENABLED=true
REDIS_HOST=localhost
REDIS_PORT=6379
CACHE_JOBS_EXPIRE=300
```

### 步骤 3: 安装Python依赖

```bash
pip install -r requirements.txt
```

### 步骤 4: 配置 Nginx

```bash
# 1. 编辑 /etc/nginx/nginx.conf，在 http 块添加：
proxy_cache_path /var/cache/nginx/api levels=1:2 keys_zone=api_cache:10m max_size=100m inactive=60m use_temp_path=off;

# 2. 创建缓存目录
sudo mkdir -p /var/cache/nginx/api
sudo chown -R www-data:www-data /var/cache/nginx

# 3. 使用优化的配置
sudo cp nginx-production.conf /etc/nginx/sites-available/jobseek.chat

# 4. 测试并重载
sudo nginx -t
sudo systemctl reload nginx
```

### 步骤 5: 启动服务

```bash
cd back
python3 fastapi_app.py
```

---

## ✅ 验证安装

### 1. 检查 Redis

```bash
redis-cli ping
# 输出: PONG
```

### 2. 检查缓存统计

```bash
curl http://localhost:5002/api/cache/stats
```

期望输出：
```json
{
  "code": 0,
  "data": {
    "backend": "redis",
    "hit_rate": "0.00%"
  }
}
```

### 3. 检查 Nginx 缓存

```bash
# 第一次请求
curl -I http://localhost/api/jobs
# X-Cache-Status: MISS

# 第二次请求
curl -I http://localhost/api/jobs
# X-Cache-Status: HIT
```

---

## 📊 快速命令

```bash
# 查看缓存统计
curl http://localhost:5002/api/cache/stats

# 清除应用缓存
curl -X POST http://localhost:5002/api/cache/clear?pattern=*

# 清除 Nginx 缓存
sudo rm -rf /var/cache/nginx/api/*

# 查看 Redis 状态
redis-cli info stats

# 重启服务
sudo systemctl restart redis nginx
cd back && python3 fastapi_app.py
```

---

## 🎯 性能目标

| 指标 | 目标值 |
|------|--------|
| 缓存命中率 | > 80% |
| API响应时间（缓存命中）| < 100ms |
| Redis内存使用 | < 256MB |

---

## 🆘 常见问题

**Q: Redis 连接失败怎么办？**  
A: 系统会自动降级到内存缓存，不影响使用。

**Q: 数据更新后不刷新？**  
A: 访问 `/api/refresh` 强制刷新数据。

**Q: 如何禁用缓存？**  
A: 在 `.env` 中设置 `REDIS_ENABLED=false`。

---

## 📖 完整文档

详细配置请参考：**CACHE_GUIDE.md**

---

**安装完成！🎉**

检查缓存状态：`curl http://localhost:5002/api/cache/stats`

