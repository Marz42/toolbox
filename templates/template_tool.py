# tools/template_tool.py

# 1. 元数据配置 (必须)
INFO = {
    "name": "工具名称",
    "icon": "🔧",  # 可以是emoji
    "desc": "一句话描述这个工具的作用",
    "category": "分类名" # 可选：如 "视频", "数据", "办公"
}

# 2. 纯业务逻辑 (Core Logic) - 不含Streamlit代码
def _core_function(input_data):
    # 这里执行实际的计算、下载等
    result = input_data.upper()
    return result

# 3. 界面渲染入口 (UI) (必须)
def main(st):
    st.subheader(f"{INFO['icon']} {INFO['name']}")
    st.markdown(INFO['desc'])
    
    # 输入区
    user_input = st.text_input("请输入内容")
    
    # 执行区
    if st.button("开始执行"):
        if not user_input:
            st.warning("请输入内容！")
            return
            
        with st.spinner("处理中..."):
            try:
                # 调用业务逻辑
                res = _core_function(user_input)
                st.success("成功！")
                st.code(res)
            except Exception as e:
                st.error(f"发生错误: {e}")