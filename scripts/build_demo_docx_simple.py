#!/usr/bin/env python3
"""scripts/build_demo_docx_simple.py -- 生成《Polus 演示说明书（简单版 · 任务二）》。

和 build_demo_docx.py 的分工：
  * build_demo_docx.py 是完整版（数学、代码逐文件讲解、算法、结果、问答、附录）；
  * 这一份是现场照读的简版：11 个动作，每条命令都拆成小段，一段一句，
    中文尽量口语化，模板与任务一的《Polus演示说明书-简单版.docx》一致。

命令全部取自项目里真实的脚本：
  scripts/build_polus.sh、scripts/smoke_test_linux.sh、
  scripts/run_stage2_polus.sh、scripts/fetch_polus_logs_stage2.ps1、
  scripts/check_logs_stage2.py、scripts/generate_report_tables.py、
  scripts/build_report_stage2.py。
文中所有数字取自 logs/stage2_*.out 的真实 LSF 日志（作业号 1623813-1623828）。

用法::

    python scripts/build_demo_docx_simple.py
    python scripts/build_demo_docx_simple.py --out 别的名字.docx
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt

from build_demo_docx import (ACCENT, ACCENT2, CN_BODY, CN_TITLE, GREY, HEAD_FILL,
                             LATIN, MONO, NOTE_FILL, OK_FILL, ROOT, WARN_FILL,
                             apply_widths, cell_shade, code, note, repeat_header,
                             set_run_font, setup)

TITLE = "Polus 演示说明书（简单版）"
SUBTITLE = "任务二：泊松方程纯 MPI 并行（Вариант 16, этап 2）"
DEFAULT_OUT = "Polus演示说明书-简单版-任务二.docx"

# 登录信息（与 scripts/fetch_polus_logs_stage2.ps1、run_stage2_polus.sh 一致）
USER_AT_HOST = "edu-cmc-skmodel26-601-04@polus.hpc.cs.msu.ru"
KEY = r"$env:USERPROFILE\.ssh\id_ed25519_skmodel"
REMOTE_DIR = "~/poisson_v16_etap2"
LOCAL_DIR = r"e:\研究生二年级\poisson_v16_etap2_MPI"


# --------------------------------------------------------------------------
# 小工具：标题 / 段落 / 表格（反引号 = 等宽字体）
# --------------------------------------------------------------------------
def h(doc, text, level=1):
    """一级标题：不加分页（简版要短，跟着排下来），但 Outlook 里仍是大纲。"""
    p = doc.add_heading(level=level)
    pf = p.paragraph_format
    pf.space_before = Pt(14 if level == 1 else 10)
    pf.space_after = Pt(6 if level == 1 else 4)
    pf.keep_with_next = True
    size = 15.5 if level == 1 else 12.5
    color = ACCENT if level == 1 else ACCENT2
    set_run_font(p.add_run(text), CN_TITLE, CN_TITLE, size, True, color=color)
    return p


def mpara(doc, text, size=10.5, color=None, space_after=6, bold=False):
    """普通段落，`反引号` 里的部分渲染成 Consolas。"""
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.26
    for i, chunk in enumerate(text.split("`")):
        if not chunk:
            continue
        if i % 2:
            set_run_font(p.add_run(chunk), MONO, CN_BODY, size - 0.5, bold, None, color)
        else:
            set_run_font(p.add_run(chunk), LATIN, CN_BODY, size, bold, None, color)
    return p


def fill_cell(cell, text, size=9.0, mono=False, center=False):
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(1)
    p.paragraph_format.line_spacing = 1.15
    if center:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if mono:
        set_run_font(p.add_run(text.replace("`", "")), MONO, CN_BODY, size - 0.5)
        return p
    for i, chunk in enumerate(text.split("`")):
        if not chunk:
            continue
        if i % 2:
            set_run_font(p.add_run(chunk), MONO, CN_BODY, size - 0.5)
        else:
            set_run_font(p.add_run(chunk), LATIN, CN_BODY, size)
    return p


def grid(doc, header, rows, widths, size=9.0, mono_cols=(0,), center_cols=()):
    """带表头的表格：第 0 列默认整列等宽字体（命令片段）。"""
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
        set_run_font(p.add_run(text), CN_TITLE, CN_TITLE, size, True, color=ACCENT)
    for row in rows:
        cells = t.add_row().cells
        for i, text in enumerate(row):
            fill_cell(cells[i], text, size=size, mono=(i in mono_cols),
                      center=(i in center_cols))
    apply_widths(doc, t, list(widths))
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def step(doc, number, name, goal):
    """每个动作统一的小标题：第 N 步 xxx，下面一行灰字说明要做什么。"""
    h(doc, f"第 {number} 步　{name}", 1)
    mpara(doc, goal, size=10, color=GREY, space_after=6)


def explain(doc, rows, size=9.0):
    """逐段解释一条命令：两列表格（命令片段 / 这句在干什么）。"""
    mpara(doc, "这条命令拆开看：", size=10, space_after=3)
    grid(doc, ["命令片段", "这句在干什么"], rows, widths=[6.4, 10.0], size=size)


def expect(doc, text):
    note(doc, "你会看到：", [text], fill=NOTE_FILL)


def warn(doc, text):
    note(doc, "没成功怎么办：", [text], fill=WARN_FILL)


def say(doc, title, text):
    note(doc, title, [text], fill=OK_FILL)


# --------------------------------------------------------------------------
# 正文
# --------------------------------------------------------------------------
def cover(doc):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(56)
    p.paragraph_format.space_after = Pt(4)
    set_run_font(p.add_run(TITLE), CN_TITLE, CN_TITLE, 26, True, color=ACCENT)

    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(2)
    set_run_font(p.add_run(SUBTITLE), CN_TITLE, CN_TITLE, 14, False, None, ACCENT2)

    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(16)
    set_run_font(p.add_run("照着抄就行：11 个动作，每条命令都解释一遍"),
                 LATIN, CN_BODY, 12, False, None, GREY)

    grid(doc, ["项目", "内容"], [
        ("用途", "在老师面前演示“把泊松方程程序用纯 MPI 放到 IBM Polus 超算上跑，并给出加速比”"),
        ("要做的事", "连服务器 → 编译 → 自检 → 提交作业 → 看时间 → 回本地出表出图"),
        ("预计时间", "10–15 分钟（其中 3–5 分钟在等作业）"),
        ("命令怎么用", "整行复制 → 粘贴到黑色窗口 → 按回车"),
        ("注意", "本文所有命令都可以直接复制，不需要改任何字"),
        ("和任务一的区别", "任务一：1 个进程开 N 个线程（OpenMP）；任务二：P 个进程各算一块（纯 MPI）。"
                           "所以任务二的日志里多出 mode=mpi、procs=P、px=2 py=4 这些字"),
    ], widths=[3.4, 13.0], size=9.5, mono_cols=())

    mpara(doc, "这份说明书和任务一那份《Polus演示说明书-简单版.docx》是同一个模板：只讲“怎么跑”，"
               "不讲代码。代码每个文件写了什么，在另一份《演示说明_超算运行与代码讲解.docx》里。", size=10)


def before_start(doc):
    h(doc, "用之前先看这一页")

    mpara(doc, "1. 命令不是让你背的，是让你复制的。", size=10.5, space_after=2)
    mpara(doc, "本文里所有灰底、等宽字体的方块，都是一整条命令。用鼠标选中整块 → Ctrl+C → "
               "切到黑色窗口 → Ctrl+V → 回车。不要只复制一半，不要把行尾的反斜杠弄丢。", size=10)

    mpara(doc, "2. 有两种窗口，不要搞混。", size=10.5, space_after=2)
    grid(doc, ["窗口", "长什么样", "在这里做什么"], [
        ("本地窗口", "蓝色底，提示符像 `PS E:\\研究生二年级\\poisson_v16_etap2_MPI>`",
         "连服务器、传文件、检查结果"),
        ("集群窗口", "黑色底，提示符像 `[edu-cmc-skmodel26-601-04@polus-ib ~]$`",
         "编译、提交作业、看作业状态"),
    ], widths=[2.4, 9.0, 5.0], size=9, mono_cols=())

    mpara(doc, "3. 作业提交后会排队，这是正常现象。", size=10.5, space_after=2)
    mpara(doc, "`PEND` = 在排队，`RUN` = 正在算，`DONE` = 算完了。看到 `PEND` 不要慌，"
               "更不要删作业（`bkill`），等一两分钟就好。", size=10)

    mpara(doc, "4. 所有作业都必须用 mpisubmit.pl 提交，而且都要写 -t 1。", size=10.5, space_after=2)
    mpara(doc, "`mpisubmit.pl` 是课程规定的提交工具（`bsub` 交的不算成绩）。"
               "`-t 1` 的意思是“每个进程只开一个线程” —— 任务二是纯 MPI，"
               "并行靠进程数，不靠线程数；写了 `-t 8` 就变成任务一的写法了。", size=10)

    mpara(doc, "5. 任务二的进程数只写在 -p 后面，程序参数里没有。", size=10.5, space_after=2)
    mpara(doc, "程序启动后用 `MPI_Comm_size` 自己数出有多少个进程，再按 4×4 这样的二维块把网格切开。"
               "所以 `-p 8` 就是 8 个进程，程序后面照样只写 `400 600 1e-8 /dev/null` 四个参数。", size=10)


def overview(doc):
    h(doc, "今天一共要做 11 件事")
    grid(doc, ["#", "做什么", "在哪做", "大约几秒"], [
        ("1", "连上服务器", "本地窗口", "5"),
        ("2", "走进项目文件夹", "集群窗口", "2"),
        ("3", "编译（生成 seq + mpi 两个程序）", "集群窗口", "10"),
        ("4", "自检（80×80 小算例，不用排队）", "集群窗口", "30"),
        ("5", "提交串行基准（400×600）", "集群窗口", "2"),
        ("6", "提交 MPI 的 P=1（加速比的基准行）", "集群窗口", "2"),
        ("7", "一条命令交完 P=2/4/8/16（400×600）", "集群窗口", "3"),
        ("8", "一条命令交完 800×1200 的 5 个（P=32 可能排队）", "集群窗口", "3"),
        ("9", "等作业算完，打开一个日志看时间", "集群窗口", "60–300"),
        ("10", "汇总所有时间，讲加速比", "集群窗口", "10"),
        ("11", "回本地：下载日志、检查、出表出图出报告", "本地窗口", "10"),
    ], widths=[1.0, 9.2, 3.0, 3.2], size=9, mono_cols=(), center_cols=(0, 2, 3))

    note(doc, "顺序建议：", [
        "先全部提交（第 5、6、7、8 步），再一起等（第 9 步），最后统一看（第 10 步）。"
        "这样等待时间只有一次，不用来回切窗口。",
        "只想演示两三分钟？那就只做第 3、5、6、7、9、10 步；剩下的用现成日志讲"
        "（cat logs/stage2_mpi400_p8.out）。",
    ], fill=OK_FILL)


def steps_1_4(doc):
    # ---------------- 第 1 步 ----------------
    step(doc, 1, "连上服务器", "在本地窗口里敲这一行，作用是“打开一台远程电脑的终端”。")
    code(doc, f'ssh -i "{KEY}" {USER_AT_HOST}')
    explain(doc, [
        ("ssh", "远程登录工具的名字，意思是“安全地连到另一台电脑”"),
        ('-i "…\\.ssh\\id_ed25519_skmodel"', "用哪个钥匙文件证明“我是我”"),
        (USER_AT_HOST, "用户名 @ 服务器地址，照抄即可"),
    ])
    expect(doc, "提示符变成 [edu-cmc-skmodel26-601-04@polus-ib ~]$，说明已经站在集群上了。"
                "下面所有命令都敲在这个黑窗口里，直到第 11 步才回本地。")
    warn(doc, "Permission denied = 钥匙文件名写错了；Connection timed out = 没连 VPN（或不在校园网）。")
    mpara(doc, "可以顺手敲一条 `bhosts` 让老师看看机器：`ok` 的那几行就是现在能用的计算节点。", size=10)

    # ---------------- 第 2 步 ----------------
    step(doc, 2, "走进项目文件夹", "集群上的家目录里已经有一份任务二的项目，先切换到那个文件夹。")
    code(doc, f"cd {REMOTE_DIR}\nls")
    explain(doc, [
        (f"cd {REMOTE_DIR}", "进入任务二的项目文件夹（~ 表示“我的家目录”）"),
        ("ls", "列出这个文件夹里有什么，确认看到 bin、logs、scripts、src"),
    ])
    expect(doc, "屏幕上出现 Makefile  README.md  bin  include  logs  otchet  scripts  src 之类的内容。")
    warn(doc, "如果提示 No such file or directory，先 ls ~ 看看项目文件夹叫什么，"
              "名字不是 poisson_v16_etap2 就换成实际那个。")

    # ---------------- 第 3 步 ----------------
    step(doc, 3, "编译（把源码变成程序）",
         "一条命令编出两个程序：串行基准 poisson_seq，和纯 MPI 版 poisson_mpi。")
    code(doc, "bash scripts/build_polus.sh")
    explain(doc, [
        ("bash", "运行一个脚本（脚本里写着一串编译命令，不用你一条条敲）"),
        ("scripts/build_polus.sh", "编译脚本：加载 SpectrumMPI → make clean 清空旧程序 → make all 重新编译 → "
                                   "检查 bin/poisson_seq 和 bin/poisson_mpi 都生成成功"),
    ])
    expect(doc, "最后打印 Build complete (stage 2: seq + pure MPI):，"
                "接着列出 bin/ 里的两个程序 bin/poisson_seq、bin/poisson_mpi。屏幕上出现 ERROR 才算失败。")
    warn(doc, "报 mpicc not found，说明登录时 MPI 环境没加载好：先敲 module load SpectrumMPI，"
              "再重新跑这一条。")
    say(doc, "一句话讲给老师：", "“编译只要一条命令，一次编好，后面 16 个作业都复用它。”")

    # ---------------- 第 4 步 ----------------
    step(doc, 4, "自检（不用排队，30 秒出结果）",
         "在登录节点上直接跑 80×80 的小算例，先确认程序和 MPI 环境都正常，再去交大作业。")
    code(doc, "bash scripts/smoke_test_linux.sh")
    explain(doc, [
        ("bash", "运行脚本，不用排队（登录节点上直接跑）"),
        ("scripts/smoke_test_linux.sh", "自检脚本：跑串行 80×80 和 mpiexec -n 1/2/4 三个 MPI 版本，逐项检查输出"),
        ("ok …", "每行检查通过；出现 FAIL … 就是那一项没过"),
    ])
    expect(doc, "一串 ok 行，最后一行 smoke test PASSED。它检查了 5 件事："
                "① 每个运行都正常退出（exit 0）；② 每次的 delta 都小于 10⁻⁸；"
                "③ 每个 MPI 运行的 procs=P、px×py=P、threads=1 都对得上；"
                "④ 串行的解和 MPI P=4 的解逐点比较，max|u_seq − u_mpi| < 10⁻⁵；"
                "⑤ 故意给 1×1 的非法网格，程序会拒绝。")
    warn(doc, "只跑 80×80 就够 —— 登录节点是大家共用的，400×600 以上必须交作业，"
              "在登录节点算大网格会被系统杀掉，也影响别人。"
              "如果报 mpiexec not found，先 module load SpectrumMPI。")
    say(doc, "一句话讲给老师：", "“大作业还没交，先在登录节点用 80×80 自检："
                                 "算得对、进程数对、分块对、误差达标，一次全验过。”")


def steps_5_8(doc):
    # ---------------- 第 5 步 ----------------
    step(doc, 5, "提交串行基准（400×600）",
         "先交一个“1 个进程、不分块”的串行版，作为独立参照。这是全场第一次真正的作业提交。")
    code(doc, "mpisubmit.pl -p 1 -t 1 -w 00:30 \\\n"
              "  --stdout logs/demo_seq400.out --stderr logs/demo_seq400.err \\\n"
              "  ./bin/poisson_seq -- 400 600 1e-8 /dev/null")
    explain(doc, [
        ("mpisubmit.pl", "提交作业的程序。作业不是马上跑，而是先交给排队系统 LSF"),
        ("-p 1", "申请 1 个核（= 1 个进程）。-p = 要几个进程"),
        ("-t 1", "每个进程只开 1 个线程（任务二永远是 1）"),
        ("-w 00:30", "最多让它跑 30 分钟，超时系统会杀掉，防止占着机器不放"),
        ("--stdout logs/demo_seq400.out", "程序的正常输出写进这个文件（成绩单）"),
        ("--stderr logs/demo_seq400.err", "程序的报错信息写进这个文件（应该是空的）"),
        ("./bin/poisson_seq", "要运行的程序：串行版（1 个进程慢慢算）"),
        ("--", "分隔线：前面的给排队系统看，后面的给程序看。最容易漏，漏了就报错"),
        ("400 600", "网格大小：横向 400 格、纵向 600 格（真正的未知量是 399×599 = 239001 个）"),
        ("1e-8", "精度要求：残差小于 10⁻⁸ 就停"),
        ("/dev/null", "VTK 结果图丢进“垃圾桶”，不保存（省空间、更快）"),
        ("\\", "行尾的反斜杠 = “这一行还没完”。复制时三行一起复制，不要只复制第一行"),
    ])
    expect(doc, "屏幕上打印一行：Job <1623456> is submitted to queue <short>. "
                "前面的数字是作业号，后面是队列名（short）。"
                "这句话的意思是“收到，已排队，作业号是 1623456”。"
                "400×600 串行实测 11.90 秒（在 c2 节点上）。")
    warn(doc, "如果出现 Unrecognized option 或参数相关的报错，99% 是漏了 --；"
              "如果出现 command not found，先敲 module load SpectrumMPI。")
    say(doc, "一句话讲给老师：", "“这一条就是提交：1 个进程，算 400×600，结果写进 logs/demo_seq400.out。”")

    # ---------------- 第 6 步 ----------------
    step(doc, 6, "提交 MPI 的 P=1（加速比的基准行）",
         "换成 MPI 版，但进程数仍然是 1。日志里的这一行，就是表里加速比的“1 倍”。")
    code(doc, "mpisubmit.pl -p 1 -t 1 -w 00:30 \\\n"
              "  --stdout logs/demo400_p1.out --stderr logs/demo400_p1.err \\\n"
              "  ./bin/poisson_mpi -- 400 600 1e-8 /dev/null")
    mpara(doc, "和第 5 步相比，只有两处不一样：", size=10, space_after=3)
    grid(doc, ["位置", "第 5 步（串行）", "第 6 步（MPI P=1）"], [
        ("程序", "`./bin/poisson_seq`", "`./bin/poisson_mpi`"),
        ("日志名", "`logs/demo_seq400.out`", "`logs/demo400_p1.out`"),
        ("程序参数", "`400 600 1e-8 /dev/null`", "`400 600 1e-8 /dev/null`（完全一样）"),
    ], widths=[2.6, 6.4, 7.4], size=9, mono_cols=())
    mpara(doc, "注意：进程数不出现在程序参数里。程序启动后用 MPI_Comm_size 自己数出有几个进程，"
               "再按二维块把网格切开。这一点和任务一不同 —— 任务一要在参数里多写一个线程数，"
               "任务二不需要。", size=10)
    expect(doc, "日志里会多出 procs=1 px=1 py=1 和 threads=1；solve_time 约 20.99 秒 —— "
                "比串行 11.90 秒还慢（慢 76%）。别慌，这是正常的，原因见下面这个框。")
    say(doc, "老师可能问“为什么 1 个进程的 MPI 比串行还慢？”：",
        "因为 MPI 版即使只有 1 个进程，每次迭代也要打包/拆包 halo、做 3 次 Allreduce（点积），"
        "这些在串行版里根本不存在；再加上它为了分块，内层循环多了边界判断。"
        "所以表里的加速比一律以 MPI 的 P=1 为基准（同一份程序、同一个起点），串行版只作独立参照。")
    say(doc, "一句话讲给老师：", "“P=1 是 MPI 自己的基准：20.99 秒。后面所有加速比都从这一行算起。”")

    # ---------------- 第 7 步 ----------------
    step(doc, 7, "一条命令交完 P=2/4/8/16（400×600）",
         "用一条 for 循环把剩下 4 个作业一次交上去，不用手敲 4 遍。")
    code(doc, "for P in 2 4 8 16; do\n"
              "  mpisubmit.pl -p $P -t 1 -w 00:30 \\\n"
              "    --stdout logs/demo400_p$P.out --stderr logs/demo400_p$P.err \\\n"
              "    ./bin/poisson_mpi -- 400 600 1e-8 /dev/null\n"
              "done")
    explain(doc, [
        ("for P in 2 4 8 16; do …; done", "对 4 个数各做一遍中间的命令（循环）"),
        ("$P", "代表当前这一轮的数字：第一轮是 2，第二轮 4，第三轮 8，第四轮 16"),
        ("-p $P", "申请 P 个进程（P 个核），4 轮分别是 2、4、8、16"),
        ("logs/demo400_p$P.out", "日志名自动带 P，例如 logs/demo400_p8.out，不会搞混"),
        ("done", "循环结束的标志，不能少"),
    ])
    expect(doc, "屏幕上连续 4 行 Job <号码> is submitted to queue <short>.，作业号是连号的"
                "（实测那次是 1623820–1623823）。4 个 P 对应的切法：P=2 → 1×2，P=4 → 2×2，"
                "P=8 → 2×4，P=16 → 4×4，px×py 一定等于 P。")
    warn(doc, "P=16 要 16 个核，可能要等一会儿才从 PEND 变 RUN（实测那次是 12 个 c4 + 4 个 c3 混着给的）。"
              "不要 bkill 它，删了就要重新排队。")
    say(doc, "一句话讲给老师：", "“一条循环交 4 个作业，-p 是 2/4/8/16，日志名跟着 P 走，"
                                 "等它们全算完就能画加速曲线。”")

    # ---------------- 第 8 步 ----------------
    step(doc, 8, "一条命令交完 800×1200 的 5 个",
         "换成大网格，P = 1、4、8、16、32。这一组是报告里的第二张表，越大的网格越能看出并行的好处。")
    code(doc, "for P in 1 4 8 16 32; do\n"
              "  mpisubmit.pl -p $P -t 1 -w 00:30 \\\n"
              "    --stdout logs/demo800_p$P.out --stderr logs/demo800_p$P.err \\\n"
              "    ./bin/poisson_mpi -- 800 1200 1e-8 /dev/null\n"
              "done")
    explain(doc, [
        ("800 1200", "网格变成 800×1200，未知量 799×1199 = 958001 个，是 400×600 的 4 倍"),
        ("-w 00:30", "大网格给足 30 分钟（1 个进程实测要 124 秒）"),
        ("32", "P=32 要 32 个核，一般得跨好几台机器，最容易被排在后面"),
        ("其余", "和第 7 步一模一样，只是网格和 P 的列表换了"),
    ])
    expect(doc, "5 行 Job <号码> is submitted。P=32 很可能长时间 PEND —— 这不算失败，是排队"
                "（实测那次它最后落在 3 个节点上，跑了 5.66 秒）。")
    warn(doc, "千万别说“排队就是失败”。也不要现场 bkill：可以 bjobs -p 作业号 看排队原因。"
              "如果时间不够，直接看现成日志：cat logs/stage2_mpi800_p32.out。")
    mpara(doc, "要不要再交 80×80 那 4 个作业？不必。80×80 只要 0.03–0.10 秒，"
               "报告里只用它验证“不同进程数算出来的解一致”，第 4 步的自检已经覆盖了。"
               "想要“一条命令交全套 16 个作业”，就在集群上跑 bash scripts/run_stage2_polus.sh"
               "（日志名是 stage2_*，本地检查脚本认的就是它）。", size=10)
    say(doc, "一句话讲给老师：", "“大网格更能看出并行的好处：1 个进程 124 秒，32 个进程 5.66 秒，"
                                 "加速 21.9 倍。”")


def steps_9_10(doc):
    # ---------------- 第 9 步 ----------------
    step(doc, 9, "等作业算完，打开一个日志看时间",
         "用一条命令看作业状态。三种状态：排队 → 在算 → 算完。")
    code(doc, "bjobs -a | grep demo")
    explain(doc, [
        ("bjobs -a", "列出所有作业（-a 表示连已经结束的也列出来）"),
        ("|", "管道：把左边命令的输出交给右边命令继续筛"),
        ("grep demo", "只显示作业名里带 demo 的那些（我们的日志都叫 demo…，所以作业名也带 demo）"),
    ])
    expect(doc, "状态会依次变化：先 PEND（排队中），再 RUN（正在算），最后 DONE（算完了）。"
                "400×600 的作业几十秒就 DONE；800×1200 的 P=1 要 2 分钟以上。")
    mpara(doc, "不想反复手敲，就用这一条让它自动等到全部结束：", size=10, space_after=3)
    code(doc, "while bjobs -a | grep demo | grep -qE 'PEND|RUN'; do sleep 10; done; echo 全部算完了")
    explain(doc, [
        ("while …; do …; done", "循环：只要条件成立就一直重复"),
        ("grep -qE 'PEND|RUN'", "检查还有没有“排队”或“在算”的作业（-q 只判断真假，不打印）"),
        ("sleep 10", "每次等 10 秒再检查一次，不占用集群"),
    ])
    warn(doc, "PEND 卡很久是正常现象（节点被别人占着，P=32 尤其明显），不要 bkill 删作业，"
              "删了就要重新排队。可以用 bjobs -p 作业号 看它为什么在排队。")

    mpara(doc, "全部 DONE 之后，打开一个日志看格式（这里以 8 个进程的 400×600 为例）：",
          size=10, space_after=3)
    code(doc, """Sender: LSF System <lsfadmin@polus-c4-ib.bmc.hpc.cs.msu.ru>
Subject: Job 1623822: <# this file was automaticly created by mpisubmit.pl ...> Done
...
Job was executed on host(s) <8*polus-c4-ib.bmc.hpc.cs.msu.ru>, in queue <short>
...
The output (if any) follows:

variant=16 mode=mpi M=400 N=600 procs=8 px=2 py=4 h1=... eps=5.000000e-05
threads=1
build_time=0.126855 solve_time=1.777178 iterations=3109 ... delta=9.933256e-09 restarts=0
vtk=/dev/null""")
    mpara(doc, "文件里那些字的意思：", size=10, space_after=3)
    grid(doc, ["看到的字", "什么意思"], [
        ("automaticly created by mpisubmit.pl",
         "这是“用 mpisubmit.pl 交的作业”的证明，成绩单靠这行认账，不能删"),
        ("Job was executed on host(s) <8*polus-c4-ib…>",
         "8 个进程跑在 c4 节点上（从节点名能看出进了哪个节点，讲异构时用得上）"),
        ("variant=16", "题号对：Вариант 16"),
        ("mode=mpi", "跑的是 MPI 版（串行版这里是 mode=seq）"),
        ("procs=8 px=2 py=4", "8 个进程，网格切成 2×4 块；px×py 一定等于 procs"),
        ("threads=1", "每个进程只有 1 个线程 —— 纯 MPI 的标志"),
        ("solve_time=1.777178", "求解花了多少秒，表里的时间就是它"),
        ("iterations=3109", "迭代了多少次（不同 P 略有出入，峰峰差 ≤ 3% 属正常）"),
        ("delta=9.933256e-09", "最后的误差，小于 10⁻⁸ 表示算对了"),
        ("vtk=/dev/null", "结果图没保存（我们只关心时间）"),
    ], widths=[6.2, 10.2], size=9, mono_cols=(0,))
    say(doc, "一句话讲给老师：", "“solve_time=1.78 秒、delta 小于 10⁻⁸：这既是速度，也是正确性。"
                                 "表里的时间全部来自这种文件。”")

    # ---------------- 第 10 步 ----------------
    step(doc, 10, "汇总所有时间，讲加速比",
         "一条 grep 就能把 400×600 的 5 个日志的时间一次全打出来，不用来回敲 cat。")
    code(doc, "grep solve_time logs/demo_seq400.out logs/demo400_p*.out")
    explain(doc, [
        ("grep solve_time", "只挑出含 solve_time 的那一行（每个日志正好一行）"),
        ("logs/demo_seq400.out", "串行基准的日志"),
        ("logs/demo400_p*.out", "通配符 * = “随便什么”，一次匹配 P=1/2/4/8/16 五个日志"),
        ("输出", "每行前面是文件名，后面是 build_time … solve_time … delta，抄数字就行"),
    ])
    warn(doc, "如果某个日志还不存在（作业还在排队），这一行会打印 No such file or directory，"
              "跳过它就行，其余照常显示。")

    mpara(doc, "把数字抄到下面这张表（400×600）：", size=10, space_after=3)
    grid(doc, ["作业", "日志", "solve_time（秒）", "加速比 Sp", "一句话"], [
        ("串行", "demo_seq400.out", "≈ 11.90", "—（独立参照）", "1 个进程、不分块"),
        ("MPI P=1", "demo400_p1.out", "≈ 20.99", "1.00", "基准行：MPI 自己的起点"),
        ("MPI P=2", "demo400_p2.out", "≈ 12.41", "1.69", "切成 1×2，通信开始划算"),
        ("MPI P=4", "demo400_p4.out", "≈ 7.22", "2.91", "切成 2×2"),
        ("MPI P=8", "demo400_p8.out", "≈ 1.78", "11.81", "8 个进程全落在快节点 c4 上"),
        ("MPI P=16", "demo400_p16.out", "≈ 1.60", "13.15", "每核只剩 1.5 万内点，提升变慢"),
    ], widths=[2.3, 4.4, 3.1, 2.6, 4.0], size=8.8, mono_cols=(1,), center_cols=(2, 3))

    mpara(doc, "再抄第二张表（800×1200），一条 grep 换掉文件名就行：", size=10, space_after=3)
    code(doc, "grep solve_time logs/demo_seq800.out logs/demo800_p*.out")
    grid(doc, ["作业", "日志", "solve_time（秒）", "加速比 Sp", "一句话"], [
        ("串行", "demo_seq800.out", "≈ 71.60", "—（独立参照）", "单核 72 秒"),
        ("MPI P=1", "demo800_p1.out", "≈ 124.15", "1.00", "基准行"),
        ("MPI P=4", "demo800_p4.out", "≈ 19.03", "6.52", "切成 2×2"),
        ("MPI P=8", "demo800_p8.out", "≈ 9.43", "13.17", "切成 2×4"),
        ("MPI P=16", "demo800_p16.out", "≈ 11.65", "10.66", "16 个进程落在慢节点 c3 上，比 P=8 还慢"),
        ("MPI P=32", "demo800_p32.out", "≈ 5.66", "21.94", "切成 4×8，全场最高加速比"),
    ], widths=[2.3, 4.4, 3.1, 2.6, 4.0], size=8.8, mono_cols=(1,), center_cols=(2, 3))

    say(doc, "老师可能问“8 个进程怎么会有 11.8 倍？这不科学”：",
        "因为每次作业被分到的节点不一样。P=1 那次跑在慢节点 c2（每核 27.6 纳秒/点/迭代），"
        "P=8 那次 8 个进程全在快节点 c4（17.1 纳秒）。把机器差异除掉之后，"
        "400×600 的 8 进程加速比是 8.17、效率 102%，16 进程是 16.25、效率 102%；"
        "800×1200 的 4/8/16/32 进程效率是 100%、101%、100%、101% —— "
        "说明算法本身是线性扩展的，表里的数字混着机器快慢。")
    say(doc, "一句话总结全场：", "“同一份代码、同一个网格，只改进程数：400×600 从 20.99 秒降到 1.60 秒"
                                 "（13.2 倍），800×1200 从 124 秒降到 5.66 秒（21.9 倍）；"
                                 "每一步 delta 都小于 10⁻⁸。”")


def step_11(doc):
    step(doc, 11, "回本地收尾（传日志、检查、出表出图出报告）",
         "切回本地窗口。把集群上的日志拿回来，自动检查一遍，再出表、出图、出 PDF。")
    mpara(doc, "先回到本地项目文件夹：", size=10, space_after=3)
    code(doc, f'cd "{LOCAL_DIR}"')
    mpara(doc, "然后三条，一条一条来：", size=10, space_after=3)
    code(doc, "powershell -NoProfile -ExecutionPolicy Bypass "
              "-File scripts\\fetch_polus_logs_stage2.ps1\n"
              "python scripts\\check_logs_stage2.py\n"
              "python scripts\\build_report_stage2.py")
    explain(doc, [
        ("fetch_polus_logs_stage2.ps1",
         "用同一个密钥连上集群，把 logs/stage2_*.out 和 .err 打包下载回本地；"
         "本地旧日志自动挪到 logs/prev_stage2_<时间戳>/，不会被覆盖"),
        ("check_logs_stage2.py",
         "自动检查 16 个日志：是不是 mpisubmit.pl 交的、variant 是不是 16、网格对不对、"
         "mode 对不对、procs 和 px×py 对不对、threads 是不是 1、delta 是否 < 10⁻⁸、.err 是不是空的"),
        ("build_report_stage2.py",
         "重新生成表 1/2/3/4 和节点分析、加速曲线，最后编出 otchet/etap2_mpi_ru.pdf"),
    ])
    expect(doc, "fetch 打印 downloaded: 32 files（16 个作业 × .out/.err）；check 每个作业一行 ok，"
                "最后打印 OK 16/16；build_report 最后打印 Wrote …otchet\\etap2_mpi_ru.pdf。"
                "只要不出现 FAIL 就没问题。")
    warn(doc, "本地没装 MiKTeX 时，build_report_stage2.py 会报 pdflatex not found —— "
              "那就只跑前两条，再单独出表和图：python scripts\\generate_report_tables.py 和 "
              "python scripts\\plot_speedup_stage2.py；PDF 直接用项目里现成的 otchet/etap2_mpi_ru.pdf。")
    say(doc, "想一条命令全干完：",
        "powershell -NoProfile -ExecutionPolicy Bypass -File scripts\\upload_and_run_polus_stage2.ps1 "
        "-WaitMinutes 60 —— 自动上传 → 编译 → 自检 → 提交 16 个作业 → 轮询 bjobs → 下载日志 → "
        "检查 → 出表出 PDF。现场演示不建议用它（太快了，看不见过程），但可以作为“一键复现”的底牌。")


def faq(doc):
    h(doc, "老师一问一答（背这几句就够）")
    grid(doc, ["老师可能会问", "你就这样答"], [
        ("你怎么证明这些作业是在 Polus 上跑的？",
         "每个 .out 开头都有 automaticly created by mpisubmit.pl 和 Job was executed on host(s) "
         "<polus-c4-ib…> 这两处；logs/stage2_* 一共 32 个文件（16 个作业 × .out/.err），"
         "作业号 1623813–1623828 连号；python scripts\\check_logs_stage2.py 一键复核，输出 OK 16/16"),
        ("加速比为什么以 MPI 的 P=1 为基准，不以串行为基准？",
         "因为要比的是“同一份程序、不同进程数”。MPI 版即使 1 个进程也有 halo 和 Allreduce 开销，"
         "所以 P=1 比串行慢（20.99 vs 11.90 秒）；拿串行当分母会把这份开销算成“加速”，不诚实。"
         "串行版单独列出来作独立参照"),
        ("为什么 1 个进程的 MPI 比串行还慢？",
         "每次迭代都要打包/拆包边界、做 3 次 Allreduce（点积、残差），这些在串行版里根本没有；"
         "分块还让内层循环多了边界判断。所以 P=1 比串行慢 76%"),
        ("最高加速比是多少？",
         "400×600：20.99 → 1.60 秒，13.2 倍（P=16）；800×1200：124.15 → 5.66 秒，21.9 倍（P=32）。"
         "把机器快慢归一化（q）以后，4/8/16/32 进程的效率都在 100% 左右，说明是线性扩展"),
        ("为什么 800×1200 的 P=16 比 P=8 还慢？",
         "那次 16 个进程被分到 16 个 c3 节点，c3 单核只有 c4 的 0.52 倍速度（q = 32.6 vs 17.0 纳秒）。"
         "扣掉机器差异后 16 进程的加速比是 16.04、效率 100% —— 是机器慢，不是程序慢"),
        ("和任务一（OpenMP）比，哪个快？",
         "8 核：MPI 1.78 秒 vs OpenMP 2.65 秒（MPI 快 1.49 倍）；800×1200 8 核：9.43 vs 14.44 秒"
         "（快 1.53 倍）。但 4 核时 OpenMP 反而快：4.83 vs 7.22 秒，因为核少时消息开销占比大。"
         "按每点每迭代折算，OpenMP 约 16 纳秒，纯 MPI 约 28 纳秒"),
        ("纯 MPI 和 OpenMP 有什么本质区别？",
         "OpenMP：1 个进程、多线程、共享同一块内存，靠线程分工；纯 MPI：P 个进程、各自一块私有内存，"
         "靠消息交换边界。前者省通信但只能待在一个节点里；后者能跨节点，理论上能一直加到几百个核"),
        ("结果算得对吗？",
         "对。每个作业都打印 delta，全部小于 10⁻⁸（800×1200 的 P=4 是 9.995e-09，表格里四舍五入显示成 "
         "1.00e-08，仍然达标）；自检脚本还把 80×80 的串行解和 MPI P=4 的解逐点比较，max|u_seq − u_mpi| < 10⁻⁵"),
    ], widths=[4.8, 11.6], size=9, mono_cols=())


def troubleshooting(doc):
    h(doc, "出错怎么办（对着表查）")
    grid(doc, ["屏幕上出现", "原因", "怎么办"], [
        ("mpisubmit.pl: command not found", "登录时 MPI 环境没加载",
         "先敲 module load SpectrumMPI，再重跑那条命令"),
        ("Unrecognized option / 参数报错", "漏了 -- 分隔线",
         "在“程序名”和“程序参数”之间补一个 --"),
        ("usage / wrong number of arguments", "参数个数不对",
         "poisson_mpi 和 poisson_seq 都要 4 个参数：M N eps vtk，没有线程数也没有进程数"),
        ("一直 PEND 不动（尤其 -p 16 / -p 32）", "计算节点被别人占满，在排队",
         "等着；bjobs -p 作业号 可以看排队原因。不要 bkill"),
        ("Permission denied (publickey)", "密钥文件路径或名字不对",
         r"检查 $env:USERPROFILE\.ssh\ 下有没有 id_ed25519_skmodel"),
        ("cat: … No such file or directory", "作业还没产生输出（在排队或在算）",
         "先 bjobs -a | grep demo 看是不是 PEND/RUN"),
        (".out 里只有 Job 头、没有数字", "作业超时被杀（-w 给太短）",
         "把 -w 00:30 调大，重新提交"),
        (".err 不是空的", "程序参数错，或 mpiexec 起不来",
         "看 .err 前 8 行；确认程序名是 ./bin/poisson_mpi，并且 scripts/build_polus.sh 编过"),
        ("smoke test FAILED", "登录节点上 mpiexec 不在 PATH",
         "先 module load SpectrumMPI，再 bash scripts/smoke_test_linux.sh"),
    ], widths=[5.6, 4.6, 6.2], size=8.8, mono_cols=())


def checklist(doc):
    h(doc, "上台前 60 秒检查（逐条打勾）")
    grid(doc, ["□", "检查什么", "怎么查"], [
        ("□", "能连上集群", "ssh … 之后提示符变成 …@polus-ib"),
        ("□", "两个程序都在", "ls bin/poisson_seq bin/poisson_mpi"),
        ("□", "提交命令没写错", "三条提交命令先在记事本里存好，现场只复制"),
        ("□", "备用素材在手边", "cat logs/stage2_mpi400_p8.out、cat logs/stage2_mpi800_p32.out"),
        ("□", "报告和曲线已打开", "otchet/etap2_mpi_ru.pdf、otchet/speedup_stage2.pdf"),
        ("□", "本地检查通过", "python scripts\\check_logs_stage2.py 最后一行是 OK 16/16"),
    ], widths=[0.9, 4.5, 11.0], size=9, mono_cols=(), center_cols=(0,))


def cheat_sheet(doc):
    h(doc, "最后一页：只背这 4 条（忘了就翻这里）")
    mpara(doc, "① 编译（一次就好）", size=10.5, space_after=3)
    code(doc, "bash scripts/build_polus.sh")
    mpara(doc, "② 提交串行基准", size=10.5, space_after=3)
    code(doc, "mpisubmit.pl -p 1 -t 1 -w 00:30 \\\n"
              "  --stdout logs/demo_seq400.out --stderr logs/demo_seq400.err \\\n"
              "  ./bin/poisson_seq -- 400 600 1e-8 /dev/null")
    mpara(doc, "③ 提交 MPI 的 8 个进程", size=10.5, space_after=3)
    code(doc, "mpisubmit.pl -p 8 -t 1 -w 00:30 \\\n"
              "  --stdout logs/demo400_p8.out --stderr logs/demo400_p8.err \\\n"
              "  ./bin/poisson_mpi -- 400 600 1e-8 /dev/null")
    mpara(doc, "④ 看结果", size=10.5, space_after=3)
    code(doc, "bjobs -a | grep demo\ncat logs/demo400_p8.out")
    say(doc, "三句必须记住的话：",
        "1）-- 不能漏；2）进程数只写在 -p 后面，程序参数里既没有线程数也没有 P；"
        "3）PEND 是排队，不要 bkill。")
    mpara(doc, "本文档由 python scripts\\build_demo_docx_simple.py 自动生成；"
               "要改文字就改这个脚本，然后重新运行一次。", size=9, color=GREY)


def main(argv=None):
    ap = argparse.ArgumentParser(description="生成《Polus 演示说明书（简单版 · 任务二）》")
    ap.add_argument("--out", default=str(ROOT / DEFAULT_OUT), help="输出 docx 路径")
    args = ap.parse_args(argv)

    doc = Document()
    setup(doc)
    cover(doc)
    before_start(doc)
    overview(doc)
    steps_1_4(doc)
    steps_5_8(doc)
    steps_9_10(doc)
    step_11(doc)
    faq(doc)
    troubleshooting(doc)
    checklist(doc)
    cheat_sheet(doc)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out)
    print(f"Wrote {out} ({out.stat().st_size / 1024:.1f} KiB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
