import opencc
import io

# 1. 元数据配置
INFO = {
    "name": "简繁转换器 (台湾正体)",
    "icon": "🇹🇼",
    "desc": "将简体中文转换为台湾正体，支持 .txt 和 .md (Markdown) 文件",
    "category": "文本处理"
}

# 2. 纯业务逻辑
def convert_string(text):
    """
    核心转换逻辑
    s2twp: Simplified to Traditional (Taiwan Standard) with Phrasing
    """
    if not text:
        return ""
    cc = opencc.OpenCC('s2twp.json')
    return cc.convert(text)

# 3. 界面渲染入口
def main(st):
    st.subheader(f"{INFO['icon']} {INFO['name']}")
    st.markdown("该工具不仅转换汉字，还会根据 **s2twp** 标准转换两岸惯用词汇（例如：`鼠标` -> `滑鼠`，`服务器` -> `伺服器`）。")

    # 使用 Tab 页签区分两种操作模式
    tab1, tab2 = st.tabs(["📝 文本输入模式", "📂 文件上传模式"])

    # --- 模式一：直接粘贴文本 ---
    with tab1:
        col1, col2 = st.columns(2)
        with col1:
            input_text = st.text_area("在此输入简体中文", height=300, placeholder="例如：我们需要更新计算机软件...")
        
        with col2:
            output_text = st.empty() # 占位符
            if input_text:
                converted = convert_string(input_text)
                output_text.text_area("转换结果 (台湾正体)", value=converted, height=300)
            else:
                output_text.text_area("转换结果 (台湾正体)", placeholder="结果将显示在这里...", height=300, disabled=True)

    # --- 模式二：文件上传 ---
    with tab2:
        st.info("支持上传 .txt 或 .md 文件，程序将自动转换并保持原有格式。")
        # 修改点 1: type 增加 'md'
        uploaded_file = st.file_uploader("选择一个文件", type=["txt", "md"])

        if uploaded_file is not None:
            try:
                # 读取上传的文件内容
                string_data = uploaded_file.getvalue().decode("utf-8")
                
                # 获取原文件名和扩展名
                file_name = uploaded_file.name
                file_ext = file_name.split('.')[-1].lower()
                
                # 确定 MIME 类型
                mime_type = "text/markdown" if file_ext == "md" else "text/plain"

                if st.button("开始转换文件", type="primary"):
                    with st.spinner("正在转换中..."):
                        converted_data = convert_string(string_data)
                        
                        st.success(f"转换成功！检测到格式为: .{file_ext}")
                        
                        # 修改点 2: 动态生成文件名和 MIME 类型
                        st.download_button(
                            label=f"📥 下载转换后的 .{file_ext} 文件",
                            data=converted_data,
                            file_name=f"tw_{file_name}",
                            mime=mime_type
                        )
                        
                        # 预览
                        with st.expander("预览转换内容 (前500字)"):
                            st.code(converted_data[:500] + "..." if len(converted_data) > 500 else converted_data, language="markdown")
                            
            except UnicodeDecodeError:
                st.error("文件编码错误：请确保上传的文件是 UTF-8 编码。")
            except Exception as e:
                st.error(f"处理文件时发生未知错误: {e}")