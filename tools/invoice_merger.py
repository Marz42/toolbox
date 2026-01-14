import streamlit as st
import fitz  # PyMuPDF
from PIL import Image
import io
import base64
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader

# 1. 元数据配置
INFO = {
    "name": "报销单据拼接助手 (V3.1 修复版)",
    "icon": "🧾",
    "desc": "支持逐个录入、独立调整每一页的分割比例，并生成多页 PDF。",
    "category": "办公自动化"
}

# -----------------------------------------------------------------------------
# 核心工具函数
# -----------------------------------------------------------------------------

def pdf_to_image(file_bytes):
    try:
        doc = fitz.open(stream=file_bytes, filetype="pdf")
        if doc.page_count < 1: return None
        page = doc[0]
        pix = page.get_pixmap(dpi=150)
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        doc.close()
        return img
    except:
        return None

def load_image(uploaded_file):
    if uploaded_file is None: return None
    uploaded_file.seek(0)
    file_bytes = uploaded_file.read()
    name = uploaded_file.name.lower()
    if name.endswith('.pdf'):
        return pdf_to_image(file_bytes)
    else:
        try:
            return Image.open(io.BytesIO(file_bytes))
        except:
            return None

def image_to_base64(img):
    if img is None: return ""
    buffered = io.BytesIO()
    img.convert('RGB').save(buffered, format="JPEG", quality=60)
    img_str = base64.b64encode(buffered.getvalue()).decode()
    return f"data:image/jpeg;base64,{img_str}"

def generate_pdf_from_queue(queue_items):
    """
    从队列生成多页 PDF
    queue_items 结构: [(img_top, img_bottom, ratio), ...] 
    注意：这里不再接收全局 ratio_split 参数，而是从每一项中读取
    """
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    a4_w, a4_h = A4
    margin = 28
    
    def draw_img(img, x, y, w, h):
        if img is None: return
        iw, ih = img.size
        aspect = ih / float(iw)
        if iw / ih > w / h:
            dw = w; dh = w * aspect
        else:
            dh = h; dw = h / aspect
        cx = x + (w - dw)/2
        cy = y + (h - dh)/2
        c.drawImage(ImageReader(img), cx, cy, width=dw, height=dh, mask='auto')

    total = len(queue_items)
    
    # 修改点：解包时获取 item_ratio
    for idx, (img_top, img_bottom, item_ratio) in enumerate(queue_items):
        
        # 使用当前页特定的比例
        mid_y = a4_h * (1 - item_ratio)
        
        # 分割线
        c.setDash(3, 3); c.setLineWidth(0.5); c.setStrokeColorRGB(0.7,0.7,0.7)
        c.line(margin, mid_y, a4_w - margin, mid_y)
        
        # 绘制 Top
        h_top = (a4_h * item_ratio) - (margin * 1.5)
        if img_top: draw_img(img_top, margin, mid_y + margin*0.5, a4_w - 2*margin, h_top)
        
        # 绘制 Bottom
        h_bot = (a4_h * (1 - item_ratio)) - (margin * 1.5)
        if img_bottom: draw_img(img_bottom, margin, margin, a4_w - 2*margin, h_bot)
        
        # 页码
        c.setFont("Helvetica", 9); c.setFillColorRGB(0.5,0.5,0.5)
        c.drawString(a4_w - 100, 15, f"Page {idx+1} / {total}")
        c.showPage()
        
    c.save()
    return buffer.getvalue()

# -----------------------------------------------------------------------------
# 主程序
# -----------------------------------------------------------------------------
def main(st):
    st.subheader(f"{INFO['icon']} {INFO['name']}")
    
    # 队列结构变更：[(img1, img2, ratio), ...]
    if 'invoice_queue' not in st.session_state:
        st.session_state['invoice_queue'] = []
    
    if 'uploader_key' not in st.session_state:
        st.session_state['uploader_key'] = 0

    col_input, col_queue = st.columns([1, 1])

    # ================= LEFT: 录入区域 =================
    with col_input:
        st.markdown("### ➕ 添加新单据")
        st.info("上传一对单据 -> 调整比例 -> 确认添加")

        current_key = st.session_state['uploader_key']
        
        file_top = st.file_uploader("1. 上传发票 (Top)", type=['jpg','png','pdf'], key=f"top_{current_key}")
        file_bottom = st.file_uploader("2. 上传凭证 (Bottom)", type=['jpg','png','pdf'], key=f"bot_{current_key}")
        
        curr_top_img = load_image(file_top)
        curr_bot_img = load_image(file_bottom)
        
        if curr_top_img or curr_bot_img:
            st.markdown("###### 👇 当前页面预览 (A4 模拟)")
            
            # 这里是用户调整比例的地方
            ratio = st.slider("分割比例 (Top占比)", 0.2, 0.8, 0.5, 0.05, key="current_ratio")
            
            b64_t = image_to_base64(curr_top_img)
            b64_b = image_to_base64(curr_bot_img)
            
            # HTML 预览 (视觉上使用 ratio)
            html = f"""
            <div style="
                border: 1px solid #ccc; width: 100%; max-width: 400px;
                height: 565px; margin: 0 auto; display: flex; flex-direction: column;
                background: #fff; box-shadow: 0 4px 8px rgba(0,0,0,0.1);">
                <div style="flex: {ratio}; border-bottom: 1px dashed #ccc; display: flex; align-items: center; justify-content: center; overflow: hidden; padding: 10px; background-color: #fafafa;">
                    {f'<img src="{b64_t}" style="max-height:100%; max-width:100%; object-fit:contain;">' if b64_t else '<span style="color:#ddd; font-size:12px;">(发票区域)</span>'}
                </div>
                <div style="flex: {1-ratio}; display: flex; align-items: center; justify-content: center; overflow: hidden; padding: 10px; background-color: #fff;">
                    {f'<img src="{b64_b}" style="max-height:100%; max-width:100%; object-fit:contain;">' if b64_b else '<span style="color:#ddd; font-size:12px;">(凭证区域)</span>'}
                </div>
            </div>
            """
            st.markdown(html, unsafe_allow_html=True)
            
            if st.button("✅ 确认无误，加入列表", type="primary", width="stretch"):
                # 修改点：将 ratio 一并存入队列
                st.session_state['invoice_queue'].append((curr_top_img, curr_bot_img, ratio))
                st.session_state['uploader_key'] += 1
                st.rerun()

    # ================= RIGHT: 队列列表 =================
    with col_queue:
        queue = st.session_state['invoice_queue']
        st.markdown(f"### 🛒 待打印列表 ({len(queue)} 页)")
        
        if len(queue) == 0:
            st.caption("列表为空，请在左侧添加。")
        else:
            # 遍历队列显示缩略图
            for i, item in enumerate(queue):
                # 兼容性处理：防止旧session数据导致崩溃
                if len(item) == 3:
                    im_t, im_b, item_ratio = item
                else:
                    im_t, im_b = item
                    item_ratio = 0.5 # 旧数据默认0.5

                with st.expander(f"第 {i+1} 页 (比例: {item_ratio})", expanded=False):
                    c1, c2 = st.columns(2)
                    if im_t: c1.image(im_t, caption="Top", width="stretch")
                    if im_b: c2.image(im_b, caption="Bottom", width="stretch")
            
            c_undo, c_clear = st.columns(2)
            if c_undo.button("↩️ 撤销最后一项"):
                st.session_state['invoice_queue'].pop()
                st.rerun()
            if c_clear.button("🗑️ 清空列表"):
                st.session_state['invoice_queue'] = []
                st.rerun()

            st.divider()
            
            if st.button("🖨️ 生成最终 PDF", type="primary", width="stretch"):
                with st.spinner("正在合成 PDF..."):
                    # 修改点：调用时不传全局 ratio，而是让函数内部读取每一页的 ratio
                    final_pdf = generate_pdf_from_queue(queue)
                    
                    st.success("生成完毕！")
                    st.download_button(
                        "📥 下载合并 PDF",
                        data=final_pdf,
                        file_name=f"报销单据汇总_{len(queue)}页.pdf",
                        mime="application/pdf"
                    )