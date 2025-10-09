#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
网络检测应用 - Flask Web应用入口文件
Network Detection App - Flask Web Application Entry Point
"""

import os
import logging
import threading
import time
import uuid
import traceback
from datetime import datetime
from dataclasses import asdict
from flask import Flask, render_template, jsonify, request, g
from werkzeug.exceptions import HTTPException
from dotenv import load_dotenv
from app.network_detector import NetworkDetector
from app.telegram_bot import TelegramBot
from app.feishu_ws_bot import FeishuWSBot

# 加载环境变量
load_dotenv()


def configure_logging(app):
    """配置结构化日志记录"""
    # 创建日志格式器
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # 配置应用日志级别
    if app.debug:
        log_level = logging.DEBUG
    else:
        log_level = logging.INFO
    
    # 配置根日志记录器
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler()
        ]
    )
    
    # 配置Flask应用日志
    app.logger.setLevel(log_level)
    
    # 添加请求日志中间件
    @app.before_request
    def log_request_info():
        """记录请求信息"""
        g.start_time = time.time()
        app.logger.info(f'请求开始: {request.method} {request.path} - IP: {request.remote_addr}')
    
    @app.after_request
    def log_response_info(response):
        """记录响应信息"""
        duration = time.time() - g.get('start_time', time.time())
        app.logger.info(f'请求完成: {request.method} {request.path} - 状态: {response.status_code} - 耗时: {duration:.3f}s')
        return response


def create_standardized_error_response(error_type, message, details=None, status_code=500):
    """创建标准化的错误响应格式"""
    error_response = {
        'success': False,
        'error': error_type,
        'message': message,
        'timestamp': datetime.now().isoformat()
    }
    
    if details:
        error_response['details'] = details
    
    return jsonify(error_response), status_code


def create_app():
    """创建Flask应用实例"""
    # 获取项目根目录的绝对路径
    project_root = os.path.dirname(os.path.abspath(__file__))
    template_dir = os.path.join(project_root, 'templates')
    static_dir = os.path.join(project_root, 'static')
    
    app = Flask(__name__, 
                template_folder=template_dir,
                static_folder=static_dir)
    
    # 基础配置
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')
    app.config['DEBUG'] = os.environ.get('DEBUG', 'false').lower() == 'true'
    
    # 配置结构化日志
    configure_logging(app)
    
    # 初始化网络检测器
    detector = NetworkDetector()
    app.detector = detector
    
    # 初始化Telegram Bot
    telegram_bot = TelegramBot(network_detector=detector)
    app.telegram_bot = telegram_bot
    
    # 初始化并尝试启动 Feishu WS Bot（官方长连接示例），传入 network_detector
    feishu_ws_bot = FeishuWSBot(network_detector=detector)
    app.feishu_ws_bot = feishu_ws_bot
    
    # 仅在实际运行进程中启动机器人，避免 Flask Debug 热重载父/子进程各启动一次
    should_start_bots = (not app.config['DEBUG']) or (os.environ.get('WERKZEUG_RUN_MAIN') == 'true')
    if should_start_bots:
        # 启动Telegram Bot（如果配置正确）
        try:
            if telegram_bot.start_bot():
                app.logger.info("Telegram Bot启动成功")
            else:
                app.logger.info("Telegram Bot未启动（可能已禁用或配置不完整）")
        except Exception as e:
            app.logger.error(f"启动Telegram Bot时出错: {e}")

        # 启动 Feishu WS Bot（如果启用且配置完善）
        try:
            if feishu_ws_bot.start():
                app.logger.info("Feishu WS Bot 启动成功")
            else:
                app.logger.info("Feishu WS Bot 未启动（可能已禁用或配置不完整）")
        except Exception as e:
            app.logger.error(f"启动Feishu WS Bot时出错: {e}")
    else:
        app.logger.info("检测到 Flask 调试重载父进程，跳过启动机器人，等待子进程接管...")
    
    # 存储检测任务状态的字典
    app.detection_tasks = {}
    
    # 增强的错误处理中间件
    @app.errorhandler(400)
    def bad_request_error(error):
        """处理400错误 - 请求参数错误"""
        app.logger.warning(f'请求参数错误: {request.path} - {error}')
        if request.path.startswith('/api/'):
            return create_standardized_error_response(
                '请求参数错误', 
                '请求参数不正确或缺失必要参数', 
                {'path': request.path, 'method': request.method},
                400
            )
        return render_template('error.html', error_message='请求参数不正确'), 400
    
    @app.errorhandler(404)
    def not_found_error(error):
        """处理404错误 - 资源不存在"""
        app.logger.warning(f'资源不存在: {request.path} - IP: {request.remote_addr}')
        if request.path.startswith('/api/'):
            return create_standardized_error_response(
                '资源不存在', 
                'API接口不存在', 
                {'path': request.path, 'method': request.method},
                404
            )
        # 对于非API请求，重定向到主页
        return render_template('index.html'), 404
    
    @app.errorhandler(405)
    def method_not_allowed_error(error):
        """处理405错误 - 方法不允许"""
        app.logger.warning(f'方法不允许: {request.method} {request.path} - IP: {request.remote_addr}')
        if request.path.startswith('/api/'):
            return create_standardized_error_response(
                '方法不允许', 
                f'此接口不支持 {request.method} 方法', 
                {'path': request.path, 'method': request.method, 'allowed_methods': error.valid_methods},
                405
            )
        return render_template('error.html', error_message='请求方法不被允许'), 405
    
    @app.errorhandler(500)
    def internal_error(error):
        """处理500错误 - 服务器内部错误"""
        error_id = str(uuid.uuid4())[:8]
        app.logger.error(f'服务器内部错误 [{error_id}]: {error}', exc_info=True)
        
        if request.path.startswith('/api/'):
            return create_standardized_error_response(
                '服务器内部错误', 
                '服务器遇到了内部错误，请稍后再试', 
                {'error_id': error_id},
                500
            )
        return render_template('error.html', 
                             error_message=f'服务器遇到了问题，请稍后再试 (错误ID: {error_id})'), 500
    
    @app.errorhandler(HTTPException)
    def handle_http_exception(error):
        """处理HTTP异常"""
        app.logger.warning(f'HTTP异常: {error.code} {error.name} - {request.path} - IP: {request.remote_addr}')
        
        if request.path.startswith('/api/'):
            return create_standardized_error_response(
                error.name,
                error.description or f'HTTP {error.code} 错误',
                {'path': request.path, 'method': request.method},
                error.code
            )
        
        return render_template('error.html', 
                             error_message=f'{error.name}: {error.description}'), error.code
    
    @app.errorhandler(Exception)
    def handle_exception(error):
        """全局异常处理器 - 捕获所有未处理的异常"""
        error_id = str(uuid.uuid4())[:8]
        error_traceback = traceback.format_exc()
        
        app.logger.error(f'未处理的异常 [{error_id}]: {type(error).__name__}: {error}')
        app.logger.error(f'异常堆栈 [{error_id}]:\n{error_traceback}')
        
        if request.path.startswith('/api/'):
            # 对于API请求，不暴露具体的异常信息
            return create_standardized_error_response(
                '系统错误',
                '系统遇到了未预期的错误，请稍后再试',
                {'error_id': error_id},
                500
            )
        
        return render_template('error.html', 
                             error_message=f'系统遇到了问题，请稍后再试 (错误ID: {error_id})'), 500
    
    # 主页路由
    @app.route('/')
    def index():
        """主页面 - 显示网络检测界面"""
        return render_template('index.html')
    
    # API路由
    @app.route('/api/detect', methods=['POST'])
    def start_detection():
        """开始网络检测 - 异步处理"""
        try:
            app.logger.info('收到网络检测请求')
            
            # 检查是否有过多的活跃任务
            active_tasks = len([t for t in app.detection_tasks.values() if t['status'] == 'running'])
            if active_tasks >= 5:  # 限制最多5个并发检测任务
                app.logger.warning(f'检测任务过多，当前活跃任务数: {active_tasks}')
                return create_standardized_error_response(
                    '任务过多',
                    '当前有太多检测任务正在运行，请稍后再试',
                    {'active_tasks': active_tasks},
                    429
                )
            
            # 生成唯一的任务ID
            task_id = str(uuid.uuid4())
            app.logger.info(f'创建检测任务: {task_id}')
            
            # 初始化任务状态
            app.detection_tasks[task_id] = {
                'id': task_id,
                'status': 'running',
                'progress': 0,
                'message': '开始检测...',
                'result': None,
                'error': None,
                'created_at': datetime.now().isoformat(),
                'completed_at': None,
                'client_ip': request.remote_addr
            }
            
            # 启动异步检测任务
            def run_detection():
                try:
                    app.logger.info(f'开始执行检测任务: {task_id}')
                    task = app.detection_tasks[task_id]
                    
                    # 更新进度：检测连通性
                    task['progress'] = 25
                    task['message'] = '检测网络连通性...'
                    app.logger.debug(f'任务 {task_id}: 检测网络连通性')
                    connectivity = app.detector.detect_connectivity()
                    
                    # 更新进度：获取公网IP
                    task['progress'] = 50
                    task['message'] = '获取公网IP信息...'
                    app.logger.debug(f'任务 {task_id}: 获取公网IP信息')
                    public_ip = app.detector.get_public_ip_v4()
                    ipv6_info = app.detector.get_ipv6_info()
                    
                    # 更新进度：获取本地网络信息
                    task['progress'] = 75
                    task['message'] = '收集本地网络信息...'
                    app.logger.debug(f'任务 {task_id}: 收集本地网络信息')
                    local_info = app.detector.get_local_network_info()
                    
                    # 更新进度：测试延迟
                    task['progress'] = 90
                    task['message'] = '测试网络延迟...'
                    app.logger.debug(f'任务 {task_id}: 测试网络延迟')
                    latency = app.detector.test_latency(['8.8.8.8', 'baidu.com'])
                    dns_servers = app.detector.get_dns_servers()
                    
                    # 组装完整结果
                    # 将dataclass转换为字典
                    connectivity_dict = asdict(connectivity) if hasattr(connectivity, '__dict__') else connectivity
                    local_info_dict = asdict(local_info) if hasattr(local_info, '__dict__') else local_info
                    
                    result = {
                        'timestamp': datetime.now().isoformat(),
                        'connectivity': connectivity_dict,
                        'network_info': {
                            **local_info_dict,
                            'dns_servers': dns_servers
                        },
                        'public_network': {
                            'ipv4': public_ip,
                            'ipv6': ipv6_info.get('address'),
                            'ipv6_supported': ipv6_info.get('supported', False),
                            'behind_nat': public_ip is None or public_ip == ''
                        },
                        'performance': latency
                    }
                    
                    # 完成检测
                    task['progress'] = 100
                    task['status'] = 'completed'
                    task['message'] = '检测完成'
                    task['result'] = result
                    task['completed_at'] = datetime.now().isoformat()
                    
                    app.logger.info(f'检测任务 {task_id} 成功完成')
                    
                except Exception as e:
                    # 检测过程中出错
                    error_msg = str(e)
                    app.logger.error(f'检测任务 {task_id} 失败: {error_msg}', exc_info=True)
                    
                    task = app.detection_tasks.get(task_id, {})
                    task['status'] = 'failed'
                    task['error'] = error_msg
                    task['message'] = f'检测失败: {error_msg}'
                    task['completed_at'] = datetime.now().isoformat()
            
            # 在后台线程中运行检测
            thread = threading.Thread(target=run_detection, name=f'detection-{task_id[:8]}')
            thread.daemon = True
            thread.start()
            
            app.logger.info(f'检测任务 {task_id} 已启动')
            return jsonify({
                'success': True,
                'task_id': task_id,
                'message': '检测任务已启动',
                'timestamp': datetime.now().isoformat()
            }), 202
            
        except Exception as e:
            error_msg = str(e)
            app.logger.error(f'启动检测任务失败: {error_msg}', exc_info=True)
            return create_standardized_error_response(
                '启动检测失败',
                '无法启动网络检测任务',
                {'error_details': error_msg},
                500
            )
    
    @app.route('/api/status/<task_id>', methods=['GET'])
    def get_detection_status(task_id):
        """获取检测任务状态"""
        try:
            app.logger.debug(f'查询任务状态: {task_id}')
            
            # 验证任务ID格式
            if not task_id or len(task_id) < 8:
                app.logger.warning(f'无效的任务ID格式: {task_id}')
                return create_standardized_error_response(
                    '无效任务ID',
                    '任务ID格式不正确',
                    {'task_id': task_id},
                    400
                )
            
            task = app.detection_tasks.get(task_id)
            if not task:
                app.logger.warning(f'任务不存在: {task_id}')
                return create_standardized_error_response(
                    '任务不存在',
                    f'找不到指定的检测任务',
                    {'task_id': task_id},
                    404
                )
            
            # 清理已完成超过1小时的任务
            if task['status'] in ['completed', 'failed'] and task.get('completed_at'):
                try:
                    completed_time = datetime.fromisoformat(task['completed_at'])
                    if (datetime.now() - completed_time).total_seconds() > 3600:
                        app.logger.info(f'清理过期任务: {task_id}')
                        del app.detection_tasks[task_id]
                        return create_standardized_error_response(
                            '任务已过期',
                            '检测结果已过期，请重新检测',
                            {'task_id': task_id, 'expired_at': task['completed_at']},
                            410
                        )
                except ValueError as e:
                    app.logger.warning(f'任务 {task_id} 完成时间格式错误: {e}')
            
            # 记录任务状态查询
            if task['status'] == 'running':
                app.logger.debug(f'任务 {task_id} 运行中，进度: {task.get("progress", 0)}%')
            
            return jsonify({
                'success': True,
                'task': task,
                'timestamp': datetime.now().isoformat()
            })
            
        except Exception as e:
            error_msg = str(e)
            app.logger.error(f'获取任务状态失败 {task_id}: {error_msg}', exc_info=True)
            return create_standardized_error_response(
                '获取状态失败',
                '无法获取检测任务状态',
                {'task_id': task_id, 'error_details': error_msg},
                500
            )
    
    @app.route('/api/detect', methods=['GET'])
    def get_detection_info():
        """获取检测功能信息"""
        try:
            active_tasks = len([t for t in app.detection_tasks.values() if t['status'] == 'running'])
            total_tasks = len(app.detection_tasks)
            
            app.logger.debug(f'API信息查询 - 活跃任务: {active_tasks}, 总任务: {total_tasks}')
            
            return jsonify({
                'success': True,
                'message': '网络检测API已就绪',
                'endpoints': {
                    'start_detection': 'POST /api/detect',
                    'get_status': 'GET /api/status/<task_id>',
                    'get_info': 'GET /api/detect'
                },
                'statistics': {
                    'active_tasks': active_tasks,
                    'total_tasks': total_tasks,
                    'max_concurrent_tasks': 5
                },
                'timestamp': datetime.now().isoformat()
            })
            
        except Exception as e:
            error_msg = str(e)
            app.logger.error(f'获取API信息失败: {error_msg}', exc_info=True)
            return create_standardized_error_response(
                '获取API信息失败',
                '无法获取检测功能信息',
                {'error_details': error_msg},
                500
            )
    
    @app.route('/api/telegram/status', methods=['GET'])
    def get_telegram_status():
        """获取Telegram Bot状态"""
        try:
            if not hasattr(app, 'telegram_bot') or not app.telegram_bot:
                return jsonify({
                    'success': True,
                    'telegram_enabled': False,
                    'status': 'disabled',
                    'message': 'Telegram Bot未初始化',
                    'timestamp': datetime.now().isoformat()
                })
            
            bot = app.telegram_bot
            is_running = bot.is_running()
            
            return jsonify({
                'success': True,
                'telegram_enabled': bot.enabled,
                'status': 'running' if is_running else 'stopped',
                'bot_token_configured': bool(bot.bot_token),
                'chat_id_configured': bool(bot.authorized_chat_id),
                'message': 'Telegram Bot运行正常' if is_running else 'Telegram Bot未运行',
                'timestamp': datetime.now().isoformat()
            })
            
        except Exception as e:
            error_msg = str(e)
            app.logger.error(f'获取Telegram Bot状态失败: {error_msg}', exc_info=True)
            return create_standardized_error_response(
                '获取Telegram状态失败',
                '无法获取Telegram Bot状态',
                {'error_details': error_msg},
                500
            )
    
    @app.route('/api/feishu-ws/status', methods=['GET'])
    def get_feishu_ws_status():
        """获取 Feishu WS Bot 状态"""
        try:
            if not hasattr(app, 'feishu_ws_bot') or not app.feishu_ws_bot:
                return jsonify({
                    'success': True,
                    'feishu_ws_enabled': False,
                    'status': 'disabled',
                    'message': 'Feishu WS Bot未初始化',
                    'timestamp': datetime.now().isoformat()
                })

            ws_bot = app.feishu_ws_bot
            is_running = ws_bot.is_running()
            return jsonify({
                'success': True,
                'feishu_ws_enabled': ws_bot.enabled,
                'status': 'running' if is_running else 'stopped',
                'message': 'Feishu WS Bot运行中' if is_running else 'Feishu WS Bot未运行',
                'timestamp': datetime.now().isoformat()
            })
        except Exception as e:
            error_msg = str(e)
            app.logger.error(f'获取Feishu WS Bot状态失败: {error_msg}', exc_info=True)
            return create_standardized_error_response(
                '获取Feishu WS状态失败',
                '无法获取Feishu WS Bot状态',
                {'error_details': error_msg},
                500
            )
    
    # 应用关闭时的清理函数
    @app.teardown_appcontext
    def cleanup_resources(error):
        """清理应用资源"""
        pass
    
    # 注册应用关闭时的清理函数
    def shutdown_handler():
        """应用关闭处理器"""
        try:
            if hasattr(app, 'telegram_bot') and app.telegram_bot:
                app.logger.info("正在停止Telegram Bot...")
                app.telegram_bot.stop_bot()
                app.logger.info("Telegram Bot已停止")
            
            if hasattr(app, 'feishu_ws_bot') and app.feishu_ws_bot:
                app.logger.info("正在停止Feishu WS Bot...")
                app.feishu_ws_bot.stop()
                app.logger.info("Feishu WS Bot已停止")
            
            app.logger.info("应用正在关闭...")
            # 强制退出应用
            import os
            os._exit(0)
        except Exception as e:
            app.logger.error(f"停止应用时出错: {e}")
            import os
            os._exit(1)
    
    # 注册信号处理器（用于优雅关闭）
    import signal
    import atexit
    
    def signal_handler(signum, frame):
        """信号处理器"""
        app.logger.info(f"收到信号 {signum}，正在关闭应用...")
        try:
            shutdown_handler()
        except Exception as e:
            app.logger.error(f"处理信号时出错: {e}")
            import os
            os._exit(1)
    
    # 注册信号处理器
    signal.signal(signal.SIGTERM, signal_handler)
    signal.signal(signal.SIGINT, signal_handler)
    
    # 注册退出处理器
    atexit.register(shutdown_handler)
    
    return app

if __name__ == '__main__':
    app = create_app()
    port = int(os.environ.get('PORT', 8080))
    app.run(host='0.0.0.0', port=port, debug=app.config['DEBUG'])