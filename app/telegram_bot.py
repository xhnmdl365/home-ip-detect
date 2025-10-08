"""
Telegram Bot模块，用于远程查询网络状态
"""
import os
import logging
import asyncio
from typing import Optional, Dict, Any
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from telegram.error import TelegramError
import threading
import time

# 配置日志
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", 
    level=logging.INFO
)
# 设置httpx日志级别，避免所有GET和POST请求被记录
logging.getLogger("httpx").setLevel(logging.WARNING)

logger = logging.getLogger(__name__)


class TelegramBot:
    """Telegram Bot类，处理远程网络状态查询"""
    
    def __init__(self, network_detector=None):
        """
        初始化Telegram Bot
        
        Args:
            network_detector: NetworkDetector实例，用于执行网络检测
        """
        self.bot_token = os.getenv('TELEGRAM_BOT_TOKEN')
        self.authorized_chat_id = os.getenv('TELEGRAM_CHAT_ID')
        self.enabled = os.getenv('TELEGRAM_ENABLED', 'true').lower() == 'true'
        self.network_detector = network_detector
        
        self.application = None
        self.bot_thread = None
        self.running = False
        self._stop_event = threading.Event()
        
        # 验证配置
        if self.enabled and (not self.bot_token or not self.authorized_chat_id):
            logger.warning("Telegram Bot配置不完整，将禁用Bot功能")
            self.enabled = False
        
        if self.enabled:
            try:
                self.authorized_chat_id = int(self.authorized_chat_id)
            except ValueError:
                logger.error("TELEGRAM_CHAT_ID必须是数字")
                self.enabled = False
    
    def is_authorized_user(self, user_id: int) -> bool:
        """
        检查用户是否有权限使用Bot
        
        Args:
            user_id: Telegram用户ID
            
        Returns:
            bool: 是否授权
        """
        return user_id == self.authorized_chat_id
    
    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """处理/start命令"""
        user = update.effective_user
        logger.info("用户 %s 启动了Bot", user.first_name)
        
        if not self.is_authorized_user(update.effective_user.id):
            await update.message.reply_text("❌ 未授权访问")
            logger.warning("未授权用户尝试访问Bot: %s", update.effective_user.id)
            return
        
        welcome_message = """🤖 网络检测Bot已启动

可用命令：
/status - 获取当前网络状态
/help - 显示帮助信息

发送 /status 开始检测网络状况"""
        
        await update.message.reply_text(welcome_message)
    
    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """处理/help命令"""
        user = update.effective_user
        logger.info("用户 %s 请求帮助", user.first_name)
        
        if not self.is_authorized_user(update.effective_user.id):
            await update.message.reply_text("❌ 未授权访问")
            return
        
        help_message = """📖 网络检测Bot帮助

🔧 可用命令：
/start - 启动Bot并显示欢迎信息
/status - 执行网络检测并返回详细状态
/help - 显示此帮助信息

💡 使用说明：
• 发送 /status 命令获取实时网络状态
• Bot会自动检测网络连通性、IP地址等信息
• 检测结果包含Web服务访问地址

⚠️ 注意：
• 只有授权用户可以使用此Bot
• 检测可能需要几秒钟时间，请耐心等待"""
        
        await update.message.reply_text(help_message)
    
    async def status_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """处理/status命令"""
        user = update.effective_user
        logger.info("用户 %s 请求网络状态", user.first_name)
        
        if not self.is_authorized_user(update.effective_user.id):
            await update.message.reply_text("❌ 未授权访问")
            return
        
        # 发送检测开始消息
        status_message = await update.message.reply_text("🔍 正在检测网络状态，请稍候...")
        
        try:
            # 执行网络检测
            if self.network_detector:
                detection_result = self.network_detector.detect_all()
                # 将DetectionResult转换为字典格式
                result_dict = detection_result.to_dict()
                formatted_message = self.format_network_status(result_dict)
            else:
                formatted_message = "❌ 网络检测模块未初始化"
            
            # 更新消息内容
            await status_message.edit_text(formatted_message)
            
        except Exception as e:
            logger.error("执行网络检测时出错: %s", e)
            error_message = f"❌ 检测失败: {str(e)}"
            await status_message.edit_text(error_message)
    
    async def unknown_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """处理未知命令"""
        user = update.effective_user
        logger.info("用户 %s 发送了未知命令: %s", user.first_name, update.message.text)
        
        if not self.is_authorized_user(update.effective_user.id):
            await update.message.reply_text("❌ 未授权访问")
            return
        
        unknown_message = """❓ 未知命令

请使用以下命令：
/start - 启动Bot
/status - 获取网络状态
/help - 显示帮助

发送 /help 查看详细说明"""
        
        await update.message.reply_text(unknown_message)
    
    async def handle_all_messages(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """处理所有消息（包括非命令消息）"""
        user = update.effective_user
        message_text = update.message.text or "[非文本消息]"
        logger.info("用户 %s 发送了消息: %s", user.first_name, message_text)
        
        # 检查授权
        if not self.is_authorized_user(update.effective_user.id):
            await update.message.reply_text("❌ 未授权访问")
            logger.warning("未授权用户发送消息: %s", update.effective_user.id)
            return
        
        # 如果不是命令，提供帮助信息
        if not message_text.startswith('/'):
            help_message = """💬 收到你的消息！

请使用以下命令：
/start - 启动Bot
/status - 获取网络状态  
/help - 显示帮助

发送 /help 查看详细说明"""
            
            await update.message.reply_text(help_message)
    
    def format_network_status(self, detection_result: Dict[str, Any]) -> str:
        """
        格式化网络检测结果为Telegram消息
        
        Args:
            detection_result: 网络检测结果字典
            
        Returns:
            str: 格式化的消息文本
        """
        try:
            # 获取基本信息
            connectivity = detection_result.get('connectivity', {})
            network_info = detection_result.get('network_info', {})
            public_network = detection_result.get('public_network', {})
            performance = detection_result.get('performance', {})
            timestamp = detection_result.get('timestamp', 'Unknown')
            
            # 构建消息
            message_parts = ["🌐 网络状态报告\n"]
            
            # Web服务访问地址
            local_ip = network_info.get('local_ip', 'Unknown')
            port = os.getenv('HOST_PORT', '8080')
            message_parts.append(f"📍 访问地址: http://{local_ip}:{port}")
            
            # 网络连通状态
            internet_status = "✅ 正常" if connectivity.get('internet') else "❌ 异常"
            message_parts.append(f"🔗 网络状态: {internet_status}")
            
            # 如果网络异常，显示错误信息
            if not connectivity.get('internet'):
                error_msg = connectivity.get('error_message')
                if error_msg:
                    message_parts.append(f"❗ 问题: {error_msg}")
                    message_parts.append("💡 建议: 检查网络连接或联系网络管理员")
            
            # 公网IP信息
            public_ip = public_network.get('ipv4')
            if public_ip and public_ip != 'Unknown':
                message_parts.append(f"🌍 公网IP: {public_ip}")
                
                # NAT状态
                behind_nat = public_network.get('behind_nat', False)
                if behind_nat:
                    message_parts.append("🔒 NAT状态: 在NAT后面")
                else:
                    message_parts.append("🔓 NAT状态: 直连公网")
            else:
                message_parts.append("🌍 公网IP: ❌ 无法获取")
                error_msg = public_network.get('error_message')
                if error_msg:
                    message_parts.append(f"   原因: {error_msg}")
            
            # IPv6信息
            ipv6_supported = public_network.get('ipv6_supported', False)
            ipv6_address = public_network.get('ipv6')
            if ipv6_supported and ipv6_address:
                message_parts.append(f"📡 IPv6: ✅ 支持 ({ipv6_address})")
            else:
                message_parts.append("📡 IPv6: ❌ 不支持")
            
            # 网络延迟信息
            latency_gateway = performance.get('latency_gateway')
            latency_baidu = performance.get('latency_baidu')
            latency_google = performance.get('latency_google')
            
            latency_info = []
            if latency_gateway and latency_gateway > 0:
                latency_info.append(f"网关: {latency_gateway:.1f}ms")
            if latency_baidu and latency_baidu > 0:
                latency_info.append(f"百度: {latency_baidu:.1f}ms")
            if latency_google and latency_google > 0:
                latency_info.append(f"谷歌: {latency_google:.1f}ms")
            
            if latency_info:
                message_parts.append(f"⚡ 网络延迟: {' | '.join(latency_info)}")
            
            # 本地网络详情
            message_parts.append("\n🏠 本地网络:")
            message_parts.append(f"- 内网IP: {local_ip}")
            
            gateway = network_info.get('gateway')
            if gateway:
                message_parts.append(f"- 网关: {gateway}")
            
            dns_servers = network_info.get('dns_servers', [])
            if dns_servers:
                dns_str = ', '.join(dns_servers[:2])  # 只显示前两个DNS
                message_parts.append(f"- DNS: {dns_str}")
            
            interface = network_info.get('interface')
            if interface:
                message_parts.append(f"- 网卡: {interface}")
            
            # 检测时间
            message_parts.append(f"\n🕐 检测时间: {timestamp}")
            
            return '\n'.join(message_parts)
            
        except Exception as e:
            logger.error("格式化网络状态消息时出错: %s", e)
            return f"❌ 消息格式化失败: {str(e)}\n\n原始数据: {detection_result}"
    
    def setup_handlers(self):
        """设置Bot命令处理器"""
        if not self.application:
            return
        
        # 添加命令处理器
        self.application.add_handler(CommandHandler("start", self.start_command))
        self.application.add_handler(CommandHandler("help", self.help_command))
        self.application.add_handler(CommandHandler("status", self.status_command))
        
        # 处理未知命令
        self.application.add_handler(MessageHandler(filters.COMMAND, self.unknown_command))
        
        # 处理所有其他消息（非命令）
        self.application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_all_messages))
        
        logger.info("Telegram Bot命令处理器已设置")
    
    async def error_handler(self, update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
        """全局错误处理器"""
        logger.error("Telegram Bot错误: %s", context.error, exc_info=True)
        
        # 如果有update对象，尝试发送错误消息给用户
        if update and hasattr(update, 'effective_chat'):
            try:
                await context.bot.send_message(
                    chat_id=update.effective_chat.id,
                    text="❌ Bot遇到错误，请稍后重试"
                )
            except Exception as e:
                logger.error("发送错误消息失败: %s", e)
    
    def start_bot(self) -> bool:
        """
        启动Telegram Bot
        
        Returns:
            bool: 启动是否成功
        """
        if not self.enabled:
            logger.info("Telegram Bot已禁用")
            return False
        
        if self.running:
            logger.warning("Telegram Bot已在运行")
            return True
        
        try:
            # 创建Application
            self.application = Application.builder().token(self.bot_token).build()
            
            # 设置处理器
            self.setup_handlers()
            
            # 添加错误处理器
            self.application.add_error_handler(self.error_handler)
            
            # 重置停止事件
            self._stop_event.clear()
            
            # 在单独线程中运行Bot
            self.bot_thread = threading.Thread(target=self._run_bot, daemon=True)
            self.running = True
            self.bot_thread.start()
            
            # 等待一小段时间确保Bot启动
            time.sleep(1)
            
            logger.info("Telegram Bot启动成功")
            return True
            
        except Exception as e:
            logger.error("启动Telegram Bot失败: %s", e)
            self.running = False
            return False
    
    def _run_bot(self):
        """在单独线程中运行Bot"""
        try:
            # 创建新的事件循环
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            # 使用更简单的方式运行Bot，避免信号处理问题
            logger.info("启动Bot轮询...")
            
            # 创建一个简单的运行函数
            async def run_bot():
                try:
                    await self.application.initialize()
                    await self.application.start()
                    await self.application.updater.start_polling(drop_pending_updates=False)
                    
                    # 保持运行直到停止事件被设置
                    while not self._stop_event.is_set():
                        await asyncio.sleep(1)
                        
                except Exception as e:
                    logger.error("Bot运行出错: %s", e)
                finally:
                    try:
                        await self.application.updater.stop()
                        await self.application.stop()
                        await self.application.shutdown()
                    except Exception as e:
                        logger.error("关闭Bot时出错: %s", e)
            
            # 运行Bot
            loop.run_until_complete(run_bot())
            logger.info("Bot轮询已启动")
            
        except Exception as e:
            logger.error("Bot运行时出错: %s", e, exc_info=True)
        finally:
            self.running = False
            try:
                if 'loop' in locals():
                    loop.close()
            except:
                pass
    
    def stop_bot(self) -> bool:
        """
        停止Telegram Bot
        
        Returns:
            bool: 停止是否成功
        """
        if not self.running:
            logger.info("Telegram Bot未在运行")
            return True
        
        try:
            logger.info("正在停止Telegram Bot...")
            
            # 设置停止事件
            self._stop_event.set()
            
            # 等待线程结束
            if self.bot_thread and self.bot_thread.is_alive():
                self.bot_thread.join(timeout=10)
                
                if self.bot_thread.is_alive():
                    logger.warning("Bot线程在10秒后仍未停止")
                    return False
            
            self.running = False
            logger.info("Telegram Bot已成功停止")
            return True
            
        except Exception as e:
            logger.error("停止Telegram Bot失败: %s", e, exc_info=True)
            return False
    
    def is_running(self) -> bool:
        """
        检查Bot是否正在运行
        
        Returns:
            bool: Bot运行状态
        """
        return self.running and self.bot_thread and self.bot_thread.is_alive()


def main() -> None:
    """运行Bot的主函数，符合官方例子的模式"""
    # 这里可以添加一个简单的测试函数
    # 在实际使用中，Bot会通过TelegramBot类来管理
    logger.info("Telegram Bot模块已加载")


if __name__ == "__main__":
    main()