# 🪟 Windows 服务器缓存系统配置指南

> JobSeek.chat 在 Windows 服务器上的缓存配置方法

---

## 📋 目录

1. [环境要求](#环境要求)
2. [方式一：使用 WSL（推荐）](#方式一使用-wsl推荐)
3. [方式二：原生 Windows 配置](#方式二原生-windows-配置)
4. [验证和测试](#验证和测试)

---

## 环境要求

- Windows Server 2016/2019/2022 或 Windows 10/11
- Python 3.8+
- 管理员权限

---

## 方式一：使用 WSL（推荐）

WSL (Windows Subsystem for Linux) 可以在Windows上运行Linux环境，这是最简单的方式。

### 1. 安装 WSL

打开 **PowerShell（管理员）**：

```powershell
# 安装 WSL
wsl --install

# 或指定 Ubuntu
wsl --install -d Ubuntu-22.04

# 重启电脑
```

### 2. 进入 WSL 环境

```powershell
# 启动 WSL
wsl

# 现在你在 Linux 环境中了
```

### 3. 运行安装脚本

```bash
# 在 WSL 中
cd /mnt/c/Users/你的用户名/Documents/jobseek.chat

# 运行安装脚本
sudo bash setup-cache.sh
```

### 4. 配置完成

WSL 中的服务会自动运行，按照脚本提示完成配置即可。

---

## 方式二：原生 Windows 配置

如果不使用 WSL，可以直接在 Windows 上配置。

### 步骤 1: 安装 Redis（Windows版）

#### 方法 A: 使用 Memurai（推荐）

Memurai 是 Redis 的 Windows 原生版本。

```powershell
# 1. 下载 Memurai
# 访问: https://www.memurai.com/get-memurai

# 2. 安装后，服务会自动启动

# 3. 验证安装
memurai-cli ping
# 应返回: PONG
```

#### 方法 B: 使用 WSL 中的 Redis

```powershell
# 1. 安装 WSL
wsl --install

# 2. 在 WSL 中安装 Redis
wsl sudo apt update
wsl sudo apt install redis-server

# 3. 启动 Redis
wsl sudo service redis-server start

# 4. Redis 会在 localhost:6379 运行
```

#### 方法 C: 使用 Docker

```powershell
# 1. 安装 Docker Desktop for Windows
# https://www.docker.com/products/docker-desktop

# 2. 运行 Redis 容器
docker run -d -p 6379:6379 --name redis redis:latest

# 3. 验证
docker exec -it redis redis-cli ping
```

### 步骤 2: 配置环境变量

在项目的 `back` 目录下创建 `.env` 文件：

```powershell
cd back
notepad .env
```

添加以下内容：

```ini
# Redis 缓存配置
REDIS_ENABLED=true
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_DB=0
REDIS_PASSWORD=

# 缓存过期时间（秒）
CACHE_JOBS_EXPIRE=300
CACHE_USER_EXPIRE=1800
CACHE_FAVORITES_EXPIRE=60

# 内存缓存配置
MEMORY_CACHE_MAX_SIZE=1000
```

### 步骤 3: 安装 Python 依赖

```powershell
# 在项目根目录
cd C:\path\to\jobseek.chat

# 创建虚拟环境（推荐）
python -m venv venv
.\venv\Scripts\Activate.ps1

# 安装依赖
pip install -r requirements.txt
```

### 步骤 4: 配置 Web 服务器

#### 选项 A: 使用 IIS + URL Rewrite（生产环境）

**1. 安装 IIS 和 ARR**

```powershell
# 启用 IIS
Enable-WindowsOptionalFeature -Online -FeatureName IIS-WebServerRole
Enable-WindowsOptionalFeature -Online -FeatureName IIS-WebServer

# 下载并安装以下组件：
# - URL Rewrite: https://www.iis.net/downloads/microsoft/url-rewrite
# - Application Request Routing (ARR): https://www.iis.net/downloads/microsoft/application-request-routing
```

**2. 创建 web.config**

在项目根目录创建 `web.config`：

```xml
<?xml version="1.0" encoding="UTF-8"?>
<configuration>
    <system.webServer>
        <!-- 静态文件处理 -->
        <staticContent>
            <clientCache cacheControlMode="UseMaxAge" cacheControlMaxAge="7.00:00:00" />
        </staticContent>
        
        <!-- URL 重写和反向代理 -->
        <rewrite>
            <rules>
                <!-- API 反向代理 -->
                <rule name="API Proxy" stopProcessing="true">
                    <match url="^api/(.*)" />
                    <action type="Rewrite" url="http://localhost:5002/api/{R:1}" />
                    <serverVariables>
                        <set name="HTTP_X_ORIGINAL_HOST" value="{HTTP_HOST}" />
                    </serverVariables>
                </rule>
                
                <!-- SPA 路由 -->
                <rule name="SPA Routes" stopProcessing="true">
                    <match url=".*" />
                    <conditions logicalGrouping="MatchAll">
                        <add input="{REQUEST_FILENAME}" matchType="IsFile" negate="true" />
                        <add input="{REQUEST_FILENAME}" matchType="IsDirectory" negate="true" />
                    </conditions>
                    <action type="Rewrite" url="/index.html" />
                </rule>
            </rules>
            
            <!-- 出站规则 - 缓存控制 -->
            <outboundRules>
                <rule name="Add Cache-Control for Static Files">
                    <match serverVariable="RESPONSE_Cache_Control" pattern=".*" />
                    <conditions>
                        <add input="{REQUEST_URI}" pattern="\.(css|js|jpg|jpeg|png|gif|ico|svg|webp|woff|woff2|ttf|eot|otf)$" />
                    </conditions>
                    <action type="Rewrite" value="public, max-age=2592000" />
                </rule>
            </outboundRules>
        </rewrite>
        
        <!-- 压缩 -->
        <httpCompression>
            <dynamicTypes>
                <add mimeType="application/json" enabled="true" />
                <add mimeType="application/javascript" enabled="true" />
            </dynamicTypes>
            <staticTypes>
                <add mimeType="text/css" enabled="true" />
                <add mimeType="application/javascript" enabled="true" />
            </staticTypes>
        </httpCompression>
        
        <!-- 安全头 -->
        <httpProtocol>
            <customHeaders>
                <add name="X-Frame-Options" value="SAMEORIGIN" />
                <add name="X-Content-Type-Options" value="nosniff" />
                <add name="X-XSS-Protection" value="1; mode=block" />
            </customHeaders>
        </httpProtocol>
    </system.webServer>
</configuration>
```

**3. 配置 ARR 缓存**

打开 IIS 管理器 → 选择站点 → Application Request Routing Cache → 启用缓存。

#### 选项 B: 使用 Nginx for Windows

```powershell
# 1. 下载 Nginx for Windows
# https://nginx.org/en/download.html

# 2. 解压到 C:\nginx

# 3. 编辑配置
notepad C:\nginx\conf\nginx.conf
```

使用我们提供的 `nginx-production.conf` 内容，但需要修改路径：

```nginx
# Windows 路径示例
root C:/inetpub/wwwroot/jobseek.chat;

# 日志路径
access_log C:/nginx/logs/jobseek_access.log;
error_log C:/nginx/logs/jobseek_error.log;

# 缓存路径
proxy_cache_path C:/nginx/cache/api levels=1:2 keys_zone=api_cache:10m max_size=100m inactive=60m use_temp_path=off;
```

**启动 Nginx：**

```powershell
# 启动
cd C:\nginx
start nginx

# 停止
nginx -s stop

# 重新加载配置
nginx -s reload

# 测试配置
nginx -t
```

### 步骤 5: 启动后端服务

#### 开发环境

```powershell
cd back
python fastapi_app.py
```

#### 生产环境（使用 Windows Service）

**方法 1: 使用 NSSM（推荐）**

```powershell
# 1. 下载 NSSM
# https://nssm.cc/download

# 2. 安装服务
nssm install JobSeekAPI "C:\path\to\venv\Scripts\python.exe" "C:\path\to\jobseek.chat\back\fastapi_app.py"

# 3. 配置服务
nssm set JobSeekAPI AppDirectory "C:\path\to\jobseek.chat\back"
nssm set JobSeekAPI DisplayName "JobSeek API Service"
nssm set JobSeekAPI Description "JobSeek Chat Backend API"
nssm set JobSeekAPI Start SERVICE_AUTO_START

# 4. 启动服务
nssm start JobSeekAPI

# 5. 查看状态
nssm status JobSeekAPI
```

**方法 2: 使用 Task Scheduler**

```powershell
# 创建计划任务
$action = New-ScheduledTaskAction -Execute "C:\path\to\venv\Scripts\python.exe" -Argument "C:\path\to\jobseek.chat\back\fastapi_app.py" -WorkingDirectory "C:\path\to\jobseek.chat\back"
$trigger = New-ScheduledTaskTrigger -AtStartup
$principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -RunLevel Highest
Register-ScheduledTask -TaskName "JobSeekAPI" -Action $action -Trigger $trigger -Principal $principal
```

---

## 验证和测试

### 1. 测试 Redis 连接

```powershell
# 如果使用 Memurai
memurai-cli ping

# 如果使用 WSL Redis
wsl redis-cli ping

# 如果使用 Docker
docker exec -it redis redis-cli ping
```

### 2. 测试后端API

```powershell
# 查看健康状态
curl http://localhost:5002/api/health

# 查看缓存统计
curl http://localhost:5002/api/cache/stats
```

### 3. 测试缓存

```powershell
# 第一次请求（MISS）
curl -I http://localhost/api/jobs

# 第二次请求（HIT）
curl -I http://localhost/api/jobs
```

---

## 快速命令参考

### Redis 管理

```powershell
# Memurai
memurai-cli ping
memurai-cli info
memurai-cli flushall

# WSL Redis
wsl redis-cli ping
wsl sudo service redis-server restart

# Docker Redis
docker exec -it redis redis-cli ping
docker restart redis
```

### 后端服务管理

```powershell
# NSSM
nssm start JobSeekAPI
nssm stop JobSeekAPI
nssm restart JobSeekAPI
nssm status JobSeekAPI

# 查看日志
Get-Content C:\path\to\jobseek.chat\back\app.log -Tail 50 -Wait
```

### IIS 管理

```powershell
# 重启 IIS
iisreset

# 启动/停止站点
Start-WebSite -Name "JobSeek"
Stop-WebSite -Name "JobSeek"

# 查看站点状态
Get-WebSite -Name "JobSeek"
```

### Nginx 管理

```powershell
# 测试配置
C:\nginx\nginx.exe -t

# 重新加载
C:\nginx\nginx.exe -s reload

# 停止
C:\nginx\nginx.exe -s stop

# 启动
cd C:\nginx
start nginx
```

---

## 性能优化建议

### 1. Windows 防火墙配置

```powershell
# 允许 Redis 端口（如果需要）
New-NetFirewallRule -DisplayName "Redis" -Direction Inbound -Protocol TCP -LocalPort 6379 -Action Allow

# 允许 FastAPI 端口
New-NetFirewallRule -DisplayName "JobSeek API" -Direction Inbound -Protocol TCP -LocalPort 5002 -Action Allow
```

### 2. 启用 HTTP/2（IIS）

```powershell
# 启用 HTTP/2
Set-ItemProperty -Path 'HKLM:\System\CurrentControlSet\Services\HTTP\Parameters' -Name EnableHttp2Tls -Value 1
Set-ItemProperty -Path 'HKLM:\System\CurrentControlSet\Services\HTTP\Parameters' -Name EnableHttp2Cleartext -Value 1

# 重启 HTTP 服务
Restart-Service HTTP
```

### 3. 配置缓存目录

```powershell
# 创建缓存目录
New-Item -ItemType Directory -Path "C:\nginx\cache\api" -Force

# 设置权限
icacls "C:\nginx\cache" /grant "IIS_IUSRS:(OI)(CI)F" /T
```

---

## 故障排查

### Redis 无法启动

```powershell
# 检查端口占用
netstat -ano | findstr :6379

# 查看服务状态
Get-Service | Where-Object {$_.Name -like "*redis*"}

# 重启服务
Restart-Service Redis  # 或 Memurai
```

### 后端服务无法访问

```powershell
# 检查进程
Get-Process python

# 查看端口占用
netstat -ano | findstr :5002

# 检查日志
Get-Content back\app.log -Tail 50
```

### IIS 配置问题

```powershell
# 查看应用程序池状态
Get-WebAppPoolState -Name "JobSeek"

# 重启应用程序池
Restart-WebAppPool -Name "JobSeek"

# 查看详细错误
# 在 web.config 中启用：
# <system.web>
#   <customErrors mode="Off"/>
# </system.web>
```

---

## 推荐方案

### 开发环境
- 使用 **WSL** + 原生 Linux 工具
- 在 WSL 中运行 `setup-cache.sh`

### 生产环境
- Redis: **Memurai** 或 **Docker**
- Web服务器: **IIS + ARR** 或 **Nginx for Windows**
- 后端服务: **NSSM** 管理为 Windows 服务

---

## 一键启动脚本（PowerShell）

创建 `start-all.ps1`：

```powershell
# JobSeek.chat 一键启动脚本

Write-Host "启动 JobSeek.chat 服务..." -ForegroundColor Green

# 启动 Redis (Memurai)
Write-Host "启动 Redis..." -ForegroundColor Yellow
Start-Service Memurai

# 启动后端 API
Write-Host "启动后端 API..." -ForegroundColor Yellow
nssm start JobSeekAPI

# 启动 Web 服务器
Write-Host "启动 Web 服务器..." -ForegroundColor Yellow
# IIS
iisreset /start
# 或 Nginx
# cd C:\nginx
# start nginx

Write-Host "所有服务已启动！" -ForegroundColor Green
Write-Host "访问: http://localhost" -ForegroundColor Cyan
Write-Host "API: http://localhost:5002" -ForegroundColor Cyan
```

运行：
```powershell
.\start-all.ps1
```

---

**配置完成！🎉**

详细的缓存使用说明请参考：`CACHE_GUIDE.md`

