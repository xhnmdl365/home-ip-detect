# 多阶段构建的Dockerfile - 网络检测应用
# Multi-stage build Dockerfile for Network Detection App

# 第一阶段：构建阶段
FROM python:3.9-slim-bullseye AS builder

# 设置工作目录
WORKDIR /app

# 安装构建依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libc6-dev \
    && rm -rf /var/lib/apt/lists/*

# 复制依赖文件
COPY requirements.txt .

# 创建虚拟环境并安装Python依赖
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# 第二阶段：运行阶段
FROM python:3.9-slim-bullseye AS runtime

# 设置标签信息
LABEL maintainer="Network Detection App" \
      version="1.0" \
      description="网络检测应用 - 容器化部署版本" \
      architecture="multi-arch"

# 安装运行时依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    # 网络工具
    iputils-ping \
    net-tools \
    iproute2 \
    dnsutils \
    # 清理缓存
    && rm -rf /var/lib/apt/lists/* \
    && apt-get clean

# 创建非root用户
RUN groupadd -r appuser && useradd -r -g appuser -u 1001 appuser

# 设置工作目录
WORKDIR /app

# 从构建阶段复制虚拟环境
COPY --from=builder /opt/venv /opt/venv

# 复制应用代码
COPY --chown=appuser:appuser . .

# 设置Python路径
ENV PATH="/opt/venv/bin:$PATH"
ENV PYTHONPATH="/app"
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

# 配置应用环境变量
ENV PORT=8080
ENV DEBUG=false
ENV DETECTION_TIMEOUT=30
ENV FLASK_APP=app.py
ENV FLASK_ENV=production

# 创建必要的目录并设置权限
RUN mkdir -p /app/logs && \
    chown -R appuser:appuser /app && \
    chmod -R 755 /app && \
    # 设置应用目录为只读（除了logs目录）
    chmod -R 555 /app/app /app/static /app/templates && \
    chmod 755 /app/logs

# 切换到非root用户
USER appuser

# 健康检查
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import requests; requests.get('http://localhost:${PORT}/', timeout=5)" || exit 1

# 暴露端口
EXPOSE ${PORT}

# 启动命令 - 使用gunicorn作为WSGI服务器
CMD ["sh", "-c", "gunicorn --bind 0.0.0.0:${PORT} --workers 2 --threads 4 --timeout 60 --keep-alive 2 --max-requests 1000 --max-requests-jitter 100 --preload --access-logfile - --error-logfile - app:create_app()"]