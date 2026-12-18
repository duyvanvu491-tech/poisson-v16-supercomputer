# 数据来源（Polus 与工作站）

本文件回答一个问题：报告里的每个数字来自哪个文件、哪条命令、哪次测量。
正文只给结论，这里是可复核的账本。

## 1 文件与生成链

| 文件 | 生产者 | 消费者 |
| --- | --- | --- |
| `logs/stage3_*.out` | `scripts/run_stage3_polus.sh`（`mpisubmit.pl`，26 个作业） | `parse_polus_log_stage3.py` |
| `timings_linux.csv` | `python3 scripts/parse_polus_log_stage3.py` | `make_tables.py`、`plot_speedup.py`、表 1 |
| `timings_linux_solo.csv` | 同上（文件名不带 `_rN` 后缀的运行） | 表 1 末行、图 1b 的斜纹柱 |
| `bench64/256/512.csv` | `scripts/bench_local.ps1` | `make_tables.py`、`plot_speedup.py`、表 2 |
| `tables.md`、`tables_polus.md` | `python3 scripts/make_tables.py ...` | 人工核对，不进 PDF |
| `docs/fig/speedup.png`、`speedup_ru.png` | `python3 scripts/plot_speedup.py [--lang=ru]` | 图 1 |
| `docs/fig/solution_256.png` | `python3 scripts/plot_solution.py` | 图 2 |

集群部分：`bash scripts/build_polus.sh` → `bash scripts/polus_matrix_stage3.sh`
（`REPS=2`）→ 等队列清空 → `parse_polus_log_stage3.py --check` → 解析。
工作站部分：`scripts\build_win.cmd` → `scripts\bench_local.ps1`（三个网格）
→ `make_tables.py` → `plot_speedup.py`。一键复现见 `scripts/rebuild_all.ps1`。

## 2 重复次数与统计口径

| 数据 | 每个配置运行次数 | 取值 |
| --- | --- | --- |
| Polus `64^2`（4 个配置 + seq） | 1（`REPS=1`，文件名无后缀） | 原值 |
| Polus `256^2`、`512^2` | 2（`_r1`、`_r2`） | 中位数 |
| Polus `256^2` `4×1` | 1（r2 被 `TERM_RUNLIMIT` 杀掉） | 原值 |
| Polus `512^2` `1×1` 单独提交（job 1653303） | 1 | 原值，**不进中位数** |
| 工作站 `64^2` | 21 | 中位数 |
| 工作站 `256^2` | 5 | 中位数 |
| 工作站 `512^2` | 2 | 中位数 |
| 工作站 `seq` | 5 / 3 / 1（`64^2` / `256^2` / `512^2`） | 中位数 |

每个 CSV 都带 `reps`（进入中位数的运行次数）与 `spread = max/min`；表 1、表 2
只印中位数，噪声留在文件里。求中位数时，迭代数、`residual`、`delta` 一律取自
**给出中位时间的那一次运行**，所以一行 CSV 不会把两次运行的量拼在一起。

## 3 已知瑕疵与处理

1. **`512^2` `1×1` 的两次批量运行差 7 %**（266.0 与 284.1 s），而同一配置
   单独提交只要 134.8 s（2.04 倍）。原因是 `-p 1 -t 2` 这类作业只占一个槽位、
   与别的作业共用节点，不是程序随机的。表 1 用同批中位数（275.06 s）作基准，
   单独那次单列成末行，两者不混。
2. **`256^2` `4×1` 只有一次**：r2 需要约 865 s，超过 `-w 00:15`（900 s）的时限，
   被 LSF 以 `TERM_RUNLIMIT` 杀掉，所以该格 `reps=1`。
3. **`64^2` 与 `256^2` 的 MPI 行在 Polus 上极慢**（20.9 s、49.3 s、415 s、
   865 s）：每次迭代 3 次集合通信，反推单次 22–52 ms，与网格无关。这是节点间
   集合通信的代价，不是程序错误，所以表里保留原值并单独解释。
4. **工作站是 6 个 P 核 + 8 个 E 核的 i7-12700H**（14 核 20 线程）：`mpiexec -n 4`
   的 4 个 rank 有时落在 E 核上，`spread` 因此能到 `64^2` 的 2.15（`4×1`）、
   `256^2` 的 1.24（`1×8`）。`64^2` 只有 3 ms 的窗口，所以用 21 次的中位数，
   并声明这两个加速比只作量级参考。
5. **`512^2` 的顺序程序在 Polus 上不收敛**：`tol=1e-8` 是绝对量，50000 步后 `delta`
   仍有 2.1e-8；工作站上同一程序 48462 步就满足（`delta=9.8e-9`），与混合版 `1×1`
   迭代数相同。所以 `512^2` 的基准只用混合程序的 `1×1`，表 1 的 `seq` 行标「未收敛」。
6. **迭代数不是不变量**：归约顺序变了，`256^2` 上从 5292（Polus）到 6855（本机
   `2×2`）都有。因此所有加速比按**每步耗时**算（§5.1 的公式），表 1/表 2 的
   $S_p$ 列就是它。

## 4 环境

| 项 | 值 |
| --- | --- |
| 集群 | IBM Polus，队列 `short`，节点 `polus-c2-ib`，账号 `edu-cmc-skmodel26-601-04` |
| 集群编译器 | Spectrum MPI 的 `mpicc -O3 -fopenmp`（`module load SpectrumMPI`） |
| 工作站 CPU | Intel Core i7-12700H（6 P + 8 E，14 核 20 线程） |
| 工作站编译器 | MSYS2 gcc 16.2.0（`-O3 -Wall -Wextra -std=c11`，混合版加 `-fopenmp`） |
| 工作站 MPI | Microsoft MPI 10.1.12498.52（`-lmsmpi`），`mpi_thread_level=1` |
| 报告构建 | `xelatex`（`scripts/md_to_tex.py` + `scripts/check_report.py`） |
