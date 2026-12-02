"""周报 Word 导出服务：将 Markdown 格式的周报正文转换为 Word 文档。"""
import re
from io import BytesIO

from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn


def markdown_to_docx(title: str, md_content: str) -> BytesIO:
    doc = Document()

    # 全局默认字体（中文宋体/英文 Calibri）
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)
    style.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")

    # 标题
    h = doc.add_heading(title, level=0)
    for run in h.runs:
        run.font.color.rgb = RGBColor(0x1F, 0x3B, 0x63)
        run.font.name = "Calibri"
        run._element.rPr.rFonts.set(qn("w:eastAsia"), "黑体")

    lines = md_content.split("\n")
    for line in lines:
        line = line.rstrip()
        if not line.strip():
            continue
        if line.startswith("### "):
            p = doc.add_heading(line[4:], level=3)
            _set_cn_font(p, "黑体")
        elif line.startswith("## "):
            p = doc.add_heading(line[3:], level=2)
            _set_cn_font(p, "黑体")
        elif line.startswith("# "):
            p = doc.add_heading(line[2:], level=1)
            _set_cn_font(p, "黑体")
        elif re.match(r"^\s*[-*•]\s+", line):
            p = doc.add_paragraph(style="List Bullet")
            _add_rich_text(p, re.sub(r"^\s*[-*•]\s+", "", line))
        elif re.match(r"^\s*\d+[.、)]\s*", line):
            p = doc.add_paragraph(style="List Number")
            _add_rich_text(p, re.sub(r"^\s*\d+[.、)]\s*", "", line))
        else:
            p = doc.add_paragraph()
            _add_rich_text(p, line)

    buf = BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf


def _set_cn_font(paragraph, cn_font: str):
    for run in paragraph.runs:
        run.font.name = "Calibri"
        run._element.rPr.rFonts.set(qn("w:eastAsia"), cn_font)


def _add_rich_text(paragraph, text: str):
    """支持 **加粗** 行内标记。"""
    parts = re.split(r"(\*\*.*?\*\*)", text)
    for part in parts:
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            run = paragraph.add_run(part[2:-2])
            run.bold = True
        else:
            paragraph.add_run(part)
        paragraph.runs[-1].font.name = "Calibri"
        paragraph.runs[-1]._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
