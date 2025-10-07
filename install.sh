#!/bin/bash
# 网络检测应用安装脚本
# Network Detection App Installation Script

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 日志函数
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 检查是否为root用户
check_root() {
    if [[ $EUID -ne 0 ]]; then
        log_error "此脚本需要root权限运行"
        log_info "请使用: sudo $0"
        exit 1
    fi
}

# 检查系统架构
check_architecture() {
    ARCH=$(uname -m)
    log_info "检测到系统架构: $ARCH"
    
    case $ARCH in
        x86_64|amd64)
            DOCKER_ARCH="amd64"
            ;;
        aarch64|arm64)
            DOCKER_ARCH="arm64"
            ;;
        armv7l)
            DOCKER_ARCH="arm/v7"
            ;;
        *)
            log_warning "未知架构: $ARCH，将尝试使用默认配置"
            DOCKER_ARCH="$ARCH"
            ;;
    esac
}

# 检查Docker是否安装
check_docker() {
    if ! command -v docker &> /dev/null; then
        log_error "Docker 未安装"
        log_info "请先安装Docker: https://docs.docker.com/engine/install/"
        exit 1
    fi
    
    if ! command -v docker-compose &> /dev/null; then
        log_error "Docker Compose 未安装"
        log_info "请先安装Docker Compose: https://docs.docker.com/compose/install/"
        exit 1
    fi
    
    log_success "Docker 和 Docker Compose 已安装"
}

# 创建部署目录
create_deployment_dir() {
    DEPLOY_DIR="/opt/network-detection-app"
    
    log_info "创建部署目录: $DEPLOY_DIR"
    mkdir -p "$DEPLOY_DIR"
    mkdir -p "$DEPLOY_DIR/logs"
    
    # 复制应用文件
    log_info "复制应用文件..."
    cp -r . "$DEPLOY_DIR/"
    
    # 设置权限
    chown -R 1001:1001 "$DEPLOY_DIR/logs"
    chmod 755 "$DEPLOY_DIR"
    
    log_success "部署目录创建完成"
}

# 配置环境变量
configure_environment() {
    log_info "配置环境变量..."
    
    if [[ ! -f "$DEPLOY_DIR/.env" ]]; then
        cp "$DEPLOY_DIR/.env.example" "$DEPLOY_DIR/.env"
        
        # 生成随机密钥
        SECRET_KEY=$(openssl rand -hex 32)
        sed -i "s/your-secret-key-here-change-in-production/$SECRET_KEY/" "$DEPLOY_DIR/.env"
        
        log_success "环境变量配置完成"
    else
        log_info "环境变量文件已存在，跳过配置"
    fi
}

# 安装systemd服务
install_systemd_service() {
    log_info "安装systemd服务..."
    
    # 更新服务文件中的路径
    sed "s|WorkingDirectory=.*|WorkingDirectory=$DEPLOY_DIR|" \
        "$DEPLOY_DIR/network-detection-app.service" > /etc/systemd/system/network-detection-app.service
    
    # 重载systemd配置
    systemctl daemon-reload
    
    # 启用服务
    systemctl enable network-detection-app.service
    
    log_success "systemd服务安装完成"
}

# 构建和启动应用
build_and_start() {
    log_info "构建Docker镜像..."
    cd "$DEPLOY_DIR"
    
    # 构建镜像
    docker-compose build --no-cache
    
    log_info "启动应用..."
    docker-compose up -d
    
    # 等待应用启动
    log_info "等待应用启动..."
    sleep 10
    
    # 检查应用状态
    if docker-compose ps | grep -q "Up"; then
        log_success "应用启动成功"
        
        # 显示访问信息
        LOCAL_IP=$(hostname -I | awk '{print $1}')
        PORT=$(grep HOST_PORT "$DEPLOY_DIR/.env" | cut -d'=' -f2)
        
        echo ""
        log_success "网络检测应用已成功部署！"
        echo -e "${GREEN}访问地址: http://$LOCAL_IP:${PORT:-8080}${NC}"
        echo ""
    else
        log_error "应用启动失败"
        log_info "查看日志: docker-compose logs"
        exit 1
    fi
}

# 显示服务管理命令
show_management_commands() {
    echo ""
    log_info "服务管理命令:"
    echo "  启动服务: sudo systemctl start network-detection-app"
    echo "  停止服务: sudo systemctl stop network-detection-app"
    echo "  重启服务: sudo systemctl restart network-detection-app"
    echo "  查看状态: sudo systemctl status network-detection-app"
    echo "  查看日志: sudo journalctl -u network-detection-app -f"
    echo ""
    echo "  Docker管理:"
    echo "  查看容器: docker-compose ps"
    echo "  查看日志: docker-compose logs -f"
    echo "  重启应用: docker-compose restart"
    echo ""
}

# 主函数
main() {
    log_info "开始安装网络检测应用..."
    
    check_root
    check_architecture
    check_docker
    create_deployment_dir
    configure_environment
    install_systemd_service
    build_and_start
    show_management_commands
    
    log_success "安装完成！"
}

# 运行主函数
main "$@"