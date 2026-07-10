import opencc
import io
import os
import re
from functools import lru_cache
from typing import Dict, List, Tuple, Set

# 1. 元数据配置
INFO = {
    "name": "简繁转换器 (台湾正体)",
    "icon": "TW",
    "desc": "将简体中文转换为台湾正体，支持自定义转换组和 .txt/.md 文件",
    "category": "文本处理"
}

# 转换组文件夹路径
CGROUPS_DIR = "assets/wiki_cgroups_dicts"

# 分类规则：基于文件名的关键词映射
CATEGORY_RULES = {
    "IT": ["IT", "Software", "Hardware", "Windows", "Games-zh", "Games", "Minecraft", "Nintendo", "SEGA", 
           "Steam", "Disney", "Pixar", "DreamWorks", "Cartoon", "Cyberpunk", "Electronics", "LOL", 
           "Counter-Strike", "Valorant", "MCD", "Square Enix", "BlueArchive"],
    "动漫": ["Anime", "Manga", "Cartoon", "Doraemon", "Pokemon", "OnePiece", "Naruto", 
             "Gundam", "Precure", "BLEACH", "SAO", "HarryPotter", "Marvel", "MCU", 
             "StarWars", "StarTrek", "Simpsons", "SpongeBob", "Disney", "Pixar", 
             "DreamWorks", "Frieren", "OshinoKo", "Solo Leveling", "Spy", "Glee", 
             "Stranger Things", "Wednesday", "Fate", "KingOfFighters", "JoJo", "Naruto",
             "Crayon Shin-chan", "Fujiko Fujio", "Jewelpet", "Danball Senki", "Hayate",
             "Tales", "Summon Night", "Danball Senki", "Saint Seiya", "SPY", "TropicalCycloneName"],
    "体育": ["Sports", "NBA", "NFL", "NHL", "EPL", "Bundesliga", "laliga", "uefa", 
             "Baseball", "Tennis", "Badminton", "Table Tennis", "Soccer", "Football",
             "AC Milan", "Chelseafc", "Leeds United", "Warriors", "Racing", "Snooker", 
             "Olympic", "FAcup", "NWSL", "MCD", "Guangzhou FC"],
    "影视": ["Movie", "TV", "Show", "Series", "Drama", "Netflix", "HBO", "Marvel", 
             "Hollywood", "Bollywood", "JP Show", "KO Show", "ZH Show", "TH Movie",
             "IN Movie", "KO Movie", "KO TV Show", "Game of Thrones", "Stranger Things", 
             "Wednesday", "House", "Glee", "Heroes", "Frozen", "Lalaland", "Les Mis",
             "Charlie Chaplin", "CWBTyphoonOld", "Entertainer", "Half-Life"],
    "音乐": ["Music", "Artist", "Taylor Swift", "Ariana Grande", "Britney Spears", 
             "Lana Del Rey", "Justin Bieber", "TheBeatles", "Glee"],
    "游戏": ["Game", "LOL", "Counter-Strike", "Valorant", "Warcraft", "Minecraft", 
             "Pokemon", "Genshin", "Honkai", "Fate", "KingOfFighters", "Street Fighter", 
             "FIFA", "PES", "NBA2K", "Half-Life", "ResidentEvil", "Warriors", 
             "RainbowSixSiege", "Danball Senki", "Summon Night", "BlueArchive"],
    "地理": ["Places", "USState", "City", "County", "AU Places", "CA Places", 
             "UK Places", "FR Places", "DE Places", "JP Places", "CN Places", 
             "CH Places", "AT Places", "BE Places", "BR Places", "CL Places", 
             "IE Places", "IN Places", "IR Places", "IT Places", "NL Places",
             "PHL Places", "UA toponyms", "MY", "Tunisia", "Pinnacle Islands",
             "Urban", "Geography", "Korea", "Transport"],
    "科学": ["Physics", "Chemistry", "Biology", "Math", "Astronomy", "Medicine",
             "Ecology", "Earthquake", "Weather", "Typhoon", "Cyclone", "CWBTyphoonOld",
             "Pesticide", "Butterfly", "Bird", "Formicidae", "Life", "Linguistics",
             "Psychology", "Psychiatry", "Unit", "Signals and Systems", "SARS-CoV-2"],
    "技术": ["Tech", "Railway", "Transport", "Military", "Firearms", "Ship", 
             "Shipname", "PerryClass", "Bridge", "Aero", "Communication",
             "Electronics", "MediaWiki"],
    "人物": ["People", "Politicians", "Entertainer", "PresidentsUS", "Popes", "Artist",
             "PoliticiansUK", "PoliticiansPT"],
    "其他": []  # 默认分类
}


def get_category(file_name: str) -> str:
    """根据文件名判断分类"""
    base_name = os.path.splitext(file_name)[0]
    for category, keywords in CATEGORY_RULES.items():
        if category == "其他":
            continue
        for keyword in keywords:
            if keyword.lower() in base_name.lower():
                return category
    return "其他"


@lru_cache(maxsize=None)
def load_conversion_group(file_name: str) -> Dict[str, str]:
    """
    加载单个转换组文件，返回简体->繁体的字典
    使用lru_cache缓存结果
    """
    file_path = os.path.join(CGROUPS_DIR, file_name)
    conversion_dict = {}
    
    if not os.path.exists(file_path):
        return conversion_dict
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                # 按制表符分割
                parts = line.split('\t')
                if len(parts) >= 2:
                    simplified = parts[0].strip()
                    traditional = parts[1].strip()
                    if simplified and traditional:
                        conversion_dict[simplified] = traditional
    except Exception as e:
        print(f"Error loading {file_name}: {e}")
    
    return conversion_dict


def get_all_conversion_groups() -> Dict[str, Dict]:
    """
    获取所有可用的转换组信息
    返回: {file_name: {"category": str, "count": int}}
    """
    groups = {}
    
    if not os.path.exists(CGROUPS_DIR):
        return groups
    
    for file_name in os.listdir(CGROUPS_DIR):
        if file_name.endswith('.txt'):
            # 获取条目数
            conv_dict = load_conversion_group(file_name)
            groups[file_name] = {
                "category": get_category(file_name),
                "count": len(conv_dict),
                "display_name": os.path.splitext(file_name)[0]
            }
    
    return groups


def detect_conflicts(selected_groups: List[str]) -> Dict[str, List[str]]:
    """
    检测选中的转换组之间的词汇冲突
    返回: {简体词汇: [包含该词汇的文件列表]}
    """
    conflicts = {}
    word_to_files = {}
    
    for file_name in selected_groups:
        conv_dict = load_conversion_group(file_name)
        for simplified in conv_dict.keys():
            if simplified not in word_to_files:
                word_to_files[simplified] = []
            word_to_files[simplified].append(file_name)
    
    # 找出出现在多个文件中的词汇
    for word, files in word_to_files.items():
        if len(files) > 1:
            conflicts[word] = files
    
    return conflicts


def merge_conversion_groups(selected_groups: List[str]) -> Dict[str, str]:
    """
    合并多个转换组，后加载的覆盖先加载的
    返回合并后的转换字典
    """
    merged = {}
    for file_name in selected_groups:
        conv_dict = load_conversion_group(file_name)
        merged.update(conv_dict)  # 后加载的覆盖先加载的
    return merged


def apply_custom_conversions(text: str, conversion_dict: Dict[str, str]) -> str:
    """
    应用自定义转换组的词汇替换
    使用最长匹配原则（通过字典键长度降序排序实现）
    """
    if not conversion_dict or not text:
        return text
    
    # 按词汇长度降序排序，确保长词优先匹配
    sorted_items = sorted(conversion_dict.items(), key=lambda x: len(x[0]), reverse=True)
    
    result = text
    for simplified, traditional in sorted_items:
        result = result.replace(simplified, traditional)
    
    return result


def convert_string(text: str, selected_groups: List[str] = None) -> Tuple[str, Dict]:
    """
    核心转换逻辑
    1. 先应用自定义转换组
    2. 再使用OpenCC进行简繁转换
    
    返回: (转换后的文本, 统计信息)
    """
    if not text:
        return "", {"custom_replacements": 0, "opencc_used": False}
    
    stats = {"custom_replacements": 0, "opencc_used": True}
    
    # 步骤1: 应用自定义转换组
    if selected_groups:
        conversion_dict = merge_conversion_groups(selected_groups)
        text = apply_custom_conversions(text, conversion_dict)
        stats["custom_replacements"] = len(conversion_dict)
    
    # 步骤2: OpenCC转换
    cc = opencc.OpenCC('s2twp.json')
    result = cc.convert(text)
    
    return result, stats


# 3. 界面渲染入口
def main(st):
    st.subheader(f"{INFO['icon']} {INFO['name']}")
    st.markdown("该工具支持自定义转换组，先应用领域词汇替换，再进行 **s2twp** 标准转换。")
    
    # 初始化session state
    if 'selected_groups' not in st.session_state:
        st.session_state.selected_groups = []
    
    # 获取所有转换组
    all_groups = get_all_conversion_groups()
    
    if not all_groups:
        st.error(f"未找到转换组文件，请检查目录: {CGROUPS_DIR}")
        return
    
    # 按分类组织转换组
    groups_by_category = {}
    for file_name, info in all_groups.items():
        category = info["category"]
        if category not in groups_by_category:
            groups_by_category[category] = []
        groups_by_category[category].append((file_name, info))
    
    # 排序分类
    category_order = ["IT", "动漫", "体育", "影视", "音乐", "游戏", "地理", "科学", "技术", "人物", "其他"]
    sorted_categories = sorted(groups_by_category.keys(), 
                               key=lambda x: (category_order.index(x) if x in category_order else 99, x))
    
    # 创建两列布局
    col_left, col_right = st.columns([1, 2])
    
    with col_left:
        st.markdown("### 转换组选择")
        
        # 搜索框
        search_term = st.text_input("搜索转换组", placeholder="输入关键词搜索...")
        
        # 快捷操作
        quick_col1, quick_col2 = st.columns(2)
        with quick_col1:
            if st.button("全选", use_container_width=True):
                st.session_state.selected_groups = list(all_groups.keys())
                st.rerun()
        with quick_col2:
            if st.button("清空", use_container_width=True):
                st.session_state.selected_groups = []
                st.rerun()
        
        # 按分类显示转换组
        st.markdown("---")
        
        new_selections = []
        
        for category in sorted_categories:
            groups_in_category = groups_by_category[category]
            
            # 过滤搜索结果
            if search_term:
                groups_in_category = [(f, i) for f, i in groups_in_category 
                                      if search_term.lower() in f.lower()]
                if not groups_in_category:
                    continue
            
            with st.expander(f"{category} ({len(groups_in_category)})", expanded=bool(search_term)):
                for file_name, info in sorted(groups_in_category, key=lambda x: x[1]["display_name"]):
                    # 获取当前状态
                    is_selected = file_name in st.session_state.selected_groups
                    
                    # 复选框
                    checkbox_col, info_col = st.columns([3, 1])
                    with checkbox_col:
                        if st.checkbox(
                            f"{info['display_name']}",
                            value=is_selected,
                            key=f"cb_{file_name}"
                        ):
                            new_selections.append(file_name)
                    with info_col:
                        st.caption(f"{info['count']}条")
        
        # 更新session state
        if new_selections != st.session_state.selected_groups:
            st.session_state.selected_groups = new_selections
            st.rerun()
        
        # 显示已选择的数量
        st.markdown("---")
        selected_count = len(st.session_state.selected_groups)
        st.info(f"已选择 **{selected_count}** 个转换组")
        
        # 冲突检测
        if selected_count > 1:
            if st.button("检测冲突", type="secondary"):
                conflicts = detect_conflicts(st.session_state.selected_groups)
                if conflicts:
                    st.warning(f"检测到 **{len(conflicts)}** 个词汇冲突")
                    with st.expander("查看冲突详情"):
                        for word, files in list(conflicts.items())[:20]:  # 只显示前20个
                            st.write(f"- **{word}**: {', '.join([os.path.splitext(f)[0] for f in files])}")
                        if len(conflicts) > 20:
                            st.write(f"... 还有 {len(conflicts) - 20} 个冲突")
                else:
                    st.success("未检测到冲突")
    
    with col_right:
        # 使用 Tab 页签区分两种操作模式
        tab1, tab2 = st.tabs(["文本输入模式", "文件上传模式"])
        
        # --- 模式一：直接粘贴文本 ---
        with tab1:
            input_col, output_col = st.columns(2)
            
            with input_col:
                st.markdown("**输入简体中文**")
                input_text = st.text_area(
                    "在此输入简体中文",
                    height=400,
                    placeholder="例如：我们需要更新计算机软件...",
                    label_visibility="collapsed"
                )
            
            with output_col:
                st.markdown("**转换结果 (台湾正体)**")
                if input_text:
                    with st.spinner("转换中..."):
                        converted, stats = convert_string(
                            input_text, 
                            st.session_state.selected_groups
                        )
                    
                    st.text_area(
                        "转换结果",
                        value=converted,
                        height=350,
                        label_visibility="collapsed"
                    )
                    
                    # 显示统计信息
                    st.caption(f"自定义替换: {stats['custom_replacements']} 条规则 | OpenCC: {'已应用' if stats['opencc_used'] else '未应用'}")
                    
                    # 复制按钮
                    st.code(converted, language="text")
                else:
                    st.text_area(
                        "转换结果",
                        placeholder="结果将显示在这里...",
                        height=400,
                        disabled=True,
                        label_visibility="collapsed"
                    )
        
        # --- 模式二：文件上传 ---
        with tab2:
            st.info("支持上传 .txt 或 .md 文件，程序将自动转换并保持原有格式。")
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
                    
                    # 预览原始内容
                    with st.expander("预览原始内容 (前500字)"):
                        st.code(string_data[:500] + "..." if len(string_data) > 500 else string_data)
                    
                    if st.button("开始转换文件", type="primary"):
                        with st.spinner("正在转换中..."):
                            converted_data, stats = convert_string(
                                string_data,
                                st.session_state.selected_groups
                            )
                            
                            st.success(f"转换成功！检测到格式为: .{file_ext}")
                            
                            # 显示统计信息
                            stat_col1, stat_col2, stat_col3 = st.columns(3)
                            with stat_col1:
                                st.metric("原文长度", f"{len(string_data)} 字符")
                            with stat_col2:
                                st.metric("转换后长度", f"{len(converted_data)} 字符")
                            with stat_col3:
                                st.metric("应用规则", f"{stats['custom_replacements']} 条")
                            
                            # 下载按钮
                            st.download_button(
                                label=f"下载转换后的 .{file_ext} 文件",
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
