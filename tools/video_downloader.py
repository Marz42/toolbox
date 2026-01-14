import os
import yt_dlp
import pandas as pd
import streamlit as st
import time

# 1. 元数据配置
INFO = {
    "name": "YouTube 视频批量下载器 (Pro)",
    "icon": "📥",
    "desc": "支持 CSV/Excel 上传并自定义列，支持直接粘贴，自动去重，断点续传。",
    "category": "多媒体"
}

# 2. 全局配置
DOWNLOAD_DIR = "downloads"
ARCHIVE_FILE = "download_history.txt"

# 3. 辅助类：重定向 yt-dlp 日志到 Streamlit 界面
class StreamlitLogger:
    def __init__(self, log_container):
        self.log_container = log_container

    def debug(self, msg):
        # 实时进度信息，只捕获进度相关的
        if msg.startswith('[download]'):
            self.log_container.code(f"{msg}", language="text")
        else:
            pass

    def info(self, msg):
        pass 

    def warning(self, msg):
        st.toast(f"⚠️ {msg}")

    def error(self, msg):
        st.error(f"❌ {msg}")

# 4. 纯业务逻辑
def get_downloaded_ids():
    """读取本地历史记录文件"""
    ids = set()
    if os.path.exists(ARCHIVE_FILE):
        with open(ARCHIVE_FILE, 'r') as f:
            for line in f:
                parts = line.split()
                if len(parts) >= 2:
                    ids.add(parts[1])
    return ids

def run_download(url_list, format_choice, log_placeholder, progress_bar):
    """执行下载"""
    if not os.path.exists(DOWNLOAD_DIR):
        os.makedirs(DOWNLOAD_DIR)

    # 格式选择逻辑
    if format_choice == '最佳视频+最佳音频 (MP4)':
        format_str = 'bestvideo+bestaudio/best'
    elif format_choice == '仅音频 (MP3)':
        format_str = 'bestaudio/best'
    else:
        format_str = 'best' 

    ydl_opts = {
        'outtmpl': f'{DOWNLOAD_DIR}/%(uploader)s/%(upload_date)s - %(title)s [%(id)s].%(ext)s',
        'format': format_str,
        'merge_output_format': 'mp4' if 'audio' not in format_choice else None,
        'download_archive': ARCHIVE_FILE,
        'writethumbnail': True,
        'addmetadata': True,
        'ignoreerrors': True,
        'retries': 10,
        'logger': StreamlitLogger(log_placeholder),
    }

    if 'MP3' in format_choice:
        ydl_opts['postprocessors'] = [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': '192',
        }]

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download(url_list)
        return True
    except Exception as e:
        st.error(f"下载器崩溃: {e}")
        return False

# 5. 界面渲染入口
def main(st):
    st.subheader(f"{INFO['icon']} {INFO['name']}")
    
    # 检查 FFmpeg
    if os.system("ffmpeg -version >nul 2>&1") != 0:
        st.error("⚠️ 未检测到 FFmpeg！视频/音频可能无法合并。")

    # --- 输入区域 ---
    tab1, tab2 = st.tabs(["📝 粘贴链接", "📂 上传表格 (CSV/Excel)"])
    
    urls_to_process = []
    
    # 方式一：直接粘贴
    with tab1:
        text_input = st.text_area("输入链接 (每行一个)", height=150, placeholder="https://www.youtube.com/watch?v=...")
        if text_input:
            urls_to_process.extend([line.strip() for line in text_input.split('\n') if line.strip()])

    # 方式二：文件上传 (核心修改部分)
    with tab2:
        # 修改点 1: 增加 xlsx 支持
        uploaded_file = st.file_uploader("上传文件", type=["csv", "xlsx", "xls"])
        
        if uploaded_file:
            try:
                # 修改点 2: 自动判断格式读取
                if uploaded_file.name.endswith('.csv'):
                    df = pd.read_csv(uploaded_file)
                else:
                    df = pd.read_excel(uploaded_file)
                
                st.write("数据预览 (前3行):")
                st.dataframe(df.head(3), height=150)
                
                # 修改点 3: 列选择逻辑
                all_columns = df.columns.tolist()
                
                # 智能猜测默认列 (查找包含 url, link, 链接 字样的列)
                default_index = 0
                for i, col in enumerate(all_columns):
                    c_lower = str(col).lower()
                    if 'url' in c_lower or 'link' in c_lower or '链接' in c_lower:
                        default_index = i
                        break
                
                target_col = st.selectbox(
                    "👇 请选择包含视频链接的列:", 
                    options=all_columns,
                    index=default_index
                )
                
                if target_col:
                    # 提取数据并转为字符串列表，去除空值
                    extracted_urls = df[target_col].dropna().astype(str).tolist()
                    # 简单的有效性过滤 (必须包含 http)
                    valid_urls = [u.strip() for u in extracted_urls if 'http' in u]
                    
                    if valid_urls:
                        urls_to_process.extend(valid_urls)
                        st.success(f"已从列 '{target_col}' 中提取 {len(valid_urls)} 个有效链接")
                    else:
                        st.warning(f"列 '{target_col}' 中似乎没有有效的 http 链接")

            except Exception as e:
                st.error(f"读取文件失败: {e}")

    # --- 过滤与配置 ---
    if urls_to_process:
        st.divider()
        st.markdown("### ⚙️ 下载配置")
        
        col1, col2 = st.columns(2)
        
        with col1:
            format_opt = st.selectbox(
                "下载格式", 
                ["最佳视频+最佳音频 (MP4)", "仅音频 (MP3)", "兼容模式 (单个文件)"]
            )
        
        with col2:
            # 预先去重逻辑
            downloaded_ids = get_downloaded_ids()
            skipped_count = 0
            final_list = []
            
            for u in urls_to_process:
                # 简单ID嗅探
                vid_id = None
                if 'v=' in u: vid_id = u.split('v=')[1].split('&')[0]
                elif 'youtu.be/' in u: vid_id = u.split('youtu.be/')[1].split('?')[0]
                
                if vid_id and vid_id in downloaded_ids:
                    skipped_count += 1
                else:
                    final_list.append(u)
            
            st.info(f"总链接: {len(urls_to_process)} | 历史跳过: {skipped_count} | **待下载: {len(final_list)}**")

        if st.button("🚀 开始批量下载", type="primary", disabled=len(final_list)==0):
            st.divider()
            st.markdown("### 📺 下载进度")
            
            log_container = st.empty()
            progress_bar = st.progress(0)
            
            with st.spinner("启动引擎中..."):
                success = run_download(final_list, format_opt, log_container, progress_bar)
            
            if success:
                st.success("✅ 队列处理完毕！")
                st.info(f"文件位置: `{os.path.abspath(DOWNLOAD_DIR)}`")
    else:
        st.info("请在上方添加链接。")