/**
 * Jobseek.chat 本地开发服务器
 * 用于本地开发时提供代理服务
 * 
 * 使用方法：
 * 1. npm install
 * 2. npm run dev
 * 3. 访问 http://localhost:3000
 */

const express = require('express');
const { createProxyMiddleware } = require('http-proxy-middleware');
const path = require('path');

const app = express();
const PORT = process.env.PORT || 3000;

// 后端API地址（本地开发时代理到线上服务器）
const API_TARGET = 'http://47.116.206.214:5002';

console.log('='.repeat(60));
console.log('🚀 Jobseek.chat 本地开发服务器');
console.log('='.repeat(60));
console.log('');

// 静态文件服务 - 提供前端页面
app.use(express.static(path.join(__dirname), {
    extensions: ['html']
}));

// API 代理中间件 - 转发到后端服务器
app.use('/api', createProxyMiddleware({
    target: API_TARGET,
    changeOrigin: true,
    pathRewrite: {
        '^/api': '/api'
    },
    onProxyReq: (proxyReq, req, res) => {
        console.log(`[代理] ${req.method} ${req.path} -> ${API_TARGET}${req.path}`);
    },
    onProxyRes: (proxyRes, req, res) => {
        const status = proxyRes.statusCode;
        const statusColor = status >= 200 && status < 300 ? '\x1b[32m' : '\x1b[31m';
        console.log(`[响应] ${statusColor}${status}\x1b[0m ${req.path}`);
    },
    onError: (err, req, res) => {
        console.error('\x1b[31m[错误]\x1b[0m', err.message);
        res.status(500).json({
            code: 1,
            message: '代理服务器错误',
            error: err.message
        });
    }
}));

// 所有其他路由返回 index.html (支持前端路由)
app.get('*', (req, res) => {
    res.sendFile(path.join(__dirname, 'index.html'));
});

// 启动服务器
const server = app.listen(PORT, () => {
    console.log('');
    console.log('✅ 服务器启动成功！');
    console.log('');
    console.log('📡 本地访问地址:');
    console.log(`   http://localhost:${PORT}`);
    console.log(`   http://127.0.0.1:${PORT}`);
    console.log('');
    console.log('🔗 代理配置:');
    console.log(`   /api/* -> ${API_TARGET}/api/*`);
    console.log('');
    console.log('💡 提示:');
    console.log('   - 修改文件后刷新浏览器即可看到变化');
    console.log('   - 按 Ctrl+C 停止服务器');
    console.log('');
    console.log('='.repeat(60));
    console.log('');
});

// 优雅关闭
process.on('SIGTERM', () => {
    console.log('\n正在关闭服务器...');
    server.close(() => {
        console.log('服务器已关闭');
        process.exit(0);
    });
});

process.on('SIGINT', () => {
    console.log('\n正在关闭服务器...');
    server.close(() => {
        console.log('服务器已关闭');
        process.exit(0);
    });
});

