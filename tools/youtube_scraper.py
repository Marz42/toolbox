import pandas as pd
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
import streamlit as st
import isodate 

# 1. 元数据配置
INFO = {
    "name": "YouTube 频道深度爬虫 (Pro)",
    "icon": "📺",
    "desc": "基于官方 playlistItems Schema 优化，支持更多基础字段（如实际发布时间、隐私状态）及深度统计数据。",
    "category": "数据抓取"
}

# 2. 字段映射配置
# 根据官方文档：https://developers.google.com/youtube/v3/docs/playlistItems
FIELD_MAPPING = {
    # --- 基础组：来自 playlistItems 接口 (速度快，不消耗额外配额) ---
    "基础信息 (极速/不耗额外配额)": {
        "视频ID":       {"type": "basic", "key": "contentDetails.videoId"}, # 核心ID
        "标题":         {"type": "basic", "key": "snippet.title"},
        "描述":         {"type": "basic", "key": "snippet.description"},
        "封面链接":     {"type": "basic", "key": "snippet.thumbnails"}, # 特殊处理
        "列表加入时间": {"type": "basic", "key": "snippet.publishedAt"},
        "实际发布时间": {"type": "basic", "key": "contentDetails.videoPublishedAt"}, # New!
        "频道名称":     {"type": "basic", "key": "snippet.channelTitle"},
        "视频所有者":   {"type": "basic", "key": "snippet.videoOwnerChannelTitle"}, # New!
        "列表位置":     {"type": "basic", "key": "snippet.position"}, # New!
        "隐私状态":     {"type": "basic", "key": "status.privacyStatus"}, # New!
    },
    
    # --- 深度组：来自 videos 接口 (速度慢，消耗额外配额) ---
    "统计与详情 (消耗额外配额)": {
        "播放量":       {"type": "deep", "key": "statistics.viewCount"},
        "点赞数":       {"type": "deep", "key": "statistics.likeCount"},
        "评论数":       {"type": "deep", "key": "statistics.commentCount"},
        "时长":         {"type": "deep", "key": "contentDetails.duration"}, # 特殊处理
        "清晰度":       {"type": "deep", "key": "contentDetails.definition"},
        "标签(Tags)":   {"type": "deep", "key": "snippet.tags"}, # 特殊处理
        "维度(2D/3D)":  {"type": "deep", "key": "contentDetails.dimension"},
    }
}

# 3. 辅助函数
def parse_duration(duration_str):
    """解析 ISO 8601 时长 (PT1M30S) -> HH:MM:SS"""
    try:
        dur = isodate.parse_duration(duration_str)
        return str(dur)
    except:
        return duration_str

def get_nested_value(data, key_path):
    """从多层字典中取值"""
    if not data: return None
    keys = key_path.split('.')
    value = data
    for k in keys:
        if isinstance(value, dict):
            value = value.get(k)
        else:
            return None
    return value

# 4. 业务逻辑
def get_channel_uploads_id(youtube, channel_id):
    """获取频道的'上传'列表ID"""
    req = youtube.channels().list(
        part="contentDetails,snippet,statistics",
        id=channel_id
    )
    res = req.execute()
    if not res['items']: return None, 0, None
    item = res['items'][0]
    return (
        item['contentDetails']['relatedPlaylists']['uploads'],
        int(item['statistics']['videoCount']),
        item['snippet']['title']
    )

def fetch_data(youtube, uploads_id, total_count, selected_fields, pbar, status):
    all_data = []
    next_token = None
    fetched = 0
    
    # 判断是否需要调用 videos 接口
    need_deep = any(cfg['type'] == 'deep' for cfg in selected_fields.values())

    while True:
        # 1. 调用 playlistItems (根据你提供的 JSON Schema)
        # 注意：这里必须请求 'snippet,contentDetails,status' 才能拿到所有基础字段
        pl_req = youtube.playlistItems().list(
            part="snippet,contentDetails,status", 
            playlistId=uploads_id,
            maxResults=50,
            pageToken=next_token
        )
        pl_res = pl_req.execute()
        
        items = pl_res.get('items', [])
        if not items: break

        # 2. 如果需要，批量获取 Deep 信息
        deep_map = {}
        if need_deep:
            # 从 contentDetails 获取 videoId (比 snippet.resourceId 更直接)
            video_ids = [i['contentDetails']['videoId'] for i in items]
            if video_ids:
                vid_req = youtube.videos().list(
                    part="statistics,contentDetails,snippet",
                    id=','.join(video_ids)
                )
                vid_res = vid_req.execute()
                for v in vid_res.get('items', []):
                    deep_map[v['id']] = v

        # 3. 提取数据
        for item in items:
            row = {}
            # 基础数据源 (PlaylistItems)
            basic_source = item 
            # 深度数据源 (Videos)
            vid_id = item['contentDetails']['videoId']
            deep_source = deep_map.get(vid_id, {})

            for col_name, cfg in selected_fields.items():
                if cfg['type'] == 'basic':
                    # 特殊处理封面
                    if cfg['key'] == 'snippet.thumbnails':
                        thumbs = get_nested_value(basic_source, 'snippet.thumbnails') or {}
                        url = (thumbs.get('maxres') or thumbs.get('standard') or 
                               thumbs.get('high') or thumbs.get('medium') or 
                               thumbs.get('default') or {}).get('url', '')
                        row[col_name] = url
                    else:
                        row[col_name] = get_nested_value(basic_source, cfg['key'])
                
                elif cfg['type'] == 'deep':
                    val = get_nested_value(deep_source, cfg['key'])
                    if cfg['key'] == 'contentDetails.duration' and val:
                        row[col_name] = parse_duration(val)
                    elif cfg['key'] == 'snippet.tags' and isinstance(val, list):
                        row[col_name] = ', '.join(val)
                    else:
                        row[col_name] = val
            
            # 自动补全链接
            if '链接' not in row:
                row['链接'] = f"https://www.youtube.com/watch?v={vid_id}"

            all_data.append(row)

        fetched += len(items)
        if total_count > 0:
            pbar.progress(min(fetched / total_count, 1.0))
            status.text(f"已抓取 {fetched} / {total_count}...")

        next_token = pl_res.get('nextPageToken')
        if not next_token: break

    return all_data

# 5. 主程序
def main(st):
    st.subheader(f"{INFO['icon']} {INFO['name']}")

    with st.expander("⚙️ 字段选择器", expanded=True):
        st.markdown("根据官方 `playlistItems` 接口优化，基础信息更丰富且免费！")
        
        selected_options = {}
        
        # 渲染基础组
        st.markdown("#### ⚡ 基础信息 (速度快)")
        cols_basic = st.columns(4)
        for i, (name, conf) in enumerate(FIELD_MAPPING["基础信息 (极速/不耗额外配额)"].items()):
            # 默认勾选
            default = name in ["标题", "实际发布时间", "视频ID", "隐私状态"]
            if cols_basic[i % 4].checkbox(name, value=default, key=f"b_{i}"):
                selected_options[name] = conf
                
        # 渲染深度组
        st.markdown("#### 🐢 深度统计 (消耗额外配额)")
        cols_deep = st.columns(4)
        for i, (name, conf) in enumerate(FIELD_MAPPING["统计与详情 (消耗额外配额)"].items()):
            if cols_deep[i % 4].checkbox(name, value=False, key=f"d_{i}"):
                selected_options[name] = conf

    col1, col2 = st.columns(2)
    api_key = col1.text_input("YouTube API Key", type="password")
    channel_id = col2.text_input("Channel ID")

    if st.button("🚀 开始抓取", type="primary"):
        if not api_key or not channel_id:
            st.error("请填写完整信息")
            return
        
        if not selected_options:
            st.warning("请至少选择一个字段")
            return

        status = st.empty()
        pbar = st.progress(0)

        try:
            status.text("连接 API...")
            youtube = build('youtube', 'v3', developerKey=api_key)
            
            uid, count, cname = get_channel_uploads_id(youtube, channel_id)
            if not uid:
                st.error("频道无效")
                return
            
            st.success(f"频道: **{cname}** | 总视频: {count}")
            
            data = fetch_data(youtube, uid, count, selected_options, pbar, status)
            
            pbar.progress(100)
            status.text("✅ 完成")
            
            df = pd.DataFrame(data)
            
            # 预览优化
            st.dataframe(
                df,
                column_config={
                    "封面链接": st.column_config.ImageColumn("封面"),
                    "链接": st.column_config.LinkColumn("URL"),
                    "实际发布时间": st.column_config.DatetimeColumn("发布时间", format="D MMM YYYY, h:mm a"),
                    "播放量": st.column_config.NumberColumn("播放量"),
                },
                width="stretch"
            )
            
            st.download_button(
                "📥 下载 CSV",
                data=df.to_csv(index=False).encode('utf-8-sig'),
                file_name=f"{cname}_data.csv",
                mime="text/csv"
            )

        except HttpError as e:
            st.error(f"API 错误: {e}")
        except Exception as e:
            st.error(f"未知错误: {e}")