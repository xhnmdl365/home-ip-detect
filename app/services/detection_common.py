"""
检测公用模块：统一执行检测与格式化消息的逻辑
"""

import os
from typing import Dict, Any


def run_full_detection(network_detector) -> Dict[str, Any]:
    """执行完整检测并返回字典结果。"""
    if not network_detector:
        return {
            'timestamp': 'Unknown',
            'connectivity': {},
            'network_info': {},
            'public_network': {},
            'performance': {},
            'error': 'network_detector not initialized'
        }
    result = network_detector.detect_all()
    return result.to_dict() if hasattr(result, 'to_dict') else result


def format_status_message(detection_result: Dict[str, Any]) -> str:
    """格式化统一的网络状态消息，供 Telegram/飞书 复用。"""
    try:
        connectivity = detection_result.get('connectivity', {})
        network_info = detection_result.get('network_info', {})
        public_network = detection_result.get('public_network', {})
        performance = detection_result.get('performance', {})
        timestamp = detection_result.get('timestamp', 'Unknown')

        message_parts = ["🌐 网络状态报告\n"]

        local_ip = network_info.get('local_ip', 'Unknown')
        port = os.getenv('HOST_PORT', '8080')
        message_parts.append(f"📍 访问地址: http://{local_ip}:{port}")

        internet_status = "✅ 正常" if connectivity.get('internet') else "❌ 异常"
        message_parts.append(f"🔗 网络状态: {internet_status}")

        if not connectivity.get('internet'):
            error_msg = connectivity.get('error_message')
            if error_msg:
                message_parts.append(f"❗ 问题: {error_msg}")
                message_parts.append("💡 建议: 检查网络连接或联系网络管理员")

        public_ip = public_network.get('ipv4')
        if public_ip and public_ip != 'Unknown':
            message_parts.append(f"🌍 公网IP: {public_ip}")
            behind_nat = public_network.get('behind_nat', False)
            message_parts.append("🔒 NAT状态: 在NAT后面" if behind_nat else "🔓 NAT状态: 直连公网")
        else:
            message_parts.append("🌍 公网IP: ❌ 无法获取")
            error_msg = public_network.get('error_message')
            if error_msg:
                message_parts.append(f"   原因: {error_msg}")

        ipv6_supported = public_network.get('ipv6_supported', False)
        ipv6_address = public_network.get('ipv6')
        if ipv6_supported and ipv6_address:
            message_parts.append(f"📡 IPv6: ✅ 支持 ({ipv6_address})")
        else:
            message_parts.append("📡 IPv6: ❌ 不支持")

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

        message_parts.append("\n🏠 本地网络:")
        message_parts.append(f"- 内网IP: {local_ip}")
        gateway = network_info.get('gateway')
        if gateway:
            message_parts.append(f"- 网关: {gateway}")
        dns_servers = network_info.get('dns_servers', [])
        if dns_servers:
            dns_str = ', '.join(dns_servers[:2])
            message_parts.append(f"- DNS: {dns_str}")
        interface = network_info.get('interface')
        if interface:
            message_parts.append(f"- 网卡: {interface}")

        message_parts.append(f"\n🕐 检测时间: {timestamp}")
        return '\n'.join(message_parts)
    except Exception as e:
        return f"❌ 消息格式化失败: {e}\n\n原始数据: {detection_result}"


