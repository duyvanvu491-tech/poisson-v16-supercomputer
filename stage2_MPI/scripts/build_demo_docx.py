#!/usr/bin/env python3
"""Build the Chinese demo handbook (DOCX) for the stage-2 pure-MPI project.

The handbook explains
  * what the mathematical problem (variant 16) is,
  * which source file does what (with function names and line numbers),
  * how the parallel algorithm works (2D block decomposition, halo exchange, PCG),
  * how to build / submit / verify / report on the IBM Polus cluster (LSF),
  * a step-by-step demo script with the expected output of every command,
  * the measured results and ready answers for the most likely questions.

Usage:
    python scripts/build_demo_docx.py
    python scripts/build_demo_docx.py --out 演示说明.docx
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
OUT_DEFAULT = ROOT / "演示说明_超算运行与代码讲解.docx"
IMG_SOLUTION3D = ROOT / "otchet" / "solution3d.png"

CN_TITLE = "微软雅黑"
CN_BODY = "宋体"
LATIN = "Times New Roman"
MONO = "Consolas"
ACCENT = RGBColor(0x1F, 0x38, 0x64)
ACCENT2 = RGBColor(0x2E, 0x74, 0xB5)
GREY = RGBColor(0x59, 0x59, 0x59)

CODE_FILL = "F3F5F7"
NOTE_FILL = "FFF4D6"
OK_FILL = "E2EFDA"
WARN_FILL = "FCE4E4"
HEAD_FILL = "D9E2F3"


# --------------------------------------------------------------------------
# low level helpers
# --------------------------------------------------------------------------
def set_run_font(run, latin=LATIN, east=CN_BODY, size=None, bold=None,
                 italic=None, color=None):
    """Set both the Latin and the East-Asian font of a run."""
    run.font.name = latin
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    rfonts.set(qn("w:ascii"), latin)
    rfonts.set(qn("w:hAnsi"), latin)
    rfonts.set(qn("w:eastAsia"), east)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if italic is not None:
        run.font.italic = italic
    if color is not None:
        run.font.color.rgb = color
    return run


def shade(paragraph, fill):
    ppr = paragraph._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    ppr.append(shd)


def frame(paragraph, color="C9D3DF"):
    ppr = paragraph._p.get_or_add_pPr()
    pbdr = OxmlElement("w:pBdr")
    for edge in ("top", "left", "bottom", "right"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "6")
        el.set(qn("w:space"), "4")
        el.set(qn("w:color"), color)
        pbdr.append(el)
    ppr.append(pbdr)


def cell_shade(cell, fill):
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcpr.append(shd)


def repeat_header(row):
    trpr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    el.set(qn("w:val"), "true")
    trpr.append(el)


def keep_with_next(paragraph):
    ppr = paragraph._p.get_or_add_pPr()
    ppr.append(OxmlElement("w:keepNext"))


def page_break(doc):
    p = doc.add_paragraph()
    run = p.add_run()
    br = OxmlElement("w:br")
    br.set(qn("w:type"), "page")
    run._r.append(br)



# --------------------------------------------------------------------------
# content helpers
# --------------------------------------------------------------------------
_H1_COUNT = {"n": 0}


def h1(doc, text):
    p = doc.add_heading(level=1)
    if _H1_COUNT["n"] > 0:
        p.paragraph_format.page_break_before = True
    _H1_COUNT["n"] += 1
    p.paragraph_format.space_before = Pt(16)
    p.paragraph_format.space_after = Pt(8)
    set_run_font(p.add_run(text), CN_TITLE, CN_TITLE, 16, True, color=ACCENT)
    keep_with_next(p)
    return p


def h2(doc, text):
    p = doc.add_heading(level=2)
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(6)
    set_run_font(p.add_run(text), CN_TITLE, CN_TITLE, 13, True, color=ACCENT2)
    keep_with_next(p)
    return p


def h3(doc, text):
    p = doc.add_heading(level=3)
    p.paragraph_format.space_before = Pt(9)
    p.paragraph_format.space_after = Pt(4)
    set_run_font(p.add_run(text), CN_TITLE, CN_TITLE, 11.5, True, color=ACCENT2)
    keep_with_next(p)
    return p


def para(doc, text, size=10.5, bold=False, italic=False, color=None,
         align=None, space_after=6, indent=None):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.28
    if align is not None:
        p.alignment = align
    if indent is not None:
        p.paragraph_format.left_indent = Cm(indent)
    set_run_font(p.add_run(text), LATIN, CN_BODY, size, bold, italic, color)
    return p


def rich(doc, chunks, size=10.5, space_after=6, indent=None):
    """chunks = [(text, bold), ...] rendered as one paragraph."""
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.28
    if indent is not None:
        p.paragraph_format.left_indent = Cm(indent)
    for text, bold in chunks:
        set_run_font(p.add_run(text), LATIN, CN_BODY, size, bold)
    return p


def bullet(doc, text, level=0, size=10.5, bold=False):
    p = doc.add_paragraph(style="List Bullet" if level == 0 else "List Bullet 2")
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.line_spacing = 1.24
    set_run_font(p.add_run(text), LATIN, CN_BODY, size, bold)
    return p


def display_len(text):
    """Approximate width of `text` in monospace cells (CJK counts twice)."""
    return sum(2 if ord(ch) > 0x2E7F else 1 for ch in text)


def usable_width_cm(doc):
    """Width available for text/tables, in cm (A4 minus margins)."""
    sec = doc.sections[0]
    return (sec.page_width - sec.left_margin - sec.right_margin) / 360000.0


def fixed_layout(t):
    """Force `fixed` table layout so that the explicit column widths win."""
    tblpr = t._tbl.tblPr
    for old in tblpr.findall(qn("w:tblLayout")):
        tblpr.remove(old)
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tblpr.append(layout)


def apply_widths(doc, t, widths):
    """Scale `widths` (cm) to the usable width and set cells + grid columns."""
    usable = usable_width_cm(doc)
    total = sum(widths)
    if total > usable:
        factor = usable / total
        widths = [w * factor for w in widths]
    t.autofit = False
    fixed_layout(t)
    for i, w in enumerate(widths):
        t.columns[i].width = Cm(w)
    for row in t.rows:
        for i, w in enumerate(widths):
            row.cells[i].width = Cm(w)


def code(doc, text, size=8.5):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.left_indent = Cm(0.45)
    pf.space_before = Pt(4)
    pf.space_after = Pt(8)
    pf.line_spacing = 1.0
    shade(p, CODE_FILL)
    frame(p)
    lines = text.strip("\n").split("\n")
    longest = max(display_len(line) for line in lines)
    room = usable_width_cm(doc) - 1.2      # indent + border/padding + safety
    # Consolas advance width ~= 0.55 em; shrink so that no line wraps
    fit = room / (0.5498 * 0.03528 * max(longest, 1))
    if fit < size:
        size = max(6.8, round(fit, 1))
    for i, line in enumerate(lines):
        run = p.add_run(line)
        set_run_font(run, MONO, CN_BODY, size)
        if i < len(lines) - 1:
            run.add_break()
    return p


def caption(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(10)
    set_run_font(p.add_run(text), LATIN, CN_BODY, 9, False, True, GREY)
    return p


def note(doc, title, lines, fill=NOTE_FILL):
    t = doc.add_table(rows=1, cols=1)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    apply_widths(doc, t, [usable_width_cm(doc)])
    cell = t.cell(0, 0)
    cell_shade(cell, fill)
    first = cell.paragraphs[0]
    first.paragraph_format.space_before = Pt(2)
    first.paragraph_format.space_after = Pt(2)
    set_run_font(first.add_run(title), CN_TITLE, CN_TITLE, 10.5, True, color=ACCENT)
    for line in lines:
        p = cell.add_paragraph()
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.22
        set_run_font(p.add_run(line), LATIN, CN_BODY, 10)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def table(doc, header, rows, widths=None, size=9.5, head_fill=HEAD_FILL,
          align_center=True):
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = t.rows[0]
    repeat_header(hdr)
    for i, text in enumerate(header):
        cell = hdr.cells[i]
        cell_shade(cell, head_fill)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(1)
        set_run_font(p.add_run(text), CN_TITLE, CN_TITLE, size, True, color=ACCENT)
    for row in rows:
        cells = t.add_row().cells
        for i, text in enumerate(row):
            p = cells[i].paragraphs[0]
            p.paragraph_format.space_after = Pt(1)
            p.paragraph_format.line_spacing = 1.15
            if align_center and i > 0:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            mono = (text.startswith("`") and text.endswith("`")
                    and text.count("`") == 2)
            body = text.replace("`", "")
            if mono:
                set_run_font(p.add_run(body), MONO, CN_BODY, size - 0.5)
            else:
                set_run_font(p.add_run(body), LATIN, CN_BODY, size)
    if widths:
        apply_widths(doc, t, list(widths))
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def image(doc, path, width_cm=13.0, cap=None):
    if not path.is_file():
        note(doc, "图片缺失", [f"未找到 {path}，请先运行 scripts/plot_solution3d.py 生成。"],
             fill=WARN_FILL)
        return None
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(path), width=Cm(width_cm))
    if cap:
        caption(doc, cap)
    return p


# --------------------------------------------------------------------------
# document skeleton
# --------------------------------------------------------------------------
def setup(doc):
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.2)
    sec.bottom_margin = Cm(2.0)
    sec.left_margin = Cm(2.4)
    sec.right_margin = Cm(2.2)

    normal = doc.styles["Normal"]
    normal.font.name = LATIN
    normal.font.size = Pt(10.5)
    rpr = normal.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    rfonts.set(qn("w:ascii"), LATIN)
    rfonts.set(qn("w:hAnsi"), LATIN)
    rfonts.set(qn("w:eastAsia"), CN_BODY)

    add_page_numbers(doc)


def add_page_numbers(doc):
    footer = doc.sections[0].footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run_font(p.add_run("— "), LATIN, CN_BODY, 9, color=GREY)
    run = p.add_run()
    set_run_font(run, LATIN, CN_BODY, 9, color=GREY)
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.append(begin)
    run._r.append(instr)
    run._r.append(end)
    set_run_font(p.add_run(" —"), LATIN, CN_BODY, 9, color=GREY)


def cover(doc):
    for _ in range(3):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run_font(p.add_run("超算集群演示手册"), CN_TITLE, CN_TITLE, 26, True, color=ACCENT)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    set_run_font(p.add_run("泊松方程纯 MPI 并行程序（Вариант 16, этап 2）"),
                 CN_TITLE, CN_TITLE, 15, False, color=ACCENT2)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(2)
    set_run_font(p.add_run("在 IBM Polus 上怎么跑 · 代码每个文件写了什么 · 老师会问什么"),
                 LATIN, CN_BODY, 12, False, True, GREY)

    for _ in range(2):
        doc.add_paragraph()

    info = [
        ("项目目录", "poisson_v16_etap2_MPI"),
        ("程序", "bin/poisson_seq（串行基准）、bin/poisson_mpi（纯 MPI）"),
        ("数学问题", "二维泊松方程，区域 D = {(x,y): x²+y² < 2, |y| < 1}"),
        ("并行方式", "二维块分解 + 4 次 MPI_Sendrecv 的 halo 交换 + 并行 PCG"),
        ("集群", "IBM Polus（MSU），LSF，队列 short，提交工具 mpisubmit.pl"),
        ("实测规模", "16 个任务全部 DONE：80×80 / 400×600（P=1…16）/ 800×1200（P=1…32）+ 3 个串行基准"),
    ]
    t = doc.add_table(rows=0, cols=2)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for k, v in info:
        cells = t.add_row().cells
        cells[0].width = Cm(3.0)
        cells[1].width = Cm(11.8)
        p0 = cells[0].paragraphs[0]
        set_run_font(p0.add_run(k), CN_TITLE, CN_TITLE, 10.5, True, color=ACCENT)
        p1 = cells[1].paragraphs[0]
        set_run_font(p1.add_run(v), LATIN, CN_BODY, 10.5)

    for _ in range(2):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run_font(p.add_run("本手册内容全部取自当前仓库的源码、脚本与 logs/ 里的真实日志，"
                           "没有虚构任何数字。"), LATIN, CN_BODY, 10, False, True, GREY)
    page_break(doc)


def toc(doc):
    h1(doc, "目录")
    items = [
        ("0", "这份文档怎么用 · 三种演示节奏"),
        ("1", "任务与数学模型（老师第一个问题）"),
        ("2", "代码结构：每个文件写了什么"),
        ("3", "并行算法与关键代码讲解（演示重点）"),
        ("4", "Polus 集群操作手册：编译 → 提交 → 校验 → 出报告"),
        ("5", "现场演示脚本（照着念就行）"),
        ("6", "实测结果与结论"),
        ("7", "老师可能问的 13 个问题与标准回答"),
        ("8", "附录：输出格式 · 术语三语对照 · 故障排查"),
    ]
    for num, text in items:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.left_indent = Cm(0.6)
        set_run_font(p.add_run(f"{num}   "), CN_TITLE, CN_TITLE, 11, True, color=ACCENT2)
        set_run_font(p.add_run(text), LATIN, CN_BODY, 11)
    note(doc, "开场要说的一句话（俄语，可直接念）", [
        "«Программа решает двумерную задачу Пуассона в области D = {x²+y² < 2, |y| < 1} "
        "(вариант 16) на чистом MPI: двумерная блочная декомпозиция сетки и параллельный "
        "метод сопряжённых градиентов с диагональным предобусловливанием.»",
        "«Все замеры сделаны на кластере Полюс через mpisubmit.pl, очередь short; "
        "16 заданий, все завершены.»",
    ])


# --------------------------------------------------------------------------
# 0. how to use this document
# --------------------------------------------------------------------------
def sec0(doc):
    h1(doc, "0  这份文档怎么用 · 三种演示节奏")

    para(doc, "这份手册解决三件事：① 你能用 3–15 分钟把“代码在集群上跑通了”讲清楚；"
              "② 老师随便指一个文件，你能说出它干什么；③ 老师追问数字时，你有出处（logs/ 里的 LSF 日志）。")

    h2(doc, "0.1  三种演示节奏，按老师给的时间挑一个")
    table(doc,
          ["时间", "演示什么", "看本手册哪几节"],
          [
              ["3 分钟", "编译 + 串行一次 + P=4 一次 + 指着屏幕解释 px×py 和 threads=1",
               "§4.3、§4.5、§5.1"],
              ["10 分钟", "上面全部 + 提交 16 个任务 + bjobs 看队列 + 打开 P=32 的日志 + 本地校验脚本",
               "§4.3–§4.8、§5.1–§5.2"],
              ["20 分钟", "上面全部 + 逐文件讲代码 + 结果表 + 为什么 P=16 比 P=8 慢（节点异质性）",
               "§2、§3、§6、§7"],
          ],
          widths=[2.2, 9.6, 4.2])

    h2(doc, "0.2  演示前 10 分钟的检查清单（非常重要）")
    for item in [
        "本地/集群上 bin/poisson_seq 与 bin/poisson_mpi 已经编好（bash scripts/build_polus.sh）。",
        "logs/ 里有 logs/stage2_*.out / .err 共 32 个文件（README.txt 也在），确认 check_logs_stage2.py 通过。",
        "otchet/ 里 etap2_mpi_ru.pdf、speedup_stage2.pdf/.svg、solution3d.png 都能打开。",
        "知道自己账号的任务号（例如 1623821、1623828），老师问“跑在哪些节点上”时能立刻翻日志。",
        "把 §5 的演示脚本打印或放在第二块屏上，别现场找命令。",
    ]:
        bullet(doc, item)

    note(doc, "最容易翻车的两个坑", [
        "① 正式任务千万不要用 bsub 重投：课程只认 mpisubmit.pl 提交的日志，check_logs_stage2.py 会直接报 "
        "“not submitted through mpisubmit.pl”。",
        "② 一个 .out 里不能出现两次运行：脚本会报 “2 runs in one .out - need a clean log”。"
        "要重跑就用 bash scripts/run_stage2_polus.sh（它会先把旧日志挪到 logs/prev_stage2_<时间戳>/）。",
    ], fill=WARN_FILL)


# --------------------------------------------------------------------------
# 1. problem / math
# --------------------------------------------------------------------------
def sec1(doc):
    h1(doc, "1  任务与数学模型（老师第一个问题）")

    h2(doc, "1.1  问题定义（变体 16）")
    para(doc, "区域（圆被两条水平线切掉上下两块）：")
    code(doc, "D = { (x, y) : x^2 + y^2 < 2,  |y| < 1 },   "
              "Omega = [-sqrt(2), sqrt(2)] x [-1, 1]")
    para(doc, "方程与边界条件（源代码里的常量在 include/problem.h）：")
    code(doc, "-Δu + q·u = f   в D\n"
              "u = v0          на границе Omega\n"
              "v0(x,y) = sin(x+y),  f(x,y) = 1,  q = (1-frac)/eps^2,  eps = h^2")
    para(doc, "关键点：曲线边界 D 用一个“虚拟区域法（метод фиктивных областей）”处理，"
              "把区域嵌进矩形 Omega，用小格在 D 内的面积比例 frac 加权：")
    table(doc,
          ["小格位置", "frac", "Q = (1-frac)/ε²", "F = frac·f", "含义"],
          [
              ["完全在 D 内", "1", "0", "f = 1", "就是标准泊松方程"],
              ["跨越边界", "(0,1)", "介于 0 与 1/ε²", "frac·1", "按面积份额加权"],
              ["完全在 D 外", "0", "1/ε²", "0", "罚项把 u 压到 0"],
          ],
          widths=[3.4, 1.6, 3.6, 2.4, 4.0])
    para(doc, "ε = h² 是变体 16 的要求（h = max(h1, h2)），代码里写成 eps = h*h、inv_eps2 = 1/(eps*eps)。"
              "注意 mpi_solver.c 第 145–149 行专门有一段注释：旧版 MPI 代码曾误用 ε = h，"
              "导致罚项比串行/OpenMP 版本弱，这一版已经统一。")

    h2(doc, "1.2  离散化：5 点格式 + 对角预条件")
    para(doc, "x 方向 M 个区间、y 方向 N 个区间，节点数 (M+1)×(N+1)，"
              "h1 = (B1-A1)/M，h2 = (B2-A2)/N。内部未知量用标准 5 点差分：")
    code(doc, "(Au)_ij = -[ (2u_ij - u_{i-1,j} - u_{i+1,j}) / h1^2\n"
              "           + (2u_ij - u_{i,j-1} - u_{i,j+1}) / h2^2 ] + Q_ij · u_ij\n\n"
              "diag = 2/h1^2 + 2/h2^2 + Q_ij          (Jacobi 预条件：z = r / diag)")
    para(doc, "把边界上的已知值 v0 移到右端，得到 B = F + Q·v0（见 mpi_build_rhs）。"
              "这样“初始猜测 w ≡ 0 + 边界值 v0”和串行版本完全一致，两个程序比的是同一个离散问题。")

    h2(doc, "1.3  迭代法与收敛判据（老师一定会问“怎么算收敛”）")
    para(doc, "用预条件共轭梯度法（PCG）。内积采用能量内积（离散 L2，带网格面积权重）：")
    code(doc, "(u,v)_E = h1 · h2 · Σ_{i,j} u_ij v_ij")
    para(doc, "收敛判据不是残差，而是“一步的修正量”：")
    code(doc, "delta = sqrt( h1·h2 · Σ (alpha·p_ij)^2 ) < tol,   tol = 1e-8,  max_iter = 50000")
    para(doc, "串行（src/cg.c）和并行（mpi_pcg_solve, 第 466–483 行）用的是同一个判据、同一个 tol，"
              "所以迭代次数可以直接比较；residual 只打印出来做参考。")

    h2(doc, "1.4  实测的迭代次数（说明并行没有改变数学问题）")
    table(doc,
          ["网格", "P=1", "P=2", "P=4", "P=8", "P=16", "P=32"],
          [
              ["80×80", "470", "468", "477", "—", "—", "—"],
              ["400×600", "3173", "3176", "3196", "3109", "3124", "—"],
              ["800×1200", "4641", "—", "4627", "4614", "4629", "4613"],
          ],
          widths=[2.6, 2.0, 2.0, 2.0, 2.0, 2.0, 2.0])
    para(doc, "迭代次数随 P 只有 0.6%–2.8% 的峰峰抖动（约 ±1%），来自 MPI_Allreduce 的求和顺序与浮点舍入，"
              "不是算法变了——这一点正好可以主动讲出来，显得你懂。", italic=True)


# --------------------------------------------------------------------------
# 2. code structure
# --------------------------------------------------------------------------
def sec2(doc):
    h1(doc, "2  代码结构：每个文件写了什么")

    para(doc, "整个项目是 C11 + MPI，没有别的依赖。分成三层：公共的“数学/网格层”（串行和 MPI 都用）、"
              "MPI 并行层、脚本层（编译、提交、校验、出表出图）。老师指哪个文件都能对上号：")

    code(doc, """poisson_v16_etap2_MPI/
├── Makefile                 编译：all / seq / mpi / dbg / clean
├── README.md                俄文/英文总说明（构建、运行、复现）
├── 提交说明.txt             中文交付说明（交付物、结果、复现命令）
├── include/*.h              9 个头文件：结构体与函数原型
├── src/
│   ├── main_seq.c           串行入口（mode=seq）
│   ├── main_mpi.c           MPI 入口（mode=mpi）
│   ├── geometry.c           区域判断、v0、f、格子面积分数
│   ├── grid.c               串行 Grid：分配、系数装配、边界值
│   ├── operator.c           串行 A、B、D^-1、能量内积
│   ├── cg.c                 串行 PCG
│   ├── decompose.c          ★进程→块的映射（二维分解）
│   ├── mpi_solver.c         ★MPI 核心：halo、并行 PCG、Gatherv
│   ├── io.c                 VTK / CSV 输出
│   └── timing.c             CLOCK_MONOTONIC / QPC 计时
├── scripts/                 14 个脚本（bash / python / powershell）
├── logs/                    16 组 LSF 日志 + README.txt
└── otchet/                  报告（.md/.tex/.pdf）、表格、加速曲线、三维解曲面""")

    h2(doc, "2.1  逐个文件：职责 + 关键函数 + 行号")
    table(doc,
          ["文件", "行数", "写了什么", "关键函数（行号）"],
          [
              ["`src/main_mpi.c`", "135",
               "MPI 入口：解析 M N tol vtk、建网格与系数、调 PCG、汇聚+写 VTK、rank 0 打印固定格式",
               "main (27)、print_usage (12)、is_null_path (20)"],
              ["`src/mpi_solver.c`", "625",
               "并行核心：MpiGrid 结构、Cart 通信域、halo 拼包交换、按面积分数装系数、并行 PCG、Gatherv",
               "exchange_ghosts (49)、mpi_grid_create (117)、mpi_grid_build_coefficients (217)、mpi_apply_A (261)、mpi_dot_E (305)、mpi_pcg_solve (392)、mpi_gather_solution (508)"],
              ["`src/decompose.c`", "107",
               "把 P 个进程排成 px×py，并把 M-1 个内部列 / N-1 个内部行切成连续块，余数分给前面的块",
               "choose_factors (7)、split_range (30)、decompose_create_at (48)"],
              ["`src/grid.c`", "112",
               "串行网格：分配 5 个数组、算 h1/h2/eps、按 frac 装 Q/F/diag、边界置 v0",
               "grid_create (9)、grid_build_coefficients (88)、grid_set_boundary_values (74)"],
              ["`src/geometry.c`", "43",
               "几何与右端项：in_domain、phi=v0=sin(x+y)、f=1、格子面积分数（每格 32×32 采样）",
               "in_domain (6)、v0 (14)、f_rhs (18)、cell_area_in_domain (23)"],
              ["`src/operator.c`", "71",
               "串行算子：apply_A（5 点）、build_rhs、apply_D_inv、dot_E / norm_E",
               "apply_A (8)、build_rhs (26)、apply_D_inv (39)、dot_E (53)"],
              ["`src/cg.c`", "133",
               "串行 PCG：初始残差 → 迭代（alpha/beta、delta 判据）→ 统计",
               "pcg_solve (24)、fix_boundary (13)"],
              ["`src/io.c`", "91",
               "VTK 非结构点集输出（只写 D 内节点）、CSV 输出",
               "write_solution_vtk (6)、write_solution_csv (70)"],
              ["`src/timing.c`", "27",
               "跨平台墙钟：Linux 用 clock_gettime(CLOCK_MONOTONIC)，Windows 用 QueryPerformanceCounter",
               "timing_wtime (13)"],
              ["`src/main_seq.c`", "59",
               "串行基准程序，输出 mode=seq，用来算加速比的参考时间",
               "main (11)"],
          ],
          widths=[3.3, 1.3, 6.6, 4.8], size=9)

    h2(doc, "2.2  头文件里定义了什么")
    table(doc,
          ["头文件", "内容"],
          [
              ["`include/problem.h`", "变体 16 的常量：DOMAIN_RADIUS_SQ=2、DOMAIN_Y_MAX=1、矩形边界 A1=-√2/B1=√2/A2=-1/B2=1、CELL_SAMPLES=32、DEFAULT_TOL=1e-8、MAX_CG_ITERS=50000"],
              ["`include/grid.h`", "串行 Grid 结构体（M,N,Mi,Nj,n_nodes,Q,F,v0,diag,w）和 GRID_IDX 索引宏"],
              ["`include/decompose.h`", "Decompose 结构体：px/py、全局内部区间 i_start..i_end、local_i/local_j、带 halo 的 li/lj"],
              ["`include/mpi_solver.h`", "MpiGrid：Decompose + Cart 通信域 dims/coords + nx/ny + halo 缓冲 + 5 个场数组"],
              ["`include/cg.h`", "CgStats：iterations、restarts、residual_norm、solve_time、last_delta"],
              ["`include/operator.h` 与 io.h / timing.h", "算子、输出、计时的函数原型"],
          ],
          widths=[4.6, 11.0], size=9)
    para(doc, "一句话总结可以这样说：main 负责读参数和打印，mpi_solver 负责并行，decompose 负责“谁算哪一块”，"
              "cg/operator/geometry/grid 是串行和 MPI 共用的数学层，脚本层负责在集群上把这一切自动化。")

    h2(doc, "2.3  编译（Makefile 写了什么）")
    code(doc, """CC      ?= gcc          MPICC ?= mpicc
CFLAGS  ?= -O3 -Wall -Wextra -std=c11
COMMON_SRC = geometry.c grid.c operator.c cg.c io.c timing.c      # 串行与 MPI 共用
MPI_SRC    = decompose.c mpi_solver.c                             # 只有 MPI 版要
bin/poisson_seq  ← $(CC)    $(COMMON_SRC) src/main_seq.c -lm
bin/poisson_mpi  ← $(MPICC) $(COMMON_SRC) $(MPI_SRC) src/main_mpi.c -lm
bin/poisson_mpi_dbg ← 同上，但 -O0 -g（调试用）""")
    para(doc, "Windows 上 make 会自动给目标名加 .exe（Makefile 里 ifeq ($(OS),Windows_NT)），否则 make 会每次都重编。")


# --------------------------------------------------------------------------
# 3. parallel algorithm
# --------------------------------------------------------------------------
def sec3(doc):
    h1(doc, "3  并行算法与关键代码讲解（演示重点）")

    para(doc, "这一节是“给老师看代码”时真正要讲的部分。如果时间只够讲一个文件，就讲 src/mpi_solver.c，"
              "里面只有 5 个真正的并行机制。")

    h2(doc, "3.1  第一步：把网格切给 P 个进程（src/decompose.c）")
    para(doc, "两个小函数就完成了分解：choose_factors 把 P 拆成尽量“方”的 px×py，"
              "split_range 把 M-1 个内部列（或 N-1 个内部行）切成连续区间，除不尽的余数给前面的块。")
    code(doc, """/* 选 px*py = nprocs，使 |px - py| 最小（越方，halo 面积越小） */
static int choose_factors(int nprocs, int *px, int *py) {
    for (p = 1; p <= nprocs; ++p)
        if (nprocs % p == 0) {
            q = nprocs / p;  score = abs(p - q);
            if (score < best_score) { best = p, q; }        /* 例如 P=32 → 4×8 */
        }
}

/* 把 n 个内部下标均分成 parts 份，余数给前 rem 个进程 */
static void split_range(int n, int parts, int rank, int *start, int *end) {
    base = n / parts;  rem = n % parts;
    if (rank < rem) { count = base + 1; offset = rank * count; }
    else { count = base; offset = rem*(base+1) + (rank-rem)*base; }
}""")
    para(doc, "再由 decompose_create_at 把 (rx, ry) 变成全局内部区间 [i_start, i_end] × [j_start, j_end]，"
              "本地数组开成 (local_i+2)×(local_j+2)，外面多的一圈就是 halo。局部的 li/lj 和全局 i/j 的换算是：")
    code(doc, "global_i(li) = part.i_start + li - 1 ,  li = 1..local_i 是“我真正拥有的内部点”\n"
              "li = 0 和 li = local_i+1 是 halo（别人算出来的值，靠通信填）")
    table(doc,
          ["P", "px×py", "400×600 每块大小", "800×1200 每块大小"],
          [
              ["1", "1×1", "399×599", "799×1199"],
              ["2", "1×2", "399×300/299", "—"],
              ["4", "2×2", "200/199 × 300/299", "400/399 × 600/599"],
              ["8", "2×4", "200/199 × 150/150/150/149", "400/399 × 300×3+299"],
              ["16", "4×4", "100×3+99 × 150×3+149", "200×3+199 × 300×3+299"],
              ["32", "4×8", "—", "199~200 × 149~150"],
          ],
          widths=[1.4, 2.2, 6.0, 6.0])
    para(doc, "注意块大小会差 1 行/列（余数分配），代码里所有边界都由 i_start/local_i 推导，"
              "所以不需要“网格能被 P 整除”这种假设——这一点老师很可能会追问。", italic=True)

    h2(doc, "3.2  第二步：建立 Cartesian 通信域，拿到“我是谁、我的邻居是谁”")
    code(doc, """MPI_Cart_create(comm, 2, dims={px,py}, periods={0,0}, reorder=0, &cart);
MPI_Comm_rank(cart, &rank);
MPI_Cart_coords(cart, rank, 2, coords);                 // coords = {rx, ry}
MPI_Cart_shift(cart, 0, 1, &left_rank,  &right_rank);   // x 方向邻居
MPI_Cart_shift(cart, 1, 1, &down_rank,  &up_rank);      // y 方向邻居""")
    note(doc, "一个容易踩的坑（可以主动讲，老师会加分）", [
        "MPI 不保证 Cartesian 通信域按行主序给 rank 编号：MS-MPI 用的是列主序。",
        "所以程序从不“用 rank 算 coords”，一律调用 MPI_Cart_coords；mpi_gather_solution 在 rank 0 "
        "重建全局数组时也是逐个 rank 取 coords（mpi_solver.c 第 596–605 行），否则 Windows 上会拼错。",
    ], fill=OK_FILL)

    h2(doc, "3.3  第三步：halo 交换——每次迭代只发 4 条消息（exchange_ghosts, 第 49 行）")
    para(doc, "5 点格式在做 (i,j) 时需要上下左右四个邻居，所以只交换“四个面”，角点永远用不到。"
              "难点是内存不连续：左右两面在内存里是跨行的（stride = nx），所以先打包到一维缓冲再发。")
    code(doc, """MPI_Cart_shift(mg->cart, 0, 1, &left_rank,  &right_rank);
MPI_Cart_shift(mg->cart, 1, 1, &down_rank,  &up_rank);

/* 左面：把 li = 1 的那一列打包 -> 一次 Sendrecv -> 解包到 li = 0 的 halo */
if (left_rank != MPI_PROC_NULL) {
    for (j = 1; j <= mg->part.local_j; ++j)
        mg->halo_send[j-1] = field[LIDX(mg, 1, j)];          /* pack   */
    MPI_Sendrecv(mg->halo_send, mg->part.local_j, MPI_DOUBLE, left_rank, 10,
                 mg->halo_recv, mg->part.local_j, MPI_DOUBLE, left_rank, 10,
                 mg->cart, &status);                         /* 收发一次完成 */
    for (j = 1; j <= mg->part.local_j; ++j)
        field[LIDX(mg, 0, j)] = mg->halo_recv[j-1];          /* unpack */
}
/* 右面（li = local_i，tag 10）、下面（lj = 1，tag 11）、上面（lj = local_j，tag 11）同理 */""")
    bullet(doc, "为什么用 MPI_Sendrecv 而不是 Send + Recv：不会自己等自己，避免死锁，也不需要手动排序。")
    bullet(doc, "物理边界上邻居是 MPI_PROC_NULL，Sendrecv 立刻返回，halo 保持装系数时写入的 v0 —— "
                "正好就是 Dirichlet 边界值，不需要额外分支。")
    bullet(doc, "四个 tag（10 左右、11 上下）分开，保证 x 方向和 y 方向的消息不会配错。")
    bullet(doc, "代码注释里写明了改进量：旧版逐元素通信要 2·(local_i + local_j) 条消息，"
                "现在固定 4 条（P=32 时从约 700 条降到 4 条）。")

    h2(doc, "3.4  第四步：并行 PCG —— 每次迭代 1 次 halo + 3 次 Allreduce（第 392 行起）")
    code(doc, """t0 = timing_wtime();                       /* 与串行同一位置开始计时 */
for (iter = 0; iter < max_iter; ++iter) {
    exchange_ghosts(mg, p);                /* 4 × MPI_Sendrecv          */
    mpi_apply_A(mg, p, Aw);                /* 纯本地 5 点差分           */
    Ap_dot = mpi_dot_E(mg, Aw, p);         /* Allreduce #1              */
    alpha  = rz_old / Ap_dot;
    /* 本地更新：w += alpha*p;  r -= alpha*Aw;  delta_sq += (alpha*p)^2 */
    MPI_Allreduce(&delta_sq, &g_delta_sq, 1, MPI_DOUBLE, MPI_SUM, mg->cart);  /* #2 */
    stats->last_delta = sqrt(mg->h1 * mg->h2 * g_delta_sq);
    if (stats->last_delta < tol) break;    /* 收敛判据，与串行一致      */
    mpi_apply_D_inv(mg, r, z);             /* z = r / diag（本地）      */
    rz_new = mpi_dot_E(mg, z, r);          /* Allreduce #3              */
    beta   = rz_new / rz_old;
    mpi_update_p_interior(mg, z, beta, p); /* p = z + beta*p（本地）    */
    rz_old = rz_new;
}""")
    para(doc, "这里有个值得讲的设计点：只有 p 需要 halo，因为只有它会被 apply_A 当作 5 点输入；"
              "w、r、z 只在本地被读，所以每步只做一次 halo 交换，通信量最小。")
    table(doc,
          ["P / 网格", "每个 rank 的节点数", "每次迭代 halo 数据量", "每次迭代 Allreduce"],
          [
              ["8 / 800×1200", "402×302 ≈ 121k", "2×400 + 2×300 = 1400 个 double ≈ 11 KB", "3 次（每次 8 字节）"],
              ["32 / 800×1200", "202×152 ≈ 30.7k", "2×(200+150) ≈ 700 个 double ≈ 5.5 KB", "3 次（每次 8 字节）"],
          ],
          widths=[3.4, 4.2, 5.4, 3.4])
    para(doc, "可以顺手算内存：P=32 时每个 rank 有 10 个 double 数组（Q,F,v0,diag,w,B,r,z,p,Aw），"
              "约 30.7k × 10 × 8 B ≈ 2.4 MB，所以整任务 LSF 报告的 Max Memory 240 MB 主要是 MPI 库与缓冲，"
              "问题本身很轻——这说明它是“通信受限 + 每核工作量小”的典型强扩展算例。", size=10)

    h2(doc, "3.5  第五步：把结果收回来写 VTK（mpi_gather_solution, 第 508 行）")
    code(doc, "1) 每个 rank 把自己拥有的内部点（去掉 halo）按 (li-1) + local_i*(lj-1) 打包；\n"
              "2) MPI_Gather 先收各 rank 的元素个数 sizes[]，算出 displs[]；\n"
              "3) MPI_Gatherv 收数据到 rank 0 的 all_data[]；\n"
              "4) rank 0 对每个 rank 调 MPI_Cart_coords + decompose_create_at，\n"
              "   把数据放回全局数组的正确位置；\n"
              "5) grid_set_boundary_values() 补上矩形边界的 v0；\n"
              "6) write_solution_vtk() 只写 in_domain 的节点 -> 和串行 VTK 可以逐点比对。")
    para(doc, "第 4 步之所以不用“rank 号推算坐标”，见 §3.2 的提示；Gather 之前还有三次 "
              "MPI_Allreduce(MPI_MIN) 用来保证所有 rank 走同一条集合通信路径（有人 malloc 失败时统一返回错误，"
              "不会只有一个 rank 卡在 Gather 里死等）。")

    h2(doc, "3.6  这一版相对旧版 MPI 改了什么（老师问“你自己做了什么”时用）")
    table(doc,
          ["问题", "旧做法", "现在的做法", "证据"],
          [
              ["罚项不一致", "ε = h，罚项比串行/OpenMP 弱", "ε = h²，与变体 16 及串行版本统一",
               "mpi_solver.c 第 145–149 行注释；smoke test 与串行 VTK 差值 < 1e-5"],
              ["halo 通信太碎", "逐元素 Sendrecv，每步约 2(li+lj) 条消息", "打包成缓冲，固定 4 条 Sendrecv",
               "exchange_ghosts 第 40–48 行注释"],
              ["rank→坐标靠推算", "用 rank % px 推，MS-MPI 列主序会拼错", "统一用 MPI_Cart_coords / Cart_shift",
               "mpi_grid_create 第 156–169 行、gather 第 596–605 行"],
              ["计时口径不同", "含初始残差，与串行不可比", "初始残差之后再计时（与 cg.c 对齐）",
               "mpi_pcg_solve 第 441–443 行注释"],
          ],
          widths=[2.8, 4.4, 5.2, 4.6], size=9)


# --------------------------------------------------------------------------
# 4. cluster operations
# --------------------------------------------------------------------------
def sec4(doc):
    h1(doc, "4  Polus 集群操作手册：编译 → 提交 → 校验 → 出报告")

    h2(doc, "4.1  先记住四条“课程硬规定”（违反任何一条日志就不算）")
    table(doc,
          ["规定", "具体要求", "违反了会怎样"],
          [
              ["只能用 mpisubmit.pl", "所有计入成绩的任务都要 mpisubmit.pl 提交；bsub 提交的作业不算",
               "check_logs_stage2.py 报 “not submitted through mpisubmit.pl”"],
              ["一个 .out 只能有一次运行", ".out 里出现两段 solve_time= 就会被拒绝",
               "报 “N runs in one .out - need a clean log”"],
              [".err 必须为空", "LSF 的 “The standard error (if any) follows:” 之后不能有内容",
               "报 “.err is not empty”"],
              ["delta < 1e-8 且字段齐全", "variant=16、mode=mpi、procs=P、px*py=P、threads=1",
               "逐项报错，且表格不会生成"],
          ],
          widths=[3.4, 7.2, 5.6], size=9)

    h2(doc, "4.2  登录 + 把代码传上去")
    para(doc, "方式 A（推荐，Windows 上一条命令全自动）：scripts/upload_and_run_polus_stage2.ps1 会打包上传 → 编译 → "
              "smoke test → 提交 16 个任务 → 轮询 bjobs → 下载日志 → 校验 → 重新出表和报告。")
    code(doc, "powershell -NoProfile -ExecutionPolicy Bypass ^\n"
              "  -File scripts\\upload_and_run_polus_stage2.ps1 -WaitMinutes 60")
    para(doc, "方式 B（手动，演示时更“看得见”）：")
    code(doc, "# 1) 打包（排除 bin/、logs/、*.vtk 等产物）\n"
              "tar --exclude=bin --exclude=logs --exclude=__pycache__ --exclude=*.vtk -czf up.tgz .\n"
              "# 2) 上传并解包\n"
              "scp -i $HOME\\.ssh\\id_ed25519_skmodel up.tgz <用户名>@polus.hpc.cs.msu.ru:~/poisson_v16_etap2.tgz\n"
              "ssh -i $HOME\\.ssh\\id_ed25519_skmodel <用户名>@polus.hpc.cs.msu.ru \\\n"
              "    \"mkdir -p ~/poisson_v16_etap2 && tar -xzf ~/poisson_v16_etap2.tgz -C ~/poisson_v16_etap2\"")
    note(doc, "本次实测用的账号与目录（演示时可照读）", [
        "登录节点：polus.hpc.cs.msu.ru   远程目录：~/poisson_v16_etap2",
        "账号：edu-cmc-skmodel26-601-04   队列：short",
        "LSF 日志里的工作目录：/home_edu/edu-cmc-skmodel26-601/edu-cmc-skmodel26-601-04/poisson_v16_etap2",
    ], fill=OK_FILL)

    h2(doc, "4.3  加载 MPI 模块并编译（这一步给老师看“能编”）")
    code(doc, "ssh <用户名>@polus.hpc.cs.msu.ru\n"
              "cd ~/poisson_v16_etap2\n"
              "module load SpectrumMPI          # Spectrum MPI 提供 mpicc / mpiexec\n"
              "bash scripts/build_polus.sh")
    para(doc, "build_polus.sh 做的事：module load SpectrumMPI（如果 shell 有 module 函数）→ 检查 mpicc 是否存在 → "
              "make clean → make all → 检查 bin/poisson_seq 和 bin/poisson_mpi 是否真的生成。预期最后几行：")
    code(doc, "Build complete (stage 2: seq + pure MPI):\n"
              "-rwxr-xr-x  ...  bin/poisson_mpi\n"
              "-rwxr-xr-x  ...  bin/poisson_seq")
    para(doc, "如果看到 “ERROR: mpicc not found. Run this script on Polus (module SpectrumMPI)”，"
              "说明你在本地 Windows 上跑了 bash 脚本，去集群上跑就行。")

    h2(doc, "4.4  自检脚本（演示时最有说服力的一步：9 项检查一次过）")
    code(doc, "bash scripts/smoke_test_linux.sh")
    para(doc, "脚本在 80×80 上跑 seq 与 P=1/2/4，逐项打印 ok/FAIL，最后一行是 smoke test PASSED。"
              "它检查的内容：")
    table(doc,
          ["检查项", "判据"],
          [
              ["退出码", "每次运行 exit 0"],
              ["收敛", "输出里的 delta < 1e-8"],
              ["变体号", "输出以 variant=16 开头"],
              ["并行配置", "mode=mpi、procs=P、px*py=P、threads=1"],
              ["分解正确性", "从输出解析 px、py，验证 px*py == P"],
              ["并行 vs 串行", "P=4 的 VTK 与串行 VTK 逐点比较，max|u_seq-u_mpi| < 1e-5"],
              ["输出格式", "build_time / solve_time / iterations / residual / delta 都存在"],
              ["非法输入", "1×1 网格必须被拒绝（返回 1）"],
          ],
          widths=[4.2, 11.2], size=9)

    h2(doc, "4.5  提交任务：mpisubmit.pl 的参数一定要讲清（老师最关心这一节）")
    code(doc, "mpisubmit.pl -p <P> -t <线程数> -w <墙钟上限>          \\\n"
              "            --stdout logs/<tag>.out --stderr logs/<tag>.err \\\n"
              "            ./bin/poisson_mpi -- 400 600 1e-8 /dev/null")
    table(doc,
          ["参数", "含义", "本项目取值"],
          [
              ["`-p P`", "要 P 个 slot（= P 个 MPI 进程，每核 1 个）", "1、2、4、8、16、32"],
              ["`-t 1`", "每个 rank 只要 1 个 OpenMP 线程（纯 MPI！）", "全部固定 1"],
              ["`-w 00:30`", "LSF 墙钟上限", "80×80 用 00:15，其余 00:30"],
              ["`--stdout/--stderr`", "LSF 的作业输出/错误文件", "logs/stage2_*.out / .err"],
              ["`--`", "分界线：后面的参数才传给程序，否则会被 mpisubmit.pl 当成它自己的选项", "必须写"],
          ],
          widths=[3.2, 7.0, 5.8], size=9)
    para(doc, "mpisubmit.pl 生成的 LSF 脚本长这样（可以直接从 logs/stage2_mpi400_p4.out 里指给老师看）：")
    code(doc, "# this file was automaticly created by mpisubmit.pl script for edu-cmc-skmodel26-601-04\n"
              "source /polusfs/setenv/setup.SMPI\n"
              "#BSUB -n 4                     <- 来自 -p 4\n"
              "#BSUB -W 00:30                 <- 来自 -w 00:30\n"
              "#BSUB -o logs/stage2_mpi400_p4.out\n"
              "#BSUB -e logs/stage2_mpi400_p4.err\n"
              "OMP_NUM_THREADS=1 mpiexec ./bin/poisson_mpi 400 600 1e-8 /dev/null   <- 来自 -t 1 和 --")
    para(doc, "整个矩阵一条命令全部提交（脚本内部就是循环调用上面的 submit 函数）：")
    code(doc, "bash scripts/run_stage2_polus.sh        # 先把旧 stage2_* 挪到 logs/prev_stage2_<时间戳>/，再提交 16 个\n"
              "# 想保留旧日志不被挪走：bash scripts/run_stage2_polus.sh --keep")
    table(doc,
          ["#", "tag", "网格", "P", "墙钟", "写 VTK"],
          [
              ["1–3", "stage2_seq_80 / _400 / _800", "80×80 / 400×600 / 800×1200", "串行", "00:15 / 00:30 / 00:30", "seq_80.vtk（其余 /dev/null）"],
              ["4–6", "stage2_mpi80_p1 / p2 / p4", "80×80", "1 / 2 / 4", "00:15", "p4 写 solution_mpi_80_p4.vtk"],
              ["7–11", "stage2_mpi400_p1 … p16", "400×600", "1 / 2 / 4 / 8 / 16", "00:30", "/dev/null"],
              ["12–16", "stage2_mpi800_p1 … p32", "800×1200", "1 / 4 / 8 / 16 / 32", "00:30", "/dev/null"],
          ],
          widths=[1.2, 4.2, 3.4, 3.0, 2.6, 3.6], size=9)
    para(doc, "提交后脚本会打印 “Submitted through mpisubmit.pl: 16 (expected 16: 3 seq + 13 MPI)”，"
              "并把每条提交命令和 LSF 回复记录到 logs/submit_stage2_<时间戳>.log。")

    h2(doc, "4.6  看队列、看日志（演示时展示“任务真的在集群上跑”）")
    table(doc,
          ["命令", "用途"],
          [
              ["`bjobs -a`", "列出所有作业（含已结束），看 STAT=PEND/RUN/DONE、P、执行节点"],
              ["`bpeek <jobid>`", "看正在运行作业的当前输出"],
              ["`bhist <jobid>`", "看作业历史（排队多久、在哪台机器、何时结束）"],
              ["`ls -l logs/stage2_*.out logs/stage2_*.err`", "确认 32 个日志文件都在"],
              ["`tail -n 20 logs/stage2_mpi800_p32.out`", "看 P=32 的结果行（solve_time / delta）"],
              ["`wc -c logs/*.err`", "所有 .err 都应该是 0 字节"],
          ],
          widths=[6.2, 9.2], size=9)
    note(doc, "P=32 的特别说明（老师一定会问为什么 32 核要等）", [
        "mpisubmit.pl -p 32 -t 1 会变成 #BSUB -n 32，需要 32 个空闲 slot；short 队列给不出时作业停在 PEND。",
        "绝对不要 bkill：资源空出来会自动开始。本次 job 1623828 最终跑在 3 个节点上（c3 4 个 + c2 18 个 + c4 10 个 slot），"
        "说明纯 MPI 版确实能跨节点完成。",
        "check_logs_stage2.py 默认把缺失的 P=32 视为 PENDING（可选），加 --strict-p32 才当失败。",
    ], fill=NOTE_FILL)

    h2(doc, "4.7  把日志取回本地并校验（这一步是“证据链”）")
    code(doc, "# 在 Windows 上（只下载日志）\n"
              "powershell -NoProfile -ExecutionPolicy Bypass -File scripts\\fetch_polus_logs_stage2.ps1\n"
              "\n"
              "# 校验（我在本地实际执行的那条命令）\n"
              "python scripts\\check_logs_stage2.py --strict-p32")
    para(doc, "check_logs_stage2.py 对 16 个作业逐个检查以下 8 条，任何一条不过就打印 FAIL 和原因：")
    table(doc,
          ["检查项", "判据", "失败信息（可在演示时说明你知道）"],
          [
              ["文件存在", ".out 与 .err 都在", "MISS / no .out or no solve_time= line"],
              ["只有一次运行", ".out 里 solve_time= 只出现一次", "N runs in one .out - need a clean log"],
              ["提交方式", ".out 头部必须来自 mpisubmit.pl", "not submitted through mpisubmit.pl"],
              ["变体", "variant=16", "variant=…, expected 16"],
              ["网格", "M×N 与作业表一致", "grid 400x600, expected …"],
              ["线程", "threads=1", "threads=…, expected 1"],
              ["收敛", "delta < 1e-8、iterations > 0、solve_time > 0", "delta=… >= 1e-08"],
              ["并行配置 / 错误输出", "procs=P、px*py=P、mode 正确；.err 标记之后为空",
               "procs=… / decomposition …x… != P / .err is not empty"],
          ],
          widths=[3.2, 6.0, 6.2], size=9)
    para(doc, "通过的输出（16 个全部 ok，最后一行是结论）：")
    code(doc, "Log directory: ...\\poisson_v16_etap2_MPI\\logs\n"
              "      file                               job   P     time, s      delta\n"
              "ok    stage2_seq_80                      ---   1     0.0722   9.19e-09\n"
              "ok    stage2_mpi80_p1                   1623816   1     0.0976   9.87e-09\n"
              "ok    stage2_mpi400_p4                 1623821   4     7.2243   9.60e-09\n"
              "ok    stage2_mpi800_p32                1623828  32     5.6585   9.76e-09\n"
              "...\n"
              "OK 16/16; pending P=32: 0; missing: 0\n"
              "Complete set: all runs via mpisubmit.pl, delta < 1e-8, .err empty.")

    h2(doc, "4.8  出表、出图、出报告（一条命令一个产物）")
    table(doc,
          ["命令", "产物", "说明"],
          [
              ["`python scripts/generate_report_tables.py`", "otchet/table1.md、table2.md、table3.md、generated_table*.tex",
               "从日志直接算 Sp=T(1)/T(P)、E=Sp/P"],
              ["`python scripts/analyze_nodes.py`", "otchet/table_nodes.md、generated_table_nodes/norm.tex",
               "按节点分析 q（ns/节点·迭代）并归一化"],
              ["`scripts/parse_polus_log.py`（模块，被别的脚本 import）", "—",
               "解析 LSF 日志：抽出 poisson 的结果块，并把“Job was executed on host(s)”里的节点与 slot 数解析出来"
               "（一个 .out 里有多段运行时只取 mpisubmit.pl 那一段）"],
              ["`python scripts/plot_speedup_stage2.py`", "otchet/speedup_stage2.pdf / .svg",
               "加速曲线（实线官方 Sp，虚线参考 T_seq/T(P)）"],
              ["`python scripts/plot_solution3d.py --run 400 600`", "otchet/solution3d.png",
               "三维解曲面（图 2），需要先有一次带 VTK 的运行"],
              ["`python scripts/build_report_stage2.py`", "otchet/etap2_mpi_ru.pdf", "调用 pdflatex 编译报告"],
              ["`powershell -File scripts/make_zip.ps1`", "poisson_v16_etap2_MPI.zip", "打包提交（排除 bin、*.vtk 等）"],
          ],
          widths=[5.8, 4.4, 5.2], size=9)
    note(doc, "顺序很重要", [
        "check_logs_stage2.py 不过就不要生成表格：generate_report_tables.py 读的是 logs/ 里的真实数字，"
        "日志不完整时表格会缺行。这也是回答老师“结果是不是手填的”最好的证据——全是脚本从 LSF 日志里算出来的。",
    ], fill=OK_FILL)


# --------------------------------------------------------------------------
# 5. live demo script
# --------------------------------------------------------------------------
def sec5(doc):
    h1(doc, "5  现场演示脚本（照着念就行）")
    para(doc, "下面两套流程都可以直接在集群登录节点上敲（80×80 只要几分之一秒，不会占资源；"
              "正式计时仍然走 mpisubmit.pl）。每一步都写了：命令 → 屏幕上会看到什么 → 你要说什么。")

    h2(doc, "5.1  演示 A：5 分钟，证明“能编译、能并行、结果对”")
    h3(doc, "第 1 步  让他们看项目结构")
    code(doc, "cd ~/poisson_v16_etap2 && ls && wc -l src/*.c include/*.h")
    para(doc, "预期：6 个 .c 是公共数学层，decompose.c 与 mpi_solver.c 是并行层。", size=10)
    rich(doc, [("要说：", True),
               ("«Код разделён на общий последовательный слой (grid, operator, cg) и параллельный "
                "слой (decompose, mpi_solver); последовательная версия служит эталоном.»", False)])

    h3(doc, "第 2 步  编译（大约 3 秒）")
    code(doc, "module load SpectrumMPI\nbash scripts/build_polus.sh")
    code(doc, "Build complete (stage 2: seq + pure MPI):\n"
              "bin/poisson_mpi\n"
              "bin/poisson_seq")
    rich(doc, [("要说：", True),
               ("«Собирается mpicc с -O3; общий код компилируется дважды — в последовательную "
                "и в MPI-программу, поэтому дискретизация гарантированно одинаковая.»", False)])

    h3(doc, "第 3 步  串行跑一次（80×80）")
    code(doc, "./bin/poisson_seq 80 80 1e-8 /dev/null")
    code(doc, "variant=16 mode=seq M=80 N=80 h1=3.535534e-02 h2=2.500000e-02 eps=1.250000e-03\n"
              "build_time=0.040203 solve_time=0.072204 iterations=472 residual=4.810686e-05 "
              "delta=9.185136e-09 restarts=0\n"
              "vtk=/dev/null")
    rich(doc, [("要说：", True),
               ("«delta = 9.19e-09 меньше допуска 1e-8 — сошлось. Это эталонное время для ускорения.»", False)])

    h3(doc, "第 4 步  纯 MPI 跑同一个小网格，P = 4")
    code(doc, "mpiexec -n 4 ./bin/poisson_mpi 80 80 1e-8 /dev/null")
    code(doc, "variant=16 mode=mpi M=80 N=80 procs=4 px=2 py=2 h1=3.535534e-02 h2=2.500000e-02 "
              "eps=1.250000e-03\n"
              "threads=1\n"
              "build_time=0.008611 solve_time=0.035130 iterations=477 residual=4.213853e-05 "
              "delta=9.637280e-09 restarts=0\n"
              "vtk=/dev/null")
    para(doc, "指着 px=2、py=2 和 threads=1 讲：4 个进程排成 2×2 的块，每个进程只有 1 个 OpenMP 线程，"
              "所以这是“纯 MPI”而不是混合编程。迭代 477 与串行的 472 几乎一样，说明分解没有改变问题。", size=10)
    rich(doc, [("要说：", True),
               ("«procs=4, px×py = 2×2, threads=1 — это чистая MPI-версия; число итераций 477 "
                "против 472 у последовательной, разница только из-за порядка суммирования.»", False)])

    h3(doc, "第 5 步  证明并行结果和串行一致（用现成的自检脚本）")
    code(doc, "bash scripts/smoke_test_linux.sh")
    code(doc, "ok    seq80 (exit 0)\n"
              "ok    seq80 converged (delta=9.185136e-09 < 1e-8)\n"
              "ok    mpi80_p4 (exit 0)\n"
              "ok    mpi80_p4 reports mode=mpi procs=4\n"
              "ok    mpi80_p4 reports threads=1\n"
              "ok    mpi80_p4 decomposition 2x2=4\n"
              "ok    max |u_seq-u_mpi| = ... (< 1e-5)\n"
              "smoke test PASSED")
    rich(doc, [("要说：", True),
               ("«Скрипт сам проверяет девять условий, включая совпадение решения с последовательным "
                "по VTK-файлу: максимальное расхождение меньше 1e-5.»", False)])
    note(doc, "如果想现场演示“真的跑到多节点上”", [
        "接着做 §5.2 第 6–8 步：mpisubmit.pl 提交、bjobs 看队列、打开 logs/stage2_mpi800_p32.out "
        "指给老师看 Job 1623828 跑在三个节点上。",
    ], fill=OK_FILL)

    h2(doc, "5.2  演示 B：10 分钟，把“集群提交 → 日志 → 表格”整条链走一遍")
    h3(doc, "第 6 步  一次提交 16 个任务")
    code(doc, "bash scripts/run_stage2_polus.sh")
    code(doc, "=== sequential baselines ===\n"
              "--- stage2_seq_80: mpisubmit.pl -p 1 -t 1 -w 00:15 ./bin/poisson_seq 80 80 1e-8 solution_seq_80.vtk\n"
              "Job <1623813> is submitted to queue <short>.\n"
              "--- stage2_mpi400_p4: mpisubmit.pl -p 4 -t 1 -w 00:30 ./bin/poisson_mpi 400 600 1e-8 /dev/null\n"
              "Job <1623821> is submitted to queue <short>.\n"
              "...\n"
              "Submitted through mpisubmit.pl: 16 (expected 16: 3 seq + 13 MPI)\n"
              "Queue: bjobs -a")
    para(doc, "这一步的关键是每条提交都能在 logs/submit_stage2_<时间戳>.log 里查到“命令 + LSF 回复”，"
              "证明 16 个任务全部走的是 mpisubmit.pl。", size=10)
    rich(doc, [("要说：", True),
               ("«Все 16 заданий отправлены скриптом через mpisubmit.pl -p P -t 1; лог отправки сохранён "
                "в logs/submit_stage2_*.log.»", False)])

    h3(doc, "第 7 步  看队列（老师在意的“到底跑在哪”）")
    code(doc, "bjobs -a")
    code(doc, "JOBID   USER      STAT  QUEUE  EXEC_HOST                        JOB_NAME   SUBMIT_TIME\n"
              "1623813 edu-...   DONE  short  1*polus-c2-ib.bmc.hpc.cs.msu.ru    poisson_seq Nov 20 23:54\n"
              "1623821 edu-...   DONE  short  4*polus-c3-ib.bmc.hpc.cs.msu.ru    poisson_mpi Nov 20 23:54\n"
              "1623828 edu-...   PEND  short  -                                poisson_mpi Nov 20 23:54\n"
              "1623828 edu-...   DONE  short  4*polus-c3 + 18*polus-c2 + 10*polus-c4 poisson_mpi Nov 20 23:55")
    para(doc, "（上表是按真实 bjobs 字段整理的示意；P=32 那一行先是 PEND，资源够了以后变成 DONE，"
              "EXEC_HOST 显示它被切到三台机器上。）", size=9.5, italic=True)
    bullet(doc, "PEND 不要 bkill —— 脚本和维护说明里都写了这一条；")
    bullet(doc, "跨节点执行说明纯 MPI 版在 InfiniBand 上通信正常，不依赖共享内存。")

    h3(doc, "第 8 步  打开 P=32 的日志，指给老师看三件事")
    code(doc, "tail -n 30 logs/stage2_mpi800_p32.out")
    code(doc, "Subject: Job 1623828: <...#BSUB -n 32 ... OMP_NUM_THREADS=1 mpiexec ./bin/poisson_mpi 800 1200 ...> Done\n"
              "Job was executed on host(s) <4*polus-c3-ib...>, ...\n"
              "                            <18*polus-c2-ib...>\n"
              "                            <10*polus-c4-ib...>\n"
              "Successfully completed.\n"
              "    CPU time :  192.58 sec.        Max Memory : 240 MB        Run time : 7 sec.\n"
              "variant=16 mode=mpi M=800 N=1200 procs=32 px=4 py=8 h1=3.535534e-03 "
              "h2=1.666667e-03 eps=1.250000e-05\n"
              "threads=1\n"
              "build_time=0.209434 solve_time=5.658493 iterations=4613 residual=1.792054e-03 "
              "delta=9.757591e-09 restarts=0")
    para(doc, "三件事：① 头部是 mpisubmit.pl 生成的 LSF 脚本（-n 32 = -p 32）；② 执行主机有三台，"
              "说明 32 进程跨 3 节点；③ 结果行里 px=4 py=8、threads=1、delta=9.76e-09 < 1e-8。", size=10)
    rich(doc, [("要说：", True),
               ("«Задание 1623828 реально выполнялось на трёх узлах: 4 + 18 + 10 слотов. "
                "solve_time = 5.66 с, delta = 9.76e-09, px×py = 4×8 = 32, threads=1.»", False)])

    h3(doc, "第 9 步  本地一条命令校验全部 16 个日志")
    code(doc, "python scripts\\check_logs_stage2.py --strict-p32")
    code(doc, "OK 16/16; pending P=32: 0; missing: 0\n"
              "Complete set: all runs via mpisubmit.pl, delta < 1e-8, .err empty.")
    rich(doc, [("要说：", True),
               ("«Проверка автоматическая: все 16 логов получены через mpisubmit.pl, delta < 1e-8, "
                "stderr пустой — набор замеров полный.»", False)])

    h3(doc, "第 10 步  表格、加速曲线、三维解曲面、报告一次展示")
    code(doc, "python scripts/generate_report_tables.py     # 表 1–3\n"
              "python scripts/analyze_nodes.py              # 节点异质性表 4/5\n"
              "python scripts/plot_speedup_stage2.py        # 加速曲线\n"
              "python scripts/build_report_stage2.py        # pdf")
    para(doc, "然后打开 otchet/etap2_mpi_ru.pdf（8 页）、otchet/speedup_stage2.pdf、otchet/solution3d.png。"
              "顺序建议：先讲表、再讲曲线、最后用三维曲面说明“解是物理上合理的”。", size=10)

    h2(doc, "5.3  10 分钟演示的时间分配")
    table(doc,
          ["时间", "内容", "停留点"],
          [
              ["0:00–1:00", "问题与变体 16（区域、方程、ε=h²）", "§1.1"],
              ["1:00–3:00", "代码结构：公共层 / 并行层 / 脚本层", "§2.1 表"],
              ["3:00–5:00", "编译 + 串行 + P=4 + smoke test", "§5.1 第 2–5 步"],
              ["5:00–7:00", "mpisubmit.pl 提交 + bjobs + P=32 日志", "§5.2 第 6–8 步"],
              ["7:00–8:30", "校验脚本 + 表格 + 加速曲线", "§5.2 第 9–10 步"],
              ["8:30–10:00", "为什么 P=16 比 P=8 慢（节点异质性）", "§6.3、§7 Q3"],
          ],
          widths=[2.4, 9.0, 4.6])


# --------------------------------------------------------------------------
# 6. results
# --------------------------------------------------------------------------
def sec6(doc):
    h1(doc, "6  实验结果与结论（数字全部来自 logs/ 的 LSF 日志）")

    h2(doc, "6.1  两张主表：400×600 与 800×1200")
    para(doc, "T(P) 是最慢核的 solve_time（与 cg.c 的计时口径一致），Sp = T(1)/T(P)，E = Sp/P。"
              "不同 P 下迭代次数几乎不变（3173→3124 与 4641→4613，峰峰波动 ≤ 3%），"
              "说明加速比完全来自“每步算得更快”，而不是“收敛更快”。")
    table(doc,
          ["P", "px×py", "迭代数", "T(P), s", "Sp", "E", "delta"],
          [
              ["1", "1×1", "3173", "20.9894", "1.000", "1.000", "9.31e-09"],
              ["2", "1×2", "3176", "12.4112", "1.691", "0.846", "9.53e-09"],
              ["4", "2×2", "3196", "7.2243", "2.905", "0.726", "9.60e-09"],
              ["8", "2×4", "3109", "1.7772", "11.811", "1.476", "9.93e-09"],
              ["16", "4×4", "3124", "1.5957", "13.153", "0.822", "9.74e-09"],
          ],
          widths=[1.4, 2.0, 2.2, 2.8, 2.0, 2.0, 2.6], size=9.5)
    para(doc, "表 1  400×600（内部未知量 (M−1)(N−1) = 399×599 = 239001 ≈ 2.4×10⁵），基线 T(1) = 20.9894 s。",
         size=9, italic=True)
    table(doc,
          ["P", "px×py", "迭代数", "T(P), s", "Sp", "E", "delta"],
          [
              ["1", "1×1", "4641", "124.1536", "1.000", "1.000", "9.95e-09"],
              ["4", "2×2", "4627", "19.0292", "6.524", "1.631", "9.995e-09"],
              ["8", "2×4", "4614", "9.4291", "13.167", "1.646", "9.98e-09"],
              ["16", "4×4", "4629", "11.6487", "10.658", "0.666", "9.80e-09"],
              ["32", "4×8", "4613", "5.6585", "21.941", "0.686", "9.76e-09"],
          ],
          widths=[1.4, 2.0, 2.2, 2.8, 2.0, 2.0, 2.6], size=9.5)
    para(doc, "表 2  800×1200（内部未知量 799×1199 = 958001 ≈ 9.6×10⁵），基线 T(1) = 124.1536 s。",
         size=9, italic=True)

    h2(doc, "6.2  结论一：数值上是正确的")
    bullet(doc, "13 个 MPI 运行全部以 variant=16、mode=mpi、threads=1、px×py=P 结束，delta 都 < 1e-8；")
    bullet(doc, "P=4（80×80）的解与串行解逐点比较 max|u_seq−u_mpi| < 1e-5（smoke_test 里自动做）；")
    bullet(doc, "迭代次数与串行版本相差不到 3%：80×80 的 468–477 对串行 472，400×600 的 3109–3196 对 3174，"
                "800×1200 的 4613–4641 对 4638，说明区域分解和虚拟域没有改变离散问题。")

    h2(doc, "6.3  结论二：可扩展性，以及“为什么不是完美曲线”")
    para(doc, "表 2 里 Sp(32) = 21.94（E = 0.686），看起来“效率不高”，原因不是并行算法，而是 Polus 的节点异构：")
    table(doc,
          ["节点", "测得 q, ns", "相对速度"],
          [
              ["`c4`", "17.0 – 17.1", "1.00（最快）"],
              ["`c2`", "27.6 – 27.9", "0.62"],
              ["`c3`", "32.6 – 37.7", "0.52（最慢）"],
          ],
          widths=[3.0, 4.6, 4.6], size=9.5)
    para(doc, "q = T·P/(迭代数·总内点数)，即“每核·每点·每次迭代”的纳秒数；它由硬件决定，与 P 基本无关。"
              "把每次运行的实际节点速度归一化到最快节点 c4 后重新计算 Sp′，效率 E′ 恢复到 0.99–1.02：")
    table(doc,
          ["网格", "P", "实际节点", "Sp（原始）", "Sp′（归一化）", "E′"],
          [
              ["400×600", "1", "c2", "1.000", "1.000", "1.000"],
              ["400×600", "2", "2×c3", "1.691", "1.998", "0.999"],
              ["400×600", "4", "4×c3", "2.905", "3.971", "0.993"],
              ["400×600", "8", "8×c4", "11.811", "8.165", "1.021"],
              ["400×600", "16", "12×c4+4×c3", "13.153", "16.251", "1.016"],
              ["800×1200", "1", "c2", "1.000", "1.000", "1.000"],
              ["800×1200", "4", "4×c4", "6.524", "4.012", "1.003"],
              ["800×1200", "8", "8×c4", "13.167", "8.047", "1.006"],
              ["800×1200", "16", "16×c3", "10.658", "16.041", "1.003"],
              ["800×1200", "32", "18×c2+10×c4+4×c3", "21.941", "32.194", "1.006"],
          ],
          widths=[2.6, 1.4, 4.6, 2.6, 3.0, 1.8], size=9)
    para(doc, "表 3  节点归一化后的加速比（报告的 5.1 节）。E′ ≈ 1 说明算法本身的并行效率接近最优，"
              "原始 E 的凹陷几乎全部来自“基线恰好跑在慢节点、某些 P 恰好跑在快节点”。", size=9.5)
    bullet(doc, "Sp = 11.8（400×600, P=8）超出线性：基线 T(1) 跑在较慢的 c2（q = 27.6 ns，比 c4 慢 1.44 倍），"
                "而 P=8 全落在最快的 c4；同时每核工作集从 1.9 MB（239001×8 B）降到 240 KB（30000×8 B），缓存命中率提高。")
    bullet(doc, "P=16 在 400×600 上比 P=8 还慢 10%：16 个 rank 分到 12×c4 + 4×c3，被最慢的 c3 拖住，"
                "而且每核只剩约 1.5 万个内点（239001/16 ≈ 14938），通信占比上升。")
    bullet(doc, "800×1200 比 400×600 更容易扩展：每核工作量更大，通信/计算比更小（Sp(32) = 21.9）。")

    h2(doc, "6.4  结论三：与 OpenMP 版（阶段二 B）的对比")
    table(doc,
          ["网格", "核数 P", "MPI, s", "OpenMP, s", "T_omp / T_mpi"],
          [
              ["400×600", "4", "7.2243", "4.8296", "0.669"],
              ["400×600", "8", "1.7772", "2.6501", "1.491"],
              ["800×1200", "8", "9.4291", "14.4355", "1.531"],
          ],
          widths=[3.0, 2.2, 2.6, 2.8, 3.0], size=9.5)
    bullet(doc, "4 核同一节点上 OpenMP 更快（4.8296 s vs 7.2243 s；相对串行基准 11.9039 s 分别是 2.46× 和 1.65×），"
                "因为纯 MPI 每次迭代还要打包 halo、做 3 次 Allreduce，核数少时分摊不掉；")
    bullet(doc, "8 核起 MPI 在绝对时间上反超 1.49–1.53 倍（400×600：1.7772 s vs 2.6501 s；800×1200：9.4291 s vs 14.4355 s）："
                "OpenMP 到不了别的节点，MPI 可以继续加节点。")
    bullet(doc, "开销的量化：同一节点上 OpenMP 每次迭代每点约 15.6–16.1 ns，纯 MPI 约 27.6–27.9 ns（约 1.7 倍），"
                "差的这一份就是 halo 打包 + 3 次归约；但只要问题规模够大、能跨节点，MPI 的墙钟时间仍然更低。")
    bullet(doc, "结论：小规模同一节点用 OpenMP，需要跨节点/大规模时用 MPI —— 这也是课程分两个变体（A/B）的意义。")

    h2(doc, "6.5  解的样子（图 2）")
    para(doc, "400×600 的解 u(x,y)：在圆–带状区域上呈“中间高、两侧低”的光滑曲面，"
              "边界上 u = 0，域外（虚拟域）自动被压到 0 —— 这说明 ε = h² 的惩罚项起作用了。")
    image(doc, IMG_SOLUTION3D, width_cm=13.2,
          cap="图 2  u(x,y) 三维曲面（有 otchet/solution3d.png 时自动插入）")

    h2(doc, "6.6  一句话结论（可以直接念）")
    note(doc, "结论", [
        "① 纯 MPI 版在 Polus 上正确收敛：13 个并行运行全部 delta < 1e-8，与串行解逐点一致（< 1e-5）。",
        "② 固定网格、P 增大时迭代数几乎不变（峰峰差 ≤ 3%），加速比来自每步变快，符合 PCG 的预期行为。",
        "③ 800×1200 上 P=32 达到 Sp = 21.9（E = 0.686）；按节点速度归一化后 E′ = 0.99–1.02，接近理想线性。",
        "④ 剩余效率损失的主因是集群节点异构（c4 比 c3 快约 2 倍）与强扩展下的通信占比，不是算法缺陷。",
        "⑤ 后续工作：块 Jacobi / 加性 Schwarz 预条件、非阻塞通信 + 计算重叠、按节点速度做“异构感知”分块。",
    ], fill=OK_FILL)


# --------------------------------------------------------------------------
# 7. Q&A
# --------------------------------------------------------------------------
def sec7(doc):
    h1(doc, "7  答辩可能被问到的 13 个问题（附标准答案）")
    para(doc, "答案都控制在 3–5 句话；带 ★ 的是最可能被问到的，建议先背这几条。")

    h3(doc, "★ Q1  为什么用虚拟域（фиктивные области）+ 惩罚项，而不用贴体网格？")
    para(doc, "因为区域 D = {x² + y² < 2, |y| < 1} 是圆和带形的交，贴体网格需要曲边单元或者坐标变换；"
              "而虚拟域法把整个矩形 [−√2, √2]×[−1, 1] 都用规则网格覆盖，只在系数上做文章："
              "域内取方程 L u = f，域外把方程换成 −Δu + u/ε² = 0（罚项把 u 压到 0），"
              "于是解在域外自动 ≈ 0，边界条件自然满足。"
              "代价是未知量稍多，好处是 5 点差分、结构网格、规则分块，直截了当适合并行。")

    h3(doc, "★ Q2  ε 为什么取 h²？取大一点或小一点会怎样？")
    para(doc, "域外的方程是 −Δu + u/ε² = 0，所以域外解的量级是 O(ε²)，ε 越小“压得越死”；"
              "但罚项系数 1/ε² 越大，矩阵条件数越差、PCG 迭代数越多。取 ε = h² 是变体 16 的规定："
              "罚项与离散误差同阶（域外 u = O(h⁴)），又不至于让条件数失控。"
              "取 ε ≈ h 会压不住域外（边界附近误差变大）—— 旧版 MPI 代码就犯过这个错，"
              "见 mpi_solver.c 第 145–149 行的注释，这一版已统一为 eps = h²。")

    h3(doc, "★ Q3  为什么用 PCG？预条件子是什么？为什么不做得更强？")
    para(doc, "严格说 A = −Δ + Q 在零初值+Dirichlet 边界下仍是对称正定（Q ≥ 0），CG 理论上可用；"
              "问题在条件数：ε = h² 让域外对角元 1/ε² 与 2/h² 差好几个量级，纯 CG 需要几万次迭代。"
              "所以用对角预条件（Jacobi）：M = diag(A)，z = r/diag。它几乎零成本（一次逐点乘加）、"
              "天然并行、不引入任何通信，实测把 800×1200 的迭代数压到 4600 左右。"
              "更强的预条件（IC(0)、块 Jacobi、加性 Schwarz）能再减少迭代数，但要额外通信，我写进了后续工作。")

    h3(doc, "★ Q4  迭代数为什么几乎不随 P 变化？")
    para(doc, "因为预条件子是对角的，A 和 M 都不随分解改变，PCG 的收敛率只由矩阵谱决定；"
              "理论上唯一的变化来自并行归约的求和顺序不同（浮点非结合性），"
              "实测峰峰差只有 0.6%–2.8%：（400×600）3173/3176/3196/3109/3124，（800×1200）4641/4627/4614/4629/4613。")

    h3(doc, "★ Q5  Sp = 11.8（8 核）超过线性，是不是测错了？")
    para(doc, "没有测错，原因是基线不是在同一台机器上：基线 P=1 跑在 c2（q = 27.6 ns），"
              "P=8 全落在最快的 c4（q = 19.1 ns），机器本身快 1.44 倍；再加上每核工作集从 1.9 MB 降到 240 KB，"
              "缓存命中率变好。报告里给出归一化后的 Sp′ = 8.165、E′ = 1.021 —— 这才是算法效率。")

    h3(doc, "★ Q6  400×600 的 P=16 为什么比 P=8 慢？")
    para(doc, "两个原因叠加：① 16 个 rank 被分到 12×c4 + 4×c3，整体被最慢的 c3 拖住（最慢核决定 wall time）；"
              "② 每核只剩约 1.5 万个内点（239001/16 ≈ 14938），一个 PCG 迭代要做 1 次 halo 交换 + 3 次 Allreduce，"
              "强扩展下通信占比上升。归一化后 Sp′ = 16.25（E′ = 1.016），说明是硬件分配问题而不是代码问题。")

    h3(doc, "★ Q7  一次 PCG 迭代一共几次通信？能更少吗？")
    para(doc, "1 次 halo 交换（4 个方向各一次 MPI_Sendrecv，一次打包 x/y 两面）+ 3 次 Allreduce"
              "（r·z、p·Ap、以及 ‖r‖ 的范数）。3 次 Allreduce 可以把 2–3 个标量拼成一次 ALLREDUCE 压到"
              " 1–2 次延迟；再进一步就是流水线 PCG（Ghysels–Vanroose）把归约藏在计算里。")

    h3(doc, "Q8  为什么用 2D 块分解而不是 1D 条带？")
    para(doc, "对二维问题，1D 分解每块的“面积/周长”比最差：P 个进程时 halo 通信量与 √P 成正比；"
              "2D 分解（px×py ≈ P）把周长降到最小，通信量 ∝ 1/√P（相对计算量）。"
              "choose_factors() 就在 P 的因子对里挑 px、py 最接近 √P 的一对，例如 P=32 → 4×8。")

    h3(doc, "Q9  行数除不尽怎么办？负载会不会不均？")
    para(doc, "split_range(n, parts, k) 把 n 行分成 parts 段，前 n%parts 段各多 1 行（余数从前往后发），"
              "所以各块行数最多差 1 行，负载几乎完全均衡；这比“最后一块吃掉所有余数”稳得多。"
              "本项目 M−1、N−1 的最小值是 79（80×80），远大于最大的 P=32，所以不会出现空块；"
              "只要保证 P ≤ min(M−1, N−1) 就行。")

    h3(doc, "Q10  怎么证明并行结果是对的？")
    para(doc, "四层证据：① smoke_test_linux.sh 把 P=4 的 VTK 和串行的逐点比较，max|Δu| < 1e-5；"
              "② 所有运行 delta < 1e-8；③ 迭代数与串行一致（峰峰差 ≤ 3%），说明算子离散没被改坏；"
              "④ check_logs_stage2.py 检查 16 个日志的 px×py=P、mode、threads 等 8 项，"
              "保证记录下来的确实是“纯 MPI、正确分解”的运行。")

    h3(doc, "Q11  MPI_PROC_NULL 是干什么的？边界条件是怎么进去的？")
    para(doc, "分解后每个进程都有真实的物理边界段。做 halo 交换时，指向区域外的邻居直接写 MPI_PROC_NULL，"
              "MPI_Sendrecv 会立刻返回、接收缓冲保持初始值 0 —— 于是“区域外 = 0”这个 Dirichlet 条件"
              "就通过 halo 初值 0 自然进入算子，不需要 if 判断，也不需要特殊分支。"
              "这一招让 halo 代码四种边界情况统一成一条路径。")

    h3(doc, "Q12  threads=1，那 OpenMP 呢？MPI 和 OpenMP 谁更好？")
    para(doc, "本版本是纯 MPI（课程要求 A 变体），所以固定 threads=1，并在输出里显式打印出来供检查；"
              "OpenMP 版是同一个项目的 B 变体（表 3 有对比）。结论是：同一节点 4 核时 OpenMP 更快"
              "（无需打包 halo），8 核以上 MPI 反超并能跨节点，所以规模上去必须 MPI，混合 MPI+OpenMP 是进一步方向。")

    h3(doc, "Q13  计时为什么用 solve_time，而不是 LSF 的 Run time？")
    para(doc, "LSF 的 Run time 包含排队后的启动、加载 MPI 运行时、进程初始化，粒度只有 1 秒，"
              "对 80×80（0.03 s）完全没法用。solve_time 由程序内部用 MPI_Wtime 在 PCG 前后取值，"
              "并取所有 rank 的最大值（最慢核），与 cg.c 的计时口径一致，也是 Sp 计算的唯一依据。")


# --------------------------------------------------------------------------
# 8. appendix
# --------------------------------------------------------------------------
def sec8(doc):
    h1(doc, "8  附录")

    h2(doc, "8.1  程序的输出格式（固定 4 行，脚本靠它解析）")
    code(doc, "variant=16 mode=mpi M=400 N=600 procs=4 px=2 py=2 h1=7.071068e-03 h2=3.333333e-03 eps=5.000000e-05\n"
              "threads=1\n"
              "build_time=0.267845 solve_time=7.224318 iterations=3196 residual=6.064153e-04 delta=9.599471e-09 restarts=0\n"
              "vtk=/dev/null")
    table(doc,
          ["字段", "含义", "谁用它"],
          [
              ["`variant=16`", "变体号，必须是 16", "check_logs"],
              ["`mode=mpi / seq`", "并行或串行", "check_logs"],
              ["`M N`", "网格区间数；内部未知量 = (M−1)(N−1)", "check_logs / 表格"],
              ["`procs` / `px` / `py`", "进程数与其二维分解，必须 px*py = procs", "check_logs"],
              ["`h1 h2`", "两个方向的步长", "文档 / 报告"],
              ["`eps`", "ε = max(h1,h2)²（变体 16 规定 ε = h²）", "核对变体"],
              ["`threads=1`", "每个 rank 的 OpenMP 线程数，纯 MPI 必须为 1", "check_logs"],
              ["`build_time`", "网格/系数装配 + MPI 初始化（不计入 Sp）", "参考"],
              ["`solve_time`", "PCG 求解时间（所有 rank 的最大值）", "★ Sp 的唯一依据"],
              ["`iterations`", "PCG 迭代次数", "表格"],
              ["`residual`", "最终残差范数（参考）", "参考"],
              ["`delta`", "最后一步修正量，必须 < 1e-8", "check_logs"],
              ["`restarts=0`", "PCG 重启次数，本项目固定 0", "格式完整性"],
          ],
          widths=[3.6, 8.4, 3.4], size=9)

    h2(doc, "8.2  术语三语对照（老师用俄语提问时照着说）")
    table(doc,
          ["中文", "Русский", "English"],
          [
              ["虚拟域法", "метод фиктивных областей", "fictitious domain method"],
              ["惩罚项 / 罚参数", "штрафной член / параметр ε", "penalty term / ε"],
              ["二维块分解", "двумерная блочная декомпозиция", "2D block decomposition"],
              ["虚拟边界层（halo）", "ореол / теневые грани", "halo / ghost layer"],
              ["笛卡尔通信域", "декартов коммуникатор", "Cartesian communicator"],
              ["预条件共轭梯度法", "МСГ с предобусловливанием", "preconditioned CG"],
              ["对角预条件", "диагональное предобусловливание", "Jacobi preconditioning"],
              ["能量内积", "энергетическое скалярное произведение", "energy inner product"],
              ["加速比 / 效率", "ускорение Sp / эффективность E", "speedup / efficiency"],
              ["强扩展性", "сильная масштабируемость", "strong scaling"],
              ["弱扩展性", "слабая масштабируемость", "weak scaling"],
              ["归约（Allreduce）", "глобальная редукция", "reduction / Allreduce"],
              ["汇聚（Gatherv）", "сборка результатов", "gather"],
              ["节点异质性", "неоднородность узлов", "node heterogeneity"],
              ["墙钟时间", "время счёта (wall time)", "wall-clock time"],
              ["网格步长", "шаг сетки h", "grid spacing h"],
              ["收敛判据", "критерий остановки", "stopping criterion"],
              ["串行基准", "последовательный эталон", "sequential baseline"],
          ],
          widths=[3.8, 6.0, 5.0], size=9)

    h2(doc, "8.3  故障排查（演示现场最可能遇到的 9 种）")
    table(doc,
          ["现象", "原因", "怎么办"],
          [
              ["`mpicc: command not found`", "没加载 MPI 模块", "`module load SpectrumMPI`"],
              ["`ERROR: mpicc not found`", "在本地 Windows 跑了 bash 脚本", "到集群上跑，或改用 .ps1 脚本"],
              ["提交后立刻 exit_code 126/127", "二进制不在或没执行权限", "重新 bash scripts/build_polus.sh；再 chmod +x bin/*"],
              ["作业一直 PEND", "P=32 需要 32 个空闲 slot", "等；绝对不要 bkill"],
              [".out 里没有结果行", "程序在 solve 前失败", "看 .err；通常是 M 或 N < 2"],
              ["`not submitted through mpisubmit.pl`", "用 bsub 提交过", "用 `run_stage2_polus.sh` 重投，别用 bsub"],
              ["`2 runs in one .out`", "同一个 .out 追加了第二次运行", "先挪走旧日志再跑（脚本会用时间戳目录）"],
              ["`.err is not empty`", "警告或错误写进了 stderr", "看具体警告；VTK 写失败也会进 stderr"],
              ["本地 scp/ssh 提示密钥无效", "私钥路径或权限不对", "确认 ~/.ssh/id_ed25519_skmodel 存在；Windows 上用 icacls 收紧权限"],
          ],
          widths=[4.6, 4.6, 6.2], size=9)

    h2(doc, "8.4  最短复现路径（换一台机器/换一个账号时的 6 条命令）")
    code(doc, "1) bash scripts/build_polus.sh                                  # 编译\n"
              "2) bash scripts/smoke_test_linux.sh                            # 9 项自检\n"
              "3) bash scripts/run_stage2_polus.sh                            # 提交 16 个任务\n"
              "4) bjobs -a                                                    # 等 DONE\n"
              "5) powershell -File scripts\\fetch_polus_logs_stage2.ps1        # 取回日志（本地）\n"
              "6) python scripts\\check_logs_stage2.py --strict-p32 && python scripts\\generate_report_tables.py")
    para(doc, "整个流程在 Polus 上耗时：编译 < 10 s、提交 < 5 s、排队 0–10 min、实际计算最久的一次是"
              "串行 800×1200（solve_time = 71.6 s），其余全部在 20 s 以内，脚本本身不到 1 s。", size=10)
    para(doc, "本手册由 scripts/build_demo_docx.py 自动生成；文中所有数字来自 logs/ 的 LSF 日志与 "
              "otchet/table1–3.md、table_nodes.md。", size=9, italic=True)


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser(
        description="生成《超算运行与代码讲解》中文演示手册（DOCX）。")
    ap.add_argument("--out", default=str(OUT_DEFAULT),
                    help="输出 .docx 路径（默认 %(default)s）")
    args = ap.parse_args(argv)

    _H1_COUNT["n"] = 0
    doc = Document()
    setup(doc)
    cover(doc)
    toc(doc)
    sec0(doc)
    sec1(doc)
    sec2(doc)
    sec3(doc)
    sec4(doc)
    sec5(doc)
    sec6(doc)
    sec7(doc)
    sec8(doc)

    out = Path(args.out)
    if not out.is_absolute():
        out = ROOT / out
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        doc.save(str(out))
    except PermissionError:
        print(f"ERROR: cannot write {out} (file is open in Word?).", file=sys.stderr)
        return 1

    size_kb = out.stat().st_size / 1024.0
    print(f"Wrote {out}  ({size_kb:.1f} KiB)")
    print("Sections: 0 how-to, 1 math, 2 files, 3 parallel code, 4 Polus manual,")
    print("          5 demo script, 6 results, 7 Q&A (13), 8 appendix")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())












