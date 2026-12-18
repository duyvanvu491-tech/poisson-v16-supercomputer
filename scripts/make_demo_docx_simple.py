#!/usr/bin/env python3
"""scripts/make_demo_docx_simple.py -- 生成《Polus 演示说明书（简单版）》Word 文档。

用法::

    python scripts/make_demo_docx_simple.py            # -> <项目根>/Polus演示说明书-简单版.docx
    python scripts/make_demo_docx_simple.py out.docx   # 自定义输出路径

和 make_demo_docx.py 的区别：那份是"完整流程"（12 节 + 附录），这份只有
11 个动作，每条命令都拆成小段逐段解释，中文尽量口语化，适合现场照着念。
命令取自项目里真实脚本（scripts/build_polus.sh、scripts/run_stage1_polus_full.sh、
scripts/omp_rank0.sh、scripts/check_logs.py 等），可直接复制执行。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from docx import Document
from docx.shared import Pt

from make_demo_docx import (ACCENT, GREY, NOTE_BG, ROOT, WARN_BG, callout, code, h,
                            para, page_setup, style_run, table)

TITLE = "Polus 演示说明书（简单版）"
DEFAULT_OUT = "Polus演示说明书-简单版.docx"

# 登录信息（与 scripts/fetch_polus_logs.ps1 的默认参数完全一致）
USER_AT_HOST = "edu-cmc-skmodel26-601-04@polus.hpc.cs.msu.ru"
KEY = r"$env:USERPROFILE\.ssh\id_ed25519_skmodel"


def step(doc, number: int, name: str, goal: str) -> None:
    """每个动作统一的小标题：第 N 步 xxx，下面一行"要做的事"。"""
    h(doc, f"第 {number} 步　{name}", 1)
    para(doc, goal, size=10.5, color=GREY, after=6)


def explain(doc, rows) -> None:
    """逐段解释一条命令：表格两列（命令片段 / 这句在干什么）。"""
    para(doc, "这条命令拆开看：", size=10, after=3)
    table(doc, ["命令片段", "这句在干什么"], rows, widths=[7.6, 9.4], size=9,
          mono_cols=(0,))


def expect(doc, text: str) -> None:
    callout(doc, "你会看到：", text, fill=NOTE_BG)


def warn(doc, text: str) -> None:
    callout(doc, "没成功怎么办：", text, fill=WARN_BG)


def build(doc) -> None:
    # ---------------- 封面 ----------------
    title_para = doc.add_paragraph()
    title_para.paragraph_format.space_before = Pt(60)
    title_para.paragraph_format.space_after = Pt(4)
    style_run(title_para.add_run(TITLE), size=26, bold=True, color=ACCENT)
    sub = doc.add_paragraph()
    sub.paragraph_format.space_after = Pt(18)
    style_run(sub.add_run("照着抄就行：11 个动作，每条命令都解释一遍"), size=12,
              color=GREY)

    table(doc, ["项目", "内容"], [
        ("用途", "在老师面前演示“我把泊松方程程序放到 IBM Polus 超算上跑”"),
        ("要做的事", "连服务器 → 编译 → 提交作业 → 看结果 → 回本地收尾"),
        ("预计时间", "8–10 分钟（其中至少 1 分钟在等作业）"),
        ("命令怎么用", "整行复制 → 粘贴到黑色窗口 → 按回车"),
        ("注意", "本文所有命令都可以直接复制，不需要改任何字"),
    ], widths=[3.6, 13.4], size=9.5)

    para(doc, "这份说明书和另一份《Polus演示流程.docx》内容一致，只是把所有解释换成了"
              "最简单的话：每种命令都拆成小段，一段一句。现场忘了就翻到对应那一步，"
              "只念绿色框里的话。", size=10)

    # ---------------- 用之前先看这一页 ----------------
    h(doc, "用之前先看这一页", 1)
    para(doc, "1. 命令不是让你背的，是让你复制的。", size=10.5)
    para(doc, "本文里所有灰底、等宽字体的方块，都是一整条命令。用鼠标选中整块 → Ctrl+C → "
              "切到黑色窗口 → Ctrl+V → 回车。不要只复制一半，不要把换行弄丢。", size=10)
    para(doc, "2. 有两种窗口，不要搞混。", size=10.5)
    table(doc, ["窗口", "长什么样", "在这里做什么"], [
        ("本地窗口", "蓝色底，提示符像 `PS E:\\研究生二年级\\poisson_v16_etap1_OpenMP>`",
         "连服务器、传文件、检查结果"),
        ("集群窗口", "黑色底，提示符像 `[edu-cmc-skmodel26-601-04@polus-ib ~]$`",
         "编译、提交作业、看作业状态"),
    ], widths=[2.6, 8.6, 5.8], size=9)
    para(doc, "3. 作业提交后会排队，这是正常现象。", size=10.5)
    para(doc, "`PEND` = 在排队，`RUN` = 正在算，`DONE` = 算完了。看到 `PEND` 不要慌，"
              "更不要删作业（`bkill`），等一两分钟就好。", size=10)
    para(doc, "4. 所有作业都必须用 `mpisubmit.pl` 提交。", size=10.5)
    para(doc, "这是课程的规定：只有 `mpisubmit.pl` 交的作业才算成绩，`bsub` 交的不算。"
              "所以下面每一条提交命令都以 `mpisubmit.pl` 开头。", size=10)

    # ---------------- 总览 ----------------
    h(doc, "今天一共要做 11 件事", 1)
    table(doc, ["#", "做什么", "在哪做", "大约几秒"], [
        ("1", "连上服务器", "本地窗口", "5"),
        ("2", "走进项目文件夹", "集群窗口", "2"),
        ("3", "编译（把源码变成程序）", "集群窗口", "10"),
        ("4", "提交“1 核 1 线程”的作业（基准）", "集群窗口", "2"),
        ("5", "等它算完", "集群窗口", "15–30"),
        ("6", "打开结果文件，看时间", "集群窗口", "2"),
        ("7", "提交“1 核 8 线程”的作业", "集群窗口", "2"),
        ("8", "提交“8 核 8 线程”的对照作业", "集群窗口", "2"),
        ("9", "提交“16 线程”的作业（可能排队）", "集群窗口", "2"),
        ("10", "一起看四个结果，讲加速比", "集群窗口", "10"),
        ("11", "回本地：把日志拿回来、检查、生成报告", "本地窗口", "10"),
    ], widths=[1.2, 9.4, 3.0, 3.4], size=9)

    callout(doc, "顺序建议：", "先全部提交（第 4、7、8、9 步），再统一等（第 5 步），"
            "最后统一看（第 6、10 步）。这样等待时间只有一次，不用来回切换。")

    # ---------------- 第 1 步 ----------------
    step(doc, 1, "连上服务器", "在**本地窗口**里敲这一行，作用是“打开一台远程电脑的终端”。")
    code(doc, f'ssh -i "{KEY}" {USER_AT_HOST}')
    explain(doc, [
        ("ssh", "远程登录工具的名字，意思是“安全地连到另一台电脑”"),
        ('-i "…\\.ssh\\id_ed25519_skmodel"', "用哪个钥匙文件证明“我是我”"),
        (USER_AT_HOST, "用户名 @ 服务器地址，照抄即可"),
    ])
    expect(doc, "提示符变成 `[edu-cmc-skmodel26-601-04@polus-ib ~]$`，说明已经站在集群上了。"
                "下面所有命令都敲在这个黑窗口里，直到第 11 步才回本地。")
    warn(doc, "`Permission denied` = 钥匙文件名写错了；`Connection timed out` = 没连 VPN（或不在校园网）。")
    para(doc, "可以顺手敲一条 `bhosts` 让老师看看机器：`ok` 的那几行就是现在能用的计算节点。", size=10)

    # ---------------- 第 2 步 ----------------
    step(doc, 2, "走进项目文件夹", "集群上的家目录里已经有一份项目，先切换到那个文件夹。")
    code(doc, "cd ~/poisson_v16\nls")
    explain(doc, [
        ("cd ~/poisson_v16", "进入项目文件夹（`~` 表示“我的家目录”）"),
        ("ls", "列出这个文件夹里有什么，确认看到 `bin`、`logs`、`scripts`、`src`"),
    ])
    expect(doc, "屏幕上出现 `Makefile  README.md  bin  include  logs  otchet  scripts  src` 之类的内容。")
    warn(doc, "如果提示 `No such file or directory`，先 `ls ~` 看看项目文件夹叫什么，"
              "名字不是 `poisson_v16` 就换成实际那个。")

    # ---------------- 第 3 步 ----------------
    step(doc, 3, "编译（把源码变成程序）", "把 C 源码编成两个程序：串行版 `poisson_seq` 和多线程版 `poisson_omp`。")
    code(doc, "bash scripts/build_polus.sh")
    explain(doc, [
        ("bash", "运行一个脚本（脚本里写着一串编译命令，不用你一条条敲）"),
        ("scripts/build_polus.sh", "编译脚本：加载 MPI 环境、用 `mpicc` 编译、检查两个程序都生成成功"),
    ])
    expect(doc, "最后出现类似 `ok  bin/poisson_seq`、`ok  bin/poisson_omp` 的字样，"
                "说明两个程序都做好了。屏幕上出现 `error` 才算失败。")
    warn(doc, "报 `mpicc: command not found`，说明登录时环境没加载好：先敲 "
              "`module load SpectrumMPI`，再重新跑这一条。")
    callout(doc, "一句话讲给老师：", "“编译只要一条命令，一次编好，后面所有作业都复用它。”")

    # ---------------- 第 4 步 ----------------
    step(doc, 4, "提交第一个作业（1 核 1 线程 = 基准）",
         "这是全场唯一的“活”操作。整条复制，回车，就完成了一次作业提交。")
    code(doc,
         "mpisubmit.pl -p 1 -t 1 -w 00:15 "
         "--stdout logs/demo_seq.out --stderr logs/demo_seq.err "
         "./bin/poisson_seq -- 400 600 1e-8 /dev/null")
    explain(doc, [
        ("mpisubmit.pl", "提交作业的程序。作业不是马上跑，而是先交给排队系统 LSF"),
        ("-p 1", "申请 1 个核（CPU）。`-p` = 要几个核"),
        ("-t 1", "开 1 个线程。`-t` = 一个程序内部用几个线程"),
        ("-w 00:15", "最多让它跑 15 分钟，超时系统会杀掉，防止占着机器"),
        ("--stdout logs/demo_seq.out", "程序的正常输出写进这个文件（成绩单）"),
        ("--stderr logs/demo_seq.err", "程序的报错信息写进这个文件（应该是空的）"),
        ("./bin/poisson_seq", "要运行的程序：串行版（一个核慢慢算）"),
        ("--", "**分隔线**：前面的给排队系统看，后面的给程序看。**最容易漏，漏了就报错**"),
        ("400 600", "网格大小：横向 400 格、纵向 600 格"),
        ("1e-8", "精度要求：误差小于 10⁻⁸ 就停下"),
        ("/dev/null", "VTK 结果图丢进“垃圾桶”，不保存（省空间、更快）"),
    ])
    expect(doc, "屏幕上打印一行：`Job <1623456> is submitted to queue <short>.`"
                "前面的数字是作业号，后面是队列名（`short`）。"
                "这句话的意思是“收到，已排队，作业号是 1623456”。")
    warn(doc, "如果出现 `Unrecognized option` 或参数相关的报错，99% 是漏了 `--`；"
              "如果出现 `Command not found`，先敲 `module load SpectrumMPI`。")
    callout(doc, "一句话讲给老师：", "“这一条就是提交：申请 1 个核、1 个线程，算 400×600，"
            "结果写到 logs/demo_seq.out。”")

    # ---------------- 第 5 步 ----------------
    step(doc, 5, "等它算完", "用一条命令看作业状态。三种状态：排队 → 在算 → 算完。")
    code(doc, "bjobs -a | grep demo")
    explain(doc, [
        ("bjobs -a", "列出所有作业（`-a` 表示连已经结束的也列出来）"),
        ("|", "管道：把左边命令的输出交给右边命令继续筛"),
        ("grep demo", "只显示名字里带 `demo` 的那些作业，也就是我们刚提交的"),
    ])
    expect(doc, "状态会依次变化：先 `PEND`（排队中），再 `RUN`（正在算），最后 `DONE`（算完了）。"
                "400×600 的串行作业大约 15 秒到 1 分钟就会变成 `DONE`。")
    para(doc, "不想反复手敲，就用这一条让它自动等到全部结束：", size=10)
    code(doc, "while bjobs -a | grep demo | grep -qE 'PEND|RUN'; do sleep 5; done; echo 全部算完了")
    explain(doc, [
        ("while …; do …; done", "循环：只要条件成立就一直重复"),
        ("grep -qE 'PEND|RUN'", "检查还有没有“排队”或“在算”的作业（`-q` 只判断真假，不打印）"),
        ("sleep 5", "每次等 5 秒再检查一次，不占用集群"),
    ])
    warn(doc, "`PEND` 卡很久是正常现象（节点被别人占着），**不要** `bkill` 删作业，"
              "删了就要重新排队。可以用 `bjobs -p 作业号` 看它为什么在排队。")

    # ---------------- 第 6 步 ----------------
    step(doc, 6, "看结果", "作业算完以后，结果就在那个 `.out` 文件里。直接打开看。")
    code(doc, "cat logs/demo_seq.out")
    explain(doc, [
        ("cat", "把文件内容直接打印到屏幕上（只读，不会改动文件）"),
        ("logs/demo_seq.out", "第 4 步里 `--stdout` 指定的那个文件"),
    ])
    para(doc, "文件里大概长这样（中间省略）：", size=10, after=3)
    code(doc, """Job <1623456> is submitted to queue <short>.
<<Waiting for dispatch ...>>
automaticly created by mpisubmit.pl
...
variant=16 mode=seq M=400 N=600 h1=... h2=... eps=...
build_time=0.0xxxxx solve_time=14.0xxxxx iterations=xxx residual=... delta=...e-09 restarts=0
vtk=/dev/null""")
    table(doc, ["看到的字", "什么意思"], [
        ("`Job <1623456>`、`automaticly created by mpisubmit.pl`",
         "这是“用 mpisubmit.pl 交的作业”的证明，成绩单靠这两行认账，不能删"),
        ("`mode=seq`、`M=400 N=600`", "跑的是串行版、400×600 的网格"),
        ("`solve_time=14.0…`", "**求解花了多少秒**，报告里的时间就是它"),
        ("`delta=…e-09`", "最后的误差，小于 10⁻⁸ 表示算对了"),
        ("`vtk=/dev/null`", "结果图没保存（我们只关心时间）"),
    ], widths=[8.6, 8.4], size=9)
    callout(doc, "一句话讲给老师：", "“`solve_time=14.0` 秒，`delta` 小于 10⁻⁸："
            "这既是速度，也是正确性。表 2 里的时间全部来自这种文件。”")

    # ---------------- 第 7 步 ----------------
    step(doc, 7, "提交第二个作业（1 核 8 线程）",
         "同一个网格，换成多线程版程序，把线程数从 1 改成 8，看快多少。")
    code(doc,
         "mpisubmit.pl -p 1 -t 8 -w 00:15 "
         "--stdout logs/demo_t8.out --stderr logs/demo_t8.err "
         "./bin/poisson_omp -- 400 600 1e-8 8 /dev/null")
    para(doc, "和第 4 步相比，只有三处不一样：", size=10, after=3)
    table(doc, ["位置", "第 4 步（串行）", "第 7 步（8 线程）", "为什么改"], [
        ("程序", "`./bin/poisson_seq`", "`./bin/poisson_omp`", "换成支持多线程的那一版"),
        ("线程参数", "`-t 1`", "`-t 8`", "告诉排队系统“这个作业要用 8 个线程”"),
        ("`--` 后面", "`400 600 1e-8 /dev/null`", "`400 600 1e-8 8 /dev/null`",
         "多一个数字 8 = 程序内部也开 8 个线程，必须和 `-t` 一样"),
    ], widths=[2.2, 5.0, 5.2, 4.6], size=9)
    expect(doc, "日志里 `threads=8`，`solve_time` 从 14 秒左右掉到 **5.3 秒左右**，"
                "也就是快了大约 2.7 倍。`delta` 仍然小于 10⁻⁸（结果没变，只是更快）。")
    warn(doc, "`threads=` 显示的数和 `-t` 不一致，说明 `--` 后面那个数字写错了；"
              "两个数字一定相同（`-t 8` ↔ 参数里的 `8`）。")
    callout(doc, "老师可能问“为什么不是快 8 倍？”：", "因为 `-p 1` 只申请了 1 个核，"
            "8 个线程是在同一个核上轮流跑；再加上程序里有必须一个线程算的部分、"
            "还有内存带宽的限制，所以只能快 2.7 倍。要真用上多核，得申请多个核（第 9 步）。")

    # ---------------- 第 8 步 ----------------
    step(doc, 8, "提交对照作业（8 核 8 线程）",
         "故意多申请 8 个核，看看“多要核”是不是就更快。这是报告里的对照实验。")
    code(doc,
         "mpisubmit.pl -p 8 -t 8 -w 00:15 "
         "--stdout logs/demo_c8.out --stderr logs/demo_c8.err "
         "./scripts/omp_rank0.sh -- 400 600 1e-8 8 /dev/null")
    explain(doc, [
        ("-p 8", "这次申请 **8 个核**（而不是 1 个）"),
        ("./scripts/omp_rank0.sh", "包装脚本：8 个进程只让第 0 个真的去算，其他 7 个立刻退出"),
        ("-- 400 600 1e-8 8 /dev/null", "参数和第 7 步完全一样，只是被包装脚本转交给真正的程序"),
    ])
    expect(doc, "时间**几乎没变**，和只开 1 个核的时候差不多（甚至略慢，因为启动 8 个进程要花钱）。")
    warn(doc, "为什么不能直接 `-p 8 ./bin/poisson_omp`？那样 8 个进程会同时往同一个日志里写、"
              "还会互相抢核，日志就乱了，所以必须用 `omp_rank0.sh` 包一层。")
    callout(doc, "一句话讲给老师：", "“这组作业申请了 8 个核但速度没提高，说明**光多要核没用**，"
            "必须是程序真的并行起来。所以我又做了第 9 步的 16/32 线程实验。”")

    # ---------------- 第 9 步 ----------------
    step(doc, 9, "提交 16 线程作业（大概率排队）",
         "线程数超过 8 时，`mpisubmit.pl` 规定必须同时申请 4 个核，所以这条命令的位置会排队。")
    code(doc,
         "mpisubmit.pl -p 4 -t 16 -w 00:30 "
         "--stdout logs/demo_t16.out --stderr logs/demo_t16.err "
         "./scripts/omp_rank0.sh -- 400 600 1e-8 16 /dev/null")
    explain(doc, [
        ("-p 4", "申请 4 个核。`-t` 大于 8 时，`-p` 最少就是 4，写 1 会被系统直接拒绝"),
        ("-t 16", "开 16 个线程（每个核上 4 个线程，4 个核共 16 个）"),
        ("-w 00:30", "给它 30 分钟上限，大网格保险一点"),
        ("-- … 16 …", "程序内部也开 16 个线程，必须和 `-t 16` 一样"),
    ])
    expect(doc, "提交会成功（同样打印 `Job <号码> is submitted`），但它要 **4 个节点**，"
                "而集群常常只有 3 个空闲，于是一直停在 `PEND`。**这不算失败，是排队。**")
    warn(doc, "不要 `bkill` 它，也不要现场用 `bmod` 改节点数（容易讲乱）。"
              "直接用下面这条看**已经跑完的现成结果**：")
    code(doc, "cat logs/stage1_omp_400_t16.out")
    para(doc, "里面 `solve_time` 约 **1.55 秒**，比串行快约 **9.1 倍**——这就是“真的用上多个核”"
              "之后的效果。另外两个 16/32 线程结果也用一条命令看：", size=10)
    code(doc, "grep solve_time logs/stage1_omp_400_t16.out logs/stage1_omp_800_t16.out logs/stage1_omp_800_t32.out")
    callout(doc, "一句话讲给老师：", "“16 线程必须 4 个节点，现在节点不够所以排队。"
            "我已经用 `bmod` 把它改成 3 个节点跑完了，结果就在这里：1.55 秒，快 9.1 倍。”")

    # ---------------- 第 10 步 ----------------
    step(doc, 10, "四个结果一起看，讲加速比",
         "用一条循环命令把四个作业的时间一次全打出来，省得来回敲。")
    code(doc, 'for f in seq t8 c8 t16; do echo "===== $f ====="; grep solve_time logs/demo_$f.out; done')
    explain(doc, [
        ("for f in seq t8 c8 t16; do …; done", "对 4 个名字各做一遍中间的命令"),
        ("echo \"===== $f =====\"", "先打印一个分隔标题，方便区分"),
        ("grep solve_time logs/demo_$f.out", "从每个日志里只挑出含 `solve_time` 的那一行"),
        ("$f", "代表当前这一轮的名字，例如第一轮它就是 `seq`"),
    ])
    warn(doc, "如果 `demo_t16.out` 不存在（还在排队），这一轮会打印 "
              "`No such file or directory`，跳过它就行，其余三个照常显示。")
    para(doc, "把数字抄到这张表里，然后照着第三列讲：", size=10, after=3)
    table(doc, ["作业", "solve_time（秒）", "比串行快几倍", "一句话"], [
        ("串行 seq", "≈ 14.1", "1 倍", "基准：一个核一个线程"),
        ("1 核 8 线程", "≈ 5.3", "≈ 2.7 倍", "同一个核上开 8 个线程，只能快这么多"),
        ("8 核 8 线程", "≈ 14", "≈ 1 倍", "多申请了核，但程序没用上，白要"),
        ("16 线程（4 核）", "≈ 1.55", "≈ 9.1 倍", "真的并行起来了，这才是加速的来源"),
    ], widths=[3.2, 3.6, 3.4, 6.8], size=9)
    callout(doc, "一句话总结全场：", "“同一份代码、同一个网格，只改线程数和核数，"
            "从 14.1 秒降到 1.55 秒；而且每个结果都和串行解一致（`delta` < 10⁻⁸）。”")

    # ---------------- 第 11 步 ----------------
    step(doc, 11, "回本地收尾（传日志、检查、生成报告）",
         "切回**本地窗口**。把集群上的日志拿回来，自动检查一遍，再生成报告。")
    para(doc, "先回到本地项目文件夹：", size=10, after=3)
    code(doc, 'cd "e:\\研究生二年级\\poisson_v16_etap1_OpenMP"')
    para(doc, "然后三条，一条一条来：", size=10, after=3)
    code(doc, """powershell -File scripts\\fetch_polus_logs.ps1
python scripts\\check_logs.py
python scripts\\build_report_latex.py""")
    explain(doc, [
        ("fetch_polus_logs.ps1", "用同样的密钥连上集群，把 `logs/` 里的 `.out`/`.err` 下载回本地"),
        ("check_logs.py", "自动检查 20 个日志：是不是 `mpisubmit.pl` 交的、"
                          "网格和线程数对不对、`delta` 是否 < 10⁻⁸、`.err` 是否为空"),
        ("build_report_latex.py", "从日志生成表 2/表 3 和加速曲线，更新俄文报告"),
    ])
    expect(doc, "`fetch_polus_logs.ps1` 会打印下载了哪些文件；`check_logs.py` 最后打印 "
                "`OK 17/17`（A 组 14 个 + B 组 3 个）和 C 组 `3/3`，只要不出现 `FAIL` 就没问题。")
    warn(doc, "想连补充实验（`bsub` 那个）一起下载，加参数："
              "`powershell -File scripts\\fetch_polus_logs.ps1 -Extra`，"
              "然后 `python scripts\\check_logs.py --extra`。这两份**不算成绩**，只是附加材料。")

    # ---------------- 老师一问一答 ----------------
    h(doc, "老师一问一答（背这几句就够）", 1)
    table(doc, ["老师可能会问", "你就这样答"], [
        ("你怎么证明这些作业是在 Polus 上跑的？",
         "每个 `.out` 开头都有 `Job <号码>` 和 `automaticly created by mpisubmit.pl` 两行；"
         "`logs/stage1_*` 一共 40 个文件（20 个作业 × .out/.err），`python scripts\\check_logs.py` 可以一键复核"),
        ("为什么有的用 `-p 1`、有的用 `-p 8`、有的用 `-p 4`？",
         "A 组是 Polus 官方推荐的纯 OpenMP 写法（1 核 + N 线程）；B 组是对照组（申请 N 个核、"
         "但只有第一个进程在算）；16/32 线程的 C 组规定必须 `-p 4`"),
        ("最高加速比是多少？",
         "400×600 的网格：串行 14.1 秒 → 16 线程 1.55 秒，约 **9.1 倍**；"
         "800×1200 是 81 秒 → 12.9 秒（16 线程，6.3 倍）、10.1 秒（32 线程，8.0 倍）"),
        ("多线程算出来的结果还对吗？",
         "对。每次运行都打印 `delta`，全部小于 10⁻⁸；1 线程的结果和串行版逐位相同。"),
        ("为什么不用 `bsub`？",
         "课程规定只有 `mpisubmit.pl` 交的作业才算成绩。`bsub` 那次只放在 `logs_extra/` 里作补充说明"),
    ], widths=[5.4, 11.6], size=9)

    # ---------------- 出错怎么办 ----------------
    h(doc, "出错怎么办（对着表查）", 1)
    table(doc, ["屏幕上出现", "原因", "怎么办"], [
        ("`mpisubmit.pl: command not found`", "登录时 MPI 环境没加载",
         "先敲 `module load SpectrumMPI`，再重跑那条命令"),
        ("`Unrecognized option` / 参数报错", "漏了 `--` 分隔线",
         "在“程序名”和“程序参数”之间补一个 `--`"),
        ("一直 `PEND` 不动", "计算节点被别人占满，在排队",
         "等着；`bjobs -p 作业号` 可以看排队原因。不要 `bkill`"),
        ("`-t` 大于 8 时提交被拒", "`-t > 8` 要求 `-p` 至少为 4",
         "把 `-p 1` 改成 `-p 4`（这也是报告里 C 组的写法）"),
        ("`Permission denied (publickey)`", "密钥文件路径或名字不对",
         "检查 `$env:USERPROFILE\\.ssh\\` 下有没有 `id_ed25519_skmodel`"),
        ("`cat: …No such file or directory`", "作业还没产生输出（在排队或在算）",
         "先 `bjobs -a | grep demo` 看是不是 `PEND`/`RUN`"),
        ("`.out` 里只有 Job 头、没有数字", "作业超时被杀（`-w` 给太短）",
         "把 `-w 00:15` 改成 `-w 00:30`，重新提交"),
        ("`.err` 里有 `error`", "程序参数个数不对",
         "多线程版要 5 个参数（`400 600 1e-8 8 /dev/null`），串行版 4 个"),
    ], widths=[6.0, 4.4, 6.6], size=8.8)

    # ---------------- 上台前 ----------------
    h(doc, "上台前 60 秒检查（逐条打勾）", 1)
    table(doc, ["□", "检查什么", "怎么查"], [
        ("□", "能连上集群", "`ssh …` 之后提示符变成 `…@polus-ib`"),
        ("□", "两个程序都在", "`ls bin/poisson_omp bin/poisson_seq`"),
        ("□", "提交的命令没写错", "四条命令先在记事本里存好，现场只复制"),
        ("□", "备用素材在手边", "`cat logs/stage1_omp_400_t16.out` 等三条现成日志命令"),
        ("□", "报告 PDF 已打开", "`otchet/etap1_openmp_ru.pdf`"),
        ("□", "本地检查通过", "`python scripts\\check_logs.py` 没有 `FAIL`"),
    ], widths=[0.8, 4.6, 11.6], size=9)

    # ---------------- 只背这 4 条 ----------------
    h(doc, "最后一页：只背这 4 条（忘了就翻这里）", 1)
    para(doc, "① 编译（一次就好）", size=10.5)
    code(doc, "bash scripts/build_polus.sh")
    para(doc, "② 提交串行（基准）", size=10.5)
    code(doc,
         "mpisubmit.pl -p 1 -t 1 -w 00:15 "
         "--stdout logs/demo_seq.out --stderr logs/demo_seq.err "
         "./bin/poisson_seq -- 400 600 1e-8 /dev/null")
    para(doc, "③ 提交 8 线程", size=10.5)
    code(doc,
         "mpisubmit.pl -p 1 -t 8 -w 00:15 "
         "--stdout logs/demo_t8.out --stderr logs/demo_t8.err "
         "./bin/poisson_omp -- 400 600 1e-8 8 /dev/null")
    para(doc, "④ 看结果", size=10.5)
    code(doc, """bjobs -a | grep demo
cat logs/demo_seq.out
cat logs/demo_t8.out""")
    callout(doc, "三句必须记住的话：",
            "1）`--` 不能漏；2）`--` 后面的线程数必须和 `-t` 一样；3）`PEND` 是排队，不要 `bkill`。")
    para(doc, "本文档由 `python scripts/make_demo_docx_simple.py` 自动生成；"
              "要改文字就改这个脚本，然后重新运行一次。", size=9, color=GREY)


def main() -> int:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / DEFAULT_OUT
    doc = Document()
    page_setup(doc, TITLE)
    build(doc)
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out)
    print(f"saved: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())



