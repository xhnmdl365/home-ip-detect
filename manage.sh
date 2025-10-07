#!/bin/bash
# 网络检测应用管理脚本
# Network Detection App Management Script

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 配置
SERVICE_NAME="network-detection-app"
DEPLOY_DIR="/opt/network-detection-app"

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

# 检查服务状态
check_service_status() {
    if systemctl is-active --quiet "$SERVICE_NAME"; then
        echo -e "${GREEN}运行中${NC}"
        return 0
    else
        echo -e "${RED}已停止${NC}"
        return 1
    fi
}

# 检查Docker容器状态
check_container_status() {
    cd "$DEPLOY_DIR" 2>/dev/null || {
        log_error "部署目录不存在: $DEPLOY_DIR"
        return 1
    }
    
    if docker-compose ps | grep -q "Up"; then
        echo -e "${GREEN}运行中${NC}"
        return 0
    else
        echo -e "${RED}已停止${NC}"
        return 1
    fi
}

# 显示状态
show_status() {
    echo "=== 网络检测应用状态 ==="
    echo ""
    
    echo -n "Systemd服务状态: "
    check_service_status
    
    echo -n "Docker容器状态: "
    check_container_status
    
    echo ""
    
    # 显示访问信息
    if check_service_status >/dev/null 2>&1; then
        LOCAL_IP=$(hostname -I | awk '{print $1}' 2>/dev/null || echo "localhost")
        PORT=$(grep HOST_PORT "$DEPLOY_DIR/.env" 2>/dev/null | cut -d'=' -f2 || echo "8080")
        echo -e "访问地址: ${GREEN}http://$LOCAL_IP:$PORT${NC}"
    fi
    
    echo ""
}

# 启动服务
start_service() {
    log_info "启动网络检测应用..."
    
    if systemctl start "$SERVICE_NAME"; then
        log_success "服务启动成功"
        sleep 3
        show_status
    else
        log_error "服务启动失败"
        return 1
    fi
}

# 停止服务
stop_service() {
    log_info "停止网络检测应用..."
    
    if systemctl stop "$SERVICE_NAME"; then
        log_success "服务停止成功"
    else
        log_error "服务停止失败"
        return 1
    fi
}

# 重启服务
restart_service() {
    log_info "重启网络检测应用..."
    
    if systemctl restart "$SERVICE_NAME"; then
        log_success "服务重启成功"
        sleep 3
        show_status
    else
        log_error "服务重启失败"
        return 1
    fi
}

# 查看日志
show_logs() {
    echo "=== 服务日志 (按 Ctrl+C 退出) ==="
    journalctl -u "$SERVICE_NAME" -f
}

# 查看Docker日志
show_docker_logs() {
    cd "$DEPLOY_DIR" || {
        log_error "部署目录不存在: $DEPLOY_DIR"
        return 1
    }
    
    echo "=== Docker容器日志 (按 Ctrl+C 退出) ==="
    docker-compose logs -f
}

# 更新应用
update_app() {
    log_info "更新网络检测应用..."
    
    cd "$DEPLOY_DIR" || {
        log_error "部署目录不存在: $DEPLOY_DIR"
        return 1
    }
    
    # 停止服务
    log_info "停止当前服务..."
    systemctl stop "$SERVICE_NAME" || true
    
    # 重新构建镜像
    log_info "重新构建Docker镜像..."
    docker-compose build --no-cache
    
    # 启动服务
    log_info "启动更新后的服务..."
    systemctl start "$SERVICE_NAME"
    
    log_success "应用更新完成"
    sleep 3
    show_status
}

# 卸载应用
uninstall_app() {
    log_warning "这将完全卸载网络检测应用"
    read -p "确认卸载? (y/N): " -n 1 -r
    echo
    
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        log_info "取消卸载"
        return 0
    fi
    
    log_info "卸载网络检测应用..."
    
    # 停止并禁用服务
    systemctl stop "$SERVICE_NAME" || true
    systemctl disable "$SERVICE_NAME" || true
    
    # 删除systemd服务文件
    rm -f "/etc/systemd/system/$SERVICE_NAME.service"
    systemctl daemon-reload
    
    # 停止并删除Docker容器
    if [[ -d "$DEPLOY_DIR" ]]; then
        cd "$DEPLOY_DIR"
        docker-compose down --rmi all --volumes || true
    fi
    
    # 删除部署目录
    read -p "删除部署目录 $DEPLOY_DIR? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        rm -rf "$DEPLOY_DIR"
        log_success "部署目录已删除"
    fi
    
    log_success "应用卸载完成"
}

# 显示帮助信息
show_help() {
    echo "网络检测应用管理脚本"
    echo ""
    echo "用法: $0 [命令]"
    echo ""
    echo "命令:"
    echo "  status      显示应用状态"
    echo "  start       启动应用"
    echo "  stop        停止应用"
    echo "  restart     重启应用"
    echo "  logs        查看systemd日志"
    echo "  docker-logs 查看Docker容器日志"
    echo "  update      更新应用"
    echo "  uninstall   卸载应用"
    echo "  help        显示此帮助信息"
    echo ""
}

# 主函数
main() {
    case "${1:-status}" in
        status)
            show_status
            ;;
        start)
            start_service
            ;;
        stop)
            stop_service
            ;;
        restart)
            restart_service
            ;;
        logs)
            show_logs
            ;;
        docker-logs)
            show_docker_logs
            ;;
        update)
            update_app
            ;;
        uninstall)
            uninstall_app
            ;;
        help|--help|-h)
            show_help
            ;;
        *)
            log_error "未知命令: $1"
            echo ""
            show_help
            exit 1
            ;;
    esac
}

# 运行主函数
main "$@"