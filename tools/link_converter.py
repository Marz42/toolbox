import yaml
import urllib.parse
import base64
import json
import re

# 1. 元数据配置
INFO = {
    "name": "全能订阅转换器 (Meta版)",
    "icon": "🌐",
    "desc": "支持 Trojan / Vmess / VLESS / SS / Socks5(IP:Port:User:Pass) 批量转 Clash Meta 配置，支持前置代理。",
    "category": "网络工具"
}

# 2. 辅助函数
def safe_base64_decode(s):
    """安全的 Base64 解码"""
    s = s.strip()
    missing_padding = len(s) % 4
    if missing_padding:
        s += '=' * (4 - missing_padding)
    return base64.b64decode(s).decode('utf-8', errors='ignore')

def get_qs(qs, key, default=None):
    """获取查询参数的便捷函数"""
    return qs.get(key, [default])[0]

# --- 协议解析器 ---

def parse_socks5_plain(link):
    """
    解析明文 Socks5 格式: ip:port:username:password
    """
    try:
        parts = link.strip().split(':')
        # 必须是 4 部分，且端口必须是数字
        if len(parts) != 4 or not parts[1].isdigit():
            return None
            
        return {
            "name": f"socks5_{parts[0]}",
            "type": "socks5",
            "server": parts[0],
            "port": int(parts[1]),
            "username": parts[2],
            "password": parts[3],
            "udp": True
        }
    except Exception:
        return None

def parse_trojan(link):
    """解析 trojan://"""
    try:
        url = urllib.parse.urlparse(link)
        qs = urllib.parse.parse_qs(url.query)
        name = urllib.parse.unquote(url.fragment) if url.fragment else f"trojan_{url.hostname}"
        
        proxy = {
            "name": name,
            "type": "trojan",
            "server": url.hostname,
            "port": url.port if url.port else 443,
            "password": url.username,
            "udp": True,
            "skip-cert-verify": True if get_qs(qs, 'allowInsecure') == '1' else False
        }

        if 'sni' in qs: proxy['sni'] = get_qs(qs, 'sni')
        
        net_type = get_qs(qs, 'type', 'tcp')
        if net_type == 'ws':
            proxy['network'] = 'ws'
            ws_opts = {}
            if 'path' in qs: ws_opts['path'] = get_qs(qs, 'path')
            if 'host' in qs: ws_opts['headers'] = {'Host': get_qs(qs, 'host')}
            if ws_opts: proxy['ws-opts'] = ws_opts
        elif net_type == 'grpc':
            proxy['network'] = 'grpc'
            if 'serviceName' in qs:
                proxy['grpc-opts'] = {'grpc-service-name': get_qs(qs, 'serviceName')}
                
        return proxy
    except: return None

def parse_vless(link):
    """解析 vless:// (适配 Clash Meta)"""
    try:
        url = urllib.parse.urlparse(link)
        qs = urllib.parse.parse_qs(url.query)
        name = urllib.parse.unquote(url.fragment) if url.fragment else f"vless_{url.hostname}"
        
        proxy = {
            "name": name,
            "type": "vless",
            "server": url.hostname,
            "port": url.port if url.port else 443,
            "uuid": url.username,
            "udp": True,
            "skip-cert-verify": True if get_qs(qs, 'allowInsecure') == '1' else False
        }
        
        # 传输协议
        net_type = get_qs(qs, 'type', 'tcp')
        if net_type != 'tcp':
            proxy['network'] = net_type

        if net_type == 'ws':
            ws_opts = {}
            if 'path' in qs: ws_opts['path'] = get_qs(qs, 'path')
            if 'host' in qs: ws_opts['headers'] = {'Host': get_qs(qs, 'host')}
            if ws_opts: proxy['ws-opts'] = ws_opts
        elif net_type == 'grpc':
            if 'serviceName' in qs:
                proxy['grpc-opts'] = {'grpc-service-name': get_qs(qs, 'serviceName')}

        # 安全层 (TLS / Reality)
        security = get_qs(qs, 'security', 'none')
        if security in ['tls', 'reality']:
            proxy['tls'] = True
            
            # Flow (Vision)
            flow = get_qs(qs, 'flow')
            if flow: proxy['flow'] = flow
            
            # SNI / ServerName
            sni = get_qs(qs, 'sni')
            if sni: proxy['servername'] = sni
            
            # Fingerprint
            fp = get_qs(qs, 'fp')
            if fp: proxy['client-fingerprint'] = fp

            # Reality 特有配置
            if security == 'reality':
                reality_opts = {}
                pbk = get_qs(qs, 'pbk')
                sid = get_qs(qs, 'sid')
                if pbk: reality_opts['public-key'] = pbk
                if sid: reality_opts['short-id'] = sid
                if reality_opts: proxy['reality-opts'] = reality_opts

        return proxy
    except: return None

def parse_vmess(link):
    """解析 vmess:// (JSON Base64)"""
    try:
        b64_str = link[8:]
        json_str = safe_base64_decode(b64_str)
        data = json.loads(json_str)
        
        proxy = {
            "name": data.get('ps', 'vmess_node'),
            "type": "vmess",
            "server": data.get('add'),
            "port": int(data.get('port')),
            "uuid": data.get('id'),
            "alterId": int(data.get('aid', 0)),
            "cipher": "auto",
            "udp": True
        }
        
        net = data.get('net', 'tcp')
        if net in ['ws', 'grpc']: proxy['network'] = net
        
        if net == 'ws':
            ws_opts = {}
            if data.get('path'): ws_opts['path'] = data.get('path')
            if data.get('host'): ws_opts['headers'] = {'Host': data.get('host')}
            if ws_opts: proxy['ws-opts'] = ws_opts
        elif net == 'grpc':
            if data.get('path'):
                proxy['grpc-opts'] = {'grpc-service-name': data.get('path')}
                
        if data.get('tls') == 'tls':
            proxy['tls'] = True
            if data.get('sni'): proxy['servername'] = data.get('sni')
            
        return proxy
    except: return None

def parse_ss(link):
    """解析 ss://"""
    try:
        # 简单处理 sip002
        body = link[5:].split('#')[0]
        name = urllib.parse.unquote(link.split('#')[1]) if '#' in link else "ss_node"
        decoded = safe_base64_decode(body)
        
        if '@' in decoded and ':' in decoded:
            user_pass, server_port = decoded.split('@')
            method, password = user_pass.split(':')
            server, port = server_port.split(':')
            
            return {
                "name": name,
                "type": "ss",
                "server": server,
                "port": int(port),
                "cipher": method,
                "password": password,
                "udp": True
            }
    except: return None

# --- 生成器 ---

def generate_clash_config(proxies):
    """生成完整配置"""
    all_names = [p['name'] for p in proxies]
    
    config = {
        "port": 7890,
        "socks-port": 7891,
        "allow-lan": True,
        "mode": "Rule",
        "log-level": "info",
        "external-controller": "127.0.0.1:9090",
        "proxies": proxies,
        "proxy-groups": [
            {
                "name": "🚀 节点选择",
                "type": "select",
                "proxies": ["♻️ 自动选择"] + all_names
            },
            {
                "name": "♻️ 自动选择",
                "type": "url-test",
                "url": "http://www.gstatic.com/generate_204",
                "interval": 300,
                "tolerance": 50,
                "proxies": all_names
            }
        ],
        "rules": [
            "GEOIP,LAN,DIRECT",
            "GEOIP,CN,DIRECT",
            "MATCH,🚀 节点选择"
        ]
    }
    return config

# 3. 界面渲染入口
def main(st):
    st.subheader(f"{INFO['icon']} {INFO['name']}")
    
    col1, col2 = st.columns([3, 1])
    with col1:
        st.caption("支持格式：Trojan, Vmess, VLESS (Reality/Vision), SS, Socks5 (IP:Port:User:Pass)")
    with col2:
        st.markdown("**适配核心：Clash Meta**")

    # 输入区域
    input_text = st.text_area(
        "粘贴链接 (每行一个)", 
        height=200, 
        placeholder="vless://...\n192.168.1.1:1080:user:pass\ntrojan://..."
    )

    # --- 高级设置区 ---
    with st.expander("⚙️ 高级选项 (前置代理/Dialer Proxy)"):
        st.info("设置前置代理可让生成的节点通过另一个代理连接（链式代理）。请确保你的 Clash 中已存在该名称的策略组或代理节点。")
        dialer_proxy = st.text_input("前置代理名称 (Dialer Proxy)", placeholder="例如: WARP-GO 或 MyUpstreamProxy").strip()

    if st.button("🔄 开始转换", type="primary"):
        if not input_text.strip():
            st.warning("请输入链接")
            return

        lines = input_text.split('\n')
        valid_proxies = []
        
        progress_bar = st.progress(0)
        
        for i, line in enumerate(lines):
            line = line.strip()
            if not line: continue
            
            p = None
            # 自动探测协议
            if line.startswith('vless://'):
                p = parse_vless(line)
            elif line.startswith('trojan://'):
                p = parse_trojan(line)
            elif line.startswith('vmess://'):
                p = parse_vmess(line)
            elif line.startswith('ss://'):
                p = parse_ss(line)
            elif len(line.split(':')) == 4 and not line.startswith('http'): # 简单的特征判断 Socks5
                p = parse_socks5_plain(line)
                
            if p:
                # 1. 注入前置代理
                if dialer_proxy:
                    p['dialer-proxy'] = dialer_proxy
                
                # 2. 名字去重
                original_name = p['name']
                count = 1
                while any(x['name'] == p['name'] for x in valid_proxies):
                    p['name'] = f"{original_name}_{count}"
                    count += 1
                valid_proxies.append(p)
            
            progress_bar.progress((i + 1) / len(lines))

        if not valid_proxies:
            st.error("未识别到有效的节点链接。请检查格式。")
            return

        # 生成 YAML
        clash_config = generate_clash_config(valid_proxies)
        yaml_str = yaml.dump(clash_config, allow_unicode=True, sort_keys=False)
        
        st.success(f"转换成功！共生成 {len(valid_proxies)} 个节点。")
        if dialer_proxy:
            st.info(f"✅ 已为所有节点添加前置代理: `{dialer_proxy}`")

        # 结果区
        col_down, col_view = st.columns(2)
        with col_down:
            st.download_button(
                label="📥 下载 config.yaml",
                data=yaml_str,
                file_name="clash_meta_config.yaml",
                mime="application/x-yaml"
            )
        
        with col_view:
            with st.popover("👀 快速预览"):
                st.code(yaml_str, language="yaml")