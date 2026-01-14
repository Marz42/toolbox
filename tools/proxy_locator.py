import requests
import socket
import re
import pandas as pd
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

# 1. 元数据配置
INFO = {
    "name": "代理/IP 归属地批量查询",
    "icon": "🌍",
    "desc": "批量解析域名 IP，并查询服务器所在的国家、城市及 ISP (基于 ip-api.com)",
    "category": "网络工具"
}

# 2. 纯业务逻辑

def parse_host(proxy_str):
    """
    从各种格式的代理字符串中提取 Host (IP 或域名)
    支持: 
    - 1.1.1.1:8080
    - user:pass@1.1.1.1:8080
    - http://1.1.1.1:8080
    """
    # 移除 http:// 等前缀
    clean_str = re.sub(r'^.*://', '', proxy_str.strip())
    
    # 如果包含 @，取 @ 后面的部分 (处理 user:pass@host:port)
    if '@' in clean_str:
        clean_str = clean_str.split('@')[-1]
    
    # 取第一个冒号前的部分
    host = clean_str.split(':')[0]
    
    # 简单的合法性检查 (排除空字符)
    return host if host else None

def resolve_dns(host):
    """DNS 解析"""
    try:
        # 如果已经是纯IP，跳过解析
        if re.match(r"^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$", host):
            return host, "IP无需解析"
        return socket.gethostbyname(host), "解析成功"
    except Exception:
        return None, "DNS解析失败"

def fetch_ip_info(line):
    """
    单个任务执行函数
    """
    line = line.strip()
    host = parse_host(line)
    
    res = {
        "原始输入": line,
        "提取Host": host,
        "解析IP": None,
        "国家": None,
        "城市": None,
        "ISP": None,
        "状态": "待处理"
    }

    if not host:
        res["状态"] = "格式错误"
        return res

    # 1. DNS 解析
    real_ip, dns_msg = resolve_dns(host)
    res["解析IP"] = real_ip
    
    if not real_ip:
        res["状态"] = dns_msg
        return res

    # 2. 调用 API 查询 (ip-api.com)
    # 注意：免费版限制 45 req/min，Web环境并发需谨慎
    try:
        url = f"http://ip-api.com/json/{real_ip}?fields=status,message,country,city,isp"
        response = requests.get(url, timeout=5)
        
        if response.status_code == 429:
            res["状态"] = "API限流(429)"
            return res
            
        data = response.json()
        
        if data.get('status') == 'success':
            res["国家"] = data.get('country')
            res["城市"] = data.get('city')
            res["ISP"] = data.get('isp')
            res["状态"] = "查询成功"
        else:
            res["状态"] = f"API错误: {data.get('message')}"
            
    except Exception as e:
        res["状态"] = "网络超时"
    
    # 强制休眠以遵守免费 API 限制 (重要!)
    time.sleep(1.5) 
    
    return res

# 3. 界面渲染入口
def main(st):
    st.subheader(f"{INFO['icon']} {INFO['name']}")
    st.caption("注意：此工具用于查询 IP/域名的物理位置，**不会**通过代理发起连接测试。")
    
    # 输入区域
    col1, col2 = st.columns([2, 1])
    with col1:
        input_text = st.text_area(
            "输入代理列表 (每行一个)", 
            height=200, 
            placeholder="192.168.1.1:8080\nuser:pass@example.com:1234\ngoogle.com"
        )
    with col2:
        st.info("💡 **API 限制说明**")
        st.markdown("""
        使用免费的 `ip-api.com` 接口。
        
        - 限制：45次/分钟
        - 建议：单次查询不超过 50 条
        - 速度：已自动限流，请耐心等待
        """)
        
    if st.button("🔍 开始查询", type="primary"):
        if not input_text.strip():
            st.warning("请输入内容")
            return

        lines = [line for line in input_text.split('\n') if line.strip()]
        total = len(lines)
        
        if total > 100:
            st.warning(f"输入了 {total} 条数据。由于 API 限制，建议分批处理（建议 < 50 条）。继续执行可能耗时较长。")

        # 初始化进度
        progress_bar = st.progress(0)
        status_text = st.empty()
        results = []
        
        # 使用 display container 实时显示最新结果
        st.divider()
        st.markdown("### ⏳ 实时进度")
        current_result_spot = st.empty()

        # 执行线程池
        # max_workers 设置为 2，配合 sleep(1.5) 尽量不触发 45req/min 限制
        with ThreadPoolExecutor(max_workers=2) as executor:
            future_to_line = {executor.submit(fetch_ip_info, line): line for line in lines}
            
            for i, future in enumerate(as_completed(future_to_line)):
                res = future.result()
                results.append(res)
                
                # 更新进度条
                percent = (i + 1) / total
                progress_bar.progress(percent)
                status_text.text(f"正在处理: {i+1}/{total} - {res['提取Host']}")
                
                # 更新实时展示 (仅展示最近一条)
                current_result_spot.dataframe(pd.DataFrame([res]), hide_index=True)

        status_text.text("✅ 处理完成！")
        progress_bar.progress(100)
        
        # 结果汇总
        st.divider()
        st.markdown(f"### 📊 查询结果汇总 ({len(results)} 条)")
        
        df = pd.DataFrame(results)
        
        # 调整列顺序
        cols = ["原始输入", "提取Host", "解析IP", "国家", "城市", "ISP", "状态"]
        df = df[cols]
        
        st.dataframe(df, width="stretch")
        
        # 下载按钮
        csv_data = df.to_csv(index=False).encode('utf-8-sig')
        st.download_button(
            label="📥 下载 CSV 报告",
            data=csv_data,
            file_name="proxy_location_report.csv",
            mime="text/csv"
        )