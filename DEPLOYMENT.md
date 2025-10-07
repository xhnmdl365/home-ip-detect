# 网络检测应用部署指南
# Network Detection App Deployment Guide

## 概述

本文档介绍如何在Armbian或其他Linux系统上部署网络检测应用。

## 系统要求

### 硬件要求
- ARM64或x86_64架构
- 最小内存: 512MB
- 最小存储: 2GB可用空间

### 软件要求
- Linux操作系统 (推荐Armbian、Ubuntu、Debian)
- Docker Engine 20.10+
- Docker Compose 2.0+
- systemd (用于自动启动)

## 快速部署

### 1. 自动安装 (推荐)

```bash
# 下载并运行安装脚本
sudo ./install.sh
```

安装脚本将自动完成以下操作:
- 检查系统环境和依赖
- 创建部署目录 `/opt/network-detection-app`
- 配置环境变量
- 构建Docker镜像
- 安装systemd服务
- 启动应用

### 2. 手动安装

#### 步骤1: 安装Docker

```bash
# Ubuntu/Debian
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh

# 添加用户到docker组
sudo usermod -aG docker $USER
```

#### 步骤2: 部署应用

```bash
# 创建部署目录
sudo mkdir -p /opt/network-detection-app
sudo cp -r . /opt/network-detection-app/
cd /opt/network-detection-app

# 配置环境变量
sudo cp .env.example .env
sudo nano .env  # 编辑配置

# 构建和启动
sudo docker-compose up -d --build
```

#### 步骤3: 配置自动启动

```bash
# 安装systemd服务
sudo cp network-detection-app.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable network-detection-app.service
sudo systemctl start network-detection-app.service
```

## 配置说明

### 环境变量配置

编辑 `.env` 文件配置应用参数:

```bash
# 端口配置
HOST_PORT=8080

# 调试模式
DEBUG=false

# 检测超时时间(秒)
DETECTION_TIMEOUT=30

# 安全密钥 (生产环境必须修改)
SECRET_KEY=your-secret-key-here
```

### 网络配置

应用使用 `host` 网络模式以便准确检测本地网络信息。如果需要使用桥接网络，请修改 `docker-compose.yml`:

```yaml
# 注释掉 network_mode: host
# network_mode: host

# 取消注释端口映射
ports:
  - "${HOST_PORT:-8080}:8080"
```

## 服务管理

### 使用管理脚本 (推荐)

```bash
# 查看状态
sudo ./manage.sh status

# 启动服务
sudo ./manage.sh start

# 停止服务
sudo ./manage.sh stop

# 重启服务
sudo ./manage.sh restart

# 查看日志
sudo ./manage.sh logs

# 更新应用
sudo ./manage.sh update
```

### 使用systemctl命令

```bash
# 查看状态
sudo systemctl status network-detection-app

# 启动服务
sudo systemctl start network-detection-app

# 停止服务
sudo systemctl stop network-detection-app

# 重启服务
sudo systemctl restart network-detection-app

# 查看日志
sudo journalctl -u network-detection-app -f
```

### 使用Docker Compose

```bash
cd /opt/network-detection-app

# 查看容器状态
sudo docker-compose ps

# 查看日志
sudo docker-compose logs -f

# 重启容器
sudo docker-compose restart

# 停止容器
sudo docker-compose down

# 重新构建并启动
sudo docker-compose up -d --build
```

## 访问应用

应用启动后，可通过以下地址访问:

```
http://[设备IP地址]:8080
```

例如:
- `http://192.168.1.100:8080`
- `http://localhost:8080` (本地访问)

## 故障排除

### 常见问题

#### 1. 端口被占用

```bash
# 检查端口占用
sudo netstat -tlnp | grep 8080

# 修改端口配置
sudo nano /opt/network-detection-app/.env
# 修改 HOST_PORT=8081

# 重启服务
sudo systemctl restart network-detection-app
```

#### 2. Docker权限问题

```bash
# 添加用户到docker组
sudo usermod -aG docker $USER

# 重新登录或执行
newgrp docker
```

#### 3. 容器无法启动

```bash
# 查看详细日志
sudo docker-compose logs

# 检查配置
sudo docker-compose config

# 重新构建
sudo docker-compose build --no-cache
```

#### 4. 网络检测失败

```bash
# 检查网络连接
ping 8.8.8.8

# 检查DNS解析
nslookup google.com

# 检查容器网络
sudo docker network ls
```

### 日志查看

#### systemd日志
```bash
# 查看服务日志
sudo journalctl -u network-detection-app

# 实时查看日志
sudo journalctl -u network-detection-app -f

# 查看最近的错误
sudo journalctl -u network-detection-app --since "1 hour ago" -p err
```

#### Docker日志
```bash
cd /opt/network-detection-app

# 查看容器日志
sudo docker-compose logs

# 实时查看日志
sudo docker-compose logs -f

# 查看特定服务日志
sudo docker-compose logs network-detection-app
```

## 安全建议

### 1. 修改默认配置

```bash
# 生成新的密钥
openssl rand -hex 32

# 更新.env文件
sudo nano /opt/network-detection-app/.env
```

### 2. 防火墙配置

```bash
# 仅允许内网访问
sudo ufw allow from 192.168.0.0/16 to any port 8080
sudo ufw allow from 10.0.0.0/8 to any port 8080
sudo ufw allow from 172.16.0.0/12 to any port 8080
```

### 3. 定期更新

```bash
# 更新系统
sudo apt update && sudo apt upgrade

# 更新应用
sudo ./manage.sh update
```

## 卸载

### 完全卸载

```bash
# 使用管理脚本
sudo ./manage.sh uninstall

# 或手动卸载
sudo systemctl stop network-detection-app
sudo systemctl disable network-detection-app
sudo rm /etc/systemd/system/network-detection-app.service
sudo systemctl daemon-reload
sudo rm -rf /opt/network-detection-app
```

## 支持

如遇到问题，请检查:

1. 系统日志: `sudo journalctl -u network-detection-app`
2. Docker日志: `sudo docker-compose logs`
3. 网络连接: `ping 8.8.8.8`
4. 端口占用: `sudo netstat -tlnp | grep 8080`

## 更新历史

- v1.0: 初始版本，支持基础网络检测功能
- 支持ARM64和x86_64架构
- 容器化部署
- systemd自动启动