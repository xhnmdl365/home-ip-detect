#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
公网IP和IPv6检测功能测试
Public IP and IPv6 Detection Tests
"""

import unittest
import sys
import os
from unittest.mock import patch, MagicMock
import socket
import requests

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.network_detector import NetworkDetector, PublicNetworkInfo


class TestPublicIPDetection(unittest.TestCase):
    """测试公网IP检测功能"""
    
    def setUp(self):
        """测试前准备"""
        self.detector = NetworkDetector(timeout=10)
    
    @patch('requests.get')
    def test_get_public_ip_v4_success(self, mock_get):
        """测试成功获取公网IPv4地址"""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = '203.0.113.1\n'  # 测试用公网IP
        mock_get.return_value = mock_response
        
        result = self.detector.get_public_ip_v4()
        
        self.assertEqual(result, '203.0.113.1')
        mock_get.assert_called()
    
    @patch('requests.get')
    def test_get_public_ip_v4_multiple_services_fallback(self, mock_get):
        """测试多个服务的回退机制"""
        # 第一个服务失败，第二个成功
        mock_get.side_effect = [
            requests.RequestException("Service unavailable"),
            MagicMock(status_code=200, text='198.51.100.1')
        ]
        
        result = self.detector.get_public_ip_v4()
        
        self.assertEqual(result, '198.51.100.1')
        self.assertEqual(mock_get.call_count, 2)
    
    @patch('requests.get')
    def test_get_public_ip_v4_all_services_fail(self, mock_get):
        """测试所有服务都失败的情况"""
        mock_get.side_effect = requests.RequestException("Network error")
        
        result = self.detector.get_public_ip_v4()
        
        self.assertIsNone(result)
    
    @patch('requests.get')
    def test_get_public_ip_v4_invalid_response(self, mock_get):
        """测试无效响应的处理"""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = '192.168.1.1'  # 私有IP，应该被拒绝
        mock_get.return_value = mock_response
        
        result = self.detector.get_public_ip_v4()
        
        self.assertIsNone(result)
    
    def test_is_valid_ipv4_valid_addresses(self):
        """测试有效IPv4地址验证"""
        valid_ips = [
            '203.0.113.1',
            '198.51.100.1',
            '8.8.8.8',
            '1.1.1.1'
        ]
        
        for ip in valid_ips:
            with self.subTest(ip=ip):
                self.assertTrue(self.detector._is_valid_ipv4(ip))
    
    def test_is_valid_ipv4_invalid_addresses(self):
        """测试无效IPv4地址验证"""
        invalid_ips = [
            '192.168.1.1',    # 私有地址
            '10.0.0.1',       # 私有地址
            '172.16.0.1',     # 私有地址
            '127.0.0.1',      # 回环地址
            '224.0.0.1',      # 组播地址
            '256.1.1.1',      # 超出范围
            '1.2.3',          # 格式错误
            'not.an.ip',      # 非数字
            ''                # 空字符串
        ]
        
        for ip in invalid_ips:
            with self.subTest(ip=ip):
                self.assertFalse(self.detector._is_valid_ipv4(ip))


class TestIPv6Detection(unittest.TestCase):
    """测试IPv6检测功能"""
    
    def setUp(self):
        """测试前准备"""
        self.detector = NetworkDetector(timeout=10)
    
    def test_test_ipv6_connectivity_success(self):
        """测试IPv6连通性检测成功"""
        with patch.object(self.detector, '_test_ipv6_socket_connection', return_value=True):
            result = self.detector._test_ipv6_connectivity()
            self.assertTrue(result)
    
    def test_test_ipv6_connectivity_failure(self):
        """测试IPv6连通性检测失败"""
        with patch.object(self.detector, '_test_ipv6_socket_connection', return_value=False):
            result = self.detector._test_ipv6_connectivity()
            self.assertFalse(result)
    
    def test_test_ipv6_socket_connection_success(self):
        """测试IPv6 Socket连接成功"""
        with patch('socket.socket') as mock_socket:
            mock_sock = MagicMock()
            mock_socket.return_value = mock_sock
            mock_sock.connect_ex.return_value = 0  # 连接成功
            
            result = self.detector._test_ipv6_socket_connection('2001:4860:4860::8888', 53)
            
            self.assertTrue(result)
            mock_socket.assert_called_with(socket.AF_INET6, socket.SOCK_STREAM)
            mock_sock.connect_ex.assert_called_with(('2001:4860:4860::8888', 53))
    
    def test_test_ipv6_socket_connection_failure(self):
        """测试IPv6 Socket连接失败"""
        with patch('socket.socket') as mock_socket:
            mock_sock = MagicMock()
            mock_socket.return_value = mock_sock
            mock_sock.connect_ex.return_value = 1  # 连接失败
            
            result = self.detector._test_ipv6_socket_connection('2001:4860:4860::8888', 53)
            
            self.assertFalse(result)
    
    def test_test_ipv6_socket_connection_exception(self):
        """测试IPv6 Socket连接异常"""
        with patch('socket.socket', side_effect=socket.error("IPv6 not supported")):
            result = self.detector._test_ipv6_socket_connection('2001:4860:4860::8888', 53)
            self.assertFalse(result)
    
    @patch('requests.get')
    def test_get_public_ipv6_address_success(self, mock_get):
        """测试成功获取公网IPv6地址"""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = '2001:db8::1\n'
        mock_get.return_value = mock_response
        
        result = self.detector._get_public_ipv6_address()
        
        self.assertEqual(result, '2001:db8::1')
    
    @patch('requests.get')
    def test_get_public_ipv6_address_failure(self, mock_get):
        """测试获取公网IPv6地址失败"""
        mock_get.side_effect = requests.RequestException("Network error")
        
        result = self.detector._get_public_ipv6_address()
        
        self.assertIsNone(result)
    
    def test_check_local_ipv6_interface_success(self):
        """测试检查本地IPv6接口成功"""
        mock_output = """
2: eth0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 qdisc pfifo_fast state UP group default qlen 1000
    inet6 2001:db8::2/64 scope global 
       valid_lft forever preferred_lft forever
    inet6 fe80::a00:27ff:fe4e:66a1/64 scope link 
       valid_lft forever preferred_lft forever
"""
        
        with patch.object(self.detector, '_run_command', return_value=mock_output):
            result = self.detector._check_local_ipv6_interface()
            self.assertEqual(result, '2001:db8::2')
    
    def test_check_local_ipv6_interface_no_global_address(self):
        """测试没有全局IPv6地址的情况"""
        mock_output = """
2: eth0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 qdisc pfifo_fast state UP group default qlen 1000
    inet6 fe80::a00:27ff:fe4e:66a1/64 scope link 
       valid_lft forever preferred_lft forever
"""
        
        with patch.object(self.detector, '_run_command', return_value=mock_output):
            result = self.detector._check_local_ipv6_interface()
            self.assertIsNone(result)
    
    def test_get_ipv6_info_full_support(self):
        """测试完整IPv6支持的情况"""
        with patch.object(self.detector, '_test_ipv6_connectivity', return_value=True), \
             patch.object(self.detector, '_get_public_ipv6_address', return_value='2001:db8::1'):
            
            result = self.detector.get_ipv6_info()
            
            self.assertTrue(result['supported'])
            self.assertTrue(result['connectivity'])
            self.assertEqual(result['address'], '2001:db8::1')
            self.assertIsNone(result['error_message'])
    
    def test_get_ipv6_info_local_only(self):
        """测试仅本地IPv6支持的情况"""
        with patch.object(self.detector, '_test_ipv6_connectivity', return_value=False), \
             patch.object(self.detector, '_check_local_ipv6_interface', return_value='2001:db8::2'):
            
            result = self.detector.get_ipv6_info()
            
            self.assertTrue(result['supported'])
            self.assertFalse(result['connectivity'])
            self.assertEqual(result['address'], '2001:db8::2')
    
    def test_get_ipv6_info_no_support(self):
        """测试不支持IPv6的情况"""
        with patch.object(self.detector, '_test_ipv6_connectivity', return_value=False), \
             patch.object(self.detector, '_check_local_ipv6_interface', return_value=None):
            
            result = self.detector.get_ipv6_info()
            
            self.assertFalse(result['supported'])
            self.assertFalse(result['connectivity'])
            self.assertIsNone(result['address'])
    
    def test_get_ipv6_info_exception_handling(self):
        """测试IPv6信息获取异常处理"""
        with patch.object(self.detector, '_test_ipv6_connectivity', side_effect=Exception("Test error")):
            
            result = self.detector.get_ipv6_info()
            
            self.assertFalse(result['supported'])
            self.assertEqual(result['error_message'], "Test error")


class TestNATDetection(unittest.TestCase):
    """测试NAT检测功能"""
    
    def setUp(self):
        """测试前准备"""
        self.detector = NetworkDetector(timeout=10)
    
    def test_detect_nat_status_no_public_ip(self):
        """测试无公网IP的NAT检测"""
        result = self.detector._detect_nat_status(None)
        self.assertTrue(result)  # 无公网IP，假设在NAT后面
    
    def test_detect_nat_status_behind_nat(self):
        """测试在NAT后面的情况"""
        with patch.object(self.detector, '_get_all_local_ips', return_value=['192.168.1.100', '10.0.0.1']):
            result = self.detector._detect_nat_status('203.0.113.1')
            self.assertTrue(result)  # 公网IP不在本地IP列表中
    
    def test_detect_nat_status_direct_connection(self):
        """测试直连（不在NAT后面）的情况"""
        with patch.object(self.detector, '_get_all_local_ips', return_value=['203.0.113.1', '192.168.1.100']):
            result = self.detector._detect_nat_status('203.0.113.1')
            self.assertFalse(result)  # 公网IP在本地IP列表中
    
    def test_detect_nat_status_exception(self):
        """测试NAT检测异常处理"""
        with patch.object(self.detector, '_get_all_local_ips', side_effect=Exception("Command failed")):
            result = self.detector._detect_nat_status('203.0.113.1')
            self.assertTrue(result)  # 出错时假设在NAT后面
    
    def test_get_all_local_ips_success(self):
        """测试获取本地IP地址成功"""
        mock_output = """
1: lo: <LOOPBACK,UP,LOWER_UP> mtu 65536 qdisc noqueue state UNKNOWN group default qlen 1000
    inet 127.0.0.1/8 scope host lo
2: eth0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 qdisc pfifo_fast state UP group default qlen 1000
    inet 192.168.1.100/24 brd 192.168.1.255 scope global eth0
    inet 203.0.113.1/24 brd 203.0.113.255 scope global eth0:1
"""
        
        with patch.object(self.detector, '_run_command', return_value=mock_output):
            result = self.detector._get_all_local_ips()
            
            expected_ips = ['192.168.1.100', '203.0.113.1']
            self.assertEqual(sorted(result), sorted(expected_ips))
    
    def test_get_all_local_ips_command_failure(self):
        """测试获取本地IP地址命令失败"""
        with patch.object(self.detector, '_run_command', return_value=None):
            result = self.detector._get_all_local_ips()
            self.assertEqual(result, [])


class TestPublicNetworkInfo(unittest.TestCase):
    """测试公网网络信息整合功能"""
    
    def setUp(self):
        """测试前准备"""
        self.detector = NetworkDetector(timeout=10)
    
    def test_get_public_network_info_full_connectivity(self):
        """测试完整公网连接的情况"""
        with patch.object(self.detector, 'get_public_ip_v4', return_value='203.0.113.1'), \
             patch.object(self.detector, 'get_ipv6_info', return_value={
                 'supported': True,
                 'address': '2001:db8::1',
                 'connectivity': True
             }), \
             patch.object(self.detector, '_detect_nat_status', return_value=False):
            
            result = self.detector.get_public_network_info()
            
            self.assertIsInstance(result, PublicNetworkInfo)
            self.assertEqual(result.ipv4, '203.0.113.1')
            self.assertEqual(result.ipv6, '2001:db8::1')
            self.assertTrue(result.ipv6_supported)
            self.assertFalse(result.behind_nat)
            self.assertIsNone(result.error_message)
    
    def test_get_public_network_info_ipv4_only(self):
        """测试仅IPv4连接的情况"""
        with patch.object(self.detector, 'get_public_ip_v4', return_value='203.0.113.1'), \
             patch.object(self.detector, 'get_ipv6_info', return_value={
                 'supported': False,
                 'address': None,
                 'connectivity': False
             }), \
             patch.object(self.detector, '_detect_nat_status', return_value=True):
            
            result = self.detector.get_public_network_info()
            
            self.assertEqual(result.ipv4, '203.0.113.1')
            self.assertIsNone(result.ipv6)
            self.assertFalse(result.ipv6_supported)
            self.assertTrue(result.behind_nat)
    
    def test_get_public_network_info_no_connectivity(self):
        """测试无公网连接的情况"""
        with patch.object(self.detector, 'get_public_ip_v4', return_value=None), \
             patch.object(self.detector, 'get_ipv6_info', return_value={
                 'supported': False,
                 'address': None,
                 'connectivity': False
             }), \
             patch.object(self.detector, '_detect_nat_status', return_value=True):
            
            result = self.detector.get_public_network_info()
            
            self.assertIsNone(result.ipv4)
            self.assertIsNone(result.ipv6)
            self.assertFalse(result.ipv6_supported)
            self.assertTrue(result.behind_nat)
    
    def test_get_public_network_info_exception_handling(self):
        """测试公网网络信息获取异常处理"""
        with patch.object(self.detector, 'get_public_ip_v4', side_effect=Exception("Network error")):
            
            result = self.detector.get_public_network_info()
            
            self.assertIsNone(result.ipv4)
            self.assertIsNone(result.ipv6)
            self.assertFalse(result.ipv6_supported)
            self.assertTrue(result.behind_nat)
            self.assertEqual(result.error_message, "Network error")


class TestPublicIPIntegration(unittest.TestCase):
    """公网IP和IPv6检测集成测试"""
    
    def setUp(self):
        """测试前准备"""
        self.detector = NetworkDetector(timeout=5)
    
    def test_real_public_ip_detection(self):
        """真实环境下的公网IP检测（需要网络连接）"""
        try:
            # 测试IPv4公网IP检测
            ipv4 = self.detector.get_public_ip_v4()
            if ipv4:
                self.assertTrue(self.detector._is_valid_ipv4(ipv4))
            
            # 测试IPv6信息获取
            ipv6_info = self.detector.get_ipv6_info()
            self.assertIsInstance(ipv6_info, dict)
            self.assertIn('supported', ipv6_info)
            self.assertIn('connectivity', ipv6_info)
            
            # 测试完整公网信息
            public_info = self.detector.get_public_network_info()
            self.assertIsInstance(public_info, PublicNetworkInfo)
            
        except Exception as e:
            self.skipTest(f"需要网络连接进行集成测试: {e}")


if __name__ == '__main__':
    unittest.main()