#!/usr/bin/env python3
"""scripts/make_demo_docx.py -- 生成《在 IBM Polus 上运行与演示：完整流程》Word 文档。

用法::

    python scripts/make_demo_docx.py                  # -> <项目根>/Polus演示流程.docx
    python scripts/make_demo_docx.py out.docx         # 自定义输出路径

文档内容全部来自项目里真实存在的脚本与文件（Makefile、scripts/build_polus.sh、
scripts/run_stage1_polus_full.sh、scripts/check_logs.py、otchet/polus_run_log.md、
提交说明.txt、CHECKLIST.md），命令可直接复制到终端执行，不需要改动。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent

CJK = "微软雅黑"
MONO = "Consolas"
ACCENT = RGBColor(0x1F, 0x4E, 0x79)
ACCENT2 = RGBColor(0x2E, 0x74, 0xB5)
CODE_FG = RGBColor(0x8B, 0x1A, 0x1A)
GREY = RGBColor(0x59, 0x59, 0x59)
CODE_BG = "F4F4F4"
NOTE_BG = "EAF1F8"
WARN_BG = "FDF3E3"
HEAD_FILL = "DCE6F1"

INLINE = re.compile(r"(`[^`]+`|\*\*[^*]+\*\*)")

# Порядок дочерних элементов w:pPr по схеме OOXML: вставляем заливку и рамку
# на своё место, иначе Word может пожаловаться на повреждённый документ.
PPR_ORDER = [
    "pStyle", "keepNext", "keepLines", "pageBreakBefore", "framePr",
    "widowControl", "numPr", "suppressLineNumbers", "pBdr", "shd", "tabs",
    "suppressAutoHyphens", "kinsoku", "wordWrap", "overflowPunct",
    "topLinePunct", "autoSpaceDE", "autoSpaceDN", "bidi", "adjustRightInd",
    "snapToGrid", "spacing", "ind", "contextualSpacing", "mirrorIndents",
    "suppressOverlap", "jc", "textDirection", "textAlignment",
    "textboxTightWrap", "outlineLvl", "divId", "cnfStyle", "rPr", "sectPr",
    "pPrChange",
]


def _local(tag: str) -> str:
    return tag.split("}")[-1]


def ppr_insert(ppr, element) -> None:
    """Вставить элемент в w:pPr с учётом схемного порядка."""
    position = PPR_ORDER.index(_local(element.tag))
    for child in ppr:
        name = _local(child.tag)
        if name in PPR_ORDER and PPR_ORDER.index(name) > position:
            child.addprevious(element)
            return
    ppr.append(element)



# --------------------------------------------------------------------------- #
# низкоуровневые помощники оформления
# --------------------------------------------------------------------------- #
def style_run(run, *, mono: bool = False, size: float = 10.5, bold: bool = False,
              italic: bool = False, color=None, bg: str | None = None) -> None:
    """Задать шрифт (в т.ч. восточноазиатский), размер и подсветку для run."""
    name = MONO if mono else CJK
    run.font.name = name
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    if color is not None:
        run.font.color.rgb = color
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(attr), name)
    if bg:
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:color"), "auto")
        shd.set(qn("w:fill"), bg)
        rpr.append(shd)


def rich(paragraph, text: str, *, size: float = 10.5, bold: bool = False,
         color=None) -> None:
    """Вставить текст с мини-разметкой: `код` и **жирный**."""
    for part in INLINE.split(text):
        if not part:
            continue
        if len(part) > 2 and part.startswith("`") and part.endswith("`"):
            style_run(paragraph.add_run(part[1:-1]), mono=True, size=size - 0.5,
                      color=CODE_FG, bg="F7F7F7")
        elif len(part) > 4 and part.startswith("**") and part.endswith("**"):
            style_run(paragraph.add_run(part[2:-2]), size=size, bold=True, color=color)
        else:
            style_run(paragraph.add_run(part), size=size, bold=bold, color=color)


def shade_paragraph(paragraph, fill: str, border: str | None = "C9C9C9") -> None:
    ppr = paragraph._p.get_or_add_pPr()
    if border:
        pbdr = OxmlElement("w:pBdr")
        left = OxmlElement("w:left")
        left.set(qn("w:val"), "single")
        left.set(qn("w:sz"), "18")
        left.set(qn("w:space"), "8")
        left.set(qn("w:color"), border)
        pbdr.append(left)
        ppr_insert(ppr, pbdr)
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    ppr_insert(ppr, shd)


def shade_cell(cell, fill: str) -> None:
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcpr.append(shd)


def h(doc, text: str, level: int = 1):
    paragraph = doc.add_heading(text, level=level)
    for run in paragraph.runs:
        style_run(run, size={1: 16, 2: 12.5, 3: 11}.get(level, 11),
                  bold=True, color=ACCENT if level == 1 else ACCENT2)
    paragraph.paragraph_format.space_before = Pt(14 if level == 1 else 10)
    paragraph.paragraph_format.space_after = Pt(6)
    paragraph.paragraph_format.keep_with_next = True
    return paragraph


def para(doc, text: str = "", *, size: float = 10.5, after: float = 4,
         before: float = 0, align=None, bold: bool = False, color=None):
    paragraph = doc.add_paragraph()
    fmt = paragraph.paragraph_format
    fmt.space_after = Pt(after)
    fmt.space_before = Pt(before)
    fmt.line_spacing = 1.16
    if align is not None:
        paragraph.alignment = align
    if text:
        rich(paragraph, text, size=size, bold=bold, color=color)
    return paragraph


def bullet(doc, text: str, *, size: float = 10.5, level: int = 0):
    style = "List Bullet" if level == 0 else "List Bullet 2"
    paragraph = doc.add_paragraph(style=style)
    fmt = paragraph.paragraph_format
    fmt.space_after = Pt(2)
    fmt.line_spacing = 1.16
    fmt.left_indent = Cm(0.75 + 0.6 * level)
    rich(paragraph, text, size=size)
    return paragraph


def numbered(doc, text: str, *, size: float = 10.5, num: int | None = None):
    """Нумерованный пункт: num=None -- автонумерация Word, иначе номер вручную."""
    if num is None:
        paragraph = doc.add_paragraph(style="List Number")
        rich(paragraph, text, size=size)
    else:
        paragraph = doc.add_paragraph()
        fmt = paragraph.paragraph_format
        fmt.left_indent = Cm(0.9)
        fmt.first_line_indent = Cm(-0.55)
        rich(paragraph, f"{num}. {text}", size=size)
    paragraph.paragraph_format.space_after = Pt(2)
    paragraph.paragraph_format.line_spacing = 1.16
    return paragraph


def code(doc, text: str, *, size: float = 8.8, fill: str = CODE_BG):
    """Блок «терминала»: моноширинный, с фоновой заливкой и левой линией."""
    paragraph = doc.add_paragraph()
    fmt = paragraph.paragraph_format
    fmt.space_before = Pt(3)
    fmt.space_after = Pt(7)
    fmt.line_spacing = 1.0
    fmt.left_indent = Cm(0.45)
    fmt.right_indent = Cm(0.2)
    lines = text.strip("\n").split("\n")
    for index, line in enumerate(lines):
        style_run(paragraph.add_run(line), mono=True, size=size)
        if index != len(lines) - 1:
            paragraph.add_run().add_break()
    shade_paragraph(paragraph, fill)
    return paragraph


def callout(doc, label: str, text: str, *, fill: str = NOTE_BG, size: float = 10):
    paragraph = doc.add_paragraph()
    fmt = paragraph.paragraph_format
    fmt.space_before = Pt(4)
    fmt.space_after = Pt(7)
    fmt.line_spacing = 1.16
    fmt.left_indent = Cm(0.3)
    style_run(paragraph.add_run(label), size=size, bold=True, color=ACCENT)
    rich(paragraph, " " + text, size=size)
    shade_paragraph(paragraph, fill)
    return paragraph


def table(doc, headers, rows, *, widths=None, size: float = 9, mono_cols=()):
    tbl = doc.add_table(rows=1, cols=len(headers))
    tbl.style = "Table Grid"
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = True
    for index, title in enumerate(headers):
        cell = tbl.rows[0].cells[index]
        cell.text = ""
        paragraph = cell.paragraphs[0]
        paragraph.paragraph_format.space_after = Pt(1)
        style_run(paragraph.add_run(title), size=size, bold=True, color=ACCENT)
        shade_cell(cell, HEAD_FILL)
    for row in rows:
        cells = tbl.add_row().cells
        for index, value in enumerate(row):
            cell = cells[index]
            cell.text = ""
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.space_after = Pt(1)
            paragraph.paragraph_format.line_spacing = 1.05
            if index in mono_cols:
                style_run(paragraph.add_run(str(value)), mono=True, size=size - 0.3)
            else:
                rich(paragraph, str(value), size=size)
    if widths:
        for column, width in enumerate(widths):
            for row in tbl.rows:
                row.cells[column].width = Cm(width)
    trpr = tbl.rows[0]._tr.get_or_add_trPr()
    header = OxmlElement("w:tblHeader")
    header.set(qn("w:val"), "true")
    trpr.append(header)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return tbl


def page_setup(doc, title: str) -> None:
    section = doc.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.left_margin = Cm(2.0)
    section.right_margin = Cm(2.0)
    section.top_margin = Cm(1.9)
    section.bottom_margin = Cm(1.8)

    normal = doc.styles["Normal"]
    normal.font.name = CJK
    normal.font.size = Pt(10.5)
    rpr = normal.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    rfonts.set(qn("w:eastAsia"), CJK)

    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    style_run(footer.add_run(title + "    ·    第 "), size=8.5, color=GREY)
    run = footer.add_run()
    style_run(run, size=8.5, color=GREY)
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.append(begin)
    run._r.append(instr)
    run._r.append(end)
    style_run(footer.add_run(" 页"), size=8.5, color=GREY)


# --------------------------------------------------------------------------- #
# содержимое документа
# --------------------------------------------------------------------------- #
def build(doc, title: str) -> None:
    """Собрать весь документ (порядок разделов = порядок демонстрации)."""
    # ---------------- титул ----------------
    para(doc, title, size=22, bold=True, color=ACCENT,
         align=WD_ALIGN_PARAGRAPH.CENTER, before=30, after=4)
    para(doc, "Вариант 16 · Этап 1 (OpenMP) · 项目 poisson_v16_etap1_OpenMP",
         size=12, color=GREY, align=WD_ALIGN_PARAGRAPH.CENTER, after=18)

    table(doc, ["项目", "内容"], [
        ("文档用途", "阶段一验收演示：向本组任课老师展示“如何在 IBM Polus 超算上运行”"
                     "（提交说明要求：表 1、加速图、Polus 日志、能讲清运行流程）"),
        ("演示对象 / 语言", "本组老师（俄语授课）；口头讲解建议以 otchet/polus_run_log.md 为准，"
                          "本文档作为中文提词卡"),
        ("集群 / 账号", "polus.hpc.cs.msu.ru ；LSF 用户 edu-cmc-skmodel26-601-04 ；"
                      "密钥 ~/.ssh/id_ed25519_skmodel ；目录 ~/poisson_v16"),
        ("建议时长", "8–10 分钟（现场只提交 1 个 80×80 小作业，其余用已完成的 20 份日志举证）"),
        ("生成方式", "python scripts/make_demo_docx.py"),
        ("版本 / 日期", "v1.0 / 2026-12-04"),
    ], widths=[3.6, 13.4], size=9)

    callout(doc, "怎么用这份文档：",
            "第 5 节是开讲前的检查清单，第 6 节是逐幕命令与话术（照着敲即可），"
            "第 8 节是命令速查，第 9–11 节是老师追问、突发状况与禁止事项。")

    # ---------------- 目录 ----------------
    h(doc, "目录", 1)
    for line in (
        "1. 演示要证明的四件事",
        "2. 整套流程一页看懂",
        "3. 前置条件与环境",
        "4. 与“在超算上跑”直接相关的文件",
        "5. 演示前 30 分钟检查清单",
        "6. 正式演示脚本（幕① / 幕② / 幕③）",
        "7. 演示时间轴总表",
        "8. 命令速查（mpisubmit.pl / 程序参数 / LSF）",
        "9. 老师可能追问的 6 个问题",
        "10. 现场风险预案",
        "11. 禁止事项",
        "12. 三分钟极简版",
        "附录 A  日志结构与字段含义",
        "附录 B  Job ID 对照表",
        "附录 C  交付文件清单与演示后收尾",
    ):
        bullet(doc, line, size=10)

    # ---------------- 1 ----------------
    h(doc, "1. 演示要证明的四件事", 1)
    table(doc, ["检查点", "老师看到的依据", "对应环节"], [
        ("① 确实在超算上跑过",
         "logs/stage1_*.out 共 20 对（.out + .err），每份含 "
         "“automaticly created by mpisubmit.pl”", "幕① / 幕②"),
        ("② 会用队列系统",
         "现场敲 mpisubmit.pl -p 1 -t 4 … → bjobs 变为 DONE", "幕②"),
        ("③ 结果可信",
         "python scripts/check_logs.py → 17/17 + C 3/3，δ < 1e-8，.err 为空", "幕① / 幕③"),
        ("④ 有并行结论",
         "表 1（串行时间）、表 2（A 组 Sp）、表 3（B 组对照）、图 1 加速曲线", "幕① / 幕③"),
    ], widths=[4.2, 10.4, 2.4])

    # ---------------- 2 ----------------
    h(doc, "2. 整套流程一页看懂", 1)
    para(doc, "整条流水线只有三步：**本地 → 集群 → 本地**。每一步都有现成脚本，"
              "演示时不需要手写任何构建规则。")
    numbered(doc, "**本地**修改代码（`src/`、`include/`），`Makefile` 负责构建两个可执行文件。")
    numbered(doc, "**打包上传**：`tar`（排除 `bin/`、`.cache`、`.vscode`、`*.vtk`）+ `scp` 到 "
                  "`~/poisson_v16`，集群上解包。可用 `scripts/upload_and_run_polus.ps1` 一键完成。")
    numbered(doc, "**集群编译**：`bash scripts/build_polus.sh`（= `module load SpectrumMPI` + "
                  "`make clean` + `make all`）→ `bin/poisson_seq`、`bin/poisson_omp`。")
    numbered(doc, "**提交作业**：`bash scripts/run_stage1_polus_full.sh` —— 17 个作业逐个用 "
                  "`mpisubmit.pl` 提交（5 个 seq + 9 个 A 组 + 3 个 B 组）。")
    numbered(doc, "**补 C 组（16/32 线程）**：`bash scripts/run_stage1_polus_full.sh --with-smt --force`，"
                  "需要 4 个 LSF 节点，排队期间**不要** `bkill`。")
    numbered(doc, "**等结果**：`bjobs -a`；C 组用 `bash scripts/poll_smt.sh --watch`。")
    numbered(doc, "**集群校验**：`bash scripts/check_logs.sh`（mpisubmit 头、网格、线程数、δ、空 .err）。")
    numbered(doc, "**下载日志**：本地 `powershell -File scripts\\fetch_polus_logs.ps1`。")
    numbered(doc, "**本地校验 + 出报告**：`python scripts/check_logs.py` → "
                  "`python scripts/build_report_latex.py`（表 1–4 + 两张图 + PDF）。")
    callout(doc, "要点：", "报告里的数字没有一个是手填的 —— 表格、图、PDF 都由 `logs/` 自动生成，"
                          "这就是“结果可复现”的最好证明。", fill=WARN_BG)

    # ---------------- 3 ----------------
    h(doc, "3. 前置条件与环境", 1)
    table(doc, ["项目", "要求 / 取值", "说明"], [
        ("网络", "VPN 或校园网", "否则 polus.hpc.cs.msu.ru 无法解析/连接"),
        ("账号", "edu-cmc-skmodel26-601-04", "LSF 用户名，bjobs 里可见"),
        ("SSH 密钥", "~/.ssh/id_ed25519_skmodel", "所有 ps1 脚本的默认值（-Key 可改）"),
        ("集群目录", "~/poisson_v16", "脚本内部都 cd 到这里"),
        ("本地工具", "Python 3（含 python-docx / markdown / matplotlib）", "check_logs.py、报告生成、本文档"),
        ("本地工具", "PowerShell + ssh / scp / tar", "上传、下载日志"),
        ("集群工具", "gcc + OpenMP、make、python3", "build_polus.sh、check_logs.sh"),
        ("集群工具", "LSF：bjobs / bhosts / bqueues；mpisubmit.pl", "提交与查看作业"),
        ("编译开关", "seq 不带 -fopenmp；omp 带 -fopenmp", "见 Makefile 第 33–37 行"),
        ("程序参数", "poisson_omp M N [tol] [threads] [vtk]", "默认 80×80、tol=1e-8"),
    ], widths=[3.2, 7.6, 6.2])

    # ---------------- 4 ----------------
    h(doc, "4. 与“在超算上跑”直接相关的文件", 1)
    table(doc, ["文件", "作用", "演示时用在哪"], [
        ("Makefile", "构建 bin/poisson_seq、bin/poisson_omp", "幕② 编译"),
        ("scripts/build_polus.sh", "module load SpectrumMPI + make clean + make all", "幕② 编译"),
        ("scripts/run_stage1_polus_full.sh",
         "17 个作业逐个 mpisubmit.pl（5 seq + 9 A + 3 B）；--with-smt 只投 C 组 3 个", "幕② 讲解（不现场执行）"),
        ("scripts/omp_rank0.sh", "B 组 -p N -t N 只让 rank 0 计算，其余 rank 立即退出", "幕② 讲解"),
        ("scripts/poll_smt.sh", "监视 C 组 3 个作业，--watch 循环轮询", "幕② 提到"),
        ("scripts/check_logs.sh", "集群端校验（内部调用 scripts/check_logs.py）", "幕② 现场执行"),
        ("scripts/summarize_polus_logs.sh", "一行一个作业的时间摘要", "幕② 现场执行"),
        ("scripts/smoke_test_linux.sh", "集群自检：编译 + 6 个算例 + seq/omp 解一致性", "幕② 可选"),
        ("scripts/fetch_polus_logs.ps1", "下载 logs/（-Extra 下载 logs_extra/）", "幕③"),
        ("scripts/upload_and_run_polus.ps1", "一键：上传 + 提交 + 等队列 + 下载 + 校验 + 出报告", "备用"),
        ("scripts/build_report_latex.py", "表格 + 两张图 + 两遍 pdflatex → PDF", "幕③"),
        ("scripts/demo_local.ps1", "本地 seq vs omp 对比（80×80，1/4/8 线程）", "断网备用"),
        ("otchet/polus_run_log.md", "Job ID 与提交方式记录（俄文）", "幕③ 收尾"),
        ("logs/stage1_*.out / .err", "20 对计分日志", "全程证据"),
    ], widths=[6.4, 8.4, 2.2], size=8.5, mono_cols=(0,))

    # ---------------- 5 ----------------
    h(doc, "5. 演示前 30 分钟检查清单", 1)
    para(doc, "目标：开讲时**只剩敲命令**，不花时间编译、不花时间找文件。")

    h(doc, "5.1 本地（Windows）", 2)
    code(doc, r"""
# 1) 报告、图、表都在
Test-Path otchet\etap1_openmp_ru.pdf, otchet\speedup.pdf, otchet\speedup.svg, otchet\table1.md

# 2) 计分日志齐全且校验通过 —— 这就是演示时的“证据一”
python scripts\check_logs.py
python scripts\check_logs.py --extra
""")
    para(doc, "预期输出（节选）：")
    code(doc, r"""
Каталог логов: E:\...\poisson_v16_etap1_OpenMP\logs
      файл                               job  нити      время, с      delta
OK    stage1_seq_20                    1618439     1        0.0043     8.7e-09
...
OK    stage1_core_800_t8               1618455     8        3.6512     9.4e-09
OK    stage1_omp_400_t16               1621259    16        1.5461     9.0e-09
OK    stage1_omp_800_t16               1621260    16       12.9200     9.6e-09
OK    stage1_omp_800_t32               1621261    32       10.1159     1.0e-08

Итого (зачётный комплект): OK 17/17
Серия C (16/32 нити): OK 3/3
Есть доп. эксперимент logs_extra/ — проверка: python scripts/check_logs.py --extra
Комплект готов к сдаче: все задания через mpisubmit.pl, δ < 1e-8, .err пустые.
""")
    callout(doc, "注意：", "具体时间数字以你本地 logs/ 为准；关键是 **OK 17/17 + C 3/3** 与最后一行"
                          "“Комплект готов к сдаче”。", fill=WARN_BG)

    h(doc, "5.2 集群（VPN / 校园网内）", 2)
    code(doc, r"""
ssh -i ~/.ssh/id_ed25519_skmodel edu-cmc-skmodel26-601-04@polus.hpc.cs.msu.ru
cd ~/poisson_v16

ls -l bin/                       # poisson_seq / poisson_omp 已存在（演示前先编译好）
ls logs/stage1_*.out | wc -l     # 应为 20
ls logs/stage1_*.err | wc -l     # 应为 20
bhosts                           # 记下当天哪些 polus-c* 是 ok
bqueues short                    # 记下 PEND 数量（讲解排队现象用）
which mpisubmit.pl               # 确认在 PATH 中
python3 --version                # check_logs.sh 需要 python3
""")
    para(doc, "如果 `bin/` 不存在或代码刚改过，**提前**跑一次 `bash scripts/build_polus.sh`，"
              "别把编译时间浪费在老师面前。")

    h(doc, "5.3 备用素材（防断网 / 防排队）", 2)
    bullet(doc, "提前录 2–3 分钟屏幕录像：登录 → 编译 → `mpisubmit.pl` → `bjobs` → `cat` 日志。")
    bullet(doc, "关键输出截图：`bjobs -a` 列表、某份 `stage1_omp_400_t8.out` 全文、`bhosts`。")
    bullet(doc, "本地保留完整 `logs/`（20 对文件）：断网也能演示“最后一步”。")
    bullet(doc, "提交 zip 不会带 `bin/`、`*.exe`、`.vscode/`、`logs/prev_*`（`scripts/make_zip.ps1` 自动剔除）。")

    # ---------------- 6 ----------------
    h(doc, "6. 正式演示脚本", 1)
    para(doc, "三幕结构：**幕① 先给结论 → 幕② 现场证明会跑 → 幕③ 闭环到报告**。"
              "每一小节都是“命令 → 预期输出 → 话术”。")

    h(doc, "6.1　幕①：本地先给结论（约 2 分钟）", 2)
    para(doc, "1. 打开 `otchet/etap1_openmp_ru.pdf`，翻到表 1–3 与图 1：")
    bullet(doc, "表 1 = 5 个串行算例（20×20、40×40、80×80、400×600、800×1200）的时间；")
    bullet(doc, "表 2 = A 组 `-p 1 -t N` 的加速比 Sp（80×80 最高 1.43，400×600 最高 2.66，"
                "800×1200 最高 2.14）；")
    bullet(doc, "表 3 = B 组 `-p N -t N` 对照（N 个核 + N 个线程，只有 rank 0 计算）；")
    bullet(doc, "图 1 = 三条曲线的加速比；表 4/§4.4 = 单节点 bsub 补充实验（明确标注“不计入”）。")
    para(doc, "2. 终端里跑一次校验：")
    code(doc, r"""
python scripts\check_logs.py
""")
    callout(doc, "话术：",
            "这 20 个作业全部通过 mpisubmit.pl 提交，每个 .out 里都有 "
            "“automaticly created by mpisubmit.pl”、正确网格、正确线程数、δ < 1e-8，.err 为空。"
            "表 1/2/3 和图 1 就是这 20 份日志自动生成的。")

    h(doc, "6.2　幕②：集群现场——证明“我会在 Polus 上跑”（约 5 分钟）", 2)

    h(doc, "步骤 1　登录并展示环境", 3)
    code(doc, r"""
ssh -i ~/.ssh/id_ed25519_skmodel edu-cmc-skmodel26-601-04@polus.hpc.cs.msu.ru
cd ~/poisson_v16
hostname; pwd; ls
bhosts
bqueues short
""")
    bullet(doc, "`bhosts` 显示 `polus-c1..c4`，每节点 20 核；`bqueues short` 显示队列 PEND 数量。")
    bullet(doc, "讲解点：集群用 LSF 调度，作业必须排队；所以结果不是现场跑出来的，而是提交后等 DONE。")

    h(doc, "步骤 2　编译（一条命令）", 3)
    code(doc, r"""
bash scripts/build_polus.sh
""")
    para(doc, "脚本内部执行：`module load SpectrumMPI` → `make clean` → `make all` → `ls -la bin/`。")
    para(doc, "预期结尾：")
    code(doc, r"""
Build complete (stage 1: seq + omp only):
-rwxr-xr-x  ...  bin/poisson_omp
-rwxr-xr-x  ...  bin/poisson_seq
""")
    callout(doc, "话术：",
            "Makefile 里 seq 不带 -fopenmp，omp 带 -fopenmp，另外 6 个源文件（geometry、grid、"
            "operator、cg、io、timing）两种版本共用。")

    h(doc, "步骤 3　提交单个作业（演示的高光，手动敲）", 3)
    code(doc, r"""
mkdir -p logs
mpisubmit.pl -p 1 -t 4 -w 00:15 \
  --stdout logs/demo_omp_t4.out --stderr logs/demo_omp_t4.err \
  ./bin/poisson_omp -- 80 80 1e-8 4 /dev/null
""")
    table(doc, ["参数", "含义"], [
        ("-p 1", "MPI 进程数 = 申请的核数（LSF -n 1）"),
        ("-t 4", "每个进程的 OpenMP 线程数；mpisubmit.pl 自动导出 OMP_NUM_THREADS=4"),
        ("-w 00:15", "墙钟上限 15 分钟"),
        ("--stdout / --stderr", "LSF 把作业输出写到指定文件（LSF 会自行追加作业头）"),
        ("--", "**分隔符**：之后的才是程序自己的参数，漏写会被当成 mpisubmit 的选项"),
        ("80 80 1e-8 4 /dev/null", "M=80、N=80、tol=1e-8、4 线程、不写 VTK（/dev/null）"),
    ], widths=[4.6, 12.4], size=9)
    callout(doc, "话术：", "课程要求只能用 mpisubmit.pl 提交；用 bsub 提交的作业课程系统不记录"
                          "（我 10 月那批 bsub 作业就没被计入，所以 11 月全部重跑）。", fill=WARN_BG)

    h(doc, "步骤 4　看队列、等完成", 3)
    code(doc, r"""
bjobs -a -w | head
bjobs -l $(bjobs -a -w | awk '/poisson_omp/ {print $1; exit}')
""")
    para(doc, "预期：20–40 秒后状态由 `PEND`/`RUN` 变为 `DONE`（80×80 很小，通常几秒到几十秒）。")

    h(doc, "步骤 5　讲解 B 组为什么要包装脚本（30 秒）", 3)
    code(doc, r"""
sed -n '1,20p' scripts/omp_rank0.sh
""")
    callout(doc, "话术：",
            "B 组用 -p N -t N 申请 N 个核、N 个线程，但程序是纯 OpenMP 的，mpisubmit 会起 N 个 MPI 进程。"
            "所以 omp_rank0.sh 只让 rank 0 计算，其余 rank 立即退出 —— 否则 N 份拷贝会抢同一批核、"
            "还会写进同一个日志。")

    h(doc, "步骤 6　看日志（闭环第一半）", 3)
    code(doc, r"""
cat logs/demo_omp_t4.out
""")
    para(doc, "预期看到的关键行：")
    code(doc, r"""
... automaticly created by mpisubmit.pl ...
variant=16 mode=omp M=80 N=80 h1=... h2=... eps=...
threads=4
build_time=... solve_time=... iterations=... residual=... delta=... restarts=...
vtk=/dev/null
""")
    callout(doc, "话术：",
            "日志里能直接看到 mpisubmit.pl 的头、网格、线程数、solve_time 和 δ < 1e-8；"
            "check_logs.py 校验的就是这些字段，表 2 的时间也来自这里。")

    h(doc, "步骤 7　说明“另外 17 个作业是怎么来的”（只展示，不执行）", 3)
    para(doc, "**不要**在现场执行 `bash scripts/run_stage1_polus_full.sh`：它会重新提交 17 个作业，"
              "并把现有 `logs/stage1_*.out` 挪到 `logs/prev_<日期>/`。演示当天只展示脚本内容：")
    code(doc, r"""
grep -n "submit_seq\|submit_omp\|submit_cores" scripts/run_stage1_polus_full.sh | head -30
sed -n '117,168p' scripts/run_stage1_polus_full.sh
""")
    para(doc, "脚本里的三个提交函数分别对应：")
    table(doc, ["函数", "提交形式", "数量"], [
        ("submit_seq", "mpisubmit.pl -p 1 -t 1 ./bin/poisson_seq -- …", "5（20/40/80/400×600/800×1200）"),
        ("submit_omp", "mpisubmit.pl -p 1 -t N ./bin/poisson_omp -- …", "9（80×80 1/4/8；400×600 2/4/8；800×1200 2/4/8）"),
        ("submit_cores", "mpisubmit.pl -p N -t N ./scripts/omp_rank0.sh -- …", "3（400×600 4/8 核；800×1200 8 核）"),
    ], widths=[3.2, 9.2, 4.6], size=8.8)
    callout(doc, "话术：",
            "正式跑就是一条命令：bash scripts/run_stage1_polus_full.sh；它内部逐个调用同一个 "
            "mpisubmit.pl。16/32 线程用 --with-smt --force 单独补，现场只演示其中一个作业，"
            "避免把 17 个作业重新排队。")

    h(doc, "步骤 8　集群上校验 + 汇总（闭环第二半）", 3)
    code(doc, r"""
bash scripts/check_logs.sh
bash scripts/summarize_polus_logs.sh | head -25
""")
    para(doc, "`check_logs.sh` 打印“文件 / job / 线程 / 时间 / delta”表格；`summarize` 一行一个作业。"
              "这两条输出就是“我确实在 Polus 上跑过”的直接证据。")

    h(doc, "6.3　幕③：回本地闭环（约 2 分钟）", 2)
    code(doc, r"""
powershell -File scripts\fetch_polus_logs.ps1
python scripts\check_logs.py
python scripts\build_report_latex.py
""")
    para(doc, "若现场网络慢，可跳过第一条并说明“日志已在项目 logs/ 里”。")
    para(doc, "最后打开 `otchet/polus_run_log.md`，指着 Job ID 表收尾：")
    code(doc, r"""
内网 / VPN 下：
logs/stage1_seq_20.out           1618439   -p 1 -t 1  ./bin/poisson_seq -- 20 20 1e-8 /dev/null
logs/stage1_omp_t4.out           1618445   -p 1 -t 4  ./bin/poisson_omp -- 80 80 1e-8 4 /dev/null
logs/stage1_core_400_t8.out      1618454   -p 8 -t 8  ./scripts/omp_rank0.sh -- 400 600 1e-8 8 /dev/null
logs/stage1_omp_400_t16.out      1621259   -p 4 -t 16 ./scripts/omp_rank0.sh -- 400 600 1e-8 16 /dev/null
logs/stage1_omp_800_t32.out      1621261   -p 4 -t 32 ./scripts/omp_rank0.sh -- 800 1200 1e-8 32 /dev/null
""")
    callout(doc, "话术：",
            "日志下载到本地后，generate_report_tables.py 从 logs/ 直接生成表 1/2/3 和 §7 的作业清单，"
            "plot_speedup_pdf.py 生成图 1，build_report_latex.py 两遍 pdflatex 出 PDF。"
            "从提交作业到报告数字，全程没有手工填表。")

    # ---------------- 7 ----------------
    h(doc, "7. 演示时间轴总表", 1)
    table(doc, ["时间", "动作", "命令 / 文件", "预期结果"], [
        ("0:00–0:30", "开场，说明今天演示什么", "本文档第 1 节", "老师知道流程：结论 → 现场 → 闭环"),
        ("0:30–2:30", "幕①：报告与日志校验", "otchet/etap1_openmp_ru.pdf；python scripts\\check_logs.py",
         "OK 17/17 + C 3/3"),
        ("2:30–3:00", "登录集群", "ssh -i ~/.ssh/id_ed25519_skmodel …@polus.hpc.cs.msu.ru", "进入 ~/poisson_v16"),
        ("3:00–4:00", "看环境与队列", "bhosts；bqueues short；ls -l bin/", "节点状态、队列 PEND 数"),
        ("4:00–5:00", "编译", "bash scripts/build_polus.sh", "bin/poisson_seq、bin/poisson_omp"),
        ("5:00–6:30", "提交 1 个作业", "mpisubmit.pl -p 1 -t 4 … ./bin/poisson_omp -- 80 80 1e-8 4 /dev/null",
         "Job <ID> is submitted to queue <short>"),
        ("6:30–7:30", "等 DONE 并看日志", "bjobs -a -w；cat logs/demo_omp_t4.out", "threads=4、δ<1e-8"),
        ("7:30–8:30", "集群校验 + 汇总", "bash scripts/check_logs.sh；bash scripts/summarize_polus_logs.sh",
         "20 行 OK + 时间摘要"),
        ("8:30–9:30", "幕③：回本地闭环", "fetch_polus_logs.ps1；build_report_latex.py", "PDF 重新生成"),
        ("9:30–10:00", "收尾：Job ID 与结论", "otchet/polus_run_log.md", "每类作业都有真实 Job ID"),
    ], widths=[2.2, 4.4, 7.2, 3.2], size=8.8)

    # ---------------- 8 ----------------
    h(doc, "8. 命令速查", 1)

    h(doc, "8.1 mpisubmit.pl 参数", 2)
    table(doc, ["参数", "含义", "本项目取值"], [
        ("-p N", "MPI 进程数 = 申请的核数（LSF -n）", "seq/A 组 1；B 组 N；C 组 4"),
        ("-t N", "每进程 OpenMP 线程数（导出 OMP_NUM_THREADS）", "1/2/4/8；C 组 16/32"),
        ("-w hh:mm", "墙钟上限", "00:15（小算例）/ 00:30（大算例）"),
        ("--stdout / --stderr", "作业输出文件", "logs/stage1_<tag>.out / .err"),
        ("--", "程序参数分隔符（**必写**）", "之后跟 M N tol threads vtk"),
    ], widths=[3.4, 8.4, 5.2], size=9)
    callout(doc, "坑：", "`-t > 8` 时 mpisubmit.pl 会生成 `#BSUB -n p·⌈t/8⌉` 和 "
                        "`span[ptile=⌈cores/4⌉]`，并要求 `-p` 是 4 的倍数 → 需要 **4 个 LSF 节点**；"
                        "节点不够就一直是 PEND。", fill=WARN_BG)

    h(doc, "8.2 程序参数", 2)
    table(doc, ["程序", "参数", "默认值", "说明"], [
        ("poisson_omp", "M N [tol] [threads] [vtk]", "80 80 1e-8 1 solution_omp.vtk", "tol 默认 1e-8，最大 50000 次 CG 迭代"),
        ("poisson_seq", "M N [tol] [vtk]", "80 80 1e-8 solution_seq.vtk", "同样默认 1e-8"),
        ("vtk=/dev/null", "第 5/第 4 个参数写 /dev/null", "—", "不写 VTK 文件（集群上省 I/O）"),
    ], widths=[2.8, 5.4, 4.4, 4.4], size=9)

    h(doc, "8.3 常用 LSF 命令", 2)
    table(doc, ["命令", "用途"], [
        ("bjobs -a", "看所有作业（含刚提交未运行的）"),
        ("bjobs -a -w", "同上，不截断命令行（mpisubmit 会把命令写成作业名）"),
        ("bjobs -p <ID>", "看作业为什么 PEND（如 Not enough hosts …）"),
        ("bjobs -l <ID>", "看单个作业详情"),
        ("bhosts", "看节点状态（ok / unavail / closed）"),
        ("bqueues short", "看队列 PEND/RUN 数量"),
        ("bmod -R \"span[ptile=3]\" <ID>", "（C 组专用）把 span 调到当前可用节点数，-n 与线程数不变"),
    ], widths=[6.4, 10.6], size=9, mono_cols=(0,))

    h(doc, "8.4 三组作业的提交写法", 2)
    table(doc, ["组", "提交命令", "说明"], [
        ("seq", "mpisubmit.pl -p 1 -t 1 ./bin/poisson_seq -- M N 1e-8 /dev/null", "串行基线"),
        ("A", "mpisubmit.pl -p 1 -t N ./bin/poisson_omp -- M N 1e-8 N /dev/null",
         "Polus 官方推荐的纯 OpenMP 写法（node/254）"),
        ("B", "mpisubmit.pl -p N -t N ./scripts/omp_rank0.sh -- M N 1e-8 N /dev/null",
         "对照：申请 N 核，只有 rank 0 计算"),
        ("C", "mpisubmit.pl -p 4 -t 16 ./scripts/omp_rank0.sh -- M N 1e-8 16 /dev/null",
         "16/32 线程，需 4 个节点；用 --with-smt 提交"),
        ("补充", "bash scripts/run_stage1_bsub_smt.sh", "bsub 单节点 16/32 线程，logs_extra/，课程不计入"),
    ], widths=[1.6, 10.4, 5.0], size=8.8)

    # ---------------- 9 ----------------
    h(doc, "9. 老师可能追问的 6 个问题", 1)
    table(doc, ["追问", "回答"], [
        ("A 组 `-p 1 -t N` 为什么也有加速？",
         "这是 Polus 官方对纯 OpenMP 的推荐写法（node/254）。只占 1 个 slot，但线程不绑核，"
         "OS 会把它们铺到节点各核上，所以 80×80 到 1.43、400×600 到 2.66、800×1200 到 2.14，"
         "明显小于 B 组。"),
        ("A 组和 B 组的区别？",
         "B 组用 `-p N -t N` 明确申请 N 个核，`scripts/omp_rank0.sh` 只让 rank 0 计算，其余 rank 立即退出；"
         "表 3 就是这组对照数据。"),
        ("16/32 线程为什么难跑？",
         "`-t > 8` 时 mpisubmit.pl 生成 `#BSUB -n p·⌈t/8⌉` + `span[ptile=⌈cores/4⌉]`，要 4 个节点。"
         "`polus-c1` unavail 时用 `bmod` 把 span 降到 3 个节点（`ptile=3` / `ptile=6`），"
         "`-n` 和线程数不变，三个作业随后全部 DONE。"),
        ("为什么不能用 bsub？",
         "课程规则：bsub 提交的作业系统不记录（28.10.2026 已验证，job 1606684–1606701 未计入）。"
         "bsub 只用于 logs_extra/ 的单节点补充实验（表 4，明确标注不计入）。"),
        ("结果可信吗？",
         "`check_logs.py` 逐项校验：mpisubmit 头、网格、线程数、δ<1e-8、`.err` 为空；"
         "`smoke_test_linux.sh` 另外验证 seq 与 omp 解 `max|u_seq−u_omp| < 1e-5`。"),
        ("80×80 本地加速为什么小于 1？",
         "每轮 CG 只有 5 个并行区、约 6600 个元素，libgomp 屏障约 30 μs，与有效工作同量级；"
         "所以基准数据以 Polus 上的 400×600 / 800×1200 为准。"),
    ], widths=[5.0, 12.0], size=9)

    # ---------------- 10 ----------------
    h(doc, "10. 现场风险预案", 1)
    table(doc, ["风险", "预案"], [
        ("队列 PEND 几百个，小作业也不跑",
         "开讲前 10 分钟先提交 1 个 80×80 作业占位；实在不跑就直接 `cat logs/stage1_omp_t4.out` 讲流程。"),
        ("VPN / ssh 断开",
         "放预录的 2–3 分钟屏幕录像 + 本地 `logs/` + `otchet/etap1_openmp_ru.pdf`。"),
        ("集群上 `bin/` 不存在",
         "提前编译；或现场 `bash scripts/build_polus.sh`（6 个源文件，几秒钟）。"),
        ("mpisubmit.pl 报参数错误",
         "一定是漏了 `--`：程序参数必须放在 `--` 之后。"),
        ("有人建议 bkill 掉 PEND 的 C 组作业",
         "**不要**（1621235–1621237 等）：节点空出后它们会自己开始，撤掉就白等。"),
        ("演示中误跑 run_stage1_polus_full.sh",
         "会重投 17 个作业并把现有 20 份日志移到 `logs/prev_*/` —— 演示当天禁止执行。"),
        ("中文路径 / 编码问题",
         "集群上只用 `~/poisson_v16`（ASCII）；本地路径含中文不影响 tar/scp。"),
    ], widths=[5.6, 11.4], size=9)

    # ---------------- 11 ----------------
    h(doc, "11. 禁止事项（课程与项目约定）", 1)
    numbered(doc, "不要用 `bsub` 提交计分作业：系统不记录，等于没跑。", num=1)
    numbered(doc, "不要 `bkill` 那些 PEND 的 C 组作业（1621235–1621237 等），它们会自己开始。", num=2)
    numbered(doc, "不要把 `bsub` 日志放进 `logs/`：计分集只认 `mpisubmit.pl`，补充实验在 `logs_extra/`。", num=3)
    numbered(doc, "不要手工改 `otchet/generated_table*.tex`、表 1–4 与 `<!-- JOBS_AUTO -->` 块，"
                  "它们由 `generate_report_tables.py` 重写。", num=4)
    numbered(doc, "不要“补画”16/32 线程的点：数据来自 1621259–1621261 的真实日志。", num=5)
    numbered(doc, "不要把 `bin/`、`.cache/`、`.vscode/`、`*.exe` 打进提交 zip（`make_zip.ps1` 会自动剔除）。", num=6)

    # ---------------- 12 ----------------
    h(doc, "12. 三分钟极简版（时间很紧时用这个）", 1)
    code(doc, r"""
# 1) 登录
ssh -i ~/.ssh/id_ed25519_skmodel edu-cmc-skmodel26-601-04@polus.hpc.cs.msu.ru
cd ~/poisson_v16

# 2) 编译
bash scripts/build_polus.sh

# 3) 提交 1 个小作业（老师面前唯一“活”的操作）
mpisubmit.pl -p 1 -t 4 -w 00:15 --stdout logs/demo.out --stderr logs/demo.err \
  ./bin/poisson_omp -- 80 80 1e-8 4 /dev/null

# 4) 等 DONE 后看结果
bjobs -a
cat logs/demo.out

# 5) 证明整套结果都走同一流程
bash scripts/check_logs.sh
""")
    para(doc, "然后本地打开 `otchet/etap1_openmp_ru.pdf` + `otchet/speedup.svg`，"
              "一句话收尾：表 1/2/3 和图 1 全部由这 20 份 `logs/stage1_*.out` 自动生成。")

    # ---------------- 附录 A ----------------
    h(doc, "附录 A　日志结构与字段含义", 1)
    para(doc, "一份 `logs/stage1_*.out` = LSF 头 + 程序输出（程序只打印三行）：")
    code(doc, r"""
Sender: LSF System <lsfadmin@polus-c2>
Subject: Job 1618449: <OMP_NUM_THREADS=8 mpiexec ./bin/poisson_omp 400 600 1e-8 8 /dev/null>

Sat Nov 15 09:41:02 2026: Job was submitted ... (automaticly created by mpisubmit.pl)

The output (if any) follows:

variant=16 mode=omp M=400 N=600 h1=... h2=... eps=...
threads=8
build_time=... solve_time=... iterations=... residual=... delta=... restarts=...
vtk=/dev/null

The standard error (if any) follows:
""")
    table(doc, ["字段", "含义", "check_logs.py 如何用"], [
        ("variant=16", "变体号", "仅作标识"),
        ("mode=omp / seq", "版本", "确认不是串行日志"),
        ("M=… N=…", "网格规模", "必须与作业期望一致"),
        ("h1, h2, eps", "步长与 fictitious domain 参数 ε = h²", "参考"),
        ("threads=…", "实际 OpenMP 线程数", "必须等于 -t"),
        ("solve_time=…", "CG 求解时间（秒）", "表 2/3 的数据来源"),
        ("iterations=…", "CG 迭代次数", "收敛性参考"),
        ("residual, delta", "残差与解增量", "要求 δ < 1e-8"),
        ("restarts=…", "重启次数", "参考"),
        ("The standard error …", ".err 中此行之后必须为空", "否则判 FAIL"),
    ], widths=[4.4, 7.6, 5.0], size=8.8)

    # ---------------- 附录 B ----------------
    h(doc, "附录 B　Job ID 对照表（节选）", 1)
    para(doc, "完整表格见 `otchet/polus_run_log.md`（由 `scripts/generate_report_tables.py` 自动更新）。")
    table(doc, ["作业", "Job ID", "提交方式"], [
        ("stage1_seq_20 / 40 / 80 / 400 / 800", "1618439 – 1618443", "-p 1 -t 1"),
        ("stage1_omp_t1 / t4 / t8（80×80）", "1618444 – 1618446", "-p 1 -t 1/4/8"),
        ("stage1_omp_400_t2 / t4 / t8", "1618447 – 1618449", "-p 1 -t 2/4/8"),
        ("stage1_omp_800_t2 / t4 / t8", "1618450 – 1618452", "-p 1 -t 2/4/8"),
        ("stage1_core_400_t4 / t8、core_800_t8", "1618453 – 1618455", "-p N -t N（omp_rank0.sh）"),
        ("stage1_omp_400_t16 / 800_t16 / 800_t32", "1621259 – 1621261",
         "-p 4 -t 16/32，span 经 bmod 调到 3 节点"),
        ("logs_extra/stage1_bsub_*（补充，不计入）", "1621276 – 1621278", "bsub，单节点"),
    ], widths=[7.2, 4.4, 5.4], size=8.8)

    # ---------------- 附录 C ----------------
    h(doc, "附录 C　交付文件清单与演示后收尾", 1)
    table(doc, ["文件", "说明"], [
        ("otchet/etap1_openmp_ru.pdf", "阶段一俄文报告（表 1–3、图 1；LaTeX 编译产物）"),
        ("otchet/table1.md、speedup.svg / speedup.pdf", "表格与加速图"),
        ("otchet/polus_run_log.md", "Job ID、提交方式与运行历史"),
        ("logs/stage1_*.out / .err", "20 对计分日志（仅 mpisubmit.pl）"),
        ("logs_extra/stage1_bsub_*.out / .err", "3 对补充实验日志（bsub，不计入）"),
        ("Polus演示流程.docx", "本文档，由 python scripts/make_demo_docx.py 生成"),
    ], widths=[6.8, 10.2], size=9, mono_cols=(0,))
    para(doc, "演示结束后的收尾命令（本地）：")
    code(doc, r"""
python scripts\check_logs.py
python scripts\check_logs.py --extra
python scripts\build_report_latex.py
powershell -File scripts\make_zip.ps1
""")
    callout(doc, "最后一句话：",
            "在 Polus 上跑这件事本身很简单 —— 编译一条命令、提交一条命令；"
            "真正花时间的是等队列和校验日志。所以演示时结论先行、现场只跑一个小作业。")


def main() -> int:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "Polus演示流程.docx"
    title = "IBM Polus 超算运行与演示流程"
    doc = Document()
    page_setup(doc, title)
    build(doc, title)
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out)
    print(f"saved: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

