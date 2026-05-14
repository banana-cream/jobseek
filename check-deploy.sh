#!/bin/bash

# Jobseek.chat 部署检查脚本
# 用于验证前端代码中是否还有暴露的服务器地址

echo "========================================="
echo "  Jobseek.chat 安全检查"
echo "========================================="
echo ""

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# 检查 HTML 文件中是否还有硬编码的服务器地址
echo "🔍 检查 HTML 文件中的硬编码服务器地址..."
echo ""

found_issues=0

# 检查所有 HTML 文件
html_files=("index.html" "my-account.html" "login.html" "registration.html")

for file in "${html_files[@]}"; do
    if [ -f "$file" ]; then
        if grep -q "47\.116\.206\.214" "$file"; then
            echo -e "${RED}❌ $file - 发现硬编码的服务器地址${NC}"
            found_issues=$((found_issues + 1))
        else
            echo -e "${GREEN}✅ $file - 安全${NC}"
        fi
    else
        echo -e "${YELLOW}⚠️  $file - 文件不存在${NC}"
    fi
done

echo ""
echo "========================================="

if [ $found_issues -eq 0 ]; then
    echo -e "${GREEN}🎉 检查通过！所有前端文件都是安全的。${NC}"
    echo ""
    echo "前端代码中不包含任何硬编码的服务器地址。"
    echo "请确保已正确配置 Nginx 反向代理。"
else
    echo -e "${RED}⚠️  发现 $found_issues 个文件包含硬编码的服务器地址！${NC}"
    echo ""
    echo "请检查并修改这些文件。"
fi

echo ""
echo "========================================="
echo ""

# 检查 Nginx 配置文件
if [ -f "nginx.conf" ]; then
    echo "📋 Nginx 配置文件检查："
    echo ""
    
    # 检查是否修改了域名
    if grep -q "your-domain.com" "nginx.conf"; then
        echo -e "${YELLOW}⚠️  请记得修改 nginx.conf 中的域名配置${NC}"
    else
        echo -e "${GREEN}✅ 域名配置已修改${NC}"
    fi
    
    # 检查是否配置了项目路径
    if grep -q "/path/to/jobseek.chat" "nginx.conf"; then
        echo -e "${YELLOW}⚠️  请记得修改 nginx.conf 中的项目路径${NC}"
    else
        echo -e "${GREEN}✅ 项目路径已配置${NC}"
    fi
    
    echo ""
else
    echo -e "${RED}❌ nginx.conf 文件不存在${NC}"
    echo ""
fi

echo "========================================="
echo ""
echo "📚 部署文档："
echo "   - README.md: 项目概述"
echo "   - DEPLOY.md: 详细部署指南"
echo "   - nginx.conf: Nginx 配置文件"
echo ""
echo "🚀 下一步："
echo "   1. 上传项目文件到服务器"
echo "   2. 配置 Nginx（参考 DEPLOY.md）"
echo "   3. 配置 HTTPS 证书（推荐）"
echo "   4. 验证部署（浏览器 F12 查看 Network）"
echo ""
echo "========================================="

