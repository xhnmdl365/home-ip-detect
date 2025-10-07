#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
网络检测器基础结构测试
Basic NetworkDetector Structure Tests
"""

import unittest
import sys
import os

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.network_detector import (
    NetworkDetector,
    DetectionResult,
    ConnectivityResult,
    NetworkInfo,
    PublicNetworkInfo,
    PerformanceInfo
)


class TestNetworkDetectorBasic(unittest.TestCase):
    """测试NetworkDetector基础结构"""
    
    def setUp(self):
        """测试前准备"""
        self.detector = NetworkDetector(timeout=10)
    
    def test_detector_initialization(self):
        """测试检测器初始化"""
        self.assertEqual(self.detector.timeout, 10)
        self.assertIsInstance(self.detector.test_hosts, dict)
        self.assertIn('baidu', self.detector.test_hosts)
        self.assertIn('google', self.detector.test_hosts)
    
    def test_data_structures(self):
        """测试数据结构定义"""
        # 测试ConnectivityResult
        conn_result = ConnectivityResult(
            internet=True,
            dns=True,
            status="正常"
        )
        self.assertTrue(conn_result.internet)
        self.assertTrue(conn_result.dns)
        self.assertEqual(conn_result.status, "正常")
        
        # 测试NetworkInfo
        net_info = NetworkInfo(
            local_ip="192.168.1.100",
            gateway="192.168.1.1",
            dns_servers=["192.168.1.1", "8.8.8.8"],
            interface="eth0"
        )
        self.assertEqual(net_info.local_ip, "192.168.1.100")
        self.assertEqual(len(net_info.dns_servers), 2)
        
        # 测试PublicNetworkInfo
        pub_info = PublicNetworkInfo(
            ipv4="123.456.789.012",
            ipv6=None,
            ipv6_supported=False,
            behind_nat=True
        )
        self.assertEqual(pub_info.ipv4, "123.456.789.012")
        self.assertFalse(pub_info.ipv6_supported)
        
        # 测试PerformanceInfo
        perf_info = PerformanceInfo(
            latency_baidu=25.0,
            latency_google=150.0,
            latency_gateway=2.0
        )
        self.assertEqual(perf_info.latency_baidu, 25.0)
    
    def test_detection_result_serialization(self):
        """测试检测结果序列化"""
        # 创建完整的检测结果
        result = DetectionResult(
            timestamp="2025-01-08T10:30:00",
            connectivity=ConnectivityResult(
                internet=True,
                dns=True,
                status="正常"
            ),
            network_info=NetworkInfo(
                local_ip="192.168.1.100",
                gateway="192.168.1.1",
                dns_servers=["192.168.1.1"],
                interface="eth0"
            ),
            public_network=PublicNetworkInfo(
                ipv4="123.456.789.012",
                ipv6=None,
                ipv6_supported=False,
                behind_nat=True
            ),
            performance=PerformanceInfo(
                latency_baidu=25.0,
                latency_google=150.0,
                latency_gateway=2.0
            )
        )
        
        # 测试转换为字典
        result_dict = result.to_dict()
        self.assertIsInstance(result_dict, dict)
        self.assertEqual(result_dict['timestamp'], "2025-01-08T10:30:00")
        self.assertTrue(result_dict['connectivity']['internet'])
        
        # 测试转换为JSON
        result_json = result.to_json()
        self.assertIsInstance(result_json, str)
        self.assertIn("2025-01-08T10:30:00", result_json)
    
    def test_local_network_methods_implemented(self):
        """测试本地网络方法已实现"""
        # 这些方法现在应该返回结果而不是抛出NotImplementedError异常
        
        # get_local_ip 应该返回字符串或None
        result = self.detector.get_local_ip()
        self.assertTrue(result is None or isinstance(result, str))
        
        # get_gateway_ip 应该返回字符串或None
        result = self.detector.get_gateway_ip()
        self.assertTrue(result is None or isinstance(result, str))
        
        # get_dns_servers 应该返回列表
        result = self.detector.get_dns_servers()
        self.assertIsInstance(result, list)
        
        # get_local_network_info 应该返回NetworkInfo
        result = self.detector.get_local_network_info()
        self.assertIsInstance(result, NetworkInfo)
        
        # test_latency 应该返回浮点数或None
        result = self.detector.test_latency('8.8.8.8', 1)
        self.assertTrue(result is None or isinstance(result, float))
        
        # test_network_performance 应该返回PerformanceInfo
        result = self.detector.test_network_performance()
        self.assertIsInstance(result, PerformanceInfo)
    
    def test_detect_connectivity_implemented(self):
        """测试detect_connectivity方法已实现"""
        # 这个方法现在应该返回ConnectivityResult而不是抛出异常
        result = self.detector.detect_connectivity()
        self.assertIsInstance(result, ConnectivityResult)
    
    def test_helper_methods(self):
        """测试辅助方法"""
        # 测试_test_socket_connection方法存在
        self.assertTrue(hasattr(self.detector, '_test_socket_connection'))
        self.assertTrue(callable(getattr(self.detector, '_test_socket_connection')))
        
        # 测试_run_command方法存在
        self.assertTrue(hasattr(self.detector, '_run_command'))
        self.assertTrue(callable(getattr(self.detector, '_run_command')))


if __name__ == '__main__':
    unittest.main()