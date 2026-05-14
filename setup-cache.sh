#!/bin/bash

# JobSeek.chat 缓存系统快速安装脚本
# 使用方法: sudo bash setup-cache.sh

set -e

echo "======================================"
echo "  JobSeek.chat 缓存系统安装脚本"
echo "======================================"
echo ""

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# 检查是否为 root 用户
if [ "$EUID" -ne 0 ]; then 
    echo -e "${RED}错误: 请使用 sudo 运行此脚本${NC}"
    exit 1
fi

# 检测操作系统
if [ -f /etc/os-release ]; then
    . /etc/os-release
    OS=$ID
else
    echo -e "${RED}无法检测操作系统${NC}"
    exit 1
fi

echo -e "${GREEN}✓ 检测到操作系统: $OS${NC}"
echo ""

# 询问是否安装 Redis
read -p "是否安装 Redis 缓存? (推荐，输入 y/n): " install_redis

if [[ $install_redis == "y" || $install_redis == "Y" ]]; then
    echo -e "${YELLOW}开始安装 Redis...${NC}"
    
    if [[ $OS == "ubuntu" || $OS == "debian" ]]; then
        apt update
        apt install -y redis-server
        
        # 配置 Redis
        echo "配置 Redis..."
        sed -i 's/^bind 127.0.0.1/bind 127.0.0.1/' /etc/redis/redis.conf
        sed -i 's/^# maxmemory <bytes>/maxmemory 256mb/' /etc/redis/redis.conf
        sed -i 's/^# maxmemory-policy noeviction/maxmemory-policy allkeys-lru/' /etc/redis/redis.conf
        
        # 启动 Redis
        systemctl enable redis-server
        systemctl start redis-server
        
        echo -e "${GREEN}✓ Redis 安装并启动成功${NC}"
        
    elif [[ $OS == "centos" || $OS == "rhel" ]]; then
        yum install -y redis
        
        # 配置 Redis
        echo "配置 Redis..."
        sed -i 's/^bind 127.0.0.1/bind 127.0.0.1/' /etc/redis.conf
        sed -i 's/^# maxmemory <bytes>/maxmemory 256mb/' /etc/redis.conf
        sed -i 's/^# maxmemory-policy noeviction/maxmemory-policy allkeys-lru/' /etc/redis.conf
        
        # 启动 Redis
        systemctl enable redis
        systemctl start redis
        
        echo -e "${GREEN}✓ Redis 安装并启动成功${NC}"
    else
        echo -e "${YELLOW}⚠ 未识别的操作系统，请手动安装 Redis${NC}"
    fi
    
    # 测试 Redis 连接
    if redis-cli ping > /dev/null 2>&1; then
        echo -e "${GREEN}✓ Redis 连接测试成功${NC}"
    else
        echo -e "${RED}✗ Redis 连接失败${NC}"
    fi
else
    echo -e "${YELLOW}⚠ 跳过 Redis 安装，将使用内存缓存${NC}"
fi

echo ""

# 配置 Nginx 缓存
read -p "是否配置 Nginx 缓存? (输入 y/n): " config_nginx

if [[ $config_nginx == "y" || $config_nginx == "Y" ]]; then
    echo -e "${YELLOW}开始配置 Nginx 缓存...${NC}"
    
    # 创建缓存目录
    mkdir -p /var/cache/nginx/api
    
    # 设置权限
    if [[ $OS == "ubuntu" || $OS == "debian" ]]; then
        chown -R www-data:www-data /var/cache/nginx
        echo -e "${GREEN}✓ 缓存目录权限已设置 (www-data)${NC}"
    elif [[ $OS == "centos" || $OS == "rhel" ]]; then
        chown -R nginx:nginx /var/cache/nginx
        echo -e "${GREEN}✓ 缓存目录权限已设置 (nginx)${NC}"
    fi
    
    # 检查 nginx.conf 中是否已配置缓存路径
    if ! grep -q "proxy_cache_path.*api_cache" /etc/nginx/nginx.conf; then
        echo -e "${YELLOW}添加缓存路径配置到 nginx.conf...${NC}"
        
        # 备份原配置
        cp /etc/nginx/nginx.conf /etc/nginx/nginx.conf.backup.$(date +%Y%m%d_%H%M%S)
        
        # 在 http 块中添加缓存配置
        sed -i '/http {/a \    # API 缓存配置\n    proxy_cache_path /var/cache/nginx/api levels=1:2 keys_zone=api_cache:10m max_size=100m inactive=60m use_temp_path=off;\n' /etc/nginx/nginx.conf
        
        echo -e "${GREEN}✓ Nginx 缓存路径配置已添加${NC}"
    else
        echo -e "${GREEN}✓ Nginx 缓存路径已配置${NC}"
    fi
    
    # 测试 Nginx 配置
    if nginx -t > /dev/null 2>&1; then
        echo -e "${GREEN}✓ Nginx 配置测试通过${NC}"
        
        # 重新加载 Nginx
        systemctl reload nginx
        echo -e "${GREEN}✓ Nginx 已重新加载${NC}"
    else
        echo -e "${RED}✗ Nginx 配置测试失败，请检查配置${NC}"
        nginx -t
    fi
else
    echo -e "${YELLOW}⚠ 跳过 Nginx 配置${NC}"
fi

echo ""

# 安装 Python 依赖
read -p "是否安装 Python 依赖? (输入 y/n): " install_python

if [[ $install_python == "y" || $install_python == "Y" ]]; then
    echo -e "${YELLOW}安装 Python 依赖...${NC}"
    
    # 检查是否在项目目录
    if [ -f "requirements.txt" ]; then
        pip3 install -r requirements.txt
        echo -e "${GREEN}✓ Python 依赖安装成功${NC}"
    else
        echo -e "${RED}✗ 未找到 requirements.txt 文件${NC}"
        echo -e "${YELLOW}请在项目根目录运行此脚本${NC}"
    fi
else
    echo -e "${YELLOW}⚠ 跳过 Python 依赖安装${NC}"
fi

echo ""
echo "======================================"
echo -e "${GREEN}  缓存系统安装完成！${NC}"
echo "======================================"
echo ""
echo "下一步操作："
echo ""
echo "1. 配置环境变量:"
echo "   cd back"
echo "   cp .env.example .env"
echo "   nano .env  # 编辑配置"
echo ""
echo "2. 如果安装了 Redis，在 .env 中设置:"
echo "   REDIS_ENABLED=true"
echo ""
echo "3. 启动后端服务:"
echo "   cd back"
echo "   python3 fastapi_app.py"
echo ""
echo "4. 查看缓存统计:"
echo "   curl http://localhost:5002/api/cache/stats"
echo ""
echo "5. 清除缓存:"
echo "   curl -X POST http://localhost:5002/api/cache/clear?pattern=*"
echo "   sudo rm -rf /var/cache/nginx/api/*"
echo ""
echo "详细文档请查看: CACHE_GUIDE.md"
echo ""

