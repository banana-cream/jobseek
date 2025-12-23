# 🚀 JobSeek.chat 缓存系统配置指南

本文档详细说明了 JobSeek.chat 项目的多层缓存架构和配置方法。

## 📋 目录

1. [缓存架构概览](#缓存架构概览)
2. [后端缓存配置](#后端缓存配置)
3. [Nginx缓存配置](#nginx缓存配置)
4. [环境变量配置](#环境变量配置)
5. [缓存管理API](#缓存管理api)
6. [性能优化建议](#性能优化建议)
7. [故障排查](#故障排查)

---

## 缓存架构概览

JobSeek.chat 采用**三层缓存架构**，从外到内依次为：

```
┌─────────────────────────────────────────────────────────┐
│                    浏览器缓存层                          │
│  • HTML: 1小时 (must-revalidate)                        │
│  • CSS/JS: 7天 (immutable)                              │
│  • 图片: 30天 (immutable)                               │
│  • 字体: 1年 (immutable)                                │
└─────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────┐
│                  Nginx 反向代理缓存                      │
│  • API响应: 5分钟                                        │
│  • 缓存击穿保护: proxy_cache_lock                        │
│  • 智能跳过: POST/PUT/DELETE 不缓存                      │
└─────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────┐
│              应用层缓存 (Redis/内存)                     │
│  • 职位数据: 5分钟                                       │
│  • 用户数据: 30分钟                                      │
│  • 收藏列表: 1分钟                                       │
│  • 自动降级: Redis不可用时使用内存缓存                    │
└─────────────────────────────────────────────────────────┘
```

---

## 后端缓存配置

### 1. 安装依赖

```bash
# 安装 Redis（可选，不安装则自动使用内存缓存）
# Ubuntu/Debian
sudo apt update
sudo apt install redis-server

# macOS
brew install redis

# 启动 Redis
sudo systemctl start redis    # Linux
brew services start redis     # macOS

# 安装 Python 依赖
pip install -r requirements.txt
```

### 2. Redis 配置文件

编辑 `/etc/redis/redis.conf`（Linux）或 `/usr/local/etc/redis.conf`（macOS）：

```conf
# 基本配置
bind 127.0.0.1
port 6379
daemonize yes

# 内存配置
maxmemory 256mb
maxmemory-policy allkeys-lru

# 持久化（可选）
save 900 1
save 300 10
save 60 10000

# 性能优化
tcp-keepalive 300
timeout 0
```

### 3. 环境变量配置

创建或编辑 `back/.env` 文件：

```bash
# Redis 缓存配置
REDIS_ENABLED=true              # 启用 Redis，false 则使用内存缓存
REDIS_HOST=localhost            # Redis 主机地址
REDIS_PORT=6379                 # Redis 端口
REDIS_DB=0                      # Redis 数据库编号
REDIS_PASSWORD=                 # Redis 密码（如有）

# 缓存过期时间（秒）
CACHE_JOBS_EXPIRE=300          # 职位数据缓存 5分钟
CACHE_USER_EXPIRE=1800         # 用户数据缓存 30分钟
CACHE_FAVORITES_EXPIRE=60      # 收藏列表缓存 1分钟

# 内存缓存配置
MEMORY_CACHE_MAX_SIZE=1000     # 内存缓存最大条目数
```

### 4. 启动后端服务

```bash
cd back
python fastapi_app.py
```

---

## Nginx缓存配置

### 1. 配置缓存路径

编辑 `/etc/nginx/nginx.conf`，在 `http` 块中添加：

```nginx
http {
    # ... 其他配置 ...
    
    # API 缓存配置
    proxy_cache_path /var/cache/nginx/api 
        levels=1:2 
        keys_zone=api_cache:10m 
        max_size=100m 
        inactive=60m 
        use_temp_path=off;
    
    # ... 其他配置 ...
}
```

### 2. 创建缓存目录

```bash
# 创建缓存目录
sudo mkdir -p /var/cache/nginx/api

# 设置权限
sudo chown -R www-data:www-data /var/cache/nginx
# 或者 (取决于你的系统)
sudo chown -R nginx:nginx /var/cache/nginx
```

### 3. 应用站点配置

```bash
# 复制优化后的配置文件
sudo cp nginx-production.conf /etc/nginx/sites-available/jobseek.chat

# 创建符号链接（如果还没有）
sudo ln -s /etc/nginx/sites-available/jobseek.chat /etc/nginx/sites-enabled/

# 测试配置
sudo nginx -t

# 重新加载 Nginx
sudo systemctl reload nginx
```

### 4. 验证缓存是否工作

```bash
# 第一次请求（MISS）
curl -I https://jobseek.chat/api/jobs

# 第二次请求（HIT）
curl -I https://jobseek.chat/api/jobs

# 查看响应头中的 X-Cache-Status:
# - MISS: 缓存未命中
# - HIT: 缓存命中
# - BYPASS: 跳过缓存
# - EXPIRED: 缓存已过期
```

---

## 缓存管理API

### 1. 查看缓存统计

```bash
GET /api/cache/stats
```

**响应示例：**
```json
{
  "code": 0,
  "message": "success",
  "data": {
    "backend": "redis",
    "hits": 1245,
    "misses": 87,
    "sets": 156,
    "hit_rate": "93.47%",
    "memory_cache_size": 0,
    "redis_keys": 23,
    "redis_used_memory": "2.34M"
  }
}
```

### 2. 清除缓存

```bash
# 清除所有缓存
POST /api/cache/clear?pattern=*

# 清除职位数据缓存
POST /api/cache/clear?pattern=api:get_jobs:*

# 清除收藏列表缓存
POST /api/cache/clear?pattern=favorites:*
```

### 3. 清除 Nginx 缓存

```bash
# 清除所有 Nginx 缓存
sudo rm -rf /var/cache/nginx/api/*

# 或者使用 nginx 的清除模块（如已安装）
curl -X PURGE https://jobseek.chat/api/jobs
```

---

## 环境变量配置

完整的环境变量配置示例（`back/.env`）：

```bash
# ==================== 基础配置 ====================
SECRET_KEY=your-secret-key-change-in-production
JWT_SECRET_KEY=jwt-secret-key-change-in-production
DEBUG=false

# ==================== 数据库配置 ====================
DATABASE_TYPE=sqlite
SQLITE_DATABASE=jobseek.db

# ==================== 飞书配置 ====================
FEISHU_APP_ID=your_app_id
FEISHU_APP_SECRET=your_app_secret
FEISHU_APP_TOKEN=your_app_token
FEISHU_TABLE_ID=your_table_id

# ==================== Redis 缓存配置 ====================
REDIS_ENABLED=true
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_DB=0
REDIS_PASSWORD=

# ==================== 缓存过期时间 ====================
CACHE_JOBS_EXPIRE=300
CACHE_USER_EXPIRE=1800
CACHE_FAVORITES_EXPIRE=60
MEMORY_CACHE_MAX_SIZE=1000
```

---

## 性能优化建议

### 1. 缓存策略优化

| 数据类型 | 推荐缓存时间 | 原因 |
|---------|------------|------|
| 职位列表 | 5-10分钟 | 数据更新频率中等 |
| 用户信息 | 30分钟 | 数据变化较少 |
| 收藏列表 | 1-5分钟 | 用户操作频繁 |
| 静态资源 | 30天-1年 | 内容不变 |

### 2. Redis 优化

```bash
# 监控 Redis 性能
redis-cli --stat

# 查看慢查询
redis-cli slowlog get 10

# 清理过期键
redis-cli --scan --pattern "api:*" | xargs redis-cli del
```

### 3. Nginx 优化

```nginx
# 增加缓存大小（如流量大）
proxy_cache_path /var/cache/nginx/api 
    levels=1:2 
    keys_zone=api_cache:50m      # 增加到 50MB
    max_size=500m                # 增加到 500MB
    inactive=120m;               # 2小时不活跃清除
```

### 4. 监控缓存命中率

```bash
# 定期检查缓存统计
curl https://jobseek.chat/api/cache/stats | jq '.data.hit_rate'

# 目标命中率：> 80%
```

---

## 故障排查

### 1. Redis 连接失败

**症状：** 日志显示 "Redis 连接失败，使用内存缓存"

**解决方案：**
```bash
# 检查 Redis 是否运行
sudo systemctl status redis

# 启动 Redis
sudo systemctl start redis

# 检查连接
redis-cli ping
# 应该返回: PONG

# 检查端口
sudo netstat -tlnp | grep 6379
```

### 2. Nginx 缓存不工作

**症状：** `X-Cache-Status` 始终显示 MISS

**解决方案：**
```bash
# 检查缓存目录权限
ls -la /var/cache/nginx/api

# 检查 Nginx 配置
sudo nginx -t

# 查看 Nginx 错误日志
sudo tail -f /var/log/nginx/error.log

# 确认缓存路径配置存在
grep -r "proxy_cache_path" /etc/nginx/
```

### 3. 缓存不更新

**症状：** 数据更新后，前端仍显示旧数据

**解决方案：**
```bash
# 1. 清除应用缓存
curl -X POST https://jobseek.chat/api/cache/clear?pattern=*

# 2. 清除 Nginx 缓存
sudo rm -rf /var/cache/nginx/api/*

# 3. 强制刷新数据
curl https://jobseek.chat/api/refresh

# 4. 重启服务
sudo systemctl reload nginx
```

### 4. 内存占用过高

**症状：** Redis 或内存缓存占用过多内存

**解决方案：**
```bash
# 查看 Redis 内存使用
redis-cli info memory

# 清理过期键
redis-cli --scan --pattern "*" | xargs redis-cli del

# 调整最大内存
redis-cli config set maxmemory 256mb

# 设置淘汰策略
redis-cli config set maxmemory-policy allkeys-lru
```

---

## 缓存性能指标

### 期望性能指标

| 指标 | 目标值 | 说明 |
|-----|-------|------|
| 缓存命中率 | > 80% | 越高越好 |
| API 响应时间 | < 100ms | 缓存命中时 |
| Redis 内存使用 | < 256MB | 根据实际调整 |
| Nginx 缓存大小 | < 100MB | 根据流量调整 |

### 监控命令

```bash
# 实时监控 Redis
redis-cli --stat

# 查看 Nginx 缓存大小
du -sh /var/cache/nginx/api

# 查看后端缓存统计
curl https://jobseek.chat/api/cache/stats

# 查看健康状态
curl https://jobseek.chat/api/health
```

---

## 快速参考

### 常用命令

```bash
# 安装依赖
pip install -r requirements.txt

# 启动 Redis
sudo systemctl start redis

# 启动后端
cd back && python fastapi_app.py

# 重载 Nginx
sudo systemctl reload nginx

# 清除所有缓存
curl -X POST http://localhost:5002/api/cache/clear?pattern=*
sudo rm -rf /var/cache/nginx/api/*

# 查看缓存统计
curl http://localhost:5002/api/cache/stats
```

### 配置文件位置

| 文件 | 路径 |
|-----|------|
| 后端配置 | `back/config.py` |
| 环境变量 | `back/.env` |
| 缓存管理器 | `back/cache_manager.py` |
| Nginx 配置 | `/etc/nginx/sites-available/jobseek.chat` |
| Redis 配置 | `/etc/redis/redis.conf` |

---

## 总结

JobSeek.chat 的缓存系统提供了：

✅ **多层缓存** - 浏览器、Nginx、应用层三重保护  
✅ **自动降级** - Redis 不可用时自动切换到内存缓存  
✅ **灵活配置** - 通过环境变量轻松调整  
✅ **智能失效** - 数据更新时自动清除相关缓存  
✅ **性能监控** - 实时查看缓存命中率和统计信息  

遇到问题请参考 [故障排查](#故障排查) 章节，或查看应用日志获取更多信息。

---

**最后更新**: 2025-10-27  
**版本**: 1.0.0

