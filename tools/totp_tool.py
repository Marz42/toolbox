# tools/totp_tool.py

import pyotp
import csv
import os
import time
import re

# 1. 元数据配置 (必须)
INFO = {
    "name": "TOTP 批量绑定管理器 (Pro Max)",
    "icon": "🔐",
    "desc": "支持多平台分类、TOTP 验证码实时预览、智能解析备用安全码，并在保存后自动清空面板，防止重复录入。",
    "category": "账号管理"
}

# 2. 纯业务逻辑 (Core Logic) - 不含Streamlit代码
def _get_totp_info(secret_input):
    secret = secret_input.replace(" ", "").upper()
    if not secret:
        raise ValueError("密钥不能为空")
    try:
        totp = pyotp.TOTP(secret)
        current_code = totp.now()
        time_remaining = 30 - (int(time.time()) % 30)
        return {"secret": secret, "code": current_code, "time_remaining": time_remaining}
    except Exception:
        raise ValueError("无效的密钥格式，请检查是否包含非法字符。")

def _format_backup_codes(codes_input):
    if not codes_input.strip():
        return "无"
    raw_codes = re.split(r'[\n\r\t]+|\s{2,}', codes_input.strip())
    formatted_list = []
    for code in raw_codes:
        clean_code = code.replace(" ", "")
        if clean_code:
            formatted_list.append(clean_code)
    return ", ".join(formatted_list)

def _save_to_csv(platform, account, secret, backup_codes, filename="totp_secrets.csv"):
    file_exists = os.path.exists(filename)
    formatted_codes = _format_backup_codes(backup_codes)
    with open(filename, mode='a', newline='', encoding='utf-8') as file:
        writer = csv.writer(file)
        if not file_exists:
            writer.writerow(["平台", "账号标识", "TOTP密钥", "备用安全码", "添加时间"])
        current_time = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
        writer.writerow([platform, account, secret, formatted_codes, current_time])
    codes_count = len(formatted_codes.split(",")) if formatted_codes != "无" else 0
    return filename, codes_count


# 3. 界面渲染入口 (UI) (必须)
def main(st):
    st.subheader(f"{INFO['icon']} {INFO['name']}")
    st.markdown(INFO['desc'])
    
    # ==========================================
    # 状态初始化与清空逻辑 (必须放在渲染任何组件之前)
    # ==========================================
    
    # 1. 确保所有需要的 key 都存在
    for key in ['input_account', 'input_secret', 'input_backup', 'input_custom_platform']:
        if key not in st.session_state:
            st.session_state[key] = ""
            
    if 'save_success_msg' not in st.session_state:
        st.session_state['save_success_msg'] = None
        
    if 'trigger_clear' not in st.session_state:
        st.session_state['trigger_clear'] = False

    # 2. 如果检测到清空标记为 True，在此处（组件渲染前）清空数据
    if st.session_state['trigger_clear']:
        st.session_state['input_account'] = ""
        st.session_state['input_secret'] = ""
        st.session_state['input_backup'] = ""
        st.session_state['input_custom_platform'] = ""
        # 还原标记
        st.session_state['trigger_clear'] = False

    # 3. 如果有上一次成功保存的提示，展示并销毁
    if st.session_state['save_success_msg']:
        msg_data = st.session_state['save_success_msg']
        st.success(msg_data['title'])
        st.info(msg_data['detail'])
        # 销毁提示，保证只显示一次
        st.session_state['save_success_msg'] = None

    # ==========================================
    # 界面渲染开始
    # ==========================================
    col1, col2 = st.columns(2)
    
    with col1:
        platform_options = ["Google", "GitHub", "Microsoft", "X (Twitter)", "Facebook", "Discord", "AWS", "自定义..."]
        selected_platform = st.selectbox("1. 选择平台", platform_options)
        
        if selected_platform == "自定义...":
            platform = st.text_input("↳ 请输入平台名称", placeholder="例如: 某小众论坛", key='input_custom_platform')
        else:
            platform = selected_platform
            
    with col2:
        account_input = st.text_input("2. 账号标识", placeholder="例如: user@gmail.com", key='input_account')
    
    secret_input = st.text_input("3. TOTP 配对码 (Secret)", placeholder="例如: aaaa bbbb cccc...", key='input_secret')
    
    backup_codes_input = st.text_area(
        "4. 备用安全码 / Backup Codes (选填)", 
        height=150, 
        placeholder="支持直接复制网页内容，例如：\n7110 8253\n4226 5701\n...",
        help="智能识别：如果是 Google 那种带空格的安全码（7110 8253），系统会自动帮你合并成 8 位连贯数字并分好组。",
        key='input_backup'
    )
    
    # ==========================================
    # 验证与保存逻辑
    # ==========================================
    if secret_input:
        try:
            totp_data = _get_totp_info(secret_input)
            
            st.markdown("### 🔑 当前验证码")
            st.metric(
                label=f"有效剩余时间: {totp_data['time_remaining']} 秒 (过期自动失效，点击下方按钮刷新)", 
                value=totp_data['code']
            )
            
            st.button("🔄 刷新验证码")
            st.divider() 
            
            if st.button("✅ 网站绑定成功，保存记录并录入下一个", type="primary", use_container_width=True):
                if not platform:
                    st.warning("⚠️ 请选择或输入【平台】！")
                elif not account_input:
                    st.warning("⚠️ 请输入【账号标识】，否则后续无法区分该密钥归属！")
                else:
                    with st.spinner("正在安全归档..."):
                        saved_file, codes_count = _save_to_csv(
                            platform, account_input, totp_data['secret'], backup_codes_input
                        )
                        
                        # 1. 准备成功提示语，留给页面重启后显示
                        st.session_state['save_success_msg'] = {
                            "title": f"🎉 成功！记录已存入本地文件 `{saved_file}`",
                            "detail": f"**💾 上一次保存摘要：**\n- **平台 / 账号**：{platform} / {account_input}\n- **备用安全码**：{'已识别并保存 **' + str(codes_count) + '** 组' if codes_count > 0 else '未提供'}"
                        }
                        
                        # 2. 设置清空标记！让页面重启后在顶部执行清空操作
                        st.session_state['trigger_clear'] = True
                        
                        # 3. 重启页面
                        if hasattr(st, "rerun"):
                            st.rerun()
                        else:
                            st.experimental_rerun()
                        
        except ValueError as e:
            st.error(f"❌ {e}")