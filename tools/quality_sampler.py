import pandas as pd
import io

# 1. 元数据配置
INFO = {
    "name": "ISO 2859-1 智能抽样 (AQL 2.5)",
    "icon": "📊",
    "desc": "依据 ISO 标准表格，根据数据总量自动计算样本量和判定数 (Ac/Re)。",
    "category": "数据处理"
}

# ==========================================
# ISO 2859-1 (ANSI/ASQ Z1.4) 标准数据表
# ==========================================

# Table A: 批量范围上限 -> 各水平对应的字码
# 格式: (上限, {水平: 字码})
TABLE_A = [
    (8,       {'I': 'A', 'II': 'A', 'III': 'B', 'S1': 'A', 'S2': 'A', 'S3': 'A', 'S4': 'A'}),
    (15,      {'I': 'A', 'II': 'B', 'III': 'C', 'S1': 'A', 'S2': 'A', 'S3': 'A', 'S4': 'A'}),
    (25,      {'I': 'B', 'II': 'C', 'III': 'D', 'S1': 'A', 'S2': 'A', 'S3': 'B', 'S4': 'B'}),
    (50,      {'I': 'C', 'II': 'D', 'III': 'E', 'S1': 'A', 'S2': 'B', 'S3': 'B', 'S4': 'C'}),
    (90,      {'I': 'C', 'II': 'E', 'III': 'F', 'S1': 'B', 'S2': 'B', 'S3': 'C', 'S4': 'C'}),
    (150,     {'I': 'D', 'II': 'F', 'III': 'G', 'S1': 'B', 'S2': 'B', 'S3': 'C', 'S4': 'D'}),
    (280,     {'I': 'E', 'II': 'G', 'III': 'H', 'S1': 'B', 'S2': 'C', 'S3': 'D', 'S4': 'E'}),
    (500,     {'I': 'E', 'II': 'H', 'III': 'J', 'S1': 'B', 'S2': 'C', 'S3': 'D', 'S4': 'E'}),
    (1200,    {'I': 'G', 'II': 'J', 'III': 'K', 'S1': 'C', 'S2': 'C', 'S3': 'E', 'S4': 'F'}),
    (3200,    {'I': 'H', 'II': 'K', 'III': 'L', 'S1': 'C', 'S2': 'D', 'S3': 'E', 'S4': 'G'}),
    (10000,   {'I': 'J', 'II': 'L', 'III': 'M', 'S1': 'C', 'S2': 'D', 'S3': 'F', 'S4': 'G'}),
    (35000,   {'I': 'K', 'II': 'M', 'III': 'N', 'S1': 'C', 'S2': 'D', 'S3': 'F', 'S4': 'H'}),
    (150000,  {'I': 'L', 'II': 'N', 'III': 'P', 'S1': 'D', 'S2': 'E', 'S3': 'G', 'S4': 'J'}),
    (500000,  {'I': 'M', 'II': 'P', 'III': 'Q', 'S1': 'D', 'S2': 'E', 'S3': 'G', 'S4': 'J'}),
    (float('inf'), {'I': 'N', 'II': 'Q', 'III': 'R', 'S1': 'D', 'S2': 'E', 'S3': 'H', 'S4': 'K'}),
]

# Table B: AQL 2.5 抽样方案
# 键: 原始字码
# 值: (实际样本量, Ac接收数, Re拒收数, 备注)
# 逻辑说明：根据图片 AQL 2.5 列
# A, B -> 箭头向下 -> 归并到 C (5, 0, 1)
# D, E -> 箭头向上 -> 归并到 C (5, 0, 1)
# P, Q, R -> 箭头向上 -> 归并到 N (500, 21, 22)
TABLE_B_AQL_2_5 = {
    'A': (5, 0, 1, "原码A(2)修正为C"),
    'B': (5, 0, 1, "原码B(3)修正为C"),
    'C': (5, 0, 1, None),
    'D': (5, 0, 1, "原码D(8)修正为C"),
    'E': (5, 0, 1, "原码E(13)修正为C"),
    'F': (20, 1, 2, None),
    'G': (32, 2, 3, None),
    'H': (50, 3, 4, None),
    'J': (80, 5, 6, None),
    'K': (125, 7, 8, None),
    'L': (200, 10, 11, None),
    'M': (315, 14, 15, None),
    'N': (500, 21, 22, None),
    'P': (500, 21, 22, "原码P(800)修正为N"),
    'Q': (500, 21, 22, "原码Q(1250)修正为N"),
    'R': (500, 21, 22, "原码R(2000)修正为N"),
}

# 2. 纯业务逻辑
def get_iso_plan(lot_size, level):
    """
    根据总量和水平计算抽样方案
    """
    # 1. 查 Table A 获取字码
    code_letter = 'A' # 默认
    for limit, levels in TABLE_A:
        if lot_size <= limit:
            code_letter = levels[level]
            break
            
    # 2. 查 Table B 获取数值
    # 如果字码不在表里(极少数情况)，默认回退到C
    plan = TABLE_B_AQL_2_5.get(code_letter, (5, 0, 1, "未知字码"))
    
    return {
        "letter": code_letter,
        "sample_size": plan[0],
        "ac": plan[1],
        "re": plan[2],
        "note": plan[3]
    }

def execute_sampling(df, plan):
    total_rows = len(df)
    target_size = plan['sample_size']
    
    # 规则：如果样本量 >= 总量，则全检
    is_full_check = False
    if target_size >= total_rows:
        target_size = total_rows
        is_full_check = True
    
    # 执行随机抽样
    sampled_df = df.sample(n=target_size)
    
    # 插入原始行号
    sampled_df.insert(0, '原始行号', sampled_df.index + 2)
    
    return sampled_df, target_size, is_full_check

def to_excel_bytes(df):
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False)
    return output.getvalue()

# 3. 界面渲染入口
def main(st):
    st.subheader(f"{INFO['icon']} {INFO['name']}")
    st.markdown("该工具严格遵循 **ISO 2859-1 (Table A & B)** 标准。")

    # 上传区
    uploaded_file = st.file_uploader("上传数据表 (Excel/CSV)", type=['xlsx', 'xls', 'csv'])
    
    if uploaded_file:
        try:
            # 读取数据
            if uploaded_file.name.endswith('.csv'):
                df = pd.read_csv(uploaded_file)
            else:
                df = pd.read_excel(uploaded_file)
            
            lot_size = len(df)
            
            # 布局：左侧配置，右侧显示标准结果
            col1, col2 = st.columns([1, 1])
            
            with col1:
                st.markdown(f"### 📂 数据概况")
                st.info(f"**数据总量 (Lot Size): {lot_size} 行**")
                
                st.markdown("### ⚙️ 检验水平 (Inspection Level)")
                # 选择检验水平
                level_options = ['I', 'II', 'III', 'S1', 'S2', 'S3', 'S4']
                selected_level = st.selectbox(
                    "选择水平 (一般建议 Level II)", 
                    level_options, 
                    index=1, # 默认选中 II
                    help="S1-S4为特殊检验水平(样本少)，I-III为一般检验水平。"
                )
                
                # 实时计算方案
                plan = get_iso_plan(lot_size, selected_level)

            with col2:
                st.markdown("### 📜 抽样方案 (AQL 2.5)")
                
                # 构建展示卡片
                note_str = f"({plan['note']})" if plan['note'] else ""
                
                # 判断是否全检
                if plan['sample_size'] >= lot_size:
                    st.warning(f"⚠️ 样本量 ({plan['sample_size']}) ≥ 总量，建议 **全检**")
                
                st.metric("字码 (Code Letter)", f"{plan['letter']}")
                
                c1, c2, c3 = st.columns(3)
                c1.metric("需抽样数", f"{plan['sample_size']}", delta_color="off")
                c2.metric("✅ 允许 (Ac)", f"{plan['ac']}")
                c3.metric("❌ 拒收 (Re)", f"{plan['re']}", delta_color="inverse")
                
                if note_str:
                    st.caption(f"*注：依据表格箭头修正 {note_str}")

            st.divider()

            # 执行按钮
            if st.button("🚀 按此标准执行抽样", type="primary", width="stretch"):
                with st.spinner("抽样中..."):
                    result_df, real_size, is_full = execute_sampling(df, plan)
                    
                    st.success(f"成功抽取 {real_size} 条数据！")
                    
                    # 结果展示
                    tab1, tab2 = st.tabs(["👀 数据预览", "📊 判定指南"])
                    
                    with tab1:
                        st.dataframe(result_df, height=300)
                    
                    with tab2:
                        st.markdown(f"""
                        #### 质检判定指南
                        1. 请检查下载表格中的 **{real_size}** 个样本。
                        2. 统计其中的**不合格品数量 (d)**。
                        3. 判定逻辑：
                           - 若 **d ≤ {plan['ac']}** : ✅ **整批通过 (Accept)**
                           - 若 **d ≥ {plan['re']}** : ❌ **整批驳回 (Reject)**
                        """)

                    # 下载
                    file_label = f"抽样结果_N{lot_size}_Level{selected_level}_n{real_size}.xlsx"
                    st.download_button(
                        label="📥 下载抽样结果表格",
                        data=to_excel_bytes(result_df),
                        file_name=file_label,
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                    )

        except Exception as e:
            st.error(f"发生错误: {str(e)}")