# tools/social_media_manager.py
import pandas as pd
import random
import io

# 1. 元数据配置
INFO = {
    "name": "社媒账号分配管理",
    "icon": "👥",
    "desc": "管理多平台账号分配、IP映射及公平人员抽选",
    "category": "办公"
}

# 2. 纯业务逻辑 (Core Logic)
def _generate_random_staff(staff_list, num_to_pick):
    """
    公平随机逻辑：
    返回一个随机排序的列表。如果需求数量大于总人数，则循环抽取。
    """
    if not staff_list:
        return []
    
    shuffled_list = list(staff_list)
    random.shuffle(shuffled_list)
    
    # 如果抽取的数量超过总人数，通过循环补齐（确保公平性）
    result = []
    while len(result) < num_to_pick:
        random.shuffle(shuffled_list)
        result.extend(shuffled_list)
        
    return result[:num_to_pick]

# 3. 界面渲染入口
def main(st):
    st.subheader(f"{INFO['icon']} {INFO['name']}")
    
    # 初始化 Session State (模拟数据库)
    if 'account_data' not in st.session_state:
        st.session_state.account_data = pd.DataFrame(columns=[
            "Platform", "Account_ID", "Status", "Details", "IP_Address", "Staff_Name"
        ])

    # --- 侧边栏：导入与导出 ---
    with st.sidebar:
        st.header("数据管理")
        uploaded_file = st.file_uploader("导入账号CSV", type="csv")
        if uploaded_file:
            try:
                df = pd.read_csv(uploaded_file)
                st.session_state.account_data = df
                st.success("导入成功！")
            except Exception as e:
                st.error(f"导入失败: {e}")

        if not st.session_state.account_data.empty:
            csv_buffer = io.StringIO()
            st.session_state.account_data.to_csv(csv_buffer, index=False)
            st.download_button(
                label="导出账号数据 (CSV)",
                data=csv_buffer.getvalue(),
                file_name="social_accounts_export.csv",
                mime="text/csv"
            )

    # --- 主界面：数据编辑 ---
    st.markdown("### 1. 账号分配总表")
    # 使用 data_editor 实现即时编辑
    edited_df = st.data_editor(
        st.session_state.account_data,
        num_rows="dynamic",
        use_container_width=True,
        key="data_editor"
    )
    if st.button("保存表格修改"):
        st.session_state.account_data = edited_df
        st.success("修改已保存")

    # --- 统计区域 ---
    st.markdown("---")
    st.markdown("### 2. 分布统计")
    if not st.session_state.account_data.empty:
        col1, col2 = st.columns(2)
        with col1:
            st.write("各平台账号数：")
            st.bar_chart(st.session_state.account_data['Platform'].value_counts())
        with col2:
            st.write("人员分配情况：")
            st.write(st.session_state.account_data['Staff_Name'].value_counts())
    else:
        st.info("暂无数据，请通过侧边栏导入或手动添加。")

    # --- 核心功能：公平随机选择 ---
    st.markdown("---")
    st.markdown("### 3. 公平随机抽选人员")
    
    staff_names = st.session_state.account_data['Staff_Name'].dropna().unique().tolist()
    
    if len(staff_names) > 0:
        col_input, col_btn = st.columns([2, 1])
        num_to_pick = col_input.number_input("需要选定的人数", min_value=1, max_value=100, value=1)
        
        if col_btn.button("执行随机抽选", use_container_width=True):
            picked_staff = _generate_random_staff(staff_names, num_to_pick)
            
            st.success(f"抽选完成！本次选定的 {num_to_pick} 位人员如下：")
            
            # 展示结果
            for i, name in enumerate(picked_staff):
                st.markdown(f"**第 {i+1} 位:** `{name}`")
                
            # 自动筛选出被选定人员负责的账号
            st.markdown("**被选中人员负责的详细信息：**")
            detail_view = st.session_state.account_data[
                st.session_state.account_data['Staff_Name'].isin(picked_staff)
            ]
            st.dataframe(detail_view, use_container_width=True)
    else:
        st.warning("人员列表为空，无法进行随机抽选。请在表格的 'Staff_Name' 列录入姓名。")