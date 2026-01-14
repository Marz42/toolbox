import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

# 1. 元数据配置
INFO = {
    "name": "YouTube 数据趋势分析 (Pro)",
    "icon": "📈",
    "desc": "支持自定义统计周期（天/周/月）和曲线平滑处理，生成专业的交互式双轴图表。",
    "category": "数据分析"
}

# 2. 纯业务逻辑

def clean_number(x):
    """清洗数字字符串"""
    if isinstance(x, (int, float)): return float(x)
    if isinstance(x, str):
        x = x.strip().lower().replace(',', '').replace(' ', '')
        if 'w' in x: return float(x.replace('w', '')) * 10000
        if 'k' in x: return float(x.replace('k', '')) * 1000
        if 'm' in x: return float(x.replace('m', '')) * 1000000
        try: return float(x)
        except: return 0.0
    return 0.0

def process_data(df, period_rule):
    """
    数据预处理与聚合
    period_rule: 'D' (天), 'W' (周), 'M' (月)
    """
    # 1. 自动寻找关键列
    cols = df.columns
    time_col = next((c for c in cols if '发布时间' in c or 'date' in c.lower()), None)
    view_col = next((c for c in cols if '播放量' in c or 'view' in c.lower()), None)
    
    if not time_col or not view_col:
        raise ValueError(f"无法识别必要列。请确保包含时间(Date)和播放量(Views)相关列。")

    # 2. 清洗与转换
    df = df.copy() # 防止修改原数据
    df[time_col] = pd.to_datetime(df[time_col], errors='coerce')
    df[view_col] = df[view_col].apply(clean_number)
    df = df.dropna(subset=[time_col])
    
    # 3. 设置时间索引并重采样 (核心修改)
    df.set_index(time_col, inplace=True)
    
    # 定义聚合逻辑：播放量求和，视频数计数
    agg_logic = {view_col: 'sum'}
    # 寻找任意一列用于计数视频数量（排除播放量列本身）
    count_col = next((c for c in cols if c != view_col), None)
    if count_col:
        agg_logic[count_col] = 'count'

    # 执行重采样
    # 'D': Day, 'W': Week, 'ME': Month End
    stats = df.resample(period_rule).agg(agg_logic)
    
    # 重命名列
    stats.columns = ['total_views', 'video_count']
    
    # 过滤掉没有数据的周期（可选，看需求，这里保留0值更有意义）
    # stats = stats[stats['total_views'] > 0]

    # 4. 计算趋势 (环比增长)
    stats['diff'] = stats['total_views'].diff().fillna(0)
    
    return stats, time_col

def create_chart(stats_df, period_name, use_smooth, zoom_factor=1.0):
    """创建图表 (优化版：分位数抗干扰 + 手动缩放)"""
    x_format = "%Y-%m-%d"
    if period_name == "按月":
        x_format = "%Y-%m"
    
    fig = make_subplots(
        rows=1, cols=1,
        shared_xaxes=True,
        specs=[[{"secondary_y": True}]]
    )

    # 1. 柱状图
    fig.add_trace(
        go.Bar(
            x=stats_df.index, 
            y=stats_df['total_views'],
            name=f"{period_name}总播放量",
            marker_color='rgba(114, 188, 212, 0.7)',
            hovertemplate='%{x|' + x_format + '}<br>播放量: %{y:,.0f}'
        ),
        secondary_y=False
    )

    # 2. 折线图
    shape_mode = 'spline' if use_smooth else 'linear'
    
    # -----------------------------------------------------------
    # 核心修改：使用分位数 (Quantile) 确定范围，剔除极端值
    # -----------------------------------------------------------
    # 过滤掉无效值
    valid_diffs = stats_df['diff'].dropna()
    
    if len(valid_diffs) > 0:
        # 取 5% 和 95% 处的数据作为基准边界 (忽略最极端的 5% 数据)
        q_low = valid_diffs.quantile(0.05)
        q_high = valid_diffs.quantile(0.95)
        
        # 如果波动太小(全是0)，强制给一个范围
        if q_high == q_low:
            q_high += 10
            q_low -= 10
            
        # 计算当前的幅度
        span = q_high - q_low
        
        # 应用手动缩放倍率 (Zoom Factor)
        # 缩放系数越大，显示范围越小(Zoom In)，曲线波动越明显
        # 这里的逻辑是：范围 = 原始跨度 / 缩放系数
        # 我们保持中心点不变，压缩边界
        center = (q_high + q_low) / 2
        new_half_span = (span / 2) / zoom_factor
        
        # 加上一点点 padding 防止顶格
        final_min = center - (new_half_span * 1.2)
        final_max = center + (new_half_span * 1.2)
        
        y2_range = [final_min, final_max]
    else:
        y2_range = None

    fig.add_trace(
        go.Scatter(
            x=stats_df.index, 
            y=stats_df['diff'],
            name="较上期增减",
            mode='lines+markers',
            marker=dict(size=6, color='#FF6B6B'),
            # 加粗线条
            line=dict(width=3, color='#FF6B6B', shape=shape_mode, smoothing=1.3),
            hovertemplate='波动: %{y:+,.0f}'
        ),
        secondary_y=True
    )
    
    fig.update_layout(
        title=f"<b>📅 播放量趋势分析 ({period_name})</b>",
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(l=20, r=20, t=60, b=20),
        height=500
    )
    
    fig.update_xaxes(tickformat=x_format)
    
    # 左轴
    fig.update_yaxes(title_text="播放量", showgrid=True, secondary_y=False)
    
    # 右轴 (应用计算出的范围)
    fig.update_yaxes(
        title_text="增减趋势", 
        showgrid=False, 
        secondary_y=True,
        range=y2_range,   # <--- 强制应用优化后的范围
        zeroline=True,
        zerolinecolor='rgba(255, 107, 107, 0.4)',
        zerolinewidth=1
    )
    
    return fig

# 3. 界面渲染入口
def main(st):
    st.subheader(f"{INFO['icon']} {INFO['name']}")
    
    # 侧边栏配置区
    with st.expander("⚙️ 分析设置", expanded=True):
        col_opt1, col_opt2 = st.columns(2)
        
        # 1. 周期选择器
        period_map = {"按天": "D", "按周 (周一至周日)": "W-MON", "按月": "ME"}
        selected_label = col_opt1.selectbox("⏱️ 统计周期", list(period_map.keys()), index=1) # 默认改为按周
        period_rule = period_map[selected_label]
        
        # 2. 平滑开关
        use_smooth = col_opt1.toggle("〰️ 开启曲线平滑", value=True)
        
        # 3. [新增] 趋势图缩放滑块 (放在右列)
        zoom_factor = col_opt2.slider(
            "🔍 趋势波幅放大 (Y轴缩放)", 
            min_value=0.5, 
            max_value=10.0, 
            value=1.0, 
            step=0.5,
            help="如果红线太平，请向右拖动此滑块。这会忽略极端值，放大普通波动。"
        )

    uploaded_file = st.file_uploader("上传 CSV 数据文件", type=["csv", "xlsx"])
    
    if uploaded_file:
        try:
            if uploaded_file.name.endswith('.csv'):
                df = pd.read_csv(uploaded_file)
            else:
                df = pd.read_excel(uploaded_file)
                
            # 处理数据
            stats, date_col_name = process_data(df, period_rule)
            
            # --- 核心指标 (根据周期变化) ---
            st.divider()
            c1, c2, c3, c4 = st.columns(4)
            
            total_v = stats['total_views'].sum()
            total_cnt = stats['video_count'].sum()
            
            # 计算平均每期播放量
            avg_v = stats['total_views'].mean()
            
            # 简化周期名称用于显示
            simple_period_name = selected_label.split(' ')[0]

            c1.metric("📊 累计总播放", f"{total_v:,.0f}")
            c2.metric("🎬 视频总数", f"{total_cnt}")
            c3.metric(f"📅 平均{simple_period_name}播放", f"{avg_v:,.0f}")
            c4.metric("📉 统计期数", f"{len(stats)} 期")

            # --- 图表 ---
            st.markdown(f"### 📈 {simple_period_name}趋势图")
            fig = create_chart(stats, simple_period_name, use_smooth, zoom_factor)
            
            # 使用 width="stretch" 替代 use_container_width=True
            st.plotly_chart(fig, width="stretch")

            # --- 详细数据表格 ---
            with st.expander(f"👀 查看详细数据 ({simple_period_name})"):
                # 格式化日期索引以便阅读
                display_df = stats.copy()
                if period_rule == 'ME':
                    display_df.index = display_df.index.strftime('%Y-%m')
                else:
                    display_df.index = display_df.index.strftime('%Y-%m-%d')
                
                st.dataframe(
                    display_df.style.format("{:,.0f}"), 
                    width="stretch"
                )

        except ValueError as e:
            st.error(f"数据错误: {e}")
        except Exception as e:
            st.error(f"发生未知错误: {e}")