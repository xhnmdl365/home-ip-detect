#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Telegram Bot功能测试
"""

import unittest
import os
import sys
from unittest.mock import Mock, patch, MagicMock
import asyncio

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.telegram_bot import TelegramBot
from app.network_detector import NetworkDetector, DetectionResult, ConnectivityResult, NetworkInfo, PublicNetworkInfo, PerformanceInfo


class TestTelegramBot(unittest.TestCase):
    """Telegram Bot测试类"""
    
    def setUp(self):
        """测试前准备"""
        # 设置测试环境变量
        os.environ['TELEGRAM_BOT_TOKEN'] = 'test_token_123'
        os.environ['TELEGRAM_CHAT_ID'] = '123456789'
        os.environ['TELEGRAM_ENABLED'] = 'true'
        os.environ['HOST_PORT'] = '8080'
        
        # 创建模拟的网络检测器
        self.mock_detector = Mock(spec=NetworkDetector)
        
        # 创建测试用的检测结果
        self.test_detection_result = DetectionResult(
            timestamp='2025-01-08T10:30:00Z',
            connectivity=ConnectivityResult(
                internet=True,
                dns=True,
                status='正常'
            ),
            network_info=NetworkInfo(
                local_ip='192.168.1.100',
                gateway='192.168.1.1',
                dns_servers=['192.168.1.1', '8.8.8.8'],
                interface='eth0'
            ),
            public_network=PublicNetworkInfo(
                ipv4='123.456.789.012',
                ipv6='2001:db8::1',
                ipv6_supported=True,
                behind_nat=False
            ),
            performance=PerformanceInfo(
                latency_baidu=25.0,
                latency_google=150.0,
                latency_gateway=2.0
            )
        )
        
        # 配置模拟检测器返回测试结果
        self.mock_detector.detect_all.return_value = self.test_detection_result
    
    def tearDown(self):
        """测试后清理"""
        # 清理环境变量
        for key in ['TELEGRAM_BOT_TOKEN', 'TELEGRAM_CHAT_ID', 'TELEGRAM_ENABLED', 'HOST_PORT']:
            if key in os.environ:
                del os.environ[key]
    
    def test_bot_initialization_with_valid_config(self):
        """测试Bot正确初始化"""
        bot = TelegramBot(network_detector=self.mock_detector)
        
        self.assertTrue(bot.enabled)
        self.assertEqual(bot.bot_token, 'test_token_123')
        self.assertEqual(bot.authorized_chat_id, 123456789)
        self.assertEqual(bot.network_detector, self.mock_detector)
        self.assertFalse(bot.running)
    
    def test_bot_initialization_with_invalid_config(self):
        """测试Bot配置无效时的处理"""
        # 删除必要的环境变量
        del os.environ['TELEGRAM_BOT_TOKEN']
        
        bot = TelegramBot(network_detector=self.mock_detector)
        
        self.assertFalse(bot.enabled)
        self.assertIsNone(bot.bot_token)
    
    def test_bot_initialization_disabled(self):
        """测试Bot禁用时的处理"""
        os.environ['TELEGRAM_ENABLED'] = 'false'
        
        bot = TelegramBot(network_detector=self.mock_detector)
        
        self.assertFalse(bot.enabled)
    
    def test_user_authorization(self):
        """测试用户授权验证"""
        bot = TelegramBot(network_detector=self.mock_detector)
        
        # 测试授权用户
        self.assertTrue(bot.is_authorized_user(123456789))
        
        # 测试未授权用户
        self.assertFalse(bot.is_authorized_user(987654321))
    
    def test_format_network_status_success(self):
        """测试网络状态消息格式化 - 成功情况"""
        bot = TelegramBot(network_detector=self.mock_detector)
        
        # 转换检测结果为字典
        result_dict = self.test_detection_result.to_dict()
        
        # 格式化消息
        message = bot.format_network_status(result_dict)
        
        # 验证消息内容
        self.assertIn('🌐 网络状态报告', message)
        self.assertIn('📍 访问地址: http://192.168.1.100:8080', message)
        self.assertIn('🔗 网络状态: ✅ 正常', message)
        self.assertIn('🌍 公网IP: 123.456.789.012', message)
        self.assertIn('📡 IPv6: ✅ 支持 (2001:db8::1)', message)
        self.assertIn('⚡ 网络延迟:', message)
        self.assertIn('🏠 本地网络:', message)
        self.assertIn('- 内网IP: 192.168.1.100', message)
        self.assertIn('- 网关: 192.168.1.1', message)
        self.assertIn('- DNS: 192.168.1.1, 8.8.8.8', message)
        self.assertIn('🕐 检测时间: 2025-01-08T10:30:00Z', message)
    
    def test_format_network_status_failure(self):
        """测试网络状态消息格式化 - 失败情况"""
        bot = TelegramBot(network_detector=self.mock_detector)
        
        # 创建失败的检测结果
        failed_result = DetectionResult(
            timestamp='2025-01-08T10:30:00Z',
            connectivity=ConnectivityResult(
                internet=False,
                dns=False,
                status='异常',
                error_message='网络连接失败'
            ),
            network_info=NetworkInfo(
                local_ip='192.168.1.100',
                gateway='192.168.1.1',
                dns_servers=['192.168.1.1'],
                interface='eth0'
            ),
            public_network=PublicNetworkInfo(
                ipv4=None,
                ipv6=None,
                ipv6_supported=False,
                behind_nat=True,
                error_message='无法获取公网IP'
            ),
            performance=PerformanceInfo(
                latency_baidu=None,
                latency_google=None,
                latency_gateway=5.0
            )
        )
        
        result_dict = failed_result.to_dict()
        message = bot.format_network_status(result_dict)
        
        # 验证失败情况的消息内容
        self.assertIn('🔗 网络状态: ❌ 异常', message)
        self.assertIn('❗ 问题: 网络连接失败', message)
        self.assertIn('💡 建议: 检查网络连接或联系网络管理员', message)
        self.assertIn('🌍 公网IP: ❌ 无法获取', message)
        self.assertIn('原因: 无法获取公网IP', message)
        self.assertIn('📡 IPv6: ❌ 不支持', message)
    
    def test_format_network_status_with_exception(self):
        """测试消息格式化异常处理"""
        bot = TelegramBot(network_detector=self.mock_detector)
        
        # 传入无效数据
        invalid_data = "invalid_data"
        message = bot.format_network_status(invalid_data)
        
        # 验证异常处理
        self.assertIn('❌ 消息格式化失败:', message)
        self.assertIn('原始数据:', message)
    
    @patch('app.telegram_bot.Application')
    def test_start_bot_success(self, mock_application_class):
        """测试Bot启动成功"""
        # 配置模拟对象
        mock_app = MagicMock()
        mock_application_class.builder.return_value.token.return_value.build.return_value = mock_app
        
        bot = TelegramBot(network_detector=self.mock_detector)
        
        # 模拟启动成功
        with patch.object(bot, '_run_bot'):
            result = bot.start_bot()
        
        self.assertTrue(result)
        self.assertTrue(bot.running)
        self.assertIsNotNone(bot.application)
    
    def test_start_bot_disabled(self):
        """测试Bot禁用时的启动"""
        os.environ['TELEGRAM_ENABLED'] = 'false'
        bot = TelegramBot(network_detector=self.mock_detector)
        
        result = bot.start_bot()
        
        self.assertFalse(result)
        self.assertFalse(bot.running)
    
    def test_start_bot_already_running(self):
        """测试Bot已运行时的启动"""
        bot = TelegramBot(network_detector=self.mock_detector)
        bot.running = True
        
        result = bot.start_bot()
        
        self.assertTrue(result)
    
    def test_stop_bot_not_running(self):
        """测试停止未运行的Bot"""
        bot = TelegramBot(network_detector=self.mock_detector)
        
        result = bot.stop_bot()
        
        self.assertTrue(result)
    
    def test_is_running(self):
        """测试Bot运行状态检查"""
        bot = TelegramBot(network_detector=self.mock_detector)
        
        # 初始状态
        self.assertFalse(bot.is_running())
        
        # 设置运行状态
        bot.running = True
        bot.bot_thread = MagicMock()
        bot.bot_thread.is_alive.return_value = True
        
        self.assertTrue(bot.is_running())
        
        # 设置停止状态
        bot.running = False
        self.assertFalse(bot.is_running())


class TestTelegramBotCommands(unittest.TestCase):
    """Telegram Bot命令测试类"""
    
    def setUp(self):
        """测试前准备"""
        os.environ['TELEGRAM_BOT_TOKEN'] = 'test_token_123'
        os.environ['TELEGRAM_CHAT_ID'] = '123456789'
        os.environ['TELEGRAM_ENABLED'] = 'true'
        
        self.mock_detector = Mock(spec=NetworkDetector)
        self.bot = TelegramBot(network_detector=self.mock_detector)
        
        # 创建模拟的Update和Context对象
        self.mock_update = MagicMock()
        self.mock_context = MagicMock()
        self.mock_update.effective_user.id = 123456789
        self.mock_update.message.reply_text = MagicMock()
        self.mock_update.message.edit_text = MagicMock()
    
    def tearDown(self):
        """测试后清理"""
        for key in ['TELEGRAM_BOT_TOKEN', 'TELEGRAM_CHAT_ID', 'TELEGRAM_ENABLED']:
            if key in os.environ:
                del os.environ[key]
    
    async def test_start_command_authorized(self):
        """测试/start命令 - 授权用户"""
        await self.bot.start_command(self.mock_update, self.mock_context)
        
        # 验证回复消息被调用
        self.mock_update.message.reply_text.assert_called_once()
        call_args = self.mock_update.message.reply_text.call_args[0][0]
        self.assertIn('网络检测Bot已启动', call_args)
        self.assertIn('/status', call_args)
        self.assertIn('/help', call_args)
    
    async def test_start_command_unauthorized(self):
        """测试/start命令 - 未授权用户"""
        self.mock_update.effective_user.id = 987654321
        
        await self.bot.start_command(self.mock_update, self.mock_context)
        
        # 验证拒绝消息
        self.mock_update.message.reply_text.assert_called_once_with("❌ 未授权访问")
    
    async def test_help_command_authorized(self):
        """测试/help命令 - 授权用户"""
        await self.bot.help_command(self.mock_update, self.mock_context)
        
        # 验证帮助消息
        self.mock_update.message.reply_text.assert_called_once()
        call_args = self.mock_update.message.reply_text.call_args[0][0]
        self.assertIn('网络检测Bot帮助', call_args)
        self.assertIn('/status', call_args)
        self.assertIn('/help', call_args)
    
    async def test_help_command_unauthorized(self):
        """测试/help命令 - 未授权用户"""
        self.mock_update.effective_user.id = 987654321
        
        await self.bot.help_command(self.mock_update, self.mock_context)
        
        # 验证拒绝消息
        self.mock_update.message.reply_text.assert_called_once_with("❌ 未授权访问")
    
    async def test_unknown_command_authorized(self):
        """测试未知命令 - 授权用户"""
        await self.bot.unknown_command(self.mock_update, self.mock_context)
        
        # 验证未知命令消息
        self.mock_update.message.reply_text.assert_called_once()
        call_args = self.mock_update.message.reply_text.call_args[0][0]
        self.assertIn('未知命令', call_args)
        self.assertIn('/help', call_args)
    
    async def test_unknown_command_unauthorized(self):
        """测试未知命令 - 未授权用户"""
        self.mock_update.effective_user.id = 987654321
        
        await self.bot.unknown_command(self.mock_update, self.mock_context)
        
        # 验证拒绝消息
        self.mock_update.message.reply_text.assert_called_once_with("❌ 未授权访问")


if __name__ == '__main__':
    # 运行测试
    unittest.main(verbosity=2)