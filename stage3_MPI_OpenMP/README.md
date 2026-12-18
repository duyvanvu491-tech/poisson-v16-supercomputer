# Variant 16 — Poisson equation in a fictitious domain, MPI + OpenMP (Task 3)

Hybrid **MPI + OpenMP** solver for the Poisson problem of variant 16, together
with the sequential reference program, a Linux/cluster tool chain and the
measurement data used in the report.

The project is the third stage of the variant-16 assignment:

| stage | directory | parallel model |
| --- | --- | --- |
| 1 | `poisson_v16_etap1_OpenMP` | OpenMP (shared memory) |
| 2 | `poisson_v16_etap2_MPI` | MPI (distributed memory) |
| 3 | **this directory** | MPI processes × OpenMP threads |

---

## 1. Problem and numerical method

The boundary value problem (see `include/problem.h`):

```
-Laplace u = 1                      in  D = { x^2 + y^2 < 2, |y| < 1 }
        u  = sin(x + y)             on  gamma = dD
```

(The set is an **intersection**, `x^2 + y^2 < 2` **and** `|y| < 1`, not a set
difference: `in_domain()` in `src/geometry.c` tests
`(x*x + y*y < R^2) && (fabs(y) < Y_MAX)`, exactly as in stages 1 and 2.)

`D` is the part of the disk `x^2 + y^2 < 2` cut out by the strip `|y| < 1`.
It is embedded into the bounding
rectangle `Pi = [-sqrt(2), sqrt(2)] x [-1, 1]` and solved by the **fictitious
domain method**:

* the domain `D` is cut out of the uniform grid on `Pi`; the area fraction of
  every cell that lies inside `D` is computed with 32×32 sub-sampling
  (`CELL_SAMPLES` in `include/problem.h`, `src/geometry.c`);
* the five-point finite-volume stencil is weighted with these areas, which
  yields the symmetric positive definite matrix `A` (`src/operator.c`);
* the Dirichlet data `sin(x + y)` enter the right-hand side on the boundary
  cells;
* the resulting system is solved by **conjugate gradients in the energy norm
  with a diagonal (Jacobi) preconditioner** (`src/cg.c`, `src/hybrid_solver.c`),
  stopped when `||w^(k+1) - w^(k)||_E < tol` (default `DEFAULT_TOL = 1e-8`,
  at most `MAX_CG_ITERS = 50000` iterations).

Every CG iteration needs one stencil product `A p`, two scalar products
(`r·z` and `p·Ap`) and three "saxpy"-like updates of the vectors `w`, `r`, `p`, `z`.

## 2. Parallel design

### 2.1 MPI — two-dimensional block decomposition

`src/decompose.c` chooses the process grid `px × py` (`decompose_choose_factors`)
and splits the interior nodes `i = 1..M-1`, `j = 1..N-1` so that the block sizes
of any two processes differ by at most one node. Each process stores its block
plus one halo layer, `nx × ny = (local_i + 2) × (local_j + 2)` doubles, row-major
with `id = i + nx * j`.

Only the four faces of the block are exchanged (the five-point stencil never
touches the halo corners). The `x` faces need packing, because one column is not
contiguous; the exchange is done with `MPI_Sendrecv` on a Cartesian communicator
with `periods = (0, 0)` (`src/hybrid_solver.c`, `mpi_grid_create`,
`exchange_halo`).

The two scalar products of one CG iteration are combined: `(A p, p)` and `(p, p)`
travel in **one `MPI_Allreduce` with `count = 2`**, `(z, r)` in a second one, so a
process that owns `n_local ≈ M·N/(px·py)` nodes performs at most 4
`MPI_Sendrecv` calls (one per face) and 2 `MPI_Allreduce` calls per iteration.
The increment `||w^(k+1) - w^(k)||_E = |alpha_k| · ||p^(k)||_E` is not measured
with an extra reduction — `(p, p)` is already available.

### 2.2 OpenMP — one parallel region for the whole CG loop

The hybrid solver is written for `MPI_THREAD_FUNNELED` (MPI is called only from
the master thread):

* `mpi_pcg_solve()` opens **a single `#pragma omp parallel` region** and the
  complete CG loop runs inside it. Creating a team per kernel (the obvious
  `#pragma omp parallel for` style) costs one fork/join pair per kernel, i.e.
  ≈ 8 fork/join pairs per iteration, which dominates the run time of small
  blocks — this was measured and is the reason for the fused layout;
* the vector kernels are `#pragma omp for schedule(static)` loops over the local
  rows `lj`; `static` is important — the `Au = A p` loop carries `nowait` and the
  following dot-product loop relies on every thread re-reading exactly the rows
  it has just written (identical `static` chunks, no entry barrier);
* the halo exchange, the `MPI_Allreduce` calls, the convergence test and the
  `restore_boundary()` sweep of `Gamma` are inside `#pragma omp master` blocks,
  each followed by an explicit `#pragma omp barrier`; `master` and not `single`
  is what makes `MPI_THREAD_FUNNELED` hold — only thread 0 (= the thread that
  called `MPI_Init_thread`) is guaranteed to execute the block, so MPI is never
  called from a non-master thread;
* the iteration counter is `private`, `alpha`/`beta`/`delta` are shared but only
  written inside the `master` blocks, and `default(none)` is used everywhere, so
  a missing clause is a compile-time error instead of a race.

The cell area `h1·h2` of the finite-volume discretisation is applied once to the
*reduced* scalar products (`alpha = rz_old / (cell_area · (Ap,p))`), not to every
node of the vector updates, which saves two multiplications per node per
iteration without changing the result.

---

## 3. Build and run

### Windows (MSYS2 / MinGW-w64 + MS-MPI)

```bash
make                      # bin/poisson_seq.exe and bin/poisson_hybrid.exe
make dbg                  # -O0 -g variants with extra checks
make bench                # bin/omp_scaling_bench.exe (pure-compute OpenMP scaling test)
make clean
```

Both binaries are built with the MSYS2 `gcc`; the hybrid one additionally links
the MS-MPI library (`gcc … -fopenmp … -lmsmpi`), because `ucrt64/include/mpi.h`
and `ucrt64/lib/libmsmpi.dll.a` are already in the default search path. The
exported `mpicc.exe` wrapper is *not* used on Windows: it derives its flags from
the caller and, when `make` runs it, aborts the link with
`input file 'bin/poisson_hybrid.exe' is the same as output file`
(the compiler is still the same `gcc`, only the wrapper is bypassed). Override
the compilers if required — on the cluster `MPICC=mpicc` is the default:

```bash
make MPICC=mpicc SEQ_CC=gcc
```

Run:

```bash
bin/poisson_seq.exe            64 64 1e-8 results/seq_64.vtk
mpiexec -n 2 bin/poisson_hybrid.exe 64 64 1e-8 2 results/hyb_64_p2t2.vtk
```

Command line of both programs:

```
poisson_seq    M N [tol] [vtk]
poisson_hybrid M N [tol] [threads] [vtk]
```

`M N` are the numbers of grid nodes on `Pi` (the interior is `1..M-1` × `1..N-1`),
`tol` is the CG tolerance (`1e-8` by default), `threads` the number of OpenMP
threads (`0` = leave the runtime default) and `vtk` the output file
(`/dev/null` switches the file off — the run is then a pure timing run).

Every run prints one machine-readable line to stdout:

```
build_time=... solve_time=... total_time=... iterations=... residual=... delta=...
```

### Linux cluster

```bash
bash scripts/build_polus.sh                  # make clean + make -j2 + build_linux.log
bash scripts/smoke_test_linux.sh             # correctness check, exit code 0/1
REPS=2 bash scripts/polus_matrix_stage3.sh   # the matrix of §5.4 (26 LSF jobs)
bjobs -a                                     # wait until the queue is empty
python3 scripts/parse_polus_log_stage3.py --check
python3 scripts/parse_polus_log_stage3.py    # logs/stage3_*.out → timings_linux.csv
python3 scripts/make_tables.py timings_linux.csv --tex tables_polus.tex > tables_polus.md
```

`scripts/run_stage3_polus.sh` is the single-grid workhorse behind
`polus_matrix_stage3.sh` (`MATRIX_MAIN`, `MATRIX_SMALL`, `REPS`, `TOL`,
`WALL_MAIN`, `WALL_SMALL`, `WALL_SEQ`, `NO_SEQ`); use it directly for a custom
matrix.

From Windows one wrapper does the upload, the build, the smoke test, the
submission, the LSF wait, the log download and the tables:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\upload_and_run_polus_stage3.ps1
```

## 4. Scripts

| script | purpose |
| --- | --- |
| `scripts/build_polus.sh` | module-safe build (`MPICC`/`SEQ_CC` overridable), keeps `build_linux.log` |
| `scripts/run_polus.sh` | one configuration → `run_<M>x<N>_p<P>t<T>.log` + one row in `timings_linux.csv` |
| `scripts/run_stage3_polus.sh` | the whole matrix through `mpisubmit.pl -p P -t T` (ranks × threads), `REPS` jobs per configuration, one `logs/stage3_*.out` per job |
| `scripts/polus_matrix_stage3.sh` | the exact matrix quoted in §5.4 of this README / §5.2–5.3 of the report: `512×512` with `t = 1,2,4`, `256×256` with `t = 1,2,4` and `p = 2,4`, plus the two sequential references (`REPS=2`) |
| `scripts/parse_polus_log_stage3.py` | `logs/stage3_*.out` → `timings_linux.csv` (median of `REPS`); `--check` proves that every submitted job finished |
| `scripts/upload_and_run_polus_stage3.ps1` | Windows → Polus in one go: upload, build, smoke test, submit, wait for LSF, fetch logs, check them, rebuild `tables_polus.md/.tex` |
| `scripts/fetch_polus_logs_stage3.ps1` | download `logs/stage3_*` into `logs\`; the previous set is moved to `logs\prev_stage3_<stamp>\` |
| `scripts/smoke_test_linux.sh` | compares `1:1 2:1 4:1 1:4 2:2` against the sequential VTK file |
| `scripts/compare_vtk.py` | point-wise comparison of two VTK files (max abs / relative L2) |
| `scripts/make_tables.py` | `*.csv` → Markdown + LaTeX (`booktabs`) tables, `S_p`, `S_p^iter`, efficiency |
| `scripts/md_to_tex.py` | `docs/report_{zh,ru}.md` → `docs/report_{zh,ru}.tex` (small Markdown subset → LaTeX for `xelatex`; `--lang ru` gives the `article` + `babel[russian]` preamble of stages 1–2, with `\caption` floats for `**表 N.**` / `**图 N.**` / `**Таблица N.**` / `**Рис. N.**`) |
| `scripts/plot_solution.py` | VTK of the solver → `docs/fig/solution_256.png` (filled contours of `u(x,y)` plus the boundary of `D`) |
| `scripts/plot_speedup.py` | speedup figure `docs/fig/speedup.png` (Chinese) / `speedup_ru.png` (`--lang=ru`), two panels: (a) `S_p` of the MPI runs on Windows against the ideal line, (b) Polus time per iteration as grouped bars on a log axis with the value printed above each bar, all bars taken from the same batch, the lone `1×1` submission drawn as a hollow hatched reference bar and `×` marking a configuration that was not measured; reads `bench*.csv`, `timings_linux.csv` and the uncontended `logs/stage3_512x512_p1t1.out` |
| `scripts/check_report.py` | verifies `docs/report_{zh,ru}.pdf` (`--lang ru` for the Russian one): no `^!`/`Overfull`/undefined in the log, that the PDF stays within 6 pages, and that the key numbers/section titles are in the text |
| `scripts/bench_local.ps1` | Windows benchmark matrix (`-M -N -Procs -Threads` cross product, or `-Combos "1,1;2,1;4,1"` for the exact report rows), writes `bench_local.csv` |
| `scripts/omp_scaling_bench.c` | pure-compute OpenMP scaling micro-benchmark (fixed total work, `make bench`); the numbers of §5.5 of the report |

### 4.1 Report → PDF

`docs/report_ru.md` is the Russian Task-3 report (the language of the stage-1 and
stage-2 reports), `docs/report_zh.md` its Chinese counterpart; both are 6-page
`docs/report_{ru,zh}.pdf` with the same content. The layout follows the
Task-1/Task-2 reports (`otchet/etap*_ru.tex`): 12 pt article, 2.2 cm margins, a
two-line header instead of a title page, numbered sections 1–8, `booktabs`
tables **with the caption above** (`Таблица 1: …` / `表 1: …`) and two figures
(the speedup plot and the solution field). The hand-typed command list that
reproduces every number is a **separate file**, `docs/reproduce_commands.md`,
exactly like `otchet/reproduce_commands.md` of stage 1.

The converter keeps `$...$` math, fenced code blocks, pipe tables, `**bold**`,
inline `code` and `![caption](image)`; a line `**表 3.** caption` (or
`**图 1.** …`) directly in front of a table/image becomes a real
`\caption{}` float, and two trailing spaces in a paragraph become a line break.
An image may carry an explicit scale — `![图 1](fig/speedup.png){width=0.99}` —
the default is `0.60\linewidth`; tables with 6 or more columns are typeset in
`\footnotesize` so that they fit the text width.
Sections are emitted as `\section*` because the numbers are written in the
Markdown headings. `xelatex` has to run **inside `docs/`**, otherwise the
relative image path `fig/solution_256.png` is not found:

```bash
python scripts/md_to_tex.py docs/report_zh.md docs/report_zh.tex      # add --lang=ru for report_ru
cd docs
xelatex -interaction=nonstopmode report_zh.tex     # run twice (page numbers, floats)
xelatex -interaction=nonstopmode report_zh.tex
cd ..
python scripts/check_report.py                    # 0 errors, 0 overfull, markers present
```

The Russian version is built the same way with `--lang=ru`
(`md_to_tex.py`, `check_report.py`), its figure is `plot_speedup.py --lang=ru`.

The PDF needs MiKTeX/TeX Live with `ctex`, `caption`, `float`, `tabularx` and
`booktabs`, plus the system fonts `Times New Roman` and `Consolas` (both ship
with Windows). `docs/report_zh.tex` is regenerated, never edited by hand —
change the Markdown or the templates in `scripts/md_to_tex.py` and rebuild.
`docs/fig/solution_256.png` is produced from a solver output:

```powershell
mpiexec -n 1 bin\poisson_hybrid.exe 256 256 1e-8 1 results\u256.vtk
python scripts/plot_solution.py results\u256.vtk docs\fig\solution_256.png
```

`docs/fig/speedup.png` (figure 1 of the report) is rebuilt by

```powershell
python scripts\plot_speedup.py docs\fig\speedup.png
```

it reads `bench64.csv`, `bench256.csv`, `bench512.csv`, `timings_linux.csv`
and the uncontended `logs/stage3_512x512_p1t1.out`, and computes every `S_p`
from the time **per CG iteration** so that the figure and tables 1–2 of the
report use the same definition.

## 5. Results

Sections 5.1–5.3: Windows 11, MSYS2 gcc (MinGW-w64), MS-MPI 10.1, **20 logical
processors**. Tolerance `1e-8`, grids `64×64`, `256×256` and `512×512`,
`solve_time` in seconds measured inside the program (VTK output off, best of
repeated runs). §5.4 is the IBM Polus cluster (Spectrum MPI, `mpisubmit.pl`,
median of two LSF jobs).

### 5.1 Correctness

`results/seq_64.vtk` (sequential reference) against
`results/hyb_64_p2t2.vtk` (2 processes × 2 threads):

```
points=3669 max_abs_diff=1.000000e-09 at=(-1.14904852, -0.8125, 0.0) rel_l2_diff=1.842310e-10
OK: the two solutions agree (rel_l2_diff <= 1.0e-08)
```

The absolute difference is limited by the 9 significant digits written to the
VTK file. The iteration counts agree as well: 313 on `64×64` for **every**
configuration, 5570…6855 on `256×256` and 39 842…48 462 on `512×512` — that
spread comes from the different floating-point reduction order, which only
changes the last iterations, not the solution (hence `S_p^iter` in the tables).

### 5.2 Timing (`tables.md` / `tables.tex` are generated from `bench64.csv`, `bench256.csv`, `bench512.csv`)

| grid | p | t | iterations | solve, s | µs/iter | S_p | S_p (per iter) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 64² | 1 | 1 | 313 | 0.002992 | 9.56 | 1.00 | 1.00 |
| 64² | 2 | 1 | 313 | 0.002225 | 7.11 | 1.34 | 1.34 |
| 64² | 4 | 1 | 313 | 0.002137 | 6.83 | 1.40 | 1.40 |
| 64² | 1 | 2 | 313 | 0.024228 | 77.4 | 0.123 | 0.123 |
| 64² | 1 | 4 | 313 | 0.049396 | 157.8 | 0.0606 | 0.0606 |
| 64² | 2 | 2 | 313 | 0.030162 | 96.4 | 0.0992 | 0.0992 |
| 64² | 4 | 2 | 313 | 0.043753 | 139.8 | 0.0684 | 0.0684 |
| 256² | 1 | 1 | 6294 | 1.106467 | 175.8 | 1.00 | 1.00 |
| 256² | 2 | 1 | 5739 | 0.473716 | 82.5 | 2.34 | 2.13 |
| 256² | 4 | 1 | 5640 | 0.253298 | 44.9 | 4.37 | 3.91 |
| 256² | 1 | 2 | 5739 | 0.999906 | 174.2 | 1.11 | 1.01 |
| 256² | 1 | 4 | 5916 | 1.171481 | 198.0 | 0.945 | 0.888 |
| 256² | 1 | 8 | 5672 | 2.038772 | 359.4 | 0.543 | 0.489 |
| 256² | 2 | 2 | 6855 | 1.041702 | 152.0 | 1.06 | 1.16 |
| 256² | 4 | 2 | 5572 | 1.147042 | 205.9 | 0.965 | 0.854 |
| 512² | 1 | 1 | 48462 | 106.0980 | 2189.3 | 1.00 | 1.00 |
| 512² | 2 | 1 | 39842 | 45.4222 | 1140.1 | 2.34 | 1.92 |
| 512² | 4 | 1 | 40454 | 26.5277 | 655.7 | 4.00 | 3.34 |

Every row is the median of repeated runs of one configuration (21 reps on
`64×64`, 5 on `256×256`, 2 on `512×512`, `scripts/bench_local.ps1`). The
max/min spread inside one configuration is 1.18–2.15 on `64×64`, 1.03–1.24 on
`256×256` and 1.00–1.05 on `512×512`: a `64×64` solve lasts 3–50 ms, so a single
scheduler hiccup doubles a run, and the `64×64` speedup columns are worth no
more than an order of magnitude. The sequential program needs `0.007090 s`
(313 iterations) on `64×64`, `2.140006 s` (6294 iterations) on `256×256` and
`204.420 s` on `512×512`, so the hybrid solver is already **2.4× (64²),
1.93× (256²) and 1.93× (512²) faster with one process and one thread** — its CG
loop has neither a function call nor a fork/join per kernel, sweeps the grid
5 times per iteration instead of 10, and never recomputes the true residual
norm, while the reference program was left in its original shape.

`512×512` is where the memory traffic starts to matter: one 511×511 block needs
2189 µs per iteration, 12.5× the `256×256` value for only four times the nodes,
because six vectors of 261 000 doubles no longer fit into the cache. The
MPI scaling therefore drops to `S_p^iter = 1.92` (2 ranks) and `3.34` (4 ranks).
Note the iteration count: 48 462 against `MAX_CG_ITERS = 50000`, i.e. `1e-8` is
already close to the limit of what the solver can converge on this grid — on
`1024×1024` the tolerance has to be relaxed to `1e-6` (or the cap raised).

### 5.3 Interpretation

1. **MPI scales.** `256×256`: 1 → 2 ranks gives `S = 2.13` per iteration, 1 → 4
   ranks `S = 3.91` (98 % efficiency): the 4 `Sendrecv` and 2 `Allreduce` per
   iteration are negligible against the work of a 255×255 block. On `64×64` a
   block holds only 3969 nodes, so the fixed cost of the halo exchange caps the
   speedup at 1.34× (2 ranks) and 1.40× (4 ranks); the max/min spread of a single
   configuration is 1.2–2.1 there, so these two are order-of-magnitude only.
2. **OpenMP does not pay off on this Windows box.** With one rank the time per
   iteration grows almost linearly with the thread count
   (9.6 → 77.4 → 157.8 µs for `t = 1, 2, 4` on `64×64`, 359.4 µs for `t = 8` on
   `256×256`), i.e. ≈ 18.5 µs per barrier with 4 threads, although 20 logical
   CPUs are available and no oversubscription occurs. A `libgomp` barrier costs
   ~20 µs in the MSYS2 build, while a whole `255×255` iteration costs 44.9 µs,
   so the 8 barriers per iteration dominate. That this is synchronisation and not
   the hardware is shown by `scripts/omp_scaling_bench.c` (one-line `gcc` in
   `docs/reproduce_commands.md`, A.5): with the same work split over the threads
   it scales 1.00 / 2.00 / 3.80 / 6.00 for `t = 1, 2, 4, 8` — 8 threads cannot
   fill 8 P-cores. `GOMP_SPINCOUNT=1000000` leaves the 4-thread `64×64` run
   unchanged (161.5 → 161.9 µs/iter, medians of 3) — this is not a tuning issue. On Linux the barriers are much cheaper (`futex`, ~1 µs),
   but the Polus measurements do **not** show a reproducible gain either:
   5–10 % on `256×256`; on `512×512` the same batch gives 1.62× for `t = 2` and
   parity for `t = 4`, yet the same `1×1` submitted alone is twice as fast — the
   nodes were not exclusive (§5.4, item 2).
3. **The hybrid split is best used as "more ranks, few threads"** (here `4×1`);
   adding threads only helps when the ranks alone cannot fill the machine — which
   is why the cluster matrix in `run_stage3_polus.sh` keeps `p·t` inside the cores
   of the requested nodes.

### 5.4 On the IBM Polus cluster (real LSF jobs, 2026-12-10)

Submitted with `scripts/polus_matrix_stage3.sh` (`REPS=2`, median), parsed from
`logs/stage3_*.out` into `timings_linux.csv`:

| grid | config | iterations | `solve_time`, s | per step | vs `1×1` |
| --- | --- | ---: | ---: | ---: | ---: |
| `256×256` | seq (`gcc`) | 5946 | 10.147 | 1.71 ms | — |
| `256×256` | `1×1` (XL) | 5292 | 7.235 | 1.37 ms | 1.00 |
| `256×256` | `1×2` | 5448 | 7.059 | 1.30 ms | 1.05 |
| `256×256` | `1×4` | 5464 | 6.746 | 1.23 ms | 1.11 |
| `256×256` | `2×1` | 5448 | 415.37 | 76.2 ms | 0.018 |
| `256×256` | `4×1` | 5568 | 864.85 | 155.3 ms | 0.009 |
| `512×512` | seq (`gcc`) | 50 000 (cap) | 357.16 | 7.14 ms | — |
| `512×512` | `1×1` (median) | 39 804 | 266.01 | 6.68 ms | 1.00 |
| `512×512` | `1×2` | 38 415 | 158.40 | 4.12 ms | 1.62 |
| `512×512` | `1×4` | 42 323 | 282.56 | 6.68 ms | 1.00 |
| `512×512` | `1×1` (alone) | 39 804 | 134.84 | 3.39 ms | 2.00 |

The `256×256`/`512×512` rows are medians of two LSF jobs, and the `vs 1×1`
column uses the median `1×1` **of the same batch**, so the ratios inside
`512×512` are directly comparable. The last row is the *same* `1×1`
configuration submitted on its own: it is twice as fast, i.e. the batch jobs did
not get exclusive nodes — that is why the figure draws it as a hollow reference
bar instead of patching the batch `1×1` with it. `tables_polus.md` is the raw
summary of `timings_linux.csv`, so it knows only the batch median (6683 µs/step
→ `1×2` = 1.62 in the per-iteration column) and has no row for the lone run.

1. **One collective costs 22–25 ms** (`p = 2`) **or 51–52 ms** (`p = 4`) and does
   not shrink with the grid: on `64×64` `p = 2` is 1400× slower per step than
   `p = 1`, on `256×256` 56×. The `p = 2` over `p = 1` gap (74.9 ms per step
   over 1 halo exchange + 2 `Allreduce`) gives 25 ms per collective, the `p = 4`
   gap (154 ms) gives 51 ms, and `64×64` reproduces the same two numbers
   (22 and 52 ms) — so the cost is per-collective and grows with the number of
   ranks instead of being amortised over the grid. The teaching cluster's
   Spectrum MPI *appears* to run the ranks inside containers and to talk over
   the loopback path rather than shared memory even when both ranks sit on one
   node; that is consistent with `CPU time ≪ Run time` (spin-waiting) in the
   `p = 2` jobs, but this run set has no IPC micro-benchmark, so it stays an
   interpretation. Whatever the reason, `p > 1` is a net loss on every grid
   that fits a queue slot.
2. **OpenMP threads: no reproducible gain on the cluster.** `256×256` is 5–10 %
   faster with `t = 2 / 4`; on `512×512` the same batch gives 1.62× for `t = 2`
   (4.12 vs 6.68 ms/step) and parity for `t = 4`, but the same `1×1` submitted
   alone runs at 3.39 ms/step, so the batch baseline is itself contended and the
   question stays open.
   The LSF accounting shows why: the job holds **one slot** (`-p 1` →
   `#BSUB -n 1`; `-t` only sets the thread count), and `CPU time / Run time` is
   144.6/162 s ≈ 0.9 for the `t = 2` jobs but 1.00 for `t = 1` — the second
   thread does not get a second core, it only adds barrier work. Same lesson as
   stage 1: with `-p 1 -t N` the measured speedup depends on how idle the node
   was, so the 5–10 % above is within the noise of a 7 s job.
3. **Iteration counts are neither a cross-platform nor a cross-configuration
   invariant**: seq 296 vs hybrid 313 on `64×64`, and 39 804 / 38 415 / 42 323
   for `t = 1, 2, 4` on `512×512` — only per-step times are comparable.
4. **The nodes are not exclusive.** All 26 jobs of this batch landed on
   `polus-c2-ib`, and the job start/stop times show up to **4** of them running
   at once: the same `512×512`, `1×1` run took 134.8 s alone and 266.0 / 284.1 s
   in a contended batch (2×), and the second `256×256`, `4×1` job was killed
   with `TERM_RUNLIMIT`. Absolute times are order-of-magnitude only; `--check`
   flags the killed job (25 of 26 usable).
5. **The sequential `512×512` run did not meet the stopping rule**: it hit
   `MAX_CG_ITERS = 50000` with `δ = 2.14e-8 > 1e-8`, while the hybrid (XL) stopped
   at 39 804 steps with `9.54e-9`. The absolute tolerance `ε = 1e-8` together with
   a different rounding path is the reason — same effect as the 296 vs 313 above.

## 6. Running on the cluster — practical notes

```bash
module load SpectrumMPI
bash scripts/build_polus.sh
bash scripts/smoke_test_linux.sh
REPS=2 bash scripts/polus_matrix_stage3.sh  # the matrix of §5.4 (26 LSF jobs)
bjobs -a                                    # wait until the queue is empty
python3 scripts/parse_polus_log_stage3.py --check
python3 scripts/parse_polus_log_stage3.py   # → timings_linux.csv
```

* every measurement is a separate LSF job submitted with `mpisubmit.pl -p P -t T`
  — the course only counts jobs submitted that way (`bsub` jobs are ignored, the
  same rule as on stages 1 and 2; the log header of every job contains
  `automaticly created by mpisubmit.pl script`). `-p P` sets the number of MPI
  ranks **and** the number of slots requested (`#BSUB -n P`, verified in
  `logs/stage3_*.out`); `-t T` only exports the thread count, so `-p 1 -t 4`
  still holds a single slot and the threads have to live off the node's spare
  cores. The program argument `threads` must equal `-t` (`omp_set_num_threads`);
* `scripts/run_polus.sh` (plain `mpiexec` on one node) is kept for interactive
  debugging only — it cannot be used from the login node, and the numbers of the
  report come from `mpisubmit.pl`;
* `REPS` jobs per configuration; `parse_polus_log_stage3.py` takes the median
  and warns when the iteration counts differ (a different reduction order);
* **the nodes are shared**: LSF happily puts several of your jobs on the same
  node, and a contended job is up to 2× slower (see §5.4, item 4). Compare only
  jobs of the same batch, and use `--check` to spot the ones killed by
  `TERM_RUNLIMIT` (a run that does not fit the `-W` limit leaves no
  `solve_time=` line);
* timings are only comparable when the VTK output is off — every submitted run
  passes `/dev/null`;
* the sequential reference is stored as `procs=0,threads=0`, so `make_tables.py`
  shows it as `seq` and does not confuse it with the hybrid `1×1` baseline;
* `512×512` with `tol = 1e-8` already needs 48 462 iterations of the 50 000
  allowed, and one rank spends ≈ 110 s on it; on `1024×1024` use `TOL=1e-6`
  (or raise `MAX_CG_ITERS`) and budget minutes rather than seconds.

## 7. Known limitations

* `MPI_THREAD_FUNNELED` only: every MPI call sits in an `omp master` block —
  a thread-parallel halo exchange (`MPI_THREAD_MULTIPLE`, `MPI_Isend/MPI_Irecv`
  per face) is *not* implemented;
* the halos are not overlapped with computation (no non-blocking exchange);
* the blocks differ by at most one node in each direction, but the cells of `D`
  are not balanced by area, so the ranks carry slightly different loads;
* 8 barriers per CG iteration are still there (4 explicit `omp barrier` after
  the `master` blocks + 4 implicit ones of the `omp for` loops); merging the
  `restore_boundary()` barrier with the neighbouring loop is the next obvious
  optimization for the Linux build;
* `64×64` is too small for meaningful parallel numbers (a block holds a few
  thousand nodes) — use `≥ 512×512` on the cluster;
* the stopping rule `||Δw||_E < tol` is absolute, so `tol` has to be scaled with
  the grid when different grids are compared.

## 8. File map

```
include/   problem.h geometry.h grid.h operator.h cg.h decompose.h hybrid_solver.h io.h timing.h
src/       main_seq.c main_hybrid.c
           geometry.c grid.c operator.c cg.c io.c timing.c        (shared)
           decompose.c hybrid_solver.c                            (MPI + OpenMP)
scripts/   build_polus.sh smoke_test_linux.sh run_polus.sh run_stage3_polus.sh
           polus_matrix_stage3.sh
           upload_and_run_polus_stage3.ps1 fetch_polus_logs_stage3.ps1
           parse_polus_log_stage3.py compare_vtk.py make_tables.py md_to_tex.py
           plot_solution.py plot_speedup.py check_report.py
           bench_local.ps1 omp_scaling_bench.c
docs/      report_ru.md             Russian Task-3 report (source, language of stages 1-2)
           report_zh.md             Chinese version of the same report (source)
           reproduce_commands.md    hand-typed command list (separate file, as in stage 1)
           fig/speedup.png          figure 1, Chinese report (scripts/plot_speedup.py)
           fig/speedup_ru.png       figure 1, Russian report (--lang=ru)
           fig/solution_256.png     figure 2 of both reports (scripts/plot_solution.py)
           report_ru.tex report_ru.pdf      generated by md_to_tex.py --lang=ru + xelatex
           report_zh.tex report_zh.pdf      generated by md_to_tex.py + xelatex
results/   seq_64.vtk hyb_64_p2t2.vtk    the two reference solutions kept in the repo
           u256.vtk               256x256 solution, input of the report figure
logs/      stage3_*.out stage3_*.err     LSF logs fetched from Polus (empty in git)
bench64.csv bench256.csv bench512.csv  measurements on Windows (input of make_tables.py)
timings_linux.csv                  measurements on the cluster (parse_polus_log_stage3.py)
tables.md tables.tex               Windows tables (make_tables.py)
tables_polus.md tables_polus.tex   cluster tables (make_tables.py on timings_linux.csv)
```



