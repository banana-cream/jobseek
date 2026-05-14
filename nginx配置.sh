#!/bin/bash
# 修复 Nginx 配置冲突

echo "========================================="
echo "  修复 Nginx 配置冲突"
echo "========================================="
echo ""

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

BT_NGINX_DIR="/www/server/panel/vhost/nginx"

# 1. 检查所有配置文件
echo -e "${GREEN}1. 检查所有站点配置...${NC}"
echo ""
echo "当前所有 Nginx 配置文件："
ls -la $BT_NGINX_DIR/*.conf | grep -v "^d"
echo ""

# 2. 查找 www.jobseek.chat 的配置
echo -e "${GREEN}2. 查找 www.jobseek.chat 域名冲突...${NC}"
echo ""
grep -r "www.jobseek.chat" $BT_NGINX_DIR/*.conf
echo ""

# 3. 检查是否有独立的 www.jobseek.chat 站点
if [ -f "$BT_NGINX_DIR/www.jobseek.chat.conf" ]; then
    echo -e "${YELLOW}⚠️  发现独立的 www.jobseek.chat.conf 配置文件${NC}"
    echo ""
    echo "是否要备份并删除 www.jobseek.chat.conf？(y/N)"
    read -p "输入选择 [y/N]: " remove_www
    
    if [[ "$remove_www" =~ ^[Yy]$ ]]; then
        cp "$BT_NGINX_DIR/www.jobseek.chat.conf" "$BT_NGINX_DIR/www.jobseek.chat.conf.backup.$(date +%Y%m%d_%H%M%S)"
        rm -f "$BT_NGINX_DIR/www.jobseek.chat.conf"
        echo -e "${GREEN}✅ 已删除 www.jobseek.chat.conf${NC}"
    fi
fi
echo ""

# 4. 创建需要的缓存目录（如果需要）
echo -e "${GREEN}3. 检查缓存目录...${NC}"
if [ ! -d "/www/wwwroot/www.jobseek.chat" ]; then
    echo -e "${YELLOW}创建 www.jobseek.chat 目录...${NC}"
    mkdir -p /www/wwwroot/www.jobseek.chat/proxy_cache_dir
    chown -R www:www /www/wwwroot/www.jobseek.chat
    echo -e "${GREEN}✅ 目录已创建${NC}"
else
    if [ ! -d "/www/wwwroot/www.jobseek.chat/proxy_cache_dir" ]; then
        mkdir -p /www/wwwroot/www.jobseek.chat/proxy_cache_dir
        chown -R www:www /www/wwwroot/www.jobseek.chat/proxy_cache_dir
        echo -e "${GREEN}✅ 缓存目录已创建${NC}"
    else
        echo -e "${GREEN}✅ 缓存目录已存在${NC}"
    fi
fi
echo ""

# 5. 修改 jobseek.chat.conf，只使用主域名
echo -e "${GREEN}4. 修改配置文件，移除 www 子域名...${NC}"

cat > "$BT_NGINX_DIR/jobseek.chat.conf" << 'EOF'
# Jobseek.chat 宝塔面板配置
# 只监听 jobseek.chat，不包含 www

server {
    listen 80;
    server_name jobseek.chat;
    
    # 网站根目录
    root /www/wwwroot/jobseek.chat;
    index index.html;
    
    # 访问日志
    access_log /www/wwwlogs/jobseek.chat.log;
    error_log /www/wwwlogs/jobseek.chat.error.log;
    
    # 字符集
    charset utf-8;
    
    # ==================== 静态文件处理 ====================
    location / {
        try_files $uri $uri/ /index.html;
        
        # 安全头
        add_header X-Frame-Options "SAMEORIGIN" always;
        add_header X-Content-Type-Options "nosniff" always;
        add_header X-XSS-Protection "1; mode=block" always;
    }
    
    # ==================== API 反向代理（关键配置）====================
    # 将 /api 请求转发到后端服务器，隐藏后端地址
    location /api/ {
        proxy_pass http://47.116.206.214:5002/api/;
        
        # 代理头设置
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # 超时设置
        proxy_connect_timeout 60s;
        proxy_send_timeout 60s;
        proxy_read_timeout 60s;
        
        # CORS 设置
        add_header Access-Control-Allow-Origin * always;
        add_header Access-Control-Allow-Methods 'GET, POST, PUT, DELETE, OPTIONS' always;
        add_header Access-Control-Allow-Headers 'Content-Type, Authorization, X-Requested-With' always;
        add_header Access-Control-Max-Age 3600 always;
        
        # 处理 OPTIONS 预检请求
        if ($request_method = 'OPTIONS') {
            add_header Access-Control-Allow-Origin * always;
            add_header Access-Control-Allow-Methods 'GET, POST, PUT, DELETE, OPTIONS' always;
            add_header Access-Control-Allow-Headers 'Content-Type, Authorization, X-Requested-With' always;
            add_header Access-Control-Max-Age 3600 always;
            add_header Content-Length 0;
            add_header Content-Type text/plain;
            return 204;
        }
    }
    
    # ==================== 静态资源缓存 ====================
    location ~* \.(css|js)$ {
        expires 7d;
        add_header Cache-Control "public, immutable";
    }
    
    location ~* \.(jpg|jpeg|png|gif|ico|svg|webp)$ {
        expires 30d;
        add_header Cache-Control "public, immutable";
    }
    
    location ~* \.(woff|woff2|ttf|eot|otf)$ {
        expires 30d;
        add_header Cache-Control "public, immutable";
        add_header Access-Control-Allow-Origin *;
    }
    
    # ==================== 禁止访问隐藏文件 ====================
    location ~ /\. {
        deny all;
        access_log off;
        log_not_found off;
    }
    
    # ==================== 禁止访问特定文件 ====================
    location ~ /(\.user\.ini|\.htaccess|\.git|\.svn|\.project|LICENSE|README\.md) {
        return 404;
    }
    
    # ==================== Gzip 压缩 ====================
    gzip on;
    gzip_vary on;
    gzip_comp_level 6;
    gzip_min_length 1024;
    gzip_types text/plain text/css text/xml text/javascript application/json application/javascript application/xml+rss image/svg+xml;
    
    # 文件上传大小限制
    client_max_body_size 10M;
}

# www 重定向到主域名
server {
    listen 80;
    server_name www.jobseek.chat;
    return 301 http://jobseek.chat$request_uri;
}
EOF

echo -e "${GREEN}✅ 配置文件已更新（www 子域名将重定向到主域名）${NC}"
echo ""

# 6. 测试配置
echo -e "${GREEN}5. 测试 Nginx 配置...${NC}"
/www/server/nginx/sbin/nginx -t

if [ $? -eq 0 ]; then
    echo -e "${GREEN}✅ Nginx 配置测试通过！${NC}"
    echo ""
    
    echo -e "${GREEN}正在重启 Nginx...${NC}"
    /etc/init.d/nginx restart
    
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✅ Nginx 重启成功！${NC}"
        echo ""
        echo "========================================="
        echo -e "${GREEN}🎉 配置修复完成！${NC}"
        echo "========================================="
        echo ""
        echo "📝 网站信息："
        echo "   主域名: http://jobseek.chat"
        echo "   www域名: http://www.jobseek.chat (自动重定向到主域名)"
        echo "   根目录: /www/wwwroot/jobseek.chat"
        echo ""
        echo "🔍 验证步骤："
        echo "   1. 访问 http://jobseek.chat"
        echo "   2. 访问 http://www.jobseek.chat（应该自动跳转）"
        echo "   3. 按 F12 查看 Network 标签"
        echo "   4. 确认 API 请求是 /api/* 格式"
        echo ""
        echo "📊 查看日志："
        echo "   tail -f /www/wwwlogs/jobseek.chat.log"
        echo "   tail -f /www/wwwlogs/jobseek.chat.error.log"
        echo ""
        echo "========================================="
    else
        echo -e "${RED}❌ Nginx 重启失败${NC}"
    fi
else
    echo -e "${RED}❌ Nginx 配置测试仍然失败${NC}"
    echo ""
    echo "请查看详细错误信息："
    echo "   /www/server/nginx/sbin/nginx -t"
    echo ""
    echo "或查看所有配置文件："
    echo "   ls -la /www/server/panel/vhost/nginx/"
fi

