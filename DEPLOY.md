# 🚀 Jobseek.chat 生产环境部署指南

## ✅ 已完成的安全改进

所有前端代码已修改，不再暴露后端服务器地址：

- ✅ **index.html** - 主页
- ✅ **my-account.html** - 我的进度页
- ✅ **login.html** - 登录页
- ✅ **registration.html** - 注册页

所有 API 请求现在都使用相对路径 `/api/*`，通过 Nginx 反向代理转发到后端服务器。

---

## 📋 部署步骤

### 1️⃣ 准备服务器环境

```bash
# 更新系统
sudo apt update && sudo apt upgrade -y

# 安装 Nginx
sudo apt install nginx -y

# 启动 Nginx
sudo systemctl start nginx
sudo systemctl enable nginx

# 检查 Nginx 状态
sudo systemctl status nginx
```

### 2️⃣ 上传项目文件

将项目文件上传到服务器（例如使用 SCP 或 FTP）：

```bash
# 示例：使用 scp 上传
scp -r /path/to/jobseek.chat user@your-server:/var/www/

# 或使用 rsync（推荐）
rsync -avz --exclude 'node_modules' \
    /path/to/jobseek.chat \
    user@your-server:/var/www/
```

### 3️⃣ 配置 Nginx

```bash
# 复制配置文件
sudo cp /var/www/jobseek.chat/nginx.conf /etc/nginx/sites-available/jobseek

# ⚠️ 编辑配置文件，修改以下内容：
sudo nano /etc/nginx/sites-available/jobseek
```

**必须修改的配置项：**

1. **server_name**: 改为你的域名
   ```nginx
   server_name yourdomain.com www.yourdomain.com;
   ```

2. **root**: 改为实际项目路径
   ```nginx
   root /var/www/jobseek.chat;
   ```

3. **proxy_pass**: 确认后端地址正确
   ```nginx
   proxy_pass http://47.116.206.214:5002/api/;
   ```

保存后，启用配置：

```bash
# 创建软链接
sudo ln -s /etc/nginx/sites-available/jobseek /etc/nginx/sites-enabled/

# 删除默认配置（可选）
sudo rm /etc/nginx/sites-enabled/default

# 测试配置
sudo nginx -t

# 重新加载 Nginx
sudo systemctl reload nginx
```

### 4️⃣ 配置防火墙

```bash
# 允许 HTTP 和 HTTPS
sudo ufw allow 'Nginx Full'

# 或手动配置
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp

# 启用防火墙
sudo ufw enable

# 查看状态
sudo ufw status
```

### 5️⃣ 配置 HTTPS（强烈推荐）

使用 Let's Encrypt 免费 SSL 证书：

```bash
# 安装 Certbot
sudo apt install certbot python3-certbot-nginx -y

# 自动配置 SSL
sudo certbot --nginx -d yourdomain.com -d www.yourdomain.com

# 测试自动续期
sudo certbot renew --dry-run
```

Certbot 会自动修改 Nginx 配置并设置 HTTP 到 HTTPS 的重定向。

### 6️⃣ 设置文件权限

```bash
# 设置正确的所有者和权限
sudo chown -R www-data:www-data /var/www/jobseek.chat
sudo find /var/www/jobseek.chat -type d -exec chmod 755 {} \;
sudo find /var/www/jobseek.chat -type f -exec chmod 644 {} \;
```

### 7️⃣ 验证部署

1. **检查 Nginx 状态**
   ```bash
   sudo systemctl status nginx
   ```

2. **测试前端访问**
   ```bash
   curl http://yourdomain.com
   ```

3. **测试 API 代理**
   ```bash
   curl http://yourdomain.com/api/jobs
   ```

4. **在浏览器中测试**
   - 打开 `http://yourdomain.com` 或 `https://yourdomain.com`
   - 按 F12 打开开发者工具
   - 查看 Network 标签，确认 API 请求地址是 `/api/*` 而不是原始服务器地址

---

## 🔒 安全加固（重要）

### 1. 后端服务器安全

```bash
# 确保后端服务器防火墙只允许来自 Nginx 服务器的连接
# 不要将后端 5002 端口暴露到公网

# 如果后端和前端在同一台服务器：
sudo ufw deny 5002/tcp  # 禁止外部访问
# 只允许本地访问（Nginx 通过 127.0.0.1 访问后端）
```

### 2. Nginx 安全头

配置文件已包含基本安全头，确保启用：
- X-Frame-Options
- X-Content-Type-Options
- X-XSS-Protection

### 3. 限流保护

在 Nginx 配置中添加限流：

```nginx
# 在 http 块中添加
limit_req_zone $binary_remote_addr zone=api_limit:10m rate=10r/s;

# 在 location /api/ 中添加
limit_req zone=api_limit burst=20 nodelay;
```

### 4. 日志监控

```bash
# 查看访问日志
sudo tail -f /var/log/nginx/jobseek_access.log

# 查看错误日志
sudo tail -f /var/log/nginx/jobseek_error.log

# 分析异常访问
sudo grep "error" /var/log/nginx/jobseek_error.log
```

---

## 🛠️ 常见问题排查

### 问题 1: API 请求 404

**原因**：Nginx 配置错误或后端服务未运行

**解决**：
```bash
# 检查 Nginx 配置
sudo nginx -t

# 检查后端服务
curl http://47.116.206.214:5002/api/jobs

# 查看 Nginx 错误日志
sudo tail -20 /var/log/nginx/jobseek_error.log
```

### 问题 2: CORS 错误

**原因**：CORS 头配置不正确

**解决**：确保 Nginx 配置中的 `/api/` location 包含：
```nginx
add_header Access-Control-Allow-Origin * always;
add_header Access-Control-Allow-Methods 'GET, POST, PUT, DELETE, OPTIONS' always;
add_header Access-Control-Allow-Headers 'Content-Type, Authorization' always;
```

### 问题 3: 静态文件无法加载

**原因**：文件权限或路径配置错误

**解决**：
```bash
# 检查文件权限
ls -la /var/www/jobseek.chat

# 修复权限
sudo chown -R www-data:www-data /var/www/jobseek.chat
sudo chmod -R 755 /var/www/jobseek.chat
```

### 问题 4: 502 Bad Gateway

**原因**：后端服务不可达

**解决**：
```bash
# 检查后端服务
curl http://47.116.206.214:5002/api/jobs

# 检查防火墙
sudo ufw status

# 查看 Nginx 错误日志
sudo tail -50 /var/log/nginx/jobseek_error.log
```

---

## 📊 性能优化

### 1. 启用浏览器缓存

已在配置文件中设置，确认生效：
```bash
curl -I http://yourdomain.com/assets/css/style.css | grep "Cache-Control"
```

### 2. 启用 Gzip 压缩

验证 Gzip 是否启用：
```bash
curl -H "Accept-Encoding: gzip" -I http://yourdomain.com | grep "Content-Encoding"
```

### 3. 使用 CDN（可选）

考虑使用 CDN 加速静态资源：
- Cloudflare（免费）
- 阿里云 CDN
- 腾讯云 CDN

---

## 🔄 更新部署

```bash
# 1. 备份当前版本
sudo cp -r /var/www/jobseek.chat /var/www/jobseek.chat.backup

# 2. 上传新文件
rsync -avz /path/to/new/files user@server:/var/www/jobseek.chat/

# 3. 重新加载 Nginx（如果配置有变化）
sudo nginx -t && sudo systemctl reload nginx

# 4. 清除浏览器缓存或版本化资源文件
# 例如：style.css?v=2.0
```

---

## 📞 技术支持

### 检查清单

- [ ] Nginx 已安装并运行
- [ ] 项目文件已上传到正确路径
- [ ] Nginx 配置文件中的域名、路径、后端地址已正确设置
- [ ] 配置文件语法测试通过（`nginx -t`）
- [ ] 防火墙允许 80 和 443 端口
- [ ] 文件权限设置正确
- [ ] HTTPS 证书已配置（推荐）
- [ ] 前端页面可以正常访问
- [ ] API 请求可以正常转发
- [ ] 开发者工具中看不到后端服务器地址

### 有用的命令

```bash
# 重启 Nginx
sudo systemctl restart nginx

# 查看 Nginx 状态
sudo systemctl status nginx

# 测试配置
sudo nginx -t

# 查看实时日志
sudo tail -f /var/log/nginx/jobseek_access.log

# 查看端口占用
sudo netstat -tlnp | grep :80
```

---

**🎉 部署完成！现在你的后端服务器地址已完全隐藏，只通过 Nginx 反向代理访问。**

