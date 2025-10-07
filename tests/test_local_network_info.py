#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
本地网络信息收集功能测试
Local Network Information Collection Tests
"""

import unittest
from unittest.mock import patch, mock_open, MagicMock
import socket
import subprocess
from app.network_detector import NetworkDetector, NetworkInfo


class TestLocalNetworkInfo(unittest.TestCase):
    """本地网络信息收集测试类"""
    
    def setUp(self):
        """测试初始化"""
        self.detector = NetworkDetector(timeout=10)
    
    def test_get_local_ip_socket_method(self):
        """测试通过socket获取本地IP地址"""
        with patch('socket.socket') as mock_socket:
            # 模拟socket连接成功
            mock_sock = MagicMock()
            mock_sock.getsockname.return_value = ('192.168.1.100', 12345)
            mock_socket.return_value.__enter__.return_value = mock_sock
            
            result = self.detector.get_local_ip()
            
            self.assertEqual(result, '192.168.1.100')
            mock_sock.connect.assert_called_once_with(('8.8.8.8', 80))
    
    def test_get_local_ip_ip_command_method(self):
        """测试通过ip命令获取本地IP地址"""
        with patch('socket.socket') as mock_socket:
            # 模拟socket方法失败
            mock_socket.side_effect = Exception("Socket failed")
            
            with patch.object(self.detector, '_run_command') as mock_run:
                mock_run.return_value = "8.8.8.8 via 192.168.1.1 dev eth0 src 192.168.1.100"
                
                result = self.detector.get_local_ip()
                
                self.assertEqual(result, '192.168.1.100')
                mock_run.assert_called_with(['ip', 'route', 'get', '8.8.8.8'], timeout=5)
    
    def test_get_local_ip_hostname_method(self):
        """测试通过hostname命令获取本地IP地址"""
        with patch('socket.socket') as mock_socket:
            mock_socket.side_effect = Exception("Socket failed")
            
            with patch.object(self.detector, '_run_command') as mock_run:
                # 第一次调用ip route失败，第二次调用hostname成功
                mock_run.side_effect = [None, "192.168.1.100 10.0.0.1"]
                
                result = self.detector.get_local_ip()
                
                self.assertEqual(result, '192.168.1.100')
    
    def test_get_local_ip_failure(self):
        """测试获取本地IP地址失败的情况"""
        with patch('socket.socket') as mock_socket:
            mock_socket.side_effect = Exception("Socket failed")
            
            with patch.object(self.detector, '_run_command') as mock_run:
                mock_run.return_value = None
                
                result = self.detector.get_local_ip()
                
                self.assertIsNone(result)
    
    def test_get_gateway_ip_route_command(self):
        """测试通过ip route命令获取网关地址"""
        with patch.object(self.detector, '_run_command') as mock_run:
            mock_run.return_value = "default via 192.168.1.1 dev eth0 proto dhcp metric 100"
            
            result = self.detector.get_gateway_ip()
            
            self.assertEqual(result, '192.168.1.1')
            mock_run.assert_called_with(['ip', 'route', 'show', 'default'], timeout=5)
    
    def test_get_gateway_ip_route_n_command(self):
        """测试通过route -n命令获取网关地址"""
        with patch.object(self.detector, '_run_command') as mock_run:
            # 第一次ip route失败，第二次route -n成功
            mock_run.side_effect = [
                None,
                "Kernel IP routing table\n"
                "Destination     Gateway         Genmask         Flags Metric Ref    Use Iface\n"
                "0.0.0.0         192.168.1.1     0.0.0.0         UG    100    0        0 eth0"
            ]
            
            result = self.detector.get_gateway_ip()
            
            self.assertEqual(result, '192.168.1.1')
    
    def test_get_gateway_ip_proc_route(self):
        """测试通过/proc/net/route文件获取网关地址"""
        with patch.object(self.detector, '_run_command') as mock_run:
            mock_run.return_value = None
            
            # 模拟/proc/net/route文件内容
            proc_route_content = (
                "Iface\tDestination\tGateway \tFlags\tRefCnt\tUse\tMetric\tMask\t\tMTU\tWindow\tIRTT\n"
                "eth0\t00000000\t0101A8C0\t0003\t0\t0\t100\t00000000\t0\t0\t0\n"
                "eth0\t0001A8C0\t00000000\t0001\t0\t0\t100\tFFFFFF00\t0\t0\t0\n"
            )
            
            with patch('builtins.open', mock_open(read_data=proc_route_content)):
                result = self.detector.get_gateway_ip()
                
                self.assertEqual(result, '192.168.1.1')  # 0101A8C0 = 192.168.1.1
    
    def test_get_gateway_ip_failure(self):
        """测试获取网关地址失败的情况"""
        with patch.object(self.detector, '_run_command') as mock_run:
            mock_run.return_value = None
            
            with patch('builtins.open', side_effect=FileNotFoundError):
                result = self.detector.get_gateway_ip()
                
                self.assertIsNone(result)
    
    def test_get_dns_servers_resolv_conf(self):
        """测试从/etc/resolv.conf获取DNS服务器"""
        resolv_conf_content = (
            "# Generated by NetworkManager\n"
            "nameserver 192.168.1.1\n"
            "nameserver 8.8.8.8\n"
            "nameserver 2001:4860:4860::8888\n"
            "search local\n"
        )
        
        with patch('builtins.open', mock_open(read_data=resolv_conf_content)):
            result = self.detector.get_dns_servers()
            
            expected = ['192.168.1.1', '8.8.8.8', '2001:4860:4860::8888']
            self.assertEqual(result, expected)
    
    def test_get_dns_servers_systemd_resolve(self):
        """测试通过systemd-resolve获取DNS服务器"""
        with patch('builtins.open', side_effect=FileNotFoundError):
            with patch.object(self.detector, '_run_command') as mock_run:
                systemd_output = (
                    "Global\n"
                    "       LLMNR setting: yes\n"
                    "MulticastDNS setting: yes\n"
                    "  DNSOverTLS setting: no\n"
                    "      DNSSEC setting: no\n"
                    "    DNSSEC supported: no\n"
                    "          DNS Servers: 192.168.1.1\n"
                    "                       8.8.8.8\n"
                    "           DNS Domain: local\n"
                )
                mock_run.return_value = systemd_output
                
                result = self.detector.get_dns_servers()
                
                self.assertIn('192.168.1.1', result)
                self.assertIn('8.8.8.8', result)
    
    def test_get_dns_servers_nmcli(self):
        """测试通过nmcli获取DNS服务器"""
        with patch('builtins.open', side_effect=FileNotFoundError):
            with patch.object(self.detector, '_run_command') as mock_run:
                # 第一次systemd-resolve失败，第二次nmcli成功
                mock_run.side_effect = [
                    None,
                    "GENERAL.DEVICE:                         eth0\n"
                    "GENERAL.TYPE:                           ethernet\n"
                    "IP4.ADDRESS[1]:                         192.168.1.100/24\n"
                    "IP4.GATEWAY:                            192.168.1.1\n"
                    "IP4.DNS[1]:                             192.168.1.1\n"
                    "IP4.DNS[2]:                             8.8.8.8\n"
                ]
                
                result = self.detector.get_dns_servers()
                
                self.assertIn('192.168.1.1', result)
                self.assertIn('8.8.8.8', result)
    
    def test_get_dns_servers_empty(self):
        """测试获取DNS服务器为空的情况"""
        with patch('builtins.open', side_effect=FileNotFoundError):
            with patch.object(self.detector, '_run_command') as mock_run:
                mock_run.return_value = None
                
                result = self.detector.get_dns_servers()
                
                self.assertEqual(result, [])
    
    def test_get_local_network_info_success(self):
        """测试成功获取完整本地网络信息"""
        with patch.object(self.detector, 'get_local_ip') as mock_local_ip:
            with patch.object(self.detector, 'get_gateway_ip') as mock_gateway:
                with patch.object(self.detector, 'get_dns_servers') as mock_dns:
                    with patch.object(self.detector, '_get_default_interface') as mock_interface:
                        mock_local_ip.return_value = '192.168.1.100'
                        mock_gateway.return_value = '192.168.1.1'
                        mock_dns.return_value = ['192.168.1.1', '8.8.8.8']
                        mock_interface.return_value = 'eth0'
                        
                        result = self.detector.get_local_network_info()
                        
                        self.assertIsInstance(result, NetworkInfo)
                        self.assertEqual(result.local_ip, '192.168.1.100')
                        self.assertEqual(result.gateway, '192.168.1.1')
                        self.assertEqual(result.dns_servers, ['192.168.1.1', '8.8.8.8'])
                        self.assertEqual(result.interface, 'eth0')
                        self.assertIsNone(result.error_message)
    
    def test_get_local_network_info_failure(self):
        """测试获取本地网络信息失败的情况"""
        with patch.object(self.detector, 'get_local_ip') as mock_local_ip:
            mock_local_ip.side_effect = Exception("Network error")
            
            result = self.detector.get_local_network_info()
            
            self.assertIsInstance(result, NetworkInfo)
            self.assertIsNone(result.local_ip)
            self.assertIsNone(result.gateway)
            self.assertEqual(result.dns_servers, [])
            self.assertIsNone(result.interface)
            self.assertIsNotNone(result.error_message)
    
    def test_test_latency_success(self):
        """测试网络延迟测试成功"""
        with patch.object(self.detector, '_run_command') as mock_run:
            ping_output = (
                "PING www.baidu.com (220.181.38.148) 56(84) bytes of data.\n"
                "64 bytes from 220.181.38.148: icmp_seq=1 time=25.2 ms\n"
                "64 bytes from 220.181.38.148: icmp_seq=2 time=24.8 ms\n"
                "64 bytes from 220.181.38.148: icmp_seq=3 time=25.5 ms\n"
                "\n"
                "--- www.baidu.com ping statistics ---\n"
                "3 packets transmitted, 3 received, 0% packet loss, time 2003ms\n"
                "rtt min/avg/max/mdev = 24.8/25.2/25.5/0.3 ms\n"
            )
            mock_run.return_value = ping_output
            
            result = self.detector.test_latency('www.baidu.com', 3)
            
            self.assertEqual(result, 25.2)
            mock_run.assert_called_with(['ping', '-c', '3', '-W', '3', 'www.baidu.com'], timeout=10)
    
    def test_test_latency_alternative_format(self):
        """测试网络延迟测试的备用格式解析"""
        with patch.object(self.detector, '_run_command') as mock_run:
            ping_output = (
                "PING 8.8.8.8 (8.8.8.8) 56(84) bytes of data.\n"
                "64 bytes from 8.8.8.8: icmp_seq=1 time=15.2 ms\n"
            )
            mock_run.return_value = ping_output
            
            result = self.detector.test_latency('8.8.8.8', 1)
            
            self.assertEqual(result, 15.2)
    
    def test_test_latency_failure(self):
        """测试网络延迟测试失败"""
        with patch.object(self.detector, '_run_command') as mock_run:
            mock_run.return_value = None
            
            result = self.detector.test_latency('unreachable.host', 3)
            
            self.assertIsNone(result)
    
    def test_test_network_performance_success(self):
        """测试网络性能测试成功"""
        with patch.object(self.detector, 'test_latency') as mock_latency:
            with patch.object(self.detector, 'get_gateway_ip') as mock_gateway:
                mock_latency.side_effect = [25.2, 150.5, 2.1]  # baidu, google, gateway
                mock_gateway.return_value = '192.168.1.1'
                
                result = self.detector.test_network_performance()
                
                self.assertEqual(result.latency_baidu, 25.2)
                self.assertEqual(result.latency_google, 150.5)
                self.assertEqual(result.latency_gateway, 2.1)
                self.assertIsNone(result.error_message)
    
    def test_test_network_performance_no_gateway(self):
        """测试网络性能测试无网关的情况"""
        with patch.object(self.detector, 'test_latency') as mock_latency:
            with patch.object(self.detector, 'get_gateway_ip') as mock_gateway:
                mock_latency.side_effect = [25.2, 150.5]  # baidu, google
                mock_gateway.return_value = None
                
                result = self.detector.test_network_performance()
                
                self.assertEqual(result.latency_baidu, 25.2)
                self.assertEqual(result.latency_google, 150.5)
                self.assertIsNone(result.latency_gateway)
                self.assertIsNone(result.error_message)
    
    def test_test_network_performance_failure(self):
        """测试网络性能测试失败"""
        with patch.object(self.detector, 'test_latency') as mock_latency:
            mock_latency.side_effect = Exception("Network error")
            
            result = self.detector.test_network_performance()
            
            self.assertIsNone(result.latency_baidu)
            self.assertIsNone(result.latency_google)
            self.assertIsNone(result.latency_gateway)
            self.assertIsNotNone(result.error_message)
    
    def test_is_valid_local_ipv4(self):
        """测试本地IPv4地址验证"""
        # 有效的私有地址
        self.assertTrue(self.detector._is_valid_local_ipv4('192.168.1.1'))
        self.assertTrue(self.detector._is_valid_local_ipv4('10.0.0.1'))
        self.assertTrue(self.detector._is_valid_local_ipv4('172.16.0.1'))
        
        # 有效的公网地址
        self.assertTrue(self.detector._is_valid_local_ipv4('8.8.8.8'))
        self.assertTrue(self.detector._is_valid_local_ipv4('1.1.1.1'))
        
        # 无效的地址
        self.assertFalse(self.detector._is_valid_local_ipv4('127.0.0.1'))  # 回环地址
        self.assertFalse(self.detector._is_valid_local_ipv4('224.0.0.1'))  # 组播地址
        self.assertFalse(self.detector._is_valid_local_ipv4('0.0.0.0'))    # 无效地址
        self.assertFalse(self.detector._is_valid_local_ipv4('256.1.1.1'))  # 超出范围
        self.assertFalse(self.detector._is_valid_local_ipv4('192.168.1'))  # 格式错误
        self.assertFalse(self.detector._is_valid_local_ipv4('not.an.ip'))  # 非数字
    
    def test_is_valid_dns_ip(self):
        """测试DNS服务器IP地址验证"""
        # 有效的IPv4 DNS地址
        self.assertTrue(self.detector._is_valid_dns_ip('8.8.8.8'))
        self.assertTrue(self.detector._is_valid_dns_ip('192.168.1.1'))
        
        # 有效的IPv6 DNS地址
        self.assertTrue(self.detector._is_valid_dns_ip('2001:4860:4860::8888'))
        self.assertTrue(self.detector._is_valid_dns_ip('::1'))
        
        # 无效的地址
        self.assertFalse(self.detector._is_valid_dns_ip('256.1.1.1'))
        self.assertFalse(self.detector._is_valid_dns_ip('not.an.ip'))
        self.assertFalse(self.detector._is_valid_dns_ip(''))
    
    def test_get_default_interface_ip_route(self):
        """测试通过ip route获取默认接口"""
        with patch.object(self.detector, '_run_command') as mock_run:
            mock_run.return_value = "default via 192.168.1.1 dev eth0 proto dhcp metric 100"
            
            result = self.detector._get_default_interface()
            
            self.assertEqual(result, 'eth0')
    
    def test_get_default_interface_route_n(self):
        """测试通过route -n获取默认接口"""
        with patch.object(self.detector, '_run_command') as mock_run:
            mock_run.side_effect = [
                None,
                "Kernel IP routing table\n"
                "Destination     Gateway         Genmask         Flags Metric Ref    Use Iface\n"
                "0.0.0.0         192.168.1.1     0.0.0.0         UG    100    0        0 eth0"
            ]
            
            result = self.detector._get_default_interface()
            
            self.assertEqual(result, 'eth0')
    
    def test_get_default_interface_failure(self):
        """测试获取默认接口失败"""
        with patch.object(self.detector, '_run_command') as mock_run:
            mock_run.return_value = None
            
            result = self.detector._get_default_interface()
            
            self.assertIsNone(result)


if __name__ == '__main__':
    unittest.main()