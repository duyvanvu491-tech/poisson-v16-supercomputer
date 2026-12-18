# 复现报告数据的完整命令手册

**项目**：`poisson_v16_etap1_OpenMP`（вариант 16, этап 1 — OpenMP）<br>
**对应报告**：`otchet/etap1_openmp_ru.pdf`（表 1–3、图 1–2）<br>
**集群**：IBM Polus，账号 `edu-cmc-skmodel26-601-04`，工作目录 `~/poisson_v16`<br>
**用途**：照本手册逐条提交作业，即可得到与报告**同源**的日志（`logs/stage1_*.out`）与数据。<br>
**重新生成本 PDF**：`python scripts/build_reproduce_pdf.py`（源文件 `otchet/reproduce_commands.md`）

---

## 0 先读这三条（避免重复踩坑）

1. **线程数有两个入口，必须同时给**：`-t N`（`mpisubmit.pl` 据此申请资源并导出 `OMP_NUM_THREADS=N`）和程序第 4 个参数 `N`（`main_omp.c` 第 35 行 `nth = atoi(argv[4])` → 第 43 行 `omp_set_num_threads(nth)`，**优先级高于环境变量**）。只设环境变量时不生效，或与 `-t` 矛盾。
2. **串行程序不能用来测线程**：`bin/poisson_seq` 编译时没有 `-fopenmp`（`Makefile` 第 34 行），`#ifdef _OPENMP` 整块被预处理器删除，`OMP_NUM_THREADS` 对它完全无效；它的第 4 个参数是 **VTK 文件名**而不是线程数（`main_seq.c` 第 29–31 行）。判别方法：日志中出现 `mode=omp` 与 `threads=N` 才是 OpenMP 版；串行版只有 `mode=seq`，且**没有** `threads=` 行。
3. **耗时不可能逐位一致**：同一段串行代码在不同日期、不同节点上的实测为 11.88 s / 12.08 s / 14.23 s（400×600），相差约 15%，属正常负载波动。所以"和报告一模一样"的准确含义是：**提交命令、日志格式、迭代数、收敛精度 δ 完全一致，耗时与加速比 Sp 同量级（±15%）**。若要引用报告里的**原始数值**，直接用仓库中 11 月的原始作业日志（Job 1618439–1618455，见下表），它们在 `logs/` 里可直接核对。

---

## 1 报告数值 ↔ 日志文件 ↔ 提交命令（完整映射）

| 报告位置 | 日志文件 | Job ID | 程序与参数（`mpisubmit.pl` 的 `--` 之后） |
|---|---|---|---|
| 表 1 | `logs/stage1_seq_20.out` | 1618439 | `./bin/poisson_seq 20 20 1e-8 /dev/null` |
| 表 1 | `logs/stage1_seq_40.out` | 1618440 | `./bin/poisson_seq 40 40 1e-8 /dev/null` |
| 表 1 / 图 2 | `logs/stage1_seq_80.out` | 1618441 | `./bin/poisson_seq 80 80 1e-8 solution_seq_80.vtk` |
| 表 2 / 表 3 分母 | `logs/stage1_seq_400.out` | 1618442 | `./bin/poisson_seq 400 600 1e-8 /dev/null` |
| 表 3 分母 | `logs/stage1_seq_800.out` | 1618443 | `./bin/poisson_seq 800 1200 1e-8 /dev/null` |
| 表 1 | `logs/stage1_omp_t1.out` | 1618444 | `./bin/poisson_omp 80 80 1e-8 1 /dev/null` |
| 表 1 | `logs/stage1_omp_t4.out` | 1618445 | `./bin/poisson_omp 80 80 1e-8 4 /dev/null` |
| 表 1 | `logs/stage1_omp_t8.out` | 1618446 | `./bin/poisson_omp 80 80 1e-8 8 /dev/null` |
| 表 2（400×600） | `logs/stage1_omp_400_t2.out` | 1618447 | `./bin/poisson_omp 400 600 1e-8 2 /dev/null` |
| 表 2（400×600） | `logs/stage1_omp_400_t4.out` | 1618448 | `./bin/poisson_omp 400 600 1e-8 4 /dev/null` |
| 表 2（400×600） | `logs/stage1_omp_400_t8.out` | 1618449 | `./bin/poisson_omp 400 600 1e-8 8 /dev/null` |
| 表 2（800×1200） | `logs/stage1_omp_800_t2.out` | 1618450 | `./bin/poisson_omp 800 1200 1e-8 2 /dev/null` |
| 表 2（800×1200） | `logs/stage1_omp_800_t4.out` | 1618451 | `./bin/poisson_omp 800 1200 1e-8 4 /dev/null` |
| 表 2（800×1200） | `logs/stage1_omp_800_t8.out` | 1618452 | `./bin/poisson_omp 800 1200 1e-8 8 /dev/null` |
| 表 3（400×600） | `logs/stage1_core_400_t4.out` | 1618453 | `./scripts/omp_rank0.sh 400 600 1e-8 4 /dev/null` |
| 表 3（400×600） | `logs/stage1_core_400_t8.out` | 1618454 | `./scripts/omp_rank0.sh 400 600 1e-8 8 /dev/null` |
| 表 3（800×1200） | `logs/stage1_core_800_t8.out` | 1618455 | `./scripts/omp_rank0.sh 800 1200 1e-8 8 /dev/null` |
| 表 2（400×600） | `logs/stage1_omp_400_t16.out` | 1621259 | `./scripts/omp_rank0.sh 400 600 1e-8 16 /dev/null` |
| 表 2（800×1200） | `logs/stage1_omp_800_t16.out` | 1621260 | `./scripts/omp_rank0.sh 800 1200 1e-8 16 /dev/null` |
| 表 2（800×1200） | `logs/stage1_omp_800_t32.out` | 1621261 | `./scripts/omp_rank0.sh 800 1200 1e-8 32 /dev/null` |
| §4.4（不计分） | `logs_extra/stage1_bsub_*.out` | 1621276–1621278 | 经 `bsub` 提交，课程不认，仅作补充 |

> 说明：表中"程序与参数"是 `mpisubmit.pl ... -- ` 之后的完整内容；每个作业的 `-p / -t / -w / --stdout / --stderr` 见下面各节的完整命令。

---

## 2 环境准备（在 Polus 登录节点 `polus-ib` 上执行一次）

```bash
# 1) 登录并进入工作目录
ssh polus-ib
cd ~/poisson_v16

# 2) 目录与权限
mkdir -p logs
chmod +x scripts/omp_rank0.sh

# 3) 编译（seq 不带 -fopenmp，omp 带 -fopenmp；见 Makefile 第 33–43 行）
bash scripts/build_polus.sh

# 4) 自检：两条命令都应存在，且 omp 能打印 threads=
ls -l bin/poisson_seq bin/poisson_omp
```

> `scripts/build_polus.sh` 会先 `module load SpectrumMPI`，再 `make clean && make all`，输出 `bin/poisson_seq` 与 `bin/poisson_omp`。

---

## 3 串行部分：表 1（80×80）与表 2/表 3 的分母

```bash
# 3.1 串行 20×20
mpisubmit.pl -p 1 -t 1 -w 00:15 --stdout logs/stage1_seq_20.out --stderr logs/stage1_seq_20.err ./bin/poisson_seq -- 20 20 1e-8 /dev/null

# 3.2 串行 40×40
mpisubmit.pl -p 1 -t 1 -w 00:15 --stdout logs/stage1_seq_40.out --stderr logs/stage1_seq_40.err ./bin/poisson_seq -- 40 40 1e-8 /dev/null

# 3.3 串行 80×80（同时产出图 2 的 solution_seq_80.vtk）
mpisubmit.pl -p 1 -t 1 -w 00:15 --stdout logs/stage1_seq_80.out --stderr logs/stage1_seq_80.err ./bin/poisson_seq -- 80 80 1e-8 solution_seq_80.vtk

# 3.4 OpenMP 80×80，1 线程
mpisubmit.pl -p 1 -t 1 -w 00:15 --stdout logs/stage1_omp_t1.out --stderr logs/stage1_omp_t1.err ./bin/poisson_omp -- 80 80 1e-8 1 /dev/null

# 3.5 OpenMP 80×80，4 线程
mpisubmit.pl -p 1 -t 4 -w 00:15 --stdout logs/stage1_omp_t4.out --stderr logs/stage1_omp_t4.err ./bin/poisson_omp -- 80 80 1e-8 4 /dev/null

# 3.6 OpenMP 80×80，8 线程
mpisubmit.pl -p 1 -t 8 -w 00:15 --stdout logs/stage1_omp_t8.out --stderr logs/stage1_omp_t8.err ./bin/poisson_omp -- 80 80 1e-8 8 /dev/null
```

对应报告表 1 的数值：串行 0.000798 / 0.008027 / 0.053899 s；OpenMP t1 0.1315 s（Sp 0.410）、t4 0.037801 s（Sp 1.426）、t8 0.041704 s（Sp 1.292）。

### 3.7 串行基准 400×600 与 800×1200（表 2 / 表 3 的 Sp 分母，务必同批提交）

表 2、表 3 的所有 Sp 都以这两个串行作业为分母。串行耗时随节点负载波动约 ±15%（实测 400×600 曾出现 11.88 / 12.08 / 14.08 / 14.23 s），**跨批比较会让 Sp 失真**，因此每次重跑都要把这两条与并行作业一起提交：

```bash
mpisubmit.pl -p 1 -t 1 -w 00:30 --stdout logs/stage1_seq_400.out --stderr logs/stage1_seq_400.err ./bin/poisson_seq -- 400 600 1e-8 /dev/null
mpisubmit.pl -p 1 -t 1 -w 00:30 --stdout logs/stage1_seq_800.out --stderr logs/stage1_seq_800.err ./bin/poisson_seq -- 800 1200 1e-8 /dev/null
```

对应报告值：400×600 = **14.078036 s**（Job 1618442），800×1200 = **81.0989 s**（Job 1618443）。

---

## 4 表 2（400×600 与 800×1200）：6 条命令（系列 A，`-p 1 -t N`）

```bash
# 4.1 400×600，2 线程
mpisubmit.pl -p 1 -t 2 -w 00:30 --stdout logs/stage1_omp_400_t2.out --stderr logs/stage1_omp_400_t2.err ./bin/poisson_omp -- 400 600 1e-8 2 /dev/null

# 4.2 400×600，4 线程
mpisubmit.pl -p 1 -t 4 -w 00:30 --stdout logs/stage1_omp_400_t4.out --stderr logs/stage1_omp_400_t4.err ./bin/poisson_omp -- 400 600 1e-8 4 /dev/null

# 4.3 400×600，8 线程
mpisubmit.pl -p 1 -t 8 -w 00:30 --stdout logs/stage1_omp_400_t8.out --stderr logs/stage1_omp_400_t8.err ./bin/poisson_omp -- 400 600 1e-8 8 /dev/null

# 4.4 800×1200，2 线程
mpisubmit.pl -p 1 -t 2 -w 00:30 --stdout logs/stage1_omp_800_t2.out --stderr logs/stage1_omp_800_t2.err ./bin/poisson_omp -- 800 1200 1e-8 2 /dev/null

# 4.5 800×1200，4 线程
mpisubmit.pl -p 1 -t 4 -w 00:30 --stdout logs/stage1_omp_800_t4.out --stderr logs/stage1_omp_800_t4.err ./bin/poisson_omp -- 800 1200 1e-8 4 /dev/null

# 4.6 800×1200，8 线程
mpisubmit.pl -p 1 -t 8 -w 00:30 --stdout logs/stage1_omp_800_t8.out --stderr logs/stage1_omp_800_t8.err ./bin/poisson_omp -- 800 1200 1e-8 8 /dev/null
```

对应报告表 2：400×600 为 12.8745 / 5.9059 / 5.2886 s（Sp 1.093 / 2.384 / 2.662）；800×1200 为 66.5260 / 54.3551 / 37.9923 s（Sp 1.219 / 1.492 / 2.135）。Sp 的分母是同批串行作业：400×600 用 `logs/stage1_seq_400.out`（14.078036 s），800×1200 用 `logs/stage1_seq_800.out`（81.0989 s）。

### 4.7 16 / 32 线程（系列 C，`-p 4 -t N`，需 4 个 LSF 节点）

`mpisubmit.pl` 在 `-t > 8` 时会生成 `#BSUB -n cores`（`cores = p·⌈t/8⌉`）和 `#BSUB -R span[ptile=⌈cores/4⌉]`，并要求 `-p` 是 4 的倍数；因此下列 3 条各占 4 个节点，节点不足时会停在 PEND（`Not enough hosts to meet the job's spanning requirement`）。

```bash
mpisubmit.pl -p 4 -t 16 -w 00:30 --stdout logs/stage1_omp_400_t16.out --stderr logs/stage1_omp_400_t16.err ./scripts/omp_rank0.sh -- 400 600 1e-8 16 /dev/null
mpisubmit.pl -p 4 -t 16 -w 00:30 --stdout logs/stage1_omp_800_t16.out --stderr logs/stage1_omp_800_t16.err ./scripts/omp_rank0.sh -- 800 1200 1e-8 16 /dev/null
mpisubmit.pl -p 4 -t 32 -w 00:30 --stdout logs/stage1_omp_800_t32.out --stderr logs/stage1_omp_800_t32.err ./scripts/omp_rank0.sh -- 800 1200 1e-8 32 /dev/null
```

> 报告中的数值 1.5461 s（400×600, t16）、12.9200 s（800×1200, t16）、10.1159 s（800×1200, t32）来自 Job 1621259–1621261；当时 `polus-c1` 不可用，`span` 曾用 `bmod` 缩小到 3 个节点（16 线程 `span[ptile=3]`，32 线程 `span[ptile=6]`），`-n` 与线程数未变。**这些作业停在 PEND 时不要 `bkill`，节点空出后会自动开始。**

---

## 5 表 3（控制系列 B，`-p N -t N`：申请 N 个真实核心）：3 条命令

```bash
# 5.1 400×600，4 核 4 线程
mpisubmit.pl -p 4 -t 4 -w 00:30 --stdout logs/stage1_core_400_t4.out --stderr logs/stage1_core_400_t4.err ./scripts/omp_rank0.sh -- 400 600 1e-8 4 /dev/null

# 5.2 400×600，8 核 8 线程
mpisubmit.pl -p 8 -t 8 -w 00:30 --stdout logs/stage1_core_400_t8.out --stderr logs/stage1_core_400_t8.err ./scripts/omp_rank0.sh -- 400 600 1e-8 8 /dev/null

# 5.3 800×1200，8 核 8 线程
mpisubmit.pl -p 8 -t 8 -w 00:30 --stdout logs/stage1_core_800_t8.out --stderr logs/stage1_core_800_t8.err ./scripts/omp_rank0.sh -- 800 1200 1e-8 8 /dev/null
```

对应报告表 3：400×600 为 4.8296 s（Sp 2.915，E 0.729）与 2.6501 s（Sp 5.312，E 0.664）；800×1200 为 14.4355 s（Sp 5.618，E 0.702），分母用 81.0989 s。`scripts/omp_rank0.sh` 只让 rank 0 计算，并用 `taskset` 把 rank 0 的 CPU 掩码扩到整节点（第 41–43 行），否则 N 个线程会挤在 1 个核上。

---

## 6 一次性复现全部（推荐，等价于第 3–5 节）

仓库里已有脚本把上述 17 个作业按顺序排好，无需手敲：

```bash
bash scripts/run_stage1_polus_full.sh
```

它会自动：编译 → 把旧的 `logs/stage1_*.out/.err` 移到 `logs/prev_<时间戳>/`（保证每个 `.out` 只含一个作业头）→ 提交 17 个作业（5 串行 + 9 系列 A + 3 系列 B）→ 打印 `logs/submit_<时间戳>.log`。

16/32 线程（系列 C，需要 4 个节点）单独用：

```bash
bash scripts/run_stage1_polus_full.sh --with-smt          # 只有 4 个节点 ok 时才提交
bash scripts/run_stage1_polus_full.sh --with-smt --force  # 节点不足也提交，等待 PEND
```

---

## 7 提交后：等待、校验、算 Sp

### 7.1 等待全部结束（不要 `bkill`）

```bash
while bjobs -a 2>/dev/null | awk 'NR>1 && ($3=="PEND"||$3=="RUN"){n++} END{exit !(n>0)}'; do
  echo "--- $(date +%H:%M:%S) 仍有作业在排队/运行 ---"
  bjobs -a | awk 'NR>1{print $1, $3}'
  sleep 15
done
echo "全部作业结束"
```

### 7.2 校验（三条都必须通过）

```bash
# ① 每个作业都成功，且日志里只有一个 Job 头
grep -c 'Job <' logs/stage1_*.out

# ② OpenMP 作业必须有 mode=omp 和 threads=N；串行作业必须是 mode=seq 且没有 threads=
grep -H 'mode='     logs/stage1_*.out
grep -H '^threads=' logs/stage1_*.out

# ③ 全部收敛（delta < 1e-8）
grep -H 'delta=' logs/stage1_*.out
```

### 7.3 自动生成与报告同格式的 Sp 表

```bash
seq400=$(sed -n 's/.*solve_time=\([0-9.eE+-]*\).*/\1/p' logs/stage1_seq_400.out | tail -1)
seq800=$(sed -n 's/.*solve_time=\([0-9.eE+-]*\).*/\1/p' logs/stage1_seq_800.out | tail -1)

for f in logs/stage1_omp_400_t2.out logs/stage1_omp_400_t4.out logs/stage1_omp_400_t8.out \
         logs/stage1_omp_400_t16.out logs/stage1_core_400_t4.out logs/stage1_core_400_t8.out; do
  [ -f "$f" ] || continue
  tp=$(sed -n 's/.*solve_time=\([0-9.eE+-]*\).*/\1/p' "$f" | tail -1)
  awk -v n="$f" -v b="$tp" -v a="$seq400" 'BEGIN{printf "%-34s Tp=%8.4f s  Sp=%.3f\n", n, b, a/b}'
done
for f in logs/stage1_omp_800_t2.out logs/stage1_omp_800_t4.out logs/stage1_omp_800_t8.out \
         logs/stage1_omp_800_t16.out logs/stage1_omp_800_t32.out logs/stage1_core_800_t8.out; do
  [ -f "$f" ] || continue
  tp=$(sed -n 's/.*solve_time=\([0-9.eE+-]*\).*/\1/p' "$f" | tail -1)
  awk -v n="$f" -v b="$tp" -v a="$seq800" 'BEGIN{printf "%-34s Tp=%8.4f s  Sp=%.3f\n", n, b, a/b}'
done
echo "分母：T_seq(400x600)=$seq400 s ；T_seq(800x1200)=$seq800 s"
```

项目自带的检查器也可以直接用（在 Polus 上或把 `logs/` 下载回 Windows 后）：

```bash
bash scripts/check_logs.sh            # Polus 上
python scripts/check_logs.py          # Windows（日志已下载到 logs/）
python scripts/check_logs.py --extra  # 追加检查 §4.4 的 bsub 实验
```

---

## 8 预期数值对照（报告值，用于判断复现是否成功）

**表 1（80×80）**

| 作业 | 线程 | 迭代数 | 耗时, s | Sp | δ（报告写作 ×10⁻⁹ 形式） |
|---|---|---|---|---|---|
| `stage1_seq_20` | — | 107 | 0.000798 | — | 8.1e-9 |
| `stage1_seq_40` | — | 234 | 0.008027 | — | 1.0e-8 |
| `stage1_seq_80` | — | 472 | 0.053899 | — | 9.2e-9 |
| `stage1_omp_t1` | 1 | 472 | 0.1315 | 0.410 | 9.2e-9 |
| `stage1_omp_t4` | 4 | 471 | 0.037801 | 1.426 | 9.5e-9 |
| `stage1_omp_t8` | 8 | 463 | 0.041704 | 1.292 | 9.2e-9 |

**表 2（系列 A，`-p 1 -t N`）**

| 网格 | 线程 | 迭代数 | 耗时, s | Sp | δ |
|---|---|---|---|---|---|
| 400×600 | 2 | 3178 | 12.8745 | 1.093 | 1.0e-8 |
| 400×600 | 4 | 3152 | 5.9059 | 2.384 | 7.9e-9 |
| 400×600 | 8 | 3182 | 5.2886 | 2.662 | 1.0e-8 |
| 400×600 | 16 | 3149 | 1.5461 | 9.105 | 9.3e-9 |
| 800×1200 | 2 | 4635 | 66.5260 | 1.219 | 1.0e-8 |
| 800×1200 | 4 | 4621 | 54.3551 | 1.492 | 1.0e-8 |
| 800×1200 | 8 | 4620 | 37.9923 | 2.135 | 1.0e-8 |
| 800×1200 | 16 | 4605 | 12.9200 | 6.277 | 1.0e-8 |
| 800×1200 | 32 | 4614 | 10.1159 | 8.017 | 1.0e-8 |

**表 3（系列 B，`-p N -t N`，申请 N 个真实核心）**

| 网格 | 核/线程 | 耗时, s | Sp | E = Sp/N |
|---|---|---|---|---|
| 400×600 | 1（串行基准） | 14.0780 | 1.000 | 1.000 |
| 400×600 | 4 | 4.8296 | 2.915 | 0.729 |
| 400×600 | 8 | 2.6501 | 5.312 | 0.664 |
| 800×1200 | 1（串行基准） | 81.0989 | 1.000 | 1.000 |
| 800×1200 | 8 | 14.4355 | 5.618 | 0.702 |

> 判定标准：**迭代数与 δ 应当基本重合**（δ < 1e-8；迭代数在并行版之间可差几次，属归约顺序舍入）；**耗时允许 ±15% 波动**，Sp 随之浮动。若耗时相差数倍或线程数不符，见第 9 节。

---

## 9 故障排查对照表

| 现象 | 原因 | 处理 |
|---|---|---|
| 日志里 `mode=seq`，且没有 `threads=` 行 | 提交成了 `./bin/poisson_seq` | 改成 `./bin/poisson_omp ... 400 600 1e-8 N /dev/null` 重新提交 |
| 1/2/4/8 线程耗时几乎相同（都是 ~12–14 s） | 同上：串行程序不受 `OMP_NUM_THREADS` 影响 | 同上；用 `grep -H '^threads='` 确认 |
| `threads=` 与 `-t` 不一致 | `--` 后面的数字没改 | `-t N` 与程序第 4 参数必须同时改 |
| `mpisubmit.pl: command not found` | 不在登录节点 | `ssh polus-ib` 后再执行 |
| `-t 16/32` 一直 PEND | 需要 4 个节点，`span` 无法满足 | 等待或 `bmod` 调整 span；**不要 `bkill`** |
| 一个 `.out` 里有多个 `Job <` 头 | 复用了同名 `--stdout` | 每个作业用唯一日志名，或先跑 `run_stage1_polus_full.sh` 的清理逻辑 |
| `make` 找不到 | 本地 Windows 只有 `mingw32-make` | 集群上直接用 `bash scripts/build_polus.sh` |
| 80×80 上 4 线程比串行慢 | 网格太小，并行区开销占主导（每次迭代 6 个并行区、约 6600 个内点） | 属正常现象，报告中已说明（Sp 仅 1.43）；看大网格数据 |
| `-p 1 -t 2` 比串行还慢 | `-p 1` 只申请 1 个核，2 线程抢 1 核 | 属正常；要真实加速用系列 B（`-p N -t N` + `omp_rank0.sh`） |

---

## 10 结论（可直接用于答辩/邮件）

- 报告表 1–3 的全部数值都由 `logs/stage1_*.out` 中 20 个作业（Job 1618439–1618455、1621259–1621261）产生，提交命令即本手册第 3–5 节，**命令与报告一一对应**。
- 复现时**迭代数与收敛精度 δ 会完全对上**，耗时与 Sp 因节点负载有 ±15% 波动；报告中的 Sp 统一以同批串行作业为分母（400×600：14.078036 s；800×1200：81.0989 s）。
- 线程数必须在两处同时给出：`mpisubmit.pl -t N` 与程序第 4 个参数 `N`；只设 `OMP_NUM_THREADS` 或误用 `poisson_seq` 都不会产生加速。

