import fitz  # PyMuPDF
from PIL import Image, ImageEnhance
import io
import streamlit as st

# 1. 元数据配置
INFO = {
    "name": "PDF 扫描件增强器",
    "icon": "📄",
    "desc": "增强扫描版 PDF 的对比度、清晰度，支持压缩体积。",
    "category": "PDF工具"
}

# 2. 纯业务逻辑

def process_single_page(page, dpi, contrast, resize_width):
    """处理单个页面，返回处理后的 PIL Image"""
    # 渲染为 Pixmap
    pix = page.get_pixmap(dpi=dpi, alpha=False)
    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
    
    # 增强对比度
    if contrast != 1.0:
        enhancer = ImageEnhance.Contrast(img)
        img = enhancer.enhance(contrast)

    # 缩放 (按短边)
    if resize_width > 0:
        w, h = img.size
        # 只有当原图大于目标尺寸时才缩放
        if min(w, h) > resize_width:
            if w < h: 
                new_w = resize_width
                new_h = int(h * (resize_width / w))
            else: 
                new_h = resize_width
                new_w = int(w * (resize_width / h))
            img = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
            
    return img

def enhance_pdf_stream(input_bytes, pages_indices, dpi, contrast, resize, quality, progress_bar, status_text):
    """批量处理 PDF"""
    doc = fitz.open(stream=input_bytes, filetype="pdf")
    output_images = []
    
    total = len(pages_indices)
    
    for i, page_idx in enumerate(pages_indices):
        # 越界检查
        if page_idx >= doc.page_count: continue
            
        status_text.text(f"正在处理第 {page_idx + 1} 页 ({i+1}/{total})...")
        progress_bar.progress((i + 1) / total)
        
        # 处理页面
        img = process_single_page(doc[page_idx], dpi, contrast, resize)
        
        # 转换为 RGB 确保兼容性
        output_images.append(img.convert('RGB'))
    
    doc.close()
    
    if not output_images:
        return None

    # 保存为新的 PDF 字节流
    output_buffer = io.BytesIO()
    status_text.text("正在合成 PDF 文件...")
    
    output_images[0].save(
        output_buffer,
        format="PDF",
        save_all=True,
        append_images=output_images[1:],
        quality=quality,
        resolution=dpi
    )
    return output_buffer.getvalue()

def parse_range_str(range_str, max_page):
    """解析 '1-3,5' 格式的字符串"""
    if not range_str.strip() or range_str.lower() == 'all':
        return list(range(max_page))
    
    indices = set()
    parts = range_str.split(',')
    for part in parts:
        try:
            if '-' in part:
                start, end = map(int, part.split('-'))
                # 转换为 0-based 索引
                indices.update(range(max(0, start-1), min(max_page, end)))
            else:
                p = int(part)
                if 1 <= p <= max_page:
                    indices.add(p-1)
        except:
            pass # 忽略错误格式
    return sorted(list(indices))

# 3. 界面渲染入口
def main(st):
    st.subheader(f"{INFO['icon']} {INFO['name']}")
    st.caption("适合处理扫描版文档：提高对比度使文字更清晰，降低分辨率以减小文件体积。")

    # 文件上传
    uploaded_file = st.file_uploader("上传 PDF 文件", type=["pdf"])

    if uploaded_file:
        # 读取基本信息
        input_bytes = uploaded_file.getvalue()
        try:
            doc = fitz.open(stream=input_bytes, filetype="pdf")
            total_pages = doc.page_count
            doc.close()
            st.info(f"文档共 {total_pages} 页。")
        except Exception:
            st.error("无法读取 PDF 文件，文件可能损坏。")
            return

        # --- 参数设置区域 ---
        with st.expander("🛠️ 增强参数设置", expanded=True):
            col1, col2 = st.columns(2)
            
            with col1:
                contrast = st.slider("对比度 (Contrast)", 0.5, 5.0, 2.0, 0.1, help=">1.0 增加黑白对比，<1.0 变灰")
                dpi = st.select_slider("渲染精度 (DPI)", options=[72, 150, 300], value=150, help="越高越清晰，但也越慢")
                
            with col2:
                resize_short = st.number_input("缩放短边至 (px)", value=0, step=100, help="设为 0 不缩放。建议设为 1000-1500 以显著减小体积。")
                quality = st.slider("JPEG 压缩质量", 10, 100, 75, help="越低体积越小，但会有噪点")

        # --- 预览区域 ---
        st.divider()
        st.markdown("### 👁️ 效果预览")
        preview_page_num = st.number_input("选择预览页码", min_value=1, max_value=total_pages, value=1)
        
        if st.button("生成预览"):
            with st.spinner("生成预览中..."):
                doc = fitz.open(stream=input_bytes, filetype="pdf")
                # 处理单页
                prev_img = process_single_page(doc[preview_page_num-1], dpi, contrast, resize_short)
                doc.close()
                
                # 双栏对比（如果可能的话，这里只展示结果）
                st.image(prev_img, caption=f"第 {preview_page_num} 页增强效果", width="stretch")

        # --- 批量处理区域 ---
        st.divider()
        st.markdown("### 🚀 批量处理与下载")
        
        pages_input = st.text_input("处理范围 (默认全部)", placeholder="例如: 1-5, 8, 10-12 或 all")
        
        if st.button("开始处理全部", type="primary"):
            target_indices = parse_range_str(pages_input, total_pages)
            
            if not target_indices:
                st.warning("页面范围无效。")
                return
            
            if len(target_indices) > 50:
                st.warning(f"即将处理 {len(target_indices)} 页，这可能需要一些时间，请耐心等待...")

            # 初始化进度条
            pbar = st.progress(0)
            status = st.empty()
            
            try:
                result_bytes = enhance_pdf_stream(
                    input_bytes, 
                    target_indices, 
                    dpi, 
                    contrast, 
                    resize_short, 
                    quality, 
                    pbar, 
                    status
                )
                
                pbar.progress(100)
                status.success("处理完成！")
                
                # 下载按钮
                file_name_base = uploaded_file.name.rsplit('.', 1)[0]
                st.download_button(
                    label="📥 下载增强后的 PDF",
                    data=result_bytes,
                    file_name=f"{file_name_base}_enhanced.pdf",
                    mime="application/pdf"
                )
            except Exception as e:
                st.error(f"处理过程中发生错误: {e}")