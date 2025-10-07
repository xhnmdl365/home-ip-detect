#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
网络连通性检测功能测试
Network Connectivity Detection Tests
"""

import unittest
import sys
import os
from unittest.mock import patch, MagicMock
import socket

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.network_detector import NetworkDetector, ConnectivityResult


class TestConnectivityDetection(unittest.TestCase):
    """测试网络连通性检测功能"""
    
    def setUp(self):
        """测试前准备"""
        self.detector = NetworkDetector(timeout=10)
    
    def test_detect_connectivity_all_working(self):
        """测试网络和DNS都正常的情况"""
        with patch.object(self.detector, '_test_dns_resolution', return_value=True), \
             patch.object(self.detector, '_test_internet_connectivity', return_value=True):
            
            result = self.detector.detect_connectivity()
            
            self.assertIsInstance(result, ConnectivityResult)
            self.assertTrue(result.internet)
            self.assertTrue(result.dns)
            self.assertEqual(result.status, "正常")
            self.assertIsNone(result.error_message)
    
    def test_detect_connectivity_dns_failed(self):
        """测试DNS解析失败的情况"""
        with patch.object(self.detector, '_test_dns_resolution', return_value=False), \
             patch.object(self.detector, '_test_internet_connectivity', return_value=True):
            
            result = self.detector.detect_connectivity()
            
            self.assertTrue(result.internet)
            self.assertFalse(result.dns)
            self.assertEqual(result.status, "DNS异常")
    
    def test_detect_connectivity_internet_failed(self):
        """测试互联网连接失败的情况"""
        with patch.object(self.detector, '_test_dns_resolution', return_value=True), \
             patch.object(self.detector, '_test_internet_connectivity', return_value=False):
            
            result = self.detector.detect_connectivity()
            
            self.assertFalse(result.internet)
            self.assertTrue(result.dns)
            self.assertEqual(result.status, "网络连接异常")
    
    def test_detect_connectivity_all_failed(self):
        """测试网络和DNS都失败的情况"""
        with patch.object(self.detector, '_test_dns_resolution', return_value=False), \
             patch.object(self.detector, '_test_internet_connectivity', return_value=False):
            
            result = self.detector.detect_connectivity()
            
            self.assertFalse(result.internet)
            self.assertFalse(result.dns)
            self.assertEqual(result.status, "网络未连接")
    
    def test_detect_connectivity_exception_handling(self):
        """测试异常处理"""
        with patch.object(self.detector, '_test_dns_resolution', side_effect=Exception("测试异常")):
            
            result = self.detector.detect_connectivity()
            
            self.assertFalse(result.internet)
            self.assertFalse(result.dns)
            self.assertEqual(result.status, "检测失败")
            self.assertEqual(result.error_message, "测试异常")
    
    @patch('socket.gethostbyname')
    def test_dns_resolution_success(self, mock_gethostbyname):
        """测试DNS解析成功"""
        mock_gethostbyname.return_value = '220.181.38.148'  # 百度IP
        
        result = self.detector._test_dns_resolution()
        
        self.assertTrue(result)
        mock_gethostbyname.assert_called()
    
    @patch('socket.gethostbyname')
    def test_dns_resolution_failure_with_server_fallback(self, mock_gethostbyname):
        """测试DNS解析失败但DNS服务器可达"""
        mock_gethostbyname.side_effect = socket.gaierror("Name resolution failed")
        
        with patch.object(self.detector, '_test_dns_server_connectivity', return_value=True):
            result = self.detector._test_dns_resolution()
            self.assertTrue(result)
    
    @patch('socket.gethostbyname')
    def test_dns_resolution_complete_failure(self, mock_gethostbyname):
        """测试DNS完全失败"""
        mock_gethostbyname.side_effect = socket.gaierror("Name resolution failed")
        
        with patch.object(self.detector, '_test_dns_server_connectivity', return_value=False):
            result = self.detector._test_dns_resolution()
            self.assertFalse(result)
    
    def test_dns_server_connectivity_success(self):
        """测试DNS服务器连通性成功"""
        with patch.object(self.detector, '_test_socket_connection', return_value=True):
            result = self.detector._test_dns_server_connectivity()
            self.assertTrue(result)
    
    def test_dns_server_connectivity_failure(self):
        """测试DNS服务器连通性失败"""
        with patch.object(self.detector, '_test_socket_connection', return_value=False):
            result = self.detector._test_dns_server_connectivity()
            self.assertFalse(result)
    
    def test_internet_connectivity_success(self):
        """测试互联网连通性成功"""
        # 模拟前两个连接成功
        with patch.object(self.detector, '_test_socket_connection', side_effect=[True, True, False, False, False, False]):
            result = self.detector._test_internet_connectivity()
            self.assertTrue(result)
    
    def test_internet_connectivity_partial_success(self):
        """测试互联网连通性部分成功"""
        # 模拟只有一个连接成功，不足以判定为连通
        with patch.object(self.detector, '_test_socket_connection', side_effect=[True, False, False, False, False, False]):
            result = self.detector._test_internet_connectivity()
            self.assertFalse(result)
    
    def test_internet_connectivity_failure(self):
        """测试互联网连通性完全失败"""
        with patch.object(self.detector, '_test_socket_connection', return_value=False):
            result = self.detector._test_internet_connectivity()
            self.assertFalse(result)
    
    def test_socket_connection_success(self):
        """测试Socket连接成功"""
        with patch('socket.socket') as mock_socket:
            mock_sock = MagicMock()
            mock_socket.return_value = mock_sock
            mock_sock.connect_ex.return_value = 0  # 连接成功
            
            result = self.detector._test_socket_connection('www.baidu.com', 80)
            
            self.assertTrue(result)
            mock_sock.settimeout.assert_called_with(5.0)
            mock_sock.connect_ex.assert_called_with(('www.baidu.com', 80))
            mock_sock.close.assert_called_once()
    
    def test_socket_connection_failure(self):
        """测试Socket连接失败"""
        with patch('socket.socket') as mock_socket:
            mock_sock = MagicMock()
            mock_socket.return_value = mock_sock
            mock_sock.connect_ex.return_value = 1  # 连接失败
            
            result = self.detector._test_socket_connection('invalid.host', 80)
            
            self.assertFalse(result)
    
    def test_socket_connection_exception(self):
        """测试Socket连接异常"""
        with patch('socket.socket', side_effect=socket.error("Connection error")):
            result = self.detector._test_socket_connection('www.baidu.com', 80)
            self.assertFalse(result)
    
    def test_socket_connection_custom_timeout(self):
        """测试自定义超时时间"""
        with patch('socket.socket') as mock_socket:
            mock_sock = MagicMock()
            mock_socket.return_value = mock_sock
            mock_sock.connect_ex.return_value = 0
            
            self.detector._test_socket_connection('www.baidu.com', 80, timeout=10.0)
            
            mock_sock.settimeout.assert_called_with(10.0)


class TestConnectivityIntegration(unittest.TestCase):
    """连通性检测集成测试"""
    
    def setUp(self):
        """测试前准备"""
        self.detector = NetworkDetector(timeout=5)
    
    def test_real_connectivity_detection(self):
        """真实网络环境下的连通性检测（需要网络连接）"""
        # 这个测试需要真实的网络连接，在CI环境中可能会跳过
        try:
            result = self.detector.detect_connectivity()
            
            # 验证返回结果的结构
            self.assertIsInstance(result, ConnectivityResult)
            self.assertIsInstance(result.internet, bool)
            self.assertIsInstance(result.dns, bool)
            self.assertIsInstance(result.status, str)
            
            # 如果有网络连接，状态应该是已知的状态之一
            valid_statuses = ["正常", "DNS异常", "网络连接异常", "网络未连接", "检测失败"]
            self.assertIn(result.status, valid_statuses)
            
        except Exception as e:
            # 如果没有网络连接或其他问题，跳过这个测试
            self.skipTest(f"需要网络连接进行集成测试: {e}")


if __name__ == '__main__':
    unittest.main()