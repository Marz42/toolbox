import streamlit as st
import importlib
import os
import sys

# 设置页面配置（必须是第一个st命令）
st.set_page_config(
    page_title="工具箱",
    page_icon="🧰",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- 工具加载逻辑 ---
def load_tools():
    """动态加载 tools 文件夹下的所有符合规范的脚本"""
    tools_map = {}
    tools_dir = "tools"
    
    # 确保 tools 目录存在
    if not os.path.exists(tools_dir):
        os.makedirs(tools_dir)
        
    # 遍历文件
    for filename in os.listdir(tools_dir):
        if filename.endswith(".py") and filename != "__init__.py":
            module_name = filename[:-3]
            try:
                # 动态导入模块
                module = importlib.import_module(f"{tools_dir}.{module_name}")
                
                # 检查是否符合规范 (是否有 INFO 和 main)
                if hasattr(module, "INFO") and hasattr(module, "main"):
                    tool_name = module.INFO.get("name", module_name)
                    tools_map[tool_name] = module
            except Exception as e:
                print(f"Error loading {filename}: {e}")
                
    return tools_map

# --- CSS 加载逻辑 ---
def load_css(file_name):
    with open(file_name) as f:
        st.markdown(f'<style>{f.read()}</style>', unsafe_allow_html=True)

# --- 主程序 ---
def main():
    # 1. 加载样式
    try:
        load_css("assets/style.css")
    except FileNotFoundError:
        st.warning("样式文件未找到，使用默认样式。")

    # 2. 加载工具
    tools_map = load_tools()
    
    # 3. 侧边栏导航
    st.sidebar.image("assets/logo.png", width=50) if os.path.exists("assets/logo.png") else None
    st.sidebar.title("🧰 工具箱菜单")
    
    # 首页选项
    options = ["🏠 首页"] + list(tools_map.keys())
    selected_option = st.sidebar.radio("请选择工具:", options)
    
    st.sidebar.markdown("---")
    st.sidebar.info(f"当前已加载 {len(tools_map)} 个工具")

    # 4. 内容渲染
    if selected_option == "🏠 首页":
        st.title("欢迎使用工具箱")
        st.markdown("### 👋 这里汇集了所有自动化脚本")
        st.markdown("请在左侧侧边栏选择你需要使用的工具。")
        
        # 可以在首页展示工具概览卡片
        st.markdown("---")
        col1, col2, col3 = st.columns(3)
        for i, (name, module) in enumerate(tools_map.items()):
            # 简单的网格布局
            with [col1, col2, col3][i % 3]:
                st.markdown(
                    f"""
                    <div class="tool-card">
                        <h3>{module.INFO['icon']} {name}</h3>
                        <p>{module.INFO['desc']}</p>
                    </div>
                    """, 
                    unsafe_allow_html=True
                )
                
    else:
        # 渲染选中的工具
        tool_module = tools_map[selected_option]
        # 运行该工具的 main 函数
        tool_module.main(st)

if __name__ == "__main__":
    main()