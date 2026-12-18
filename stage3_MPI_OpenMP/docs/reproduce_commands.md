# 复现命令（阶段 3，Windows 11 / MSYS2 与 IBM Polus）

本文件是**照着敲就能得到报告正文数字**的命令清单，A.1 → A.6 依次执行即可
（集群部分的复现命令在 A.8，需要在 Polus 上执行）。报告正文是 `docs/report_zh.md` / `docs/report_zh.pdf`（中文）
和 `docs/report_ru.md` / `docs/report_ru.pdf`（俄文，与阶段 1、2 的 `otchet/etap*_ru.*` 同结构）。
所有命令都在项目根目录（含 `Makefile` 的那一层）的 PowerShell 窗口里执行。
先分清两类结果：

* **确定值**：迭代数、残差 `residual`、停机步长 `delta`、VTK 对比的
  `max_abs_diff` / `rel_l2_diff`——必须与正文完全一致，否则就是环境或代码不对；
* **抖动量**：`solve_time`、μs/步、加速比——同一条命令重跑相差 5–10 % 属正常，
  正文表格用的是 `bench64/256/512.csv` 里保存的那一轮。

### A.0 环境核对（对应 §5.1 的环境与口径）

```powershell
gcc --version
mpicc -show
where mpiexec
python --version
```

本机输出（`mpicc -show` 只是用来看 MPI 头文件与库的位置，实际编译用 `gcc -lmsmpi`）：

```
gcc (Rev4, Built by MSYS2 project) 16.2.0
cc.exe -ID:/DevTools/msys64/ucrt64/include -LD:/DevTools/msys64/ucrt64/lib -l:libmsmpi.dll.a
C:\Program Files\Microsoft MPI\Bin\mpiexec.exe
Python 3.14.7
```

| 项目 | 本机取值 |
| --- | --- |
| CPU / 内存 | Intel Core i7-12700H，14 核 20 逻辑处理器，32 GB |
| 系统 | Windows 11 专业版 10.0.26300 |
| C 编译器 | MSYS2 MinGW-w64 UCRT gcc 16.2.0（`-O3`，`-fopenmp`） |
| MPI | Microsoft MPI 10.1.12498.52；Windows 上直接用 gcc 链 `-lmsmpi`（见 A.1） |
| Python | 3.14.7（只用于 `compare_vtk.py` / `make_tables.py`） |

### A.1 编译（得到 bin\poisson_seq.exe、bin\poisson_hybrid.exe）

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build_win.cmd
```

输出是两条编译命令（两个程序都用 `gcc`，混合版多一个 `-lmsmpi`；集群上混合版
换成 `mpicc -fopenmp`，不加 `-lmsmpi`），都没有警告，`bin\` 下应出现两个 exe：

```
gcc -O3 … -Iinclude <srcs> -o bin/poisson_seq.exe -lm
gcc -O3 … -fopenmp -Iinclude <srcs> -lmsmpi -o bin/poisson_hybrid.exe -lm
```

（`…` 代表 `-Wall -Wextra -std=c11`；`<srcs>` 是该程序的源文件列表——顺序版是
`src/geometry.c src/grid.c src/operator.c src/cg.c src/io.c src/timing.c src/main_seq.c`，
混合版把最后一个换成 `src/decompose.c src/hybrid_solver.c src/main_hybrid.c`。
脚本本身只打印 `[1/2] poisson_seq`、`[2/2] poisson_hybrid`、`build OK`；
这两条 gcc 命令行与 `Makefile` 的 `seq` / `hybrid` 目标逐字对应，装了 MSYS2 的
`make` 时 `make hybrid` 等价。）

为什么不用 `mpicc`：MSYS2 提供的 `mpicc.exe` 是个包装程序，它按调用它的
shell（`cmd` / `sh`）推出 MPI 的头文件与库路径；在 `make` 派生的 shell 下它会把
`-o` 的输出文件又当成输入，报
`input file 'bin/poisson_hybrid.exe' is the same as output file`。
直接 `gcc … -lmsmpi` 用的是同一个编译器、同一个 MS-MPI 库，产物完全一样
（跑出来的 313 步、5.408764e-06 与顺序版一致），但没有这个问题。
`mpicc -show` 打印的 `-l:libmsmpi.dll.a` 就是这个 `-lmsmpi`。

### A.2 正确性（§4：相对 $L_2$ 差 $1.8\times10^{-10}$）

下面代码块里的长行是程序原样输出，排版时会自动折行，实际是一条；
**要手打的只有以 `bin\`、`mpiexec`、`python` 开头的那几行**。

第 1 步，顺序参考解，同时写出 VTK：

```powershell
bin\poisson_seq.exe 64 64 1e-8 results\seq_64.vtk
```

```
variant=16 mode=seq M=64 N=64 h1=4.419417e-02 h2=3.125000e-02 eps=4.419417e-02
build_time=0.002730 solve_time=0.006174 iterations=313 residual=5.408764e-06 delta=9.970214e-09
vtk=results\seq_64.vtk
```

第 2 步，2 进程 × 2 线程的混合解：

```powershell
mpiexec -n 2 bin\poisson_hybrid.exe 64 64 1e-8 2 results\hyb_64_p2t2.vtk
```

```
variant=16 mode=mpi+omp M=64 N=64 h1=4.419417e-02 h2=3.125000e-02 eps=4.419417e-02
procs=2 dims=1x2 threads=2
rank0_block i=[1,63] j=[1,32] local=63x32
build_time=0.001945 solve_time=0.032498 total_time=0.038541 iterations=313 residual=5.408888e-06 delta=9.970471e-09
vtk=results\hyb_64_p2t2.vtk
```

第 3 步，逐节点比较（第 4 节引用的就是这两行）：

```powershell
python scripts\compare_vtk.py results\seq_64.vtk results\hyb_64_p2t2.vtk
```

```
points=3669 max_abs_diff=1.000000e-09 at=(-1.14904852, -0.8125, 0.0) rel_l2_diff=1.842310e-10
OK: the two solutions agree (rel_l2_diff <= 1.0e-08)
```

把网格、容差、线程数换掉就能复现第 4 节「迭代数全为 313」那一句：
命令格式是 `M N tol threads vtk`，最后的 `/dev/null` 表示不写 VTK（只计时）。

| 配置 | 命令 | 迭代数 | residual |
| --- | --- | ---: | ---: |
| 顺序 | `bin\poisson_seq.exe 64 64 1e-8 /dev/null` | 313 | 5.408764e-06 |
| 1×1 | `mpiexec -n 1 bin\poisson_hybrid.exe 64 64 1e-8 1 /dev/null` | 313 | 5.408764e-06 |
| 2×1 | `mpiexec -n 2 bin\poisson_hybrid.exe 64 64 1e-8 1 /dev/null` | 313 | 5.408871e-06 |
| 1×2 | `mpiexec -n 1 bin\poisson_hybrid.exe 64 64 1e-8 2 /dev/null` | 313 | 5.408871e-06 |
| 2×2 | `mpiexec -n 2 bin\poisson_hybrid.exe 64 64 1e-8 2 /dev/null` | 313 | 5.408888e-06 |
| 4×1 | `mpiexec -n 4 bin\poisson_hybrid.exe 64 64 1e-8 1 /dev/null` | 313 | 5.408770e-06 |
| 4×2 | `mpiexec -n 4 bin\poisson_hybrid.exe 64 64 1e-8 2 /dev/null` | 313 | 5.408777e-06 |
| 1×4 | `mpiexec -n 1 bin\poisson_hybrid.exe 64 64 1e-8 4 /dev/null` | 313 | 5.409254e-06 |

### A.3 单次计时（表 2 的每一格）

命令格式（`vtk` 写 `/dev/null` 表示只计时，不写文件）：

```
bin\poisson_seq.exe                  M N [tol] [vtk]
mpiexec -n P bin\poisson_hybrid.exe  M N [tol] [threads] [vtk]
```

每次运行打印的 `solve_time` 与 `iterations` 就是表里的两列，
μs/步 $=10^{6}\times$（`solve_time` $/$ `iterations`）：

```powershell
bin\poisson_seq.exe 64 64 1e-8 /dev/null
bin\poisson_seq.exe 256 256 1e-8 /dev/null
mpiexec -n 1 bin\poisson_hybrid.exe 64 64 1e-8 1 /dev/null
mpiexec -n 4 bin\poisson_hybrid.exe 256 256 1e-8 1 /dev/null
```

本次实测（右列是 CSV 那一轮、也就是正文表格里的值）：

| 配置 | 迭代数 | 本次 solve_time, s | CSV 里, s |
| --- | ---: | ---: | ---: |
| 顺序 64² | 313 | 0.006118 | 0.007090 |
| 顺序 256² | 6294 | 2.225475 | 2.140006 |
| 1×1 64² | 313 | 0.002998 | 0.002992 |
| 4×1 256² | 5640 | 0.279045 | 0.253298 |



### A.4 批量计时（复现表 2）

`scripts/bench_local.ps1` 按 `-Combos "p,t;p,t;..."` 逐格跑，VTK 关闭。每个配置跑
`-Repeat` 次（默认 3），CSV 里写的是**中位数**，并附 `reps` 与 `spread = max/min`；
迭代数、`residual`、`delta` 取自给出中位时间的那一次。短窗口的 `64²` 用 21 次，
`256²` 用 5 次，`512²` 用 2 次（见 `docs/data_provenance.md`）。三条命令是：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\bench_local.ps1 -M 64 -N 64 `
  -Combos "1,1;2,1;4,1;1,2;1,4;2,2;4,2" -Out bench64.csv
powershell -ExecutionPolicy Bypass -File scripts\bench_local.ps1 -M 256 -N 256 `
  -Combos "1,1;2,1;4,1;1,2;1,4;1,8;2,2;4,2" -Out bench256.csv
powershell -ExecutionPolicy Bypass -File scripts\bench_local.ps1 -M 512 -N 512 `
  -Combos "1,1;2,1;4,1" -Out bench512.csv
```

`-Combos` 里的每个 `p,t` 就是表里的一行，顺序与表 4 相同。每个配置打印一行
（下面这条会折行，实际是一条输出）：

```
p=1 t=1 iters=313 solve=0.002992s wall=0.006031s us/iter=9.56 residual=5.408764e-06 delta=9.970214e-09
```

（`wall` 含 `mpiexec` 的启动开销，所以比 `solve` 大；表里用的是 `solve`。）
写出的 CSV 列为 `M,N,procs,threads,iterations,solve_s,wall_s,residual,delta,...`。

耗时参考：`64²` 七格不到 2 s；`256²` 八格约 30 s；`512²` 三格各跑两次、再加一次顺序基准约 9 min
（`1×1` 单次 106 s，`poisson_seq` 单次 204 s，这就是表 2 的数据来源）。

### A.5 微基准（§5.3 的微基准）

```powershell
gcc -O3 -Wall -Wextra -std=c11 -fopenmp scripts\omp_scaling_bench.c -o bin\omp_scaling_bench.exe -lm
bin\omp_scaling_bench.exe
```

（等价于 `Makefile` 的 `bench` 目标；装了 MSYS2 的 `make` 时 `make bench` 即可。）

```
pure-compute OpenMP benchmark: 115500000 additions in total, best of 3
 threads    adds/thread    time, s         Gadd/s   speed-up
       1      1.155e+08     0.1140           1.01       1.00
       2      5.775e+07     0.0570           2.03       2.00
       4      2.888e+07     0.0300           3.85       3.80
       8      1.444e+07     0.0190           6.08       6.00
```

第 1 列是线程数、第 3 列是时间、第 5 列是 $T(1)/T(t)$；只跑某一个线程数用
`bin\omp_scaling_bench.exe 4 115500000 3`（线程数、总加法数、重复次数）。
重跑时数值有 ±10 % 的抖动（实测 4 线程 3.77–3.80，8 线程 6.00–7.53：8 个线程落在
i7-12700H 的 6 个 P 核加 2 个 E 核上，落点随调度而变），但「4 线程接近 4 倍、
8 线程至少 6 倍」每次都成立。报告取的是上面这一轮（2.00 / 3.80 / 6.00）。


### A.6 出表与报告 PDF（表 2）

```powershell
python scripts\make_tables.py bench64.csv bench256.csv bench512.csv `
  --tex tables.tex | Out-File tables.md -Encoding utf8
python scripts\plot_speedup.py docs\fig\speedup.png          # 图 1（中文版）
python scripts\md_to_tex.py docs\report_zh.md docs\report_zh.tex
cd docs; xelatex -interaction=nonstopmode report_zh.tex     # 跑两遍
xelatex -interaction=nonstopmode report_zh.tex; cd ..
python scripts\check_report.py                              # 0 error / 0 overfull / ≤6 页 / 13 markers
```

俄文版（与阶段 1、2 的 `otchet/etap*_ru.*` 同结构）多一个 `--lang ru`：

```powershell
python scripts\plot_speedup.py --lang=ru docs\fig\speedup_ru.png
python scripts\md_to_tex.py --lang=ru docs\report_ru.md docs\report_ru.tex
cd docs; xelatex -interaction=nonstopmode report_ru.tex
xelatex -interaction=nonstopmode report_ru.tex; cd ..
python scripts\check_report.py --lang ru
```

`tables.md` 的每行形如 `| 4 | 1 | 4 | 5640 | 0.2533 | 44.9 | 4.37 | 3.91 | 0.979 |`
（$p$、$t$、$p\cdot t$、迭代数、solve、μs/步、$S_p$、$S_p^{\text{iter}}$、效率），
`tables.tex` 是同一张表的 `booktabs` 版本；`xelatex` 要跑两遍（第二遍定页码与引用），
并且必须在 `docs/` 里跑，否则找不到 `fig/` 下的图片。

### A.7 一页对照：正文数字 ↔ 命令

| 正文位置 | 数字 | 生成命令 |
| --- | --- | --- |
| 4 节 | 313 步、5.408764e-06、rel $L_2$ 1.8e-10 | A.2 |
| §5.3 / 表 2 | 64² 五行，9.6 → 157.8 μs/步 | A.4 第 1 条 |
| §5.3 / 表 2 | 256² 六行，$S_p=2.13$ / 3.91 | A.4 第 2 条 |
| §5.3 / 表 2 | 512² 三行，106.10 / 45.42 / 26.53 s | A.4 第 3 条 |
| §5.3 | 微基准 0.1140 → 0.0190 s（2.00 / 3.80 / 6.00） | A.5 |
| §5.3 | 每个栅栏约 18.5 μs | A.3 与 A.4 的 $t$ 列 |
| §4 / 表 2 | 顺序 0.006118 s vs 混合 0.002992 s | A.3 |
| §5.2 / 表 1 | $64^2$ 五行、296/313 步、20.95–49.34 s | A.8 |
| §5.2 / 表 1 | $256^2$、$512^2$ 各六/五行、22–25 ms/次集合通信 | A.8 |
| 表 2 | `tables.md` / `tables.tex` | A.6 |

### A.8 集群上的数字（表 1–表 3：Polus，不是本机）

集群侧全部走 `mpisubmit.pl`，**不要在登录节点直接 `mpiexec`**。在登录节点上：

```bash
bash scripts/build_polus.sh                 # module load SpectrumMPI + mpicc -O3 -fopenmp
bash scripts/smoke_test_linux.sh            # 先验证正确性，退出码 0 才算通过
REPS=2 bash scripts/polus_matrix_stage3.sh  # 整套矩阵：26 个作业（$64^2$ 5 个 + $256^2$/$512^2$ 各 10/12 个）
bjobs -a                                    # 等到队列清空
python3 scripts/parse_polus_log_stage3.py --check   # 26 个作业里 25 个可用（1 个 TERM_RUNLIMIT）
python3 scripts/parse_polus_log_stage3.py           # 写 timings_linux.csv（中位数）
python3 scripts/make_tables.py timings_linux.csv --tex tables_polus.tex > tables_polus.md
```

Windows 侧一条命令做完上传、编译、自检、提交、等队列、取日志、校验、出表：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\upload_and_run_polus_stage3.ps1
```

只想重取日志再重算表格（作业已经跑完）时：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\fetch_polus_logs_stage3.ps1
python scripts\parse_polus_log_stage3.py --check
python scripts\parse_polus_log_stage3.py --out timings_linux.csv
python scripts\make_tables.py timings_linux.csv --tex tables_polus.tex > tables_polus.md
```

`timings_linux.csv` 的 `reps` 列告诉每个配置取了几次的中位数
（$512^2$ 的 $1\times1$ 有 3 次，因为最早还单独跑过一次）。两条核对要点：

* **同节点争用**：LSF 会把同一用户的多个作业塞在同一节点上（本批 26 个作业
  全在 `polus-c2-ib` 上，同时最多 4 个），同一配置的
  `solve_time` 可以差 2 倍（§5.3 第 3 条）。要看「干净」的值，就把每个
  `logs/stage3_*.out` 里 `Job was executed on host(s)` 的时间戳和
  `solve_time=` 一起看，同批开始时间的作业彼此有争用；
* **作业是否正常结束**：`--check` 的标准是每个 `stage3_*.out` 里必须有一条
  `solve_time=` 结果行——被 `TERM_RUNLIMIT`（超过 `-W` 时限）或信号杀掉的作业
  没有这一行，会被列成 `BAD`。例如 $256^2$ 的 $4\times1$ 第二次作业，
  这一格因此只有 1 次测量。



`tables.md` / `tables.tex` 由 `scripts/make_tables.py` 从 CSV 生成
（`bench64.csv`、`bench256.csv`、`bench512.csv`），每个 CSV 一张表，列为
`procs, threads, tasks, iterations, solve, us/iter, S_p, S_p(per iter), efficiency`。
LaTeX 版使用 `booktabs`，可直接 `\input{}` 到报告中。
集群脚本 `run_stage3_polus.sh` 提交的作业经 `parse_polus_log_stage3.py`
写进 CSV，顺序程序那一行用
`procs = 0, threads = 0` 标记，制表时显示为 `seq` / `-`，
`tasks = 0` 的效率显示为 `-`，避免与混合程序的 `1×1` 基准混淆
（混合版 1×1 本身已比顺序版快 1.8 倍）。


