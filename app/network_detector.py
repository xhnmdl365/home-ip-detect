#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
网络检测核心模块
Network Detection Core Module
"""

import socket
import subprocess
import time
from datetime import datetime
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
import json
import requests


@dataclass
class ConnectivityResult:
    """网络连通性检测结果"""
    internet: bool
    dns: bool
    status: str
    error_message: Optional[str] = None


@dataclass
class NetworkInfo:
    """本地网络信息"""
    local_ip: Optional[str]
    gateway: Optional[str]
    dns_servers: List[str]
    interface: Optional[str]
    error_message: Optional[str] = None


@dataclass
class PublicNetworkInfo:
    """公网网络信息"""
    ipv4: Optional[str]
    ipv6: Optional[str]
    ipv6_supported: bool
    behind_nat: bool
    error_message: Optional[str] = None


@dataclass
class PerformanceInfo:
    """网络性能信息"""
    latency_baidu: Optional[float]
    latency_google: Optional[float]
    latency_gateway: Optional[float]
    error_message: Optional[str] = None


@dataclass
class DetectionResult:
    """完整的网络检测结果"""
    timestamp: str
    connectivity: ConnectivityResult
    network_info: NetworkInfo
    public_network: PublicNetworkInfo
    performance: PerformanceInfo
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return asdict(self)
    
    def to_json(self) -> str:
        """转换为JSON格式"""
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)


class NetworkDetector:
    """网络检测器主类"""
    
    def __init__(self, timeout: int = 30):
        """
        初始化网络检测器
        
        Args:
            timeout: 检测超时时间（秒）
        """
        self.timeout = timeout
        self.test_hosts = {
            'baidu': 'www.baidu.com',
            'google': 'www.google.com',
            'dns_primary': '8.8.8.8',
            'dns_secondary': '1.1.1.1'
        }
    
    def detect_all(self) -> DetectionResult:
        """
        执行完整的网络检测
        
        Returns:
            DetectionResult: 完整的检测结果
        """
        timestamp = datetime.now().isoformat()
        
        # 执行各项检测
        connectivity = self.detect_connectivity()
        network_info = self.get_local_network_info()
        public_network = self.get_public_network_info()
        performance = self.test_network_performance()
        
        return DetectionResult(
            timestamp=timestamp,
            connectivity=connectivity,
            network_info=network_info,
            public_network=public_network,
            performance=performance
        )
    
    def detect_connectivity(self) -> ConnectivityResult:
        """
        检测网络连通性
        
        Returns:
            ConnectivityResult: 连通性检测结果
        """
        try:
            # 检测DNS解析功能
            dns_working = self._test_dns_resolution()
            
            # 检测互联网连通性
            internet_working = self._test_internet_connectivity()
            
            # 判断网络连通状态
            if internet_working and dns_working:
                status = "正常"
            elif internet_working and not dns_working:
                status = "DNS异常"
            elif not internet_working and dns_working:
                status = "网络连接异常"
            else:
                status = "网络未连接"
            
            return ConnectivityResult(
                internet=internet_working,
                dns=dns_working,
                status=status
            )
            
        except Exception as e:
            return ConnectivityResult(
                internet=False,
                dns=False,
                status="检测失败",
                error_message=str(e)
            )
    
    def get_public_ip_v4(self) -> Optional[str]:
        """
        获取公网IPv4地址
        
        Returns:
            str: 公网IPv4地址，如果无法获取则返回None
        """
        # 多个公网IP检测服务，提高成功率
        ip_services = [
            'https://ipv4.icanhazip.com',
            'https://api.ipify.org',
            'https://ipv4.ident.me',
            'https://checkip.amazonaws.com',
            'https://myexternalip.com/raw'
        ]
        
        for service_url in ip_services:
            try:
                import requests
                response = requests.get(service_url, timeout=10)
                if response.status_code == 200:
                    ip = response.text.strip()
                    # 验证IP地址格式
                    if self._is_valid_ipv4(ip):
                        return ip
            except Exception:
                continue
        
        return None
    
    def get_ipv6_info(self) -> Dict[str, Any]:
        """
        获取IPv6连通性和地址信息
        
        Returns:
            dict: IPv6相关信息，包含supported, address, connectivity等字段
        """
        ipv6_info = {
            'supported': False,
            'address': None,
            'connectivity': False,
            'error_message': None
        }
        
        try:
            # 检测IPv6连通性
            ipv6_connectivity = self._test_ipv6_connectivity()
            ipv6_info['connectivity'] = ipv6_connectivity
            
            if ipv6_connectivity:
                # 获取IPv6地址
                ipv6_address = self._get_public_ipv6_address()
                ipv6_info['address'] = ipv6_address
                ipv6_info['supported'] = True
            else:
                # 检查本地是否有IPv6接口
                local_ipv6 = self._check_local_ipv6_interface()
                if local_ipv6:
                    ipv6_info['supported'] = True
                    ipv6_info['address'] = local_ipv6
                    
        except Exception as e:
            ipv6_info['error_message'] = str(e)
        
        return ipv6_info
    
    def get_public_network_info(self) -> PublicNetworkInfo:
        """
        获取公网网络信息
        
        Returns:
            PublicNetworkInfo: 公网网络信息
        """
        try:
            # 获取公网IPv4地址
            public_ipv4 = self.get_public_ip_v4()
            
            # 获取IPv6信息
            ipv6_info = self.get_ipv6_info()
            
            # 检测NAT状态
            behind_nat = self._detect_nat_status(public_ipv4)
            
            return PublicNetworkInfo(
                ipv4=public_ipv4,
                ipv6=ipv6_info.get('address'),
                ipv6_supported=ipv6_info.get('supported', False),
                behind_nat=behind_nat
            )
            
        except Exception as e:
            return PublicNetworkInfo(
                ipv4=None,
                ipv6=None,
                ipv6_supported=False,
                behind_nat=True,  # 默认假设在NAT后面
                error_message=str(e)
            )
    
    def get_local_ip(self) -> Optional[str]:
        """
        获取本机IP地址
        
        Returns:
            str: 本机IP地址，如果无法获取则返回None
        """
        try:
            # 方法1: 通过连接外部地址获取本地IP（推荐方法）
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                # 连接到一个外部地址（不会实际发送数据）
                s.connect(('8.8.8.8', 80))
                local_ip = s.getsockname()[0]
                return local_ip
        except Exception:
            pass
        
        try:
            # 方法2: 使用ip命令获取默认路由接口的IP
            output = self._run_command(['ip', 'route', 'get', '8.8.8.8'], timeout=5)
            if output:
                lines = output.split('\n')
                for line in lines:
                    if 'src' in line:
                        parts = line.split()
                        src_index = parts.index('src')
                        if src_index + 1 < len(parts):
                            return parts[src_index + 1]
        except Exception:
            pass
        
        try:
            # 方法3: 使用hostname -I命令
            output = self._run_command(['hostname', '-I'], timeout=5)
            if output:
                # 取第一个IP地址
                ips = output.split()
                for ip in ips:
                    if self._is_valid_local_ipv4(ip):
                        return ip
        except Exception:
            pass
        
        return None
    
    def get_gateway_ip(self) -> Optional[str]:
        """
        获取默认网关地址
        
        Returns:
            str: 网关IP地址，如果无法获取则返回None
        """
        try:
            # 方法1: 使用ip route命令获取默认网关
            output = self._run_command(['ip', 'route', 'show', 'default'], timeout=5)
            if output:
                lines = output.split('\n')
                for line in lines:
                    if 'default via' in line:
                        parts = line.split()
                        via_index = parts.index('via')
                        if via_index + 1 < len(parts):
                            gateway_ip = parts[via_index + 1]
                            if self._is_valid_local_ipv4(gateway_ip):
                                return gateway_ip
        except Exception:
            pass
        
        try:
            # 方法2: 使用route命令
            output = self._run_command(['route', '-n'], timeout=5)
            if output:
                lines = output.split('\n')
                for line in lines:
                    parts = line.split()
                    if len(parts) >= 8 and parts[0] == '0.0.0.0':
                        gateway_ip = parts[1]
                        if self._is_valid_local_ipv4(gateway_ip):
                            return gateway_ip
        except Exception:
            pass
        
        try:
            # 方法3: 解析/proc/net/route文件
            with open('/proc/net/route', 'r') as f:
                lines = f.readlines()
                for line in lines[1:]:  # 跳过标题行
                    parts = line.split()
                    if len(parts) >= 3 and parts[1] == '00000000':  # 默认路由
                        # 网关地址是十六进制，需要转换
                        gateway_hex = parts[2]
                        if len(gateway_hex) == 8:
                            # 转换为IP地址（小端序）
                            gateway_bytes = [
                                int(gateway_hex[6:8], 16),
                                int(gateway_hex[4:6], 16),
                                int(gateway_hex[2:4], 16),
                                int(gateway_hex[0:2], 16)
                            ]
                            gateway_ip = '.'.join(map(str, gateway_bytes))
                            if self._is_valid_local_ipv4(gateway_ip):
                                return gateway_ip
        except Exception:
            pass
        
        return None
    
    def get_dns_servers(self) -> List[str]:
        """
        获取DNS服务器配置
        
        Returns:
            List[str]: DNS服务器地址列表
        """
        dns_servers = []
        
        try:
            # 方法1: 读取/etc/resolv.conf文件
            with open('/etc/resolv.conf', 'r') as f:
                lines = f.readlines()
                for line in lines:
                    line = line.strip()
                    if line.startswith('nameserver'):
                        parts = line.split()
                        if len(parts) >= 2:
                            dns_ip = parts[1]
                            # 验证IP地址格式
                            if self._is_valid_dns_ip(dns_ip):
                                dns_servers.append(dns_ip)
        except Exception:
            pass
        
        try:
            # 方法2: 使用systemd-resolve命令（适用于使用systemd的系统）
            output = self._run_command(['systemd-resolve', '--status'], timeout=5)
            if output:
                lines = output.split('\n')
                in_dns_section = False
                for line in lines:
                    line = line.strip()
                    if 'DNS Servers:' in line:
                        in_dns_section = True
                        # 检查同一行是否有DNS服务器
                        parts = line.split('DNS Servers:')
                        if len(parts) > 1 and parts[1].strip():
                            dns_ip = parts[1].strip()
                            if self._is_valid_dns_ip(dns_ip):
                                dns_servers.append(dns_ip)
                    elif in_dns_section and line and not line.startswith('DNS'):
                        # 处理多行DNS服务器
                        dns_ip = line.strip()
                        if self._is_valid_dns_ip(dns_ip):
                            dns_servers.append(dns_ip)
                        else:
                            in_dns_section = False
        except Exception:
            pass
        
        try:
            # 方法3: 使用nmcli命令（NetworkManager）
            output = self._run_command(['nmcli', 'dev', 'show'], timeout=5)
            if output:
                lines = output.split('\n')
                for line in lines:
                    if 'IP4.DNS' in line or 'IP6.DNS' in line:
                        parts = line.split(':')
                        if len(parts) >= 2:
                            dns_ip = parts[1].strip()
                            if self._is_valid_dns_ip(dns_ip):
                                dns_servers.append(dns_ip)
        except Exception:
            pass
        
        # 去重并保持顺序
        unique_dns = []
        for dns in dns_servers:
            if dns not in unique_dns:
                unique_dns.append(dns)
        
        return unique_dns
    
    def get_local_network_info(self) -> NetworkInfo:
        """
        获取本地网络配置信息
        
        Returns:
            NetworkInfo: 本地网络信息
        """
        try:
            # 获取本机IP地址
            local_ip = self.get_local_ip()
            
            # 获取网关地址
            gateway = self.get_gateway_ip()
            
            # 获取DNS服务器
            dns_servers = self.get_dns_servers()
            
            # 获取网络接口名称
            interface = self._get_default_interface()
            
            return NetworkInfo(
                local_ip=local_ip,
                gateway=gateway,
                dns_servers=dns_servers,
                interface=interface
            )
            
        except Exception as e:
            return NetworkInfo(
                local_ip=None,
                gateway=None,
                dns_servers=[],
                interface=None,
                error_message=str(e)
            )
    
    def test_latency(self, host: str, count: int = 3) -> Optional[float]:
        """
        测试到指定主机的网络延迟
        
        Args:
            host: 目标主机地址
            count: ping次数
            
        Returns:
            float: 平均延迟时间（毫秒），如果测试失败则返回None
        """
        try:
            # 使用ping命令测试延迟
            command = ['ping', '-c', str(count), '-W', '3', host]
            output = self._run_command(command, timeout=10)
            
            if output:
                lines = output.split('\n')
                for line in lines:
                    # 查找包含统计信息的行
                    if 'rtt min/avg/max/mdev' in line or 'round-trip min/avg/max' in line:
                        # 解析延迟统计信息
                        parts = line.split('=')
                        if len(parts) >= 2:
                            stats = parts[1].strip().split('/')
                            if len(stats) >= 2:
                                # 返回平均延迟时间
                                avg_latency = float(stats[1])
                                return avg_latency
                    
                    # 备用解析方法：查找包含时间的行
                    elif 'time=' in line:
                        # 从ping输出中提取时间
                        time_part = line.split('time=')[1].split()[0]
                        try:
                            return float(time_part)
                        except ValueError:
                            continue
            
            return None
            
        except Exception:
            return None
    
    def test_network_performance(self) -> PerformanceInfo:
        """
        测试网络性能
        
        Returns:
            PerformanceInfo: 网络性能信息
        """
        try:
            # 测试到百度的延迟
            latency_baidu = self.test_latency(self.test_hosts['baidu'])
            
            # 测试到Google的延迟
            latency_google = self.test_latency(self.test_hosts['google'])
            
            # 测试到网关的延迟
            gateway_ip = self.get_gateway_ip()
            latency_gateway = None
            if gateway_ip:
                latency_gateway = self.test_latency(gateway_ip)
            
            return PerformanceInfo(
                latency_baidu=latency_baidu,
                latency_google=latency_google,
                latency_gateway=latency_gateway
            )
            
        except Exception as e:
            return PerformanceInfo(
                latency_baidu=None,
                latency_google=None,
                latency_gateway=None,
                error_message=str(e)
            )
    
    def _test_dns_resolution(self) -> bool:
        """
        测试DNS解析功能
        
        Returns:
            bool: DNS解析是否正常工作
        """
        test_domains = [
            self.test_hosts['baidu'],
            self.test_hosts['google']
        ]
        
        for domain in test_domains:
            try:
                # 尝试解析域名
                socket.gethostbyname(domain)
                return True
            except (socket.gaierror, socket.herror, OSError):
                continue
        
        # 如果所有域名都解析失败，再测试直接连接DNS服务器
        return self._test_dns_server_connectivity()
    
    def _test_dns_server_connectivity(self) -> bool:
        """
        测试DNS服务器连通性
        
        Returns:
            bool: DNS服务器是否可达
        """
        dns_servers = [
            self.test_hosts['dns_primary'],
            self.test_hosts['dns_secondary']
        ]
        
        for dns_server in dns_servers:
            if self._test_socket_connection(dns_server, 53, timeout=3.0):
                return True
        
        return False
    
    def _test_internet_connectivity(self) -> bool:
        """
        测试互联网连通性
        
        Returns:
            bool: 互联网连接是否正常
        """
        # 测试多个知名网站的HTTP连接
        test_targets = [
            ('www.baidu.com', 80),
            ('www.baidu.com', 443),
            ('www.google.com', 80),
            ('www.google.com', 443),
            ('8.8.8.8', 53),  # Google DNS
            ('1.1.1.1', 53)   # Cloudflare DNS
        ]
        
        successful_connections = 0
        
        for host, port in test_targets:
            if self._test_socket_connection(host, port, timeout=5.0):
                successful_connections += 1
                # 如果至少有2个连接成功，认为互联网连通
                if successful_connections >= 2:
                    return True
        
        return False
    
    def _run_command(self, command: List[str], timeout: Optional[int] = None) -> Optional[str]:
        """
        执行系统命令的辅助方法
        
        Args:
            command: 要执行的命令列表
            timeout: 超时时间，如果为None则使用默认超时
            
        Returns:
            str: 命令输出，如果执行失败则返回None
        """
        try:
            if timeout is None:
                timeout = self.timeout
            
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False
            )
            
            if result.returncode == 0:
                return result.stdout.strip()
            else:
                return None
                
        except (subprocess.TimeoutExpired, subprocess.SubprocessError, OSError):
            return None
    
    def _test_socket_connection(self, host: str, port: int, timeout: float = 5.0) -> bool:
        """
        测试Socket连接的辅助方法
        
        Args:
            host: 目标主机
            port: 目标端口
            timeout: 连接超时时间
            
        Returns:
            bool: 连接是否成功
        """
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(timeout)
            result = sock.connect_ex((host, port))
            sock.close()
            return result == 0
        except (socket.error, OSError):
            return False
    
    def _is_valid_ipv4(self, ip: str) -> bool:
        """
        验证IPv4地址格式
        
        Args:
            ip: IP地址字符串
            
        Returns:
            bool: 是否为有效的IPv4地址
        """
        try:
            parts = ip.split('.')
            if len(parts) != 4:
                return False
            
            for part in parts:
                num = int(part)
                if num < 0 or num > 255:
                    return False
            
            # 排除私有地址和特殊地址
            first_octet = int(parts[0])
            second_octet = int(parts[1])
            
            # 排除私有地址范围
            if (first_octet == 10 or 
                (first_octet == 172 and 16 <= second_octet <= 31) or
                (first_octet == 192 and second_octet == 168) or
                first_octet == 127 or  # 回环地址
                first_octet >= 224):   # 组播和保留地址
                return False
                
            return True
            
        except (ValueError, IndexError):
            return False
    
    def _test_ipv6_connectivity(self) -> bool:
        """
        测试IPv6连通性
        
        Returns:
            bool: IPv6是否可用
        """
        # 测试IPv6连接到知名服务
        ipv6_targets = [
            ('2001:4860:4860::8888', 53),  # Google DNS IPv6
            ('2606:4700:4700::1111', 53),  # Cloudflare DNS IPv6
            ('2001:da8:8000:1:202:120:2:100', 80)  # 清华大学IPv6
        ]
        
        for host, port in ipv6_targets:
            if self._test_ipv6_socket_connection(host, port):
                return True
        
        return False
    
    def _test_ipv6_socket_connection(self, host: str, port: int, timeout: float = 5.0) -> bool:
        """
        测试IPv6 Socket连接
        
        Args:
            host: IPv6地址
            port: 端口
            timeout: 超时时间
            
        Returns:
            bool: 连接是否成功
        """
        try:
            sock = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
            sock.settimeout(timeout)
            result = sock.connect_ex((host, port))
            sock.close()
            return result == 0
        except (socket.error, OSError):
            return False
    
    def _get_public_ipv6_address(self) -> Optional[str]:
        """
        获取公网IPv6地址
        
        Returns:
            str: 公网IPv6地址，如果无法获取则返回None
        """
        ipv6_services = [
            'https://ipv6.icanhazip.com',
            'https://api6.ipify.org',
            'https://ipv6.ident.me'
        ]
        
        for service_url in ipv6_services:
            try:
                import requests
                response = requests.get(service_url, timeout=10)
                if response.status_code == 200:
                    ipv6 = response.text.strip()
                    # 简单验证IPv6格式（包含冒号）
                    if ':' in ipv6 and len(ipv6) > 7:
                        return ipv6
            except Exception:
                continue
        
        return None
    
    def _check_local_ipv6_interface(self) -> Optional[str]:
        """
        检查本地IPv6接口
        
        Returns:
            str: 本地IPv6地址，如果没有则返回None
        """
        try:
            # 使用ip命令获取IPv6地址
            output = self._run_command(['ip', '-6', 'addr', 'show', 'scope', 'global'], timeout=5)
            if output:
                # 解析输出查找全局IPv6地址
                lines = output.split('\n')
                for line in lines:
                    if 'inet6' in line and 'scope global' in line:
                        parts = line.strip().split()
                        for part in parts:
                            if ':' in part and '/' in part:
                                # 提取IPv6地址（去掉前缀长度）
                                ipv6_addr = part.split('/')[0]
                                return ipv6_addr
        except Exception:
            pass
        
        return None
    
    def _detect_nat_status(self, public_ip: Optional[str]) -> bool:
        """
        检测NAT状态
        
        Args:
            public_ip: 公网IP地址
            
        Returns:
            bool: 是否在NAT后面
        """
        if not public_ip:
            return True  # 无法获取公网IP，假设在NAT后面
        
        try:
            # 获取本地IP地址列表
            local_ips = self._get_all_local_ips()
            
            # 如果公网IP在本地IP列表中，说明不在NAT后面
            if public_ip in local_ips:
                return False
            
            # 否则在NAT后面
            return True
            
        except Exception:
            return True  # 出错时假设在NAT后面
    
    def _get_all_local_ips(self) -> List[str]:
        """
        获取所有本地IP地址
        
        Returns:
            List[str]: 本地IP地址列表
        """
        local_ips = []
        
        try:
            # 使用ip命令获取所有IP地址
            output = self._run_command(['ip', 'addr', 'show'], timeout=5)
            if output:
                lines = output.split('\n')
                for line in lines:
                    if 'inet ' in line and 'scope global' in line:
                        parts = line.strip().split()
                        for part in parts:
                            if '.' in part and '/' in part:
                                # 提取IP地址（去掉CIDR）
                                ip_addr = part.split('/')[0]
                                local_ips.append(ip_addr)
        except Exception:
            pass
        
        return local_ips
    
    def _is_valid_local_ipv4(self, ip: str) -> bool:
        """
        验证本地IPv4地址格式（包括私有地址）
        
        Args:
            ip: IP地址字符串
            
        Returns:
            bool: 是否为有效的IPv4地址
        """
        try:
            parts = ip.split('.')
            if len(parts) != 4:
                return False
            
            for part in parts:
                num = int(part)
                if num < 0 or num > 255:
                    return False
            
            # 排除回环地址和组播地址，但允许私有地址
            first_octet = int(parts[0])
            
            if (first_octet == 127 or      # 回环地址
                first_octet >= 224 or      # 组播和保留地址
                first_octet == 0):         # 无效地址
                return False
                
            return True
            
        except (ValueError, IndexError):
            return False
    
    def _is_valid_dns_ip(self, ip: str) -> bool:
        """
        验证DNS服务器IP地址格式
        
        Args:
            ip: IP地址字符串
            
        Returns:
            bool: 是否为有效的DNS服务器IP地址
        """
        # IPv4地址验证
        if '.' in ip:
            return self._is_valid_local_ipv4(ip)
        
        # IPv6地址简单验证
        if ':' in ip:
            try:
                # 简单的IPv6格式检查
                parts = ip.split(':')
                if len(parts) >= 3 and len(parts) <= 8:
                    return True
            except Exception:
                pass
        
        return False
    
    def _get_default_interface(self) -> Optional[str]:
        """
        获取默认网络接口名称
        
        Returns:
            str: 网络接口名称，如果无法获取则返回None
        """
        try:
            # 方法1: 使用ip route命令获取默认路由的接口
            output = self._run_command(['ip', 'route', 'show', 'default'], timeout=5)
            if output:
                lines = output.split('\n')
                for line in lines:
                    if 'default via' in line and 'dev' in line:
                        parts = line.split()
                        dev_index = parts.index('dev')
                        if dev_index + 1 < len(parts):
                            return parts[dev_index + 1]
        except Exception:
            pass
        
        try:
            # 方法2: 使用route命令
            output = self._run_command(['route', '-n'], timeout=5)
            if output:
                lines = output.split('\n')
                for line in lines:
                    parts = line.split()
                    if len(parts) >= 8 and parts[0] == '0.0.0.0':
                        return parts[7]  # 接口名称通常在最后一列
        except Exception:
            pass
        
        return None