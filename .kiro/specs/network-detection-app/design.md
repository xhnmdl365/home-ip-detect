# 设计文档

## 概述

网络检测应用是一个轻量级的Web应用，使用Python Flask框架构建，提供RESTful API和简洁的前端界面。应用将部署在Docker容器中，在ARM架构的Armbian系统上运行，为非技术用户提供一键式网络检测功能。

## 架构

### 整体架构
```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   前端界面      │────│   Flask Web App   │────│   网络检测模块   │
│  (HTML/CSS/JS)  │    │   (Python)        │    │   (Python)      │
└─────────────────┘    └──────────────────┘    └─────────────────┘
                                │                       │
                                │                       │
                    ┌──────────────────┐               │
                    │  Telegram Bot    │───────────────┘
                    │   (Python)       │
                    └──────────────────┘
                                │
                    ┌──────────────────┐
                    │  Docker 容器     │
                    │  (ARM64 Linux)   │
                    └──────────────────┘
                                │
                    ┌──────────────────┐
                    │  Telegram API    │
                    │   (外部服务)     │
                    └──────────────────┘
```

### 技术栈
- **后端**: Python 3.9+ with Flask
- **前端**: HTML5, CSS3, JavaScript (Vanilla)
- **容器**: Docker with multi-stage build
- **网络检测**: Python标准库 + requests + subprocess
- **Telegram Bot**: python-telegram-bot库
- **部署**: Docker Compose (可选)

## 组件和接口

### 1. Web服务器组件 (Flask App)
```python
# 主要路由
GET  /                 # 主页面
GET  /api/detect       # 开始网络检测
GET  /api/status       # 获取检测状态
POST /api/detect       # 触发新的检测
```

### 2. 网络检测模块 (NetworkDetector)
```python
class NetworkDetector:
    def detect_connectivity(self) -> dict
    def get_public_ip(self) -> str
    def get_ipv6_info(self) -> dict
    def get_local_network_info(self) -> dict
    def test_latency(self, targets: list) -> dict
    def get_dns_info(self) -> dict
```

### 3. 前端界面组件
- **检测按钮**: 大型、醒目的开始检测按钮
- **状态显示**: 实时显示检测进度
- **结果展示**: 分类显示各项检测结果
- **响应式设计**: 适配手机和桌面浏览器

### 4. Telegram Bot组件 (TelegramBot)
```python
class TelegramBot:
    def start_bot(self) -> None
    def handle_status_command(self, update, context) -> None
    def handle_help_command(self, update, context) -> None
    def is_authorized_user(self, user_id: int) -> bool
    def format_network_status(self, detection_result: dict) -> str
    def send_error_message(self, chat_id: int, error: str) -> None
```

## 数据模型

### 检测结果数据结构
```json
{
  "timestamp": "2025-01-08T10:30:00Z",
  "connectivity": {
    "internet": true,
    "dns": true,
    "status": "正常"
  },
  "network_info": {
    "local_ip": "192.168.1.100",
    "gateway": "192.168.1.1",
    "dns_servers": ["192.168.1.1", "8.8.8.8"],
    "interface": "eth0"
  },
  "public_network": {
    "ipv4": "123.456.789.012",
    "ipv6": "2001:db8::1",
    "ipv6_supported": true,
    "behind_nat": false
  },
  "performance": {
    "latency_baidu": 25,
    "latency_google": 150,
    "latency_gateway": 2
  }
}
```

### Telegram消息格式
```
🌐 网络状态报告

📍 访问地址: http://192.168.1.100:8080
🔗 网络状态: ✅ 正常
🌍 公网IP: 123.456.789.012
📡 IPv6: ✅ 支持 (2001:db8::1)
⚡ 网络延迟: 25ms

🏠 本地网络:
- 内网IP: 192.168.1.100
- 网关: 192.168.1.1
- DNS: 192.168.1.1, 8.8.8.8

检测时间: 2025-01-08 10:30:00
```

## 错误处理

### 网络检测错误
- **无网络连接**: 显示"网络未连接"状态
- **DNS解析失败**: 显示"DNS配置问题"
- **超时错误**: 显示"网络响应慢"
- **权限错误**: 记录日志，显示通用错误信息

### Web服务错误
- **500错误**: 返回友好的错误页面
- **404错误**: 重定向到主页
- **API错误**: 返回JSON格式的错误信息

### 容器运行错误
- **端口冲突**: 使用环境变量配置端口
- **权限问题**: 容器以非root用户运行
- **资源限制**: 设置合理的内存和CPU限制

### Telegram Bot错误
- **Bot Token无效**: 记录错误，禁用Telegram功能
- **网络连接失败**: 重试机制，记录失败日志
- **未授权访问**: 发送拒绝消息，记录安全日志
- **API限制**: 实现请求频率控制

## 测试策略

### 单元测试
- **网络检测模块测试**: 模拟各种网络状况
- **API端点测试**: 测试所有REST API
- **数据处理测试**: 验证数据格式和处理逻辑
- **Telegram Bot测试**: 模拟Bot命令和响应

### 集成测试
- **端到端测试**: 完整的检测流程测试
- **容器测试**: 验证Docker容器正常运行
- **跨平台测试**: 在ARM和x86架构上测试
- **Telegram集成测试**: 验证Bot与检测模块的集成

### 用户验收测试
- **界面易用性测试**: 非技术用户操作测试
- **移动端兼容性测试**: 手机浏览器访问测试
- **网络环境测试**: 不同网络条件下的功能测试

## 部署配置

### Docker配置
```dockerfile
FROM python:3.9-slim-bullseye
# 多阶段构建，优化镜像大小
# 支持ARM64架构
# 非root用户运行
```

### 环境变量
- `PORT`: Web服务端口 (默认: 8080)
- `DEBUG`: 调试模式 (默认: false)
- `DETECTION_TIMEOUT`: 检测超时时间 (默认: 30秒)
- `TELEGRAM_BOT_TOKEN`: Telegram Bot的API Token
- `TELEGRAM_CHAT_ID`: 授权的Telegram Chat ID
- `TELEGRAM_ENABLED`: 是否启用Telegram Bot (默认: true)

### 自动启动配置
- **systemd服务**: 系统启动时自动启动容器
- **Docker restart policy**: 容器异常退出时自动重启
- **健康检查**: 定期检查服务状态

## 安全考虑

### 网络安全
- **仅监听内网**: 不暴露到公网
- **无敏感数据存储**: 检测结果不持久化
- **输入验证**: 防止注入攻击

### 容器安全
- **最小权限原则**: 容器仅获取必要权限
- **只读文件系统**: 应用目录设为只读
- **资源限制**: 防止资源耗尽攻击

## 性能优化

### 检测性能
- **并发检测**: 多个检测项并行执行
- **超时控制**: 避免长时间等待
- **缓存机制**: 短时间内复用检测结果

### Web性能
- **静态资源优化**: CSS/JS文件压缩
- **异步加载**: 检测结果异步更新
- **轻量级框架**: 使用Flask而非重型框架