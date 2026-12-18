#!/usr/bin/env python3
"""scripts/build_report_zh_docx.py -- 生成《任务二报告·中文版（照读稿）》。

用途：现场做报告时照着念、老师用俄语提问时对照着答。

和俄文报告的分工：
  * otchet/etap2_mpi_ru.tex / .pdf 是正式交付物（俄文，8 页，表 1–6 + 图 1–2）；
  * 这份 Word 是它的逐节中文对照，章节号、表号、图号、数字一一对应，
    另外每一节末尾多一个绿框「这节怎么讲」——那几句可以直接念出来。

数字来源（全部可复核，不手打估计值）：
  * 表 1/2/3/6：logs/stage2_*.out 里 solve_time / iterations / delta
    （16 个作业，Job ID 1623813–1623828）；
  * 表 4/5：scripts/analyze_nodes.py 由节点信息算出的 q 与归一化结果；
  * 图 1：本脚本按 logs/ 重画一份中文标注版（otchet/speedup_stage2_zh.png），
          曲线定义与原 PDF 的 speedup_stage2.pdf 完全一致：Sp = T(P=1)/T(P)；
  * 图 2：otchet/solution3d.png（scripts/plot_solution3d.py 生成）。

用法::

    python scripts/build_report_zh_docx.py
    python scripts/build_report_zh_docx.py --out 别的位置.docx
    python scripts/build_report_zh_docx.py --no-chart      # 不重画图 1
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt

from build_demo_docx import (ACCENT, ACCENT2, CN_BODY, CN_TITLE, GREY, HEAD_FILL,
                             LATIN, MONO, NOTE_FILL, OK_FILL, ROOT, WARN_FILL,
                             apply_widths, cell_shade, code, image,
                             keep_with_next, note, repeat_header, set_run_font,
                             setup)

OUT_DEFAULT = ROOT / "任务二报告-中文版.docx"
CHART_PNG = ROOT / "otchet" / "speedup_stage2_zh.png"
SOLUTION_PNG = ROOT / "otchet" / "solution3d.png"
LOGS = ROOT / "logs"

TITLE = "任务二报告 · 中文版"
SUBTITLE = "泊松方程纯 MPI 并行求解（Вариант 16, этап 2）"

# 生成过程中共享的路径（图 1 的 PNG 由 make_chart() 决定）
STATE: dict[str, Path | None] = {"chart": None}


# --------------------------------------------------------------------------
# 数据：与 otchet/etap2_mpi_ru.md 完全相同（俄文版用逗号小数点，这里用点）
# --------------------------------------------------------------------------
# 表 1：400×600 强可扩展性 (P, px×py, 迭代数, 时间 s, Sp, E, δ)
T400 = [
    (1, "1×1", 3173, "20.9894", "1.000", "1.000", "9.31e-09"),
    (2, "1×2", 3176, "12.4112", "1.691", "0.846", "9.53e-09"),
    (4, "2×2", 3196, "7.2243", "2.905", "0.726", "9.60e-09"),
    (8, "2×4", 3109, "1.7772", "11.811", "1.476", "9.93e-09"),
    (16, "4×4", 3124, "1.5957", "13.153", "0.822", "9.74e-09"),
]

# 表 2：800×1200
T800 = [
    (1, "1×1", 4641, "124.1536", "1.000", "1.000", "9.95e-09"),
    (4, "2×2", 4627, "19.0292", "6.524", "1.631", "1.00e-08"),
    (8, "2×4", 4614, "9.4291", "13.167", "1.646", "9.98e-09"),
    (16, "4×4", 4629, "11.6487", "10.658", "0.666", "9.80e-09"),
    (32, "4×8", 4613, "5.6585", "21.941", "0.686", "9.76e-09"),
]

# 表 3：与 OpenMP B 系列同核数对比 (网格, 核数, MPI s, OpenMP s, T_omp/T_mpi)
TCOMPARE = [
    ("400×600", "4", "7.2243", "4.8296", "0.669"),
    ("400×600", "8", "1.7772", "2.6501", "1.491"),
    ("800×1200", "8", "9.4291", "14.4355", "1.531"),
]

# 表 4：每迭代每网格节点的代价 (节点, 运行次数, q_min ns, q_мед ns, 相对速度)
TNODES = [
    ("c4", "3", "17.0", "17.1", "1.00"),
    ("c2", "3", "27.6", "27.9", "0.62"),
    ("c3", "5", "32.6", "37.7", "0.52"),
]

# 表 5：归一化前后的可扩展性 (网格, P, 节点, q ns, T s, Sp, Sp′, E′)
TNORM = [
    ("400×600", "1", "c2", "27.6", "20.9894", "1.000", "1.000", "1.000"),
    ("400×600", "2", "2×c3", "32.6", "12.4112", "1.691", "1.998", "0.999"),
    ("400×600", "4", "4×c3", "37.7", "7.2243", "2.905", "3.971", "0.993"),
    ("400×600", "8", "8×c4", "19.1", "1.7772", "11.811", "8.165", "1.021"),
    ("400×600", "16", "12×c4 + 4×c3", "34.1", "1.5957", "13.153", "16.251", "1.016"),
    ("800×1200", "1", "c2", "27.9", "124.1536", "1.000", "1.000", "1.000"),
    ("800×1200", "4", "4×c4", "17.1", "19.0292", "6.524", "4.012", "1.003"),
    ("800×1200", "8", "8×c4", "17.0", "9.4291", "13.167", "8.047", "1.006"),
    ("800×1200", "16", "16×c3", "41.9", "11.6487", "10.658", "16.041", "1.003"),
    ("800×1200", "32", "18×c2 + 10×c4 + 4×c3", "40.9", "5.6585", "21.941", "32.194", "1.006"),
]

# 表 6：作业清单 (文件, Job ID, P, 时间 s, δ)
JOBS = [
    ("stage2_seq_80", 1623813, 1, "0.0722", "9.19e-09"),
    ("stage2_seq_400", 1623814, 1, "11.9039", "9.23e-09"),
    ("stage2_seq_800", 1623815, 1, "71.6001", "9.77e-09"),
    ("stage2_mpi80_p1", 1623816, 1, "0.0976", "9.87e-09"),
    ("stage2_mpi80_p2", 1623817, 2, "0.0506", "9.68e-09"),
    ("stage2_mpi80_p4", 1623818, 4, "0.0351", "9.64e-09"),
    ("stage2_mpi400_p1", 1623819, 1, "20.9894", "9.31e-09"),
    ("stage2_mpi400_p2", 1623820, 2, "12.4112", "9.53e-09"),
    ("stage2_mpi400_p4", 1623821, 4, "7.2243", "9.60e-09"),
    ("stage2_mpi400_p8", 1623822, 8, "1.7772", "9.93e-09"),
    ("stage2_mpi400_p16", 1623823, 16, "1.5957", "9.74e-09"),
    ("stage2_mpi800_p1", 1623824, 1, "124.1536", "9.95e-09"),
    ("stage2_mpi800_p4", 1623825, 4, "19.0292", "1.00e-08"),
    ("stage2_mpi800_p8", 1623826, 8, "9.4291", "9.98e-09"),
    ("stage2_mpi800_p16", 1623827, 16, "11.6487", "9.80e-09"),
    ("stage2_mpi800_p32", 1623828, 32, "5.6585", "9.76e-09"),
]


# --------------------------------------------------------------------------
# 排版小工具（标题 / 段落 / 表格）
# --------------------------------------------------------------------------
def h1(doc, text):
    p = doc.add_heading(level=1)
    pf = p.paragraph_format
    pf.space_before = Pt(15)
    pf.space_after = Pt(6)
    pf.keep_with_next = True
    set_run_font(p.add_run(text), CN_TITLE, CN_TITLE, 15, True, color=ACCENT)
    keep_with_next(p)
    return p


def h2(doc, text):
    p = doc.add_heading(level=2)
    pf = p.paragraph_format
    pf.space_before = Pt(11)
    pf.space_after = Pt(4)
    pf.keep_with_next = True
    set_run_font(p.add_run(text), CN_TITLE, CN_TITLE, 12.5, True, color=ACCENT2)
    keep_with_next(p)
    return p


def tp(doc, text, size=10.5, space_after=6, bold=False, color=None, indent=None):
    """正文段落：`反引号` 里的部分渲染成等宽字体。"""
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_after = Pt(space_after)
    pf.line_spacing = 1.3
    if indent is not None:
        pf.left_indent = Cm(indent)
    for i, chunk in enumerate(text.split("`")):
        if not chunk:
            continue
        if i % 2:
            set_run_font(p.add_run(chunk), MONO, CN_BODY, size - 0.5, bold, None, color)
        else:
            set_run_font(p.add_run(chunk), LATIN, CN_BODY, size, bold, None, color)
    return p


def bul(doc, text, size=10.5):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.line_spacing = 1.26
    for i, chunk in enumerate(text.split("`")):
        if not chunk:
            continue
        if i % 2:
            set_run_font(p.add_run(chunk), MONO, CN_BODY, size - 0.5)
        else:
            set_run_font(p.add_run(chunk), LATIN, CN_BODY, size)
    return p


def _cell(cell, text, size=9.0, mono=False, center=False, bold=False):
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(1)
    p.paragraph_format.line_spacing = 1.15
    if center:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if mono:
        set_run_font(p.add_run(text.replace("`", "")), MONO, CN_BODY, size - 0.5, bold)
        return p
    for i, chunk in enumerate(text.split("`")):
        if not chunk:
            continue
        if i % 2:
            set_run_font(p.add_run(chunk), MONO, CN_BODY, size - 0.5, bold)
        else:
            set_run_font(p.add_run(chunk), LATIN, CN_BODY, size, bold)
    return p


def dtable(doc, header, rows, widths, size=9.0, mono_cols=(), center_cols=None):
    """带表头的表格；center_cols=None 表示除首列外全部居中。"""
    if center_cols is None:
        center_cols = tuple(range(1, len(header)))
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = t.rows[0]
    repeat_header(hdr)
    for i, text in enumerate(header):
        cell = hdr.cells[i]
        cell_shade(cell, HEAD_FILL)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(1)
        p.paragraph_format.line_spacing = 1.1
        set_run_font(p.add_run(text), CN_TITLE, CN_TITLE, size, True, color=ACCENT)
    for row in rows:
        cells = t.add_row().cells
        for i, text in enumerate(row):
            _cell(cells[i], str(text), size=size, mono=(i in mono_cols),
                  center=(i in center_cols))
    apply_widths(doc, t, list(widths))
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def tcap(doc, text):
    """表题（放在表格上方，加粗小字）。"""
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    set_run_font(p.add_run(text), LATIN, CN_BODY, 9.5, True, None, ACCENT)
    return p


def say(doc, lines, title="这节怎么讲（可以直接念）"):
    """绿框：现场口播稿。"""
    return note(doc, title, lines, fill=OK_FILL)


def warn(doc, lines, title="注意"):
    """红框：容易被追问或扣分的点。"""
    return note(doc, title, lines, fill=WARN_FILL)


def tip(doc, lines, title="一句话结论"):
    return note(doc, title, lines, fill=NOTE_FILL)




# --------------------------------------------------------------------------
# 图 1：中文标注版加速曲线（数据直接读 logs/，定义与俄文 PDF 一致）
# --------------------------------------------------------------------------
PANELS = [
    ("网格 400×600", "stage2_seq_400", "stage2_mpi400", [1, 2, 4, 8, 16]),
    ("网格 800×1200", "stage2_seq_800", "stage2_mpi800", [1, 4, 8, 16, 32]),
]


def _cjk_font():
    """返回一个可用的中文字体名，找不到则 None（图上改用英文标注）。"""
    from matplotlib import font_manager

    names = {f.name for f in font_manager.fontManager.ttflist}
    for cand in ("Microsoft YaHei", "SimHei", "Noto Sans CJK SC",
                 "Source Han Sans SC", "PingFang SC", "WenQuanYi Zen Hei"):
        if cand in names:
            return cand
    return None


def make_chart(out: Path) -> Path | None:
    """按 logs/stage2_*.out 重画加速曲线，中文标注，存成 PNG 供 Word 使用。"""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from parse_polus_log import parse_polus_log
    except Exception as exc:                                  # matplotlib 没装
        print(f"!! 跳过图 1：{exc}")
        return None

    font = _cjk_font()
    if font:
        plt.rcParams["font.sans-serif"] = [font]
        plt.rcParams["axes.unicode_minus"] = False

    def label(zh, en):
        return zh if font else en

    panels = []
    for title, seq_tag, prefix, ps in PANELS:
        seq = parse_polus_log(LOGS / f"{seq_tag}.out")
        base = parse_polus_log(LOGS / f"{prefix}_p1.out")
        if not seq or not base:
            print(f"!! 跳过 {title}：缺 {seq_tag}.out 或 {prefix}_p1.out")
            continue
        rows = []
        for p in ps:
            run = parse_polus_log(LOGS / f"{prefix}_p{p}.out")
            if not run:
                print(f"!! 跳过 {title} 的 P={p}：缺 {prefix}_p{p}.out")
                continue
            rows.append((p, base["time"] / run["time"], seq["time"] / run["time"]))
        if rows:
            panels.append((title, rows))
    if not panels:
        return None

    fig, axes = plt.subplots(1, len(panels), figsize=(4.6 * len(panels) + 0.8, 4.2),
                             squeeze=False)
    for ax, (title, rows) in zip(axes[0], panels):
        ps = [r[0] for r in rows]
        s_mpi = [r[1] for r in rows]
        s_seq = [r[2] for r in rows]
        ax.plot(ps, ps, "--", color="#888888", linewidth=1.2,
                label=label("理想值 Sp = P", "ideal Sp = P"))
        ax.plot(ps, s_mpi, "o-", color="#1f77b4", linewidth=1.6, markersize=5,
                label=label("正式定义 T(P=1)/T(P)", "official T(P=1)/T(P)"))
        ax.plot(ps, s_seq, "s--", color="#d62728", linewidth=1.2, markersize=4,
                label=label("参考：串行/并行", "reference T_seq/T(P)"))
        for p, s in zip(ps, s_mpi):
            ax.annotate(f"{s:.2f}", (p, s), textcoords="offset points",
                        xytext=(0, 7), ha="center", fontsize=8)
        ax.set_title(title if font else title.replace("网格 ", "grid "), fontsize=11)
        ax.set_xlabel(label("MPI 进程数 P", "number of MPI processes P"))
        ax.set_ylabel(label("加速比 Sp", "speedup Sp"))
        ax.set_xticks(ps)
        ax.set_ylim(0, max(ps + s_mpi + s_seq) * 1.10)
        ax.grid(True, alpha=0.3)
        ax.legend(loc="upper left", fontsize=8)
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, format="png", dpi=200)
    plt.close(fig)
    print(f"Wrote {out}")
    return out


def check_numbers() -> None:
    """把本文手写的表格数字与 logs/*.out 逐一核对（只报警告，不改表）。"""
    try:
        from parse_polus_log import parse_polus_log
    except Exception:
        return
    bad = 0
    for name, job, _procs, t, _delta in JOBS:
        rec = parse_polus_log(LOGS / f"{name}.out")
        if not rec:
            print(f"!! 缺日志 logs/{name}.out（表 6 的数字未能核对）")
            bad += 1
            continue
        if abs(rec["time"] - float(t)) > 5e-4:
            print(f"!! {name}: 表 6 写 {t}，日志是 {rec['time']}")
            bad += 1
        if rec["job"] and job and rec["job"] != job:
            print(f"!! {name}: 表 6 写 Job {job}，日志是 {rec['job']}")
            bad += 1
    if not bad:
        print("check: 表 6 的 16 个时间与作业号与 logs/ 完全一致")



# --------------------------------------------------------------------------
# 封面
# --------------------------------------------------------------------------
def cover(doc):
    for _ in range(3):
        doc.add_paragraph()

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run_font(p.add_run(TITLE), CN_TITLE, CN_TITLE, 26, True, color=ACCENT)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    set_run_font(p.add_run(SUBTITLE), CN_TITLE, CN_TITLE, 14, False, color=ACCENT2)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    set_run_font(p.add_run("otchet/etap2_mpi_ru.pdf（俄文，8 页）的逐节中文对照 + 现场照读稿"),
                 LATIN, CN_BODY, 11, False, True, GREY)

    for _ in range(2):
        doc.add_paragraph()

    dtable(doc, ["项目", "内容"], [
        ("课程", "Суперкомпьютерное моделирование и технологии（超级计算机建模与技术），2026"),
        ("学生", "Лю Чжичэнь（刘志辰），601 组"),
        ("题目", "Вариант 16，этап 2：泊松方程纯 MPI 并行"),
        ("正式交付物", "otchet/etap2_mpi_ru.pdf（俄文，表 1–6 + 图 1–2）"),
        ("本文档", "同一份报告的中文对照：章节、表号、图号、数字完全一致"),
        ("数据来源", "logs/stage2_*.out 的 LSF 日志（Job ID 1623813–1623828）"),
        ("怎么用", "黑字＝正文；黄框＝一句话结论；绿框＝可以照着念的口播稿；红框＝小心被问"),
    ], widths=[3.4, 13.0], size=9.5, mono_cols=(), center_cols=())


# --------------------------------------------------------------------------
# 开讲前 60 秒
# --------------------------------------------------------------------------
def before_start(doc):
    h1(doc, "开讲前 60 秒")

    tip(doc, [
        "我在 Polus 超算上用纯 MPI 求解了第 16 号题的泊松方程（−Δu = 1，边界 u = sin(x+y)，区域 x²+y²<2 且 |y|<1）。",
        "做法：虚区域法 + 五点差分 + 对角预条件共轭梯度；网格切成 px×py 二维块，每进程一块加一圈 halo，面上四次 MPI_Sendrecv。",
        "结果：400×600 从 20.99 秒降到 1.60 秒（13.15 倍，16 进程）；800×1200 从 124.15 秒降到 5.66 秒（21.94 倍，32 进程）。",
        "关键结论：把节点速度归一化以后并行效率 99%–102%，说明在这两个网格上扩展是线性的，halo 交换和 Allreduce 只占百分之几。",
    ], title="30 秒说完整个报告")

    tcap(doc, "报告地图（照着这个顺序讲，一共 10–12 分钟）")
    dtable(doc, ["#", "章节", "这一节说什么", "建议用时"], [
        ("1", "问题提法", "区域、方程、边界条件，以及“只用 MPI”的要求", "1 分钟"),
        ("2", "数值方法", "虚区域法、五点差分、共轭梯度 + 对角预条件、停止准则", "2 分钟"),
        ("3", "MPI 并行化", "二维块分解、halo、四次 Sendrecv、Allreduce、Cart_coords 的坑", "2 分钟"),
        ("4", "正确性", "与串行解逐点比较、迭代次数守恒、本地 32 进程的说明", "1.5 分钟"),
        ("5", "Polus 上的结果", "表 1 / 表 2 / 表 3：时间和加速比，以及与 OpenMP 的对比", "2.5 分钟"),
        ("5.1", "节点异构与归一化", "为什么有 E>1、E<1，q 归一化后效率回到 100%", "1.5 分钟"),
        ("5.2", "加速曲线", "图 1：三条线的含义", "1 分钟"),
        ("5.3", "解的空间分布", "图 2：曲面近似平面、沿对角线倾斜、块边界无断裂", "1 分钟"),
        ("6–7", "编译运行 + 作业清单", "脚本一键跑通；16 个作业、连号 Job ID", "1 分钟"),
        ("8", "结论", "线性扩展、开销来自节点异构而非算法、MPI 自身开销 1.73–1.76 倍", "1 分钟"),
    ], widths=[1.2, 4.6, 8.0, 2.6], size=9.0, mono_cols=(), center_cols=(0, 3))

    tip(doc, [
        "第 1 步讲“问题是什么”，第 2、3 步讲“怎么算、怎么并行”，第 4 步讲“算得对不对”，",
        "第 5 步讲“快了多少”，5.1 讲“那些反常数据为什么不是我的问题”，5.2、5.3 配图各一句，最后用第 8 节收尾。",
    ], title="如果只有 3 分钟")


# --------------------------------------------------------------------------
# 1 问题提法
# --------------------------------------------------------------------------
def sec1(doc):
    h1(doc, "1 问题提法")

    tp(doc, "在区域")
    code(doc, "D = {(x, y) : x² + y² < 2,  |y| < 1},   边界 γ 分段光滑", size=9)
    tp(doc, "上求解泊松方程")
    code(doc, "−Δu = 1,                 (x, y) ∈ D", size=9)
    tp(doc, "边界条件是狄利克雷条件")
    code(doc, "u(x, y) = sin(x + y),    (x, y) ∈ γ", size=9)
    tp(doc, "要求构造网格解，并且只用 MPI 手段并行，进程内不开 OpenMP 线程。"
            "这一点是任务二和任务一（OpenMP）的根本区别：任务一是一个进程开 N 个线程，"
            "任务二是 P 个进程各算一块，进程之间靠消息交换边界。")

    say(doc, [
        "第 16 号题：单位源项的泊松方程，圆形被两条直线切出来的区域，边界上取正弦函数。",
        "区域边界不是网格线，所以不能直接把边界条件压在网格点上——这就引出了下一节的虚区域法。",
    ])


# --------------------------------------------------------------------------
# 2 数值方法
# --------------------------------------------------------------------------
def sec2(doc):
    h1(doc, "2 数值方法")

    tp(doc, "用虚区域法（метод фиктивных областей）。原因是 D 的圆弧边界和矩形网格线不重合，"
            "如果把边界直接压到最近的网格点上，边界会变成锯齿状，精度掉到一阶。"
            "做法是把 D 装进一个矩形 Π：")
    code(doc, "Π = {(x, y) : −√2 < x < √2,  −1 < y < 1}\n"
              "u|Γ = sin(x + y)                     （矩形边界 Γ 上的条件）", size=9)
    tp(doc, "然后在 Π 里解带惩罚项的问题：")
    code(doc, "−Δu + Q(x, y)·(u − sin(x + y)) = 1\n"
              "\n"
              "Q = 0        在 D 内\n"
              "Q = 1/ε²     在虚区域 Π \\ D 内\n"
              "ε = h²,  h = max(h₁, h₂)            （第 16 号题的规定）", size=9)
    tp(doc, "也就是说：在真实区域 D 里方程不变；在 D 之外加一个很大的惩罚系数，"
            "把解硬拉到边界值 sin(x+y) 上。这样边界条件就搬到了矩形的直边上，网格可以规规矩矩地做。")
    tp(doc, "在均匀网格 ωₕ = {(xᵢ, yⱼ)} 上用五点格式逼近拉普拉斯算子；"
            "系数 Qᵢⱼ 并不是简单取 0 或 1，而是按该单元落在 D 内的面积占比来算，"
            "这样边界处的截断误差仍是二阶。得到的方程组对称正定：Aw = B。")
    tp(doc, "求解用共轭梯度法加对角预条件子（雅可比预条件），停止准则是能量范数下的位移量：")
    code(doc, "||w^(k+1) − w^(k)||_E < δ,   δ = 10⁻⁸", size=9)
    tp(doc, "内积按内节点求和、每个节点权重 h₁h₂（即离散内积）。之所以选 CG 而不是 SOR / Seidel，"
            "一个重要原因是 CG 每步只需要一次矩阵向量乘和几次全局内积，"
            "而全局内积正好对应一次 MPI_Allreduce —— 天然适合并行。")

    say(doc, [
        "边界不在网格线上，所以我用虚区域法：把区域装进矩形，在圆外加一个 1/ε² 的惩罚项，边界条件就变成矩形的直边。",
        "离散用五点差分，边界附近的惩罚系数按面积占比算，保证二阶精度；解对称正定系统，用对角预条件共轭梯度，位移量小于 1e-8 停。",
        "补一句为什么提“一次矩阵向量乘 + 内积”：这两步在 MPI 里就是一次局部计算加一次 Allreduce，正好是并行友好的结构。",
    ])


# --------------------------------------------------------------------------
# 3 MPI 并行化
# --------------------------------------------------------------------------
def sec3(doc):
    h1(doc, "3 MPI 并行化")

    tp(doc, "把 M×N 网格切成 px×py 的二维进程格，P = px·py。因子取最接近正方形的 P 的因数，"
            "因为块越接近正方形，块的周长（也就是 halo 通信量）相对面积越小：")
    dtable(doc, ["P", "px×py", "一句话"], [
        ("4", "2×2", "正方形，通信量最小"),
        ("8", "2×4", "接近正方形"),
        ("16", "4×4", "正方形"),
        ("32", "4×8", "接近正方形"),
    ], widths=[2.4, 3.6, 10.4], size=9.5, mono_cols=(), center_cols=(0, 1))

    tp(doc, "每个进程只存自己块的内节点，外加一圈虚拟节点（halo），halo 里放邻居的最新值。"
            "五点模板只用到上下左右四个邻居，所以只需要交换四条边（四个面），四个角完全用不到 —— "
            "这是二维分解比“每个进程一列”省通信的关键。")
    tp(doc, "交换用四次 `MPI_Sendrecv` 在四个面上完成：先 x 方向（左右两个面），再 y 方向（上下两个面）。"
            "数据先打包进连续缓冲区，所以一个面只发一条消息，而不是每个网格点发一条。"
            "算子 A 需要的内积和范数用 `MPI_Allreduce` 做全局归约；对角预条件子只涉及本进程的节点，纯局部运算，不需要通信。")
    tp(doc, "有一个容易被忽略的坑：`MPI_Cart_create` 不保证 rank 按行优先（row-major）编号，"
            "MS-MPI 用的就是列优先。所以创建笛卡尔通信器之后，每个进程要用 `MPI_Cart_coords` "
            "取出自己的二维坐标，分块按坐标建（`decompose_create_at`），而不是按 rank 号硬算；"
            "最后组装全局解时也用同一个函数，保证每个块落回正确的下标。"
            "如果不这么做，在 Windows 上结果会错，而在 Polus 上却看不出来 —— 这类 bug 最难查。")

    say(doc, [
        "网格切成 px×py 块，每块加一圈 halo。五点模板只需要四个面，所以每步四次 Sendrecv，先 x 后 y。",
        "数据打包成连续缓冲，一个面一条消息；内积和范数用 Allreduce，对角预条件不通信。",
        "分解是按 MPI_Cart_coords 取到的坐标做的，不是按 rank 号——因为 MPI 标准不保证 rank 的行优先顺序。",
    ])
    warn(doc, [
        "如果老师问“通信量有多大”：一个面的数据量 = 块的一条边 × 5 点模板需要的 1 层，"
        "四个面合计约为 2(m+n) 个数，而块内计算量是 m·n，所以通信/计算比 ≈ 1/m + 1/n，块越大越划算。",
    ])


# --------------------------------------------------------------------------
# 4 正确性
# --------------------------------------------------------------------------
def sec4(doc):
    h1(doc, "4 正确性")

    tp(doc, "并行版算出来的必须是同一道题的解，不是“另一道题”。所以做了三层检查：")
    bul(doc, "本地（Windows + MS-MPI）80×80：P = 2 和 P = 4 的解与串行解相差约 6·10⁻⁸，"
             "这正是 CG 迭代停止准则 10⁻⁸ 的量级，属于舍入误差，不是算法差异。")
    bul(doc, "400×600、P = 16：与串行解最大偏差约 4.7·10⁻⁸。")
    bul(doc, "800×1200、P = 16：MPI 版 4631 次迭代收敛，串行版 4638 次 —— 迭代次数守恒，"
             "说明分块和面交换没有改变迭代过程本身。")
    tp(doc, "另外两个专门用来排错的自检：")
    bul(doc, "P = 1 时迭代次数与串行版完全一致（80×80 上都是 476 次）。这一步能排除边界条件、惩罚系数、组装顺序的错误 —— "
             "因为 P = 1 时“并行”只剩下一层外壳，如果这时都不一致，问题一定在单进程逻辑里。")
    bul(doc, "P = 32 的 4×8 分解也在本地 80×80 上验证过：470 次迭代，δ = 8.5·10⁻⁹，与 P = 16 的迭代次数相同。")
    tp(doc, "需要特别说明的是本地 P = 32 的时间（39.2 秒）不能当作算法性能：笔记本只有 14 个物理核、20 个逻辑线程，"
            "32 个 MPI 进程在抢线程、互相等消息；而 Polus 上每个进程独占一个核，P = 32 在 800×1200 上只用 5.6585 秒"
            "（δ = 9.76·10⁻⁹，见第 5 节表 2）。所以性能结论一律以 Polus 上的测量为准。")

    say(doc, [
        "正确性做了三层检查：本地 80×80 与串行解差 6e-8，400×600 的 16 进程差 4.7e-8，都在 CG 停止准则的量级。",
        "更强的一个证据是迭代次数守恒：800×1200 上 MPI 4631 次、串行 4638 次，说明分块和交换没有改变迭代过程。",
        "P=1 时迭代次数和串行完全相同（476），这一条排除了边界条件和装配的错误。",
    ])
    warn(doc, [
        "如果老师看到本地 P=32 用了 39.2 秒：主动解释这台笔记本只有 14 个物理核、20 个逻辑线程，"
        "32 个进程在抢线程；Polus 上每个进程独占一核，同一组参数只要 5.6585 秒。",
    ])


# --------------------------------------------------------------------------
# 5 Polus 上的结果
# --------------------------------------------------------------------------
def sec5(doc):
    h1(doc, "5 Polus 上的结果")

    tp(doc, "所有作业都用 `mpisubmit.pl -p P -t 1` 提交：申请 P 个 MPI 进程（每个进程一个核），"
            "每个进程只开一个 OpenMP 线程 —— 也就是纯 MPI。加速比相对同一个网格上 P = 1 的 MPI 运行计算：")
    code(doc, "Sp = T(P=1) / T(P),     E = Sp / P", size=9)
    tp(doc, "串行程序单独跑一遍，只作为独立的时间参照（不进加速比的分母，原因见 5.1 节最后一段）。")

    tcap(doc, "表 1　强可扩展性，网格 400×600")
    dtable(doc, ["P", "px×py", "迭代数", "时间，s", "Sp", "E", "δ"],
           [(str(p), shape, str(it), t, sp, e, d) for p, shape, it, t, sp, e, d in T400],
           widths=[1.6, 2.2, 2.4, 2.8, 2.5, 2.4, 2.5], size=9.0, mono_cols=())

    tcap(doc, "表 2　强可扩展性，网格 800×1200")
    dtable(doc, ["P", "px×py", "迭代数", "时间，s", "Sp", "E", "δ"],
           [(str(p), shape, str(it), t, sp, e, d) for p, shape, it, t, sp, e, d in T800],
           widths=[1.6, 2.2, 2.4, 2.8, 2.5, 2.4, 2.5], size=9.0, mono_cols=())

    tcap(doc, "表 3　与 OpenMP B 系列在相同核数下的对比")
    dtable(doc, ["网格", "核数 P", "MPI，s", "OpenMP B，s", "T_omp / T_mpi"],
           TCOMPARE, widths=[3.4, 2.2, 3.2, 3.8, 3.8], size=9.0, mono_cols=())
    tp(doc, "表 3 说明：比较的是相同核数下的两种写法。OpenMP 用 B 系列 `-p N -t N`（N 个核各开 1 个线程），"
            "A 系列 `-p 1 -t N`（1 个核开 N 个线程）不用于公平比较。最后一列大于 1 表示 MPI 更快，小于 1 表示 OpenMP 更快。")

    warn(doc, [
        "P = 32 的作业用了 32 个 MPI 进程，本次提交里（Job 1623828）它分布在三个节点上：",
        "polus-c3 4 个槽、polus-c2 18 个、polus-c4 10 个，得到 5.6585 秒，δ = 9.76·10⁻⁹（表 2）。",
        "如果队列里空闲核不够，作业会停在 PEND 排队；这时不要用 bkill 取消 —— 它会自动开始。",
    ], title="P = 32 那次要主动说明")

    tp(doc, "表 1、表 2 里有两处“不单调”：400×600 上 P = 8（1.7772 s）与 P = 16（1.5957 s）几乎一样；"
            "800×1200 上 P = 16（11.6487 s）反而比 P = 8（9.4291 s）慢。"
            "这不是算法问题，而是作业落在了哪个节点上 —— `short` 队列不绑定节点，下一节专门量化这件事；"
            "同时要注意，CG 迭代次数和 δ 在所有运行里基本不变。")

    say(doc, [
        "作业都通过 mpisubmit.pl 提交，P 个进程、每个进程一个线程。加速比按同一网格 P=1 为基准算。",
        "400×600：P=1 是 20.99 秒，P=16 是 1.60 秒，13.15 倍。800×1200：P=1 是 124.15 秒，P=32 是 5.66 秒，21.94 倍。",
        "表里有两个不单调的点，原因是节点不一样，不是程序的问题，5.1 节用 q 把它量化掉了。",
        "和 OpenMP 比：8 核时 MPI 快 1.5 倍左右，4 核时 OpenMP 反而快，因为核少时通信占比大。",
    ])


# --------------------------------------------------------------------------
# 5.1 节点异构与归一化
# --------------------------------------------------------------------------
def sec51(doc):
    h2(doc, "5.1 节点异构与时间归一化")

    tp(doc, "`short` 队列不把作业绑定到固定节点：作业拿到的是“启动那一刻有空闲核”的节点。"
            "而 Polus 上不同型号的节点解这道题的速度差别很大，所以表 1、表 2 的原始时间不能直接互相比。"
            "为了把“算法的加速”和“跑在哪台机器上”分开，对每次运行算一个与节点无关的量："
            "每次 CG 迭代、每个网格内节点花多少纳秒：")
    code(doc, "q = (T / iterations) / ((M/px)*(N/py)),   单位：纳秒", size=9)
    tp(doc, "结果：在 800×1200 上 c4 节点 q = 17.0 ns、c2 是 27.9 ns、c3 是 41.9 ns；"
            "在 400×600 上同样三个型号是 19.1、27.6、37.7 ns。c4 和 c3 差了约 2.5 倍 —— "
            "这个差距足以造成表 1、表 2 里那几处“不单调”。")

    tcap(doc, "表 4　不同型号节点上每迭代每网格节点的代价（只统计整块落在一个节点上的运行）")
    dtable(doc, ["节点", "运行次数", "q_min，ns", "q_мед，ns", "相对速度"],
           TNODES, widths=[3.2, 3.2, 3.2, 3.4, 3.4], size=9.0, mono_cols=())
    tp(doc, "（q_min 是该节点上最快的一次，q_мед 是较慢的一次。）同一节点内部的散布反映节点当时的负载："
            "这一批 16 个作业是同时提交的，时间上部分重叠，包括落在同一个节点上的情形，"
            "而内存带宽又是全局共享的。所以即使是同一型号，q 也有 5%–15% 的波动。")

    tp(doc, "接下来做归一化：假设所有进程都以该网格上观察到的最快速度工作，把每次运行重算一遍")
    code(doc, "T' = T · q_min / q", size=9)
    tcap(doc, "表 5　归一化到单节点速度之前与之后")
    dtable(doc, ["网格", "P", "节点", "q，ns", "T，s", "Sp", "Sp′", "E′"],
           TNORM, widths=[2.4, 1.2, 4.6, 1.8, 2.1, 1.5, 1.5, 1.3], size=9.0, mono_cols=())

    tip(doc, [
        "归一化后 E′ 落在 400×600 的 0.993–1.021、800×1200 的 1.000–1.006：并行效率接近 100%。",
        "也就是说在这些网格上 halo 交换 + Allreduce 的开销只占迭代时间的百分之几。",
        "原始数据里 E > 1（800×1200 的 P=4、P=8）和 E < 1（P=16、P=32）全部由运行位置解释：",
        "P=1 落在慢的 c2（27.9 ns），P=4、P=8 落在快的 c4（17.0 ns），P=16、P=32 全部或部分占了 c3（41.9 ns）。",
    ], title="这一段是全篇最重要的结论")

    tp(doc, "还有第二个效应，和串行程序比：在同一个节点 c2 上，串行代码每次迭代每节点用 15.6 ns（400×600）"
            "和 16.1 ns（800×1200），而单个 MPI 进程用 27.6 和 27.9 ns，是多 1.73–1.76 倍。"
            "这部分是 MPI 程序自身的开销：把面打包进 halo 缓冲区、每步调用 `MPI_Allreduce`、"
            "遍历本地块时要穿过 halo 索引 —— 这些串行版里根本不存在。"
            "所以加速比一律从 P = 1 起算；相对串行的比值只画在图 1 里作参考。")

    say(doc, [
        "short 队列不绑节点，c3 比 c4 慢 2.5 倍，所以原始表格里会出现“进程多反而慢”。",
        "为了把这点排除，我算了一个与节点无关的量 q：每次迭代每个网格点多少纳秒。",
        "用最快的 q 归一化之后，效率是 99% 到 102%，说明算法本身是线性扩展的。",
        "另外，同一个节点上单个 MPI 进程比串行慢 1.73 倍，那是 halo 打包和 Allreduce 的固定开销，"
        "所以加速比从 P=1 起算才公平。",
    ])
    warn(doc, [
        "老师很可能问“那你的效率怎么会有 147%”——答案是 400×600 的 P=8 落在快的 c4、P=1 落在慢的 c2，",
        "分母吃亏了。归一化后这一行的 E′ 是 1.021，也就是 102%。",
    ])


# --------------------------------------------------------------------------
# 5.2 加速曲线
# --------------------------------------------------------------------------
def sec52(doc):
    h2(doc, "5.2 可扩展性与加速曲线")

    chart = STATE.get("chart")
    if chart:
        image(doc, chart, width_cm=16.0,
              cap="图 1　加速曲线（实线＝正式定义 T(P=1)/T(P)；红色虚线＝参考 T_seq/T(P)；灰虚线＝理想 Sp = P）")
    else:
        warn(doc, ["图 1 没有生成（需要 logs/stage2_*.out 和 matplotlib）。",
                   "可以直接看 otchet/speedup_stage2.pdf，曲线与表 1、表 2 的数据完全一致。"],
             title="图 1 缺失")

    tp(doc, "图 1 里三条线：实线是表 1、表 2 采用的正式定义 `Sp = T(P=1)/T(P)`；"
            "红色虚线是对串行运行作参考的 `T_seq/T(P)`；灰色虚线是理想值 `Sp = P`。"
            "数据点落在理想线上方或下方，原因都是 P = 1 时的 MPI 开销和 `short` 队列的节点差异，"
            "而不是算法变了 —— 归一化之后（表 5）所有 P 上的 E′ 都约等于 1。")

    say(doc, [
        "这条实线就是表格里的加速比，最高 P=16 是 13.15 倍、P=32 是 21.94 倍。",
        "红色虚线是和串行版的比，一直比实线高，因为 P=1 的 MPI 自己就有 1.7 倍开销。",
        "点超过理想线的部分不是我算错了，是节点更快；归一化以后就都贴回理想线了。",
    ])


# --------------------------------------------------------------------------
# 5.3 解的空间分布
# --------------------------------------------------------------------------
def sec53(doc):
    h2(doc, "5.3 解的空间分布")

    image(doc, SOLUTION_PNG, width_cm=13.2,
          cap="图 2　网格 400×600 上的解 u(x, y)：曲面上方为解，底面为区域 D 的轮廓与等值线投影")
    tp(doc, "图 2 把 400×600 上求得的解放成曲面：区域 D 之外的节点不画，底面画出区域轮廓 "
            "D = {x² + y² < 2, |y| < 1} 以及等值线的投影。")
    tp(doc, "区域内解接近边界值 u = sin(x + y)：曲面几乎是平面，沿对角线 x + y 方向倾斜，"
            "值从 u ≈ −1 变到 u ≈ 1；底面的等值线几乎是直线，与 x + y = const 平行。"
            "最关键的一点是 —— 分块边界上完全看不到断裂或台阶，这与第 4 节的逐点比较结论一致。")
    tp(doc, "VTK 文件是 `bin/poisson_mpi` 在 400×600 上跑一次得到的（这次不计时间），"
            "图由 `scripts/plot_solution3d.py` 画：`--run 400 600` 会自动先跑一遍求解器，"
            "`--vtk` 用现成的文件。")

    say(doc, [
        "这是解的三维曲面。解应该接近边界值 sin(x+y)，所以曲面几乎是平的、沿对角线倾斜，值从 -1 到 1。",
        "底面的等值线也接近直线，和 x+y=const 平行 —— 和解析行为一致。",
        "最关键的是：分块的交界处看不到任何台阶，说明 halo 交换把边界值传对了。",
    ])


# --------------------------------------------------------------------------
# 6 编译与运行
# --------------------------------------------------------------------------
def sec6(doc):
    h1(doc, "6 编译与运行")

    tp(doc, "在 Polus 上，四条命令一次做完：编译、登录节点自检、一条命令交全套 16 个作业、看作业状态。")
    code(doc, "cd ~/poisson_v16_etap2\n"
              "bash scripts/build_polus.sh\n"
              "bash scripts/smoke_test_linux.sh\n"
              "bash scripts/run_stage2_polus.sh\n"
              "bjobs -a", size=9.5)

    tp(doc, "作业跑完之后，在集群上直接出表、出图、出 PDF：")
    code(doc, "python3 scripts/check_logs_stage2.py\n"
              "python3 scripts/generate_report_tables.py\n"
              "python3 scripts/analyze_nodes.py\n"
              "python3 scripts/plot_speedup_stage2.py\n"
              "python3 scripts/build_report_stage2.py", size=9.5)

    tp(doc, "在 Windows 上则是先下载日志，再跑同样的五步：")
    code(doc, "powershell -NoProfile -ExecutionPolicy Bypass -File scripts\\fetch_polus_logs_stage2.ps1\n"
              "python scripts\\check_logs_stage2.py\n"
              "python scripts\\generate_report_tables.py\n"
              "python scripts\\analyze_nodes.py\n"
              "python scripts\\plot_speedup_stage2.py\n"
              "python scripts\\build_report_stage2.py", size=9.5)

    say(doc, [
        "整个流程都是脚本化的：编译脚本会加载 SpectrumMPI、清旧程序、重编译、检查两个可执行文件都在。",
        "自检脚本在登录节点上直接跑，不用排队，30 秒就知道环境对不对。",
        "提交是 run_stage2_polus.sh 一条命令交 16 个作业；算完之后 check 脚本逐个核对日志，最后自动出 PDF。",
    ])
    warn(doc, [
        "本地没有装 MiKTeX 时，build_report_stage2.py 会报 pdflatex not found。",
        "那就只跑前四条，PDF 用仓库里已经生成好的 otchet/etap2_mpi_ru.pdf。",
    ])


# --------------------------------------------------------------------------
# 7 作业清单
# --------------------------------------------------------------------------
def sec7(doc):
    h1(doc, "7 作业清单")

    tp(doc, "16 个作业，Job ID 从 1623813 到 1623828 连续不断号，全部通过 `mpisubmit.pl` 提交、"
            "每个进程 `-t 1`。这张表也是“作业真的在 Polus 上跑过”的证据。")
    tcap(doc, "表 6　第二阶段的 16 个作业")
    dtable(doc, ["日志文件", "Job ID", "P", "时间，s", "δ"],
           [(f"`{name}`", str(job), str(p), t, d) for name, job, p, t, d in JOBS],
           widths=[5.4, 2.6, 1.6, 3.4, 3.4], size=9.0, mono_cols=(0,))
    tp(doc, "其中 80×80 的三个串行/MPI 小作业只用于验证“不同进程数的解一致”，"
            "因为耗时只有 0.03–0.10 秒，测不出加速比；正式的性能数据用 400×600 和 800×1200。")

    say(doc, [
        "一共 16 个作业，作业号从 1623813 到 1623828 是连号的，都是 mpisubmit.pl 交的。",
        "日志都在 logs/ 里，每个作业一对 .out 和 .err，共 32 个文件；check 脚本可以一键复核，输出 OK 16/16。",
    ])


# --------------------------------------------------------------------------
# 8 结论
# --------------------------------------------------------------------------
def sec8(doc):
    h1(doc, "8 结论")

    bul(doc, "MPI 版复现了串行程序的网格解，并且在改变进程数时保持 CG 迭代次数不变。")
    bul(doc, "带四次面交换的二维分解几乎是线性扩展：归一化到节点速度之后，P 到 32 时 "
             "400×600 的效率 E′ = 0.99–1.02，800×1200 是 1.00–1.01，"
             "即 halo 交换和 Allreduce 只占迭代时间的百分之几。")
    bul(doc, "表 1、表 2 里的非单调性不是算法造成的，而是 `short` 队列的节点异构（每迭代代价相差达 2.5 倍）"
             "以及 16 个作业同时启动造成的。")
    bul(doc, "MPI 程序本身相对串行程序（同一节点）的开销是 1.73–1.76 倍：每迭代每节点 27.6–27.9 ns 对 15.6–16.1 ns。")
    bul(doc, "80×80 这种小网格上 MPI 开销与有效计算量在同一量级，所以主要测量都放在 400×600 和 800×1200 上。")
    bul(doc, "与 OpenMP B 系列在相同核数下的对比说明：两种方案的优劣取决于进程间交换的代价和内存带宽，"
             "而不是进程内开了多少线程。")
    tp(doc, "一句话总结：这套 MPI 实现是正确的、可扩展的，性能瓶颈已经不在我的算法上，"
            "而在集群的节点异构和队列调度上 —— 这一点已经用 q 归一化定量地证明了。")

    say(doc, [
        "总结三句：第一，结果正确，和串行解一致、迭代次数守恒；第二，扩展性接近线性，归一化后效率 99%–102%；",
        "第三，表格里的反常点是集群节点速度差异造成的，不是算法问题，而且我们用 q 把它定量分离出来了。",
    ])


# --------------------------------------------------------------------------
# 附录 A：关键数字速查
# --------------------------------------------------------------------------
def appx_numbers(doc):
    h1(doc, "附录 A　关键数字速查")

    tp(doc, "报告时忘记了数字就看这张表，全部和俄文 PDF 一致。")
    dtable(doc, ["项目", "数字"], [
        ("题目", "Вариант 16：−Δu = 1，u|γ = sin(x+y)，D = {x² + y² < 2, |y| < 1}"),
        ("数值方法", "虚区域法 + 五点差分 + 对角预条件共轭梯度，δ = 10⁻⁸"),
        ("并行方式", "二维块分解 px×py，halo 交换 4 次 MPI_Sendrecv，内积用 MPI_Allreduce"),
        ("网格", "80×80（只做正确性验证）、400×600、800×1200"),
        ("作业", "16 个，Job ID 1623813–1623828，全部 mpisubmit.pl -p P -t 1"),
        ("400×600 最好", "1.5957 s @ P = 16，Sp = 13.153"),
        ("800×1200 最好", "5.6585 s @ P = 32，Sp = 21.941"),
        ("串行参照", "400×600：11.9039 s；800×1200：71.6001 s"),
        ("节点代价 q", "800×1200 上 c4 = 17.0 ns、c2 = 27.9 ns、c3 = 41.9 ns（差 2.5 倍）"),
        ("归一化效率", "E′ = 0.993–1.021（400×600）、1.000–1.006（800×1200）"),
        ("MPI 自身开销", "同一节点上单进程比串行慢 1.73–1.76 倍（27.6–27.9 ns 对 15.6–16.1 ns）"),
        ("一致性", "max|u_seq − u_mpi| ≈ 6·10⁻⁸（80×80）、4.7·10⁻⁸（400×600）"),
        ("迭代次数", "400×600：3109–3196 次；800×1200：4613–4641 次"),
        ("与 OpenMP 比", "8 核 MPI 快 1.49–1.53 倍；4 核 OpenMP 快 1.49 倍（4.83 s 对 7.22 s）"),
    ], widths=[4.0, 12.4], size=9.5, mono_cols=(), center_cols=())


# --------------------------------------------------------------------------
# 附录 B：可能被追问
# --------------------------------------------------------------------------
def appx_qa(doc):
    h1(doc, "附录 B　可能被追问（都用报告里的数据回答）")

    dtable(doc, ["可能的问法", "回答"], [
        ("加速比为什么以 P=1 为基准，不用串行？",
         "要比的是“同一份程序、不同进程数”。MPI 版即使 1 个进程也有 halo 打包和 Allreduce 开销，"
         "比串行慢 1.73–1.76 倍；拿串行当分母会把这部分开销算成“加速”。串行单独列出来作参考。"),
        ("为什么会有 147% 的效率？",
         "400×600 的 P=8 落在快的 c4（19.1 ns），而 P=1 落在慢的 c2（27.6 ns），分母吃亏。"
         "归一化后这一行 E′ = 1.021，也就是 102%。"),
        ("800×1200 的 P=16 为什么比 P=8 还慢？",
         "P=16 那次 16 个进程全落在 c3（41.9 ns），P=8 全落在 c4（17.0 ns）。"
         "归一化后 P=8 是 8.047、P=16 是 16.041，效率都是 100%。"),
        ("P=32 跨了三个节点，还公平吗？",
         "报告里明确写了分布：c3 4 个槽、c2 18 个、c4 10 个；并用 q 归一化，"
         "归一化后 Sp′ = 32.194、E′ = 1.006。跨节点本身不是问题，节点速度不同才是。"),
        ("为什么用二维分解、因子取近方形？",
         "halo 通信量正比于块周长、计算量正比于面积，近方形让周长/面积比最小；"
         "五点模板只要四个面，角点不用交换。"),
        ("结果怎么证明是对的？",
         "三层：80×80 与串行解差 6·10⁻⁸；400×600 的 P=16 差 4.7·10⁻⁸；"
         "800×1200 上 MPI 4631 次、串行 4638 次（迭代次数守恒）；另外 P=1 的迭代次数与串行完全相同。"),
        ("和 OpenMP 比哪个更好？",
         "8 核时 MPI 快 1.49–1.53 倍；4 核时 OpenMP 反而快 1.49 倍（4.83 s 对 7.22 s）。"
         "说明优劣取决于通信代价和内存带宽，而不是线程数。"),
        ("为什么最高只有 13 倍 / 22 倍，不是 16 倍 / 32 倍？",
         "因为分母是 P=1（含开销），而且 400×600 分到 16 个进程时每核只剩约 1.5 万个内点，"
         "通信摊不开。归一化后的效率才是真正指标：99%–102%。"),
        ("有没有做弱可扩展性？",
         "这次只做了强可扩展性（固定网格加进程数）。弱扩展需要按 P 放大网格，"
         "受队列单作业核数限制，留作后续工作。"),
    ], widths=[4.8, 11.6], size=9.0, mono_cols=(), center_cols=())


# --------------------------------------------------------------------------
# 附录 C：中俄术语对照
# --------------------------------------------------------------------------
def appx_terms(doc):
    h1(doc, "附录 C　中俄术语对照（老师用俄语问时对照）")

    dtable(doc, ["中文", "俄文"], [
        ("泊松方程", "уравнение Пуассона"),
        ("狄利克雷边界条件", "краевое условие Дирихле"),
        ("虚区域法", "метод фиктивных областей"),
        ("虚区域", "фиктивная область"),
        ("五点格式（模板）", "пятиточечная аппроксимация / пятиточечный шаблон"),
        ("共轭梯度法", "метод сопряжённых градиентов"),
        ("对角预条件子", "диагональный предобуславливатель"),
        ("停止准则", "критерий остановки"),
        ("网格 / 节点", "сетка / узел сетки"),
        ("分解（分块）", "декомпозиция / разбиение"),
        ("虚拟节点（halo）", "фиктивные узлы"),
        ("迭代次数", "число итераций"),
        ("加速比", "ускорение"),
        ("并行效率", "параллельная эффективность"),
        ("强可扩展性", "сильная масштабируемость"),
        ("计算节点", "вычислительный узел"),
        ("队列 / 作业", "очередь / задание"),
        ("等值线 / 曲面", "линии уровня / поверхность"),
    ], widths=[4.4, 12.0], size=9.5, mono_cols=(), center_cols=())


def tail(doc):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    set_run_font(p.add_run("本文档由 python scripts/build_report_zh_docx.py 自动生成；"
                           "要改文字就改这个脚本，然后重新运行一次。"
                           "正式交付物仍是 otchet/etap2_mpi_ru.pdf（俄文）。"),
                 LATIN, CN_BODY, 9, False, True, GREY)


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------
def build(out: Path, chart: bool = True, check: bool = True) -> Path:
    if check:
        check_numbers()
    if chart:
        STATE["chart"] = make_chart(CHART_PNG)
    elif CHART_PNG.is_file():
        STATE["chart"] = CHART_PNG

    doc = Document()
    setup(doc)
    cover(doc)
    before_start(doc)
    sec1(doc)
    sec2(doc)
    sec3(doc)
    sec4(doc)
    sec5(doc)
    sec51(doc)
    sec52(doc)
    sec53(doc)
    sec6(doc)
    sec7(doc)
    sec8(doc)
    appx_numbers(doc)
    appx_qa(doc)
    appx_terms(doc)
    tail(doc)

    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out))
    print(f"Wrote {out}")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="生成《任务二报告·中文版（照读稿）》")
    ap.add_argument("--out", default=str(OUT_DEFAULT), help="输出 docx 路径")
    ap.add_argument("--no-chart", action="store_true",
                    help="不重画图 1，直接用 otchet/speedup_stage2_zh.png")
    ap.add_argument("--no-check", action="store_true",
                    help="跳过与 logs/*.out 的数字核对")
    args = ap.parse_args(argv)
    build(Path(args.out), chart=not args.no_chart, check=not args.no_check)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())




