# Записи о расчётах на IBM Polus (этап 1)

Полный комплект: `logs/stage1_*.out` + `logs/stage1_*.err` — **20 заданий (40 файлов)**
(серия A — 14 заданий, серия B — 3 задания, серия C — 3 задания).
Каждый файл содержит ровно один запуск: перед постановкой скрипт
`scripts/run_stage1_polus_full.sh` переносит прежние логи в `logs/prev_<дата>/`,
поэтому в одном `.out` нет смеси заданий.

Каталог на кластере: `~/poisson_v16`  
Пользователь LSF: `edu-cmc-skmodel26-601-04`

## Как ставятся задания

По правилам курса задания ставятся **только через `mpisubmit.pl`**: запуск,
поставленный через `bsub`, система не засчитывает.

| Случай | Команда |
|--------|---------|
| `poisson_seq` | `mpisubmit.pl -p 1 -t 1 …` |
| **A.** OpenMP, 1–8 нитей | `mpisubmit.pl -p 1 -t N ./bin/poisson_omp …` |
| **B.** контроль: N ядер | `mpisubmit.pl -p N -t N ./scripts/omp_rank0.sh …` |

Серия **A** — официальная рекомендация Polus для чистого OpenMP
([node/254](http://hpc.cmc.msu.ru/node/254)): `-p 1 -t N`; формально задание
занимает один слот, но нити распределяются ОС по ядрам узла, поэтому ускорение
есть, хотя и меньшее, чем в серии B: Sp = 1,43 (80×80, 4 нити), 2,66 (400×600,
8 нитей), 2,14 (800×1200, 8 нитей) — см. §4 отчёта.

Серия **B** — контрольная: `-p N -t N`, т.е. запрашиваются N ядер. Арифметику
выполняет только `rank 0` (`scripts/omp_rank0.sh`), остальные ранги сразу
завершаются — иначе N копий делили бы ядра и писали в один и тот же лог.

**Серия C — 16 и 32 нити.** Задания C (`mpisubmit.pl -p 4 -t 16/32`) сначала
были поставлены как 1621235–1621237 и 1621259–1621261; при `-t > 8`
`mpisubmit.pl` печатает `#BSUB -n cores` (`cores = p·⌈t/8⌉`) и
`#BSUB -R span[ptile=⌈cores/4⌉]`, поэтому `-p 4 -t 16` = `-n 8` + `span[ptile=2]`
обычно требует **4 узла LSF**. В ноябре 2026 `polus-c1` был unavail, а
`polus-c2`, `polus-c3` и `polus-c4` — ok, поэтому задания оставались в PEND
(«Not enough hosts to meet the job's spanning requirement»). 21.11.2026 для
jobs 1621259–1621261 span был уменьшен через `bmod` (16 нитей —
`span[ptile=3]`, 32 нити — `span[ptile=6]`), чтобы использовать три доступных
узла; `-n` (8/8/16) и число OpenMP-нитей не изменились. Все три задания
**DONE**; логи `logs/stage1_omp_{400_t16,800_t16,800_t32}.{out,err}` уже
скачаны, `check_logs.py` видит C 3/3, а `generate_report_tables.py` /
`plot_speedup_pdf.py` добавили точки в табл. 2 и рис. 1. Старые дубликаты
1621235–1621237 остаются в PEND; `bkill` не делаем.

Дополнительно те же 16 и 32 нити измерены на **одном** узле по node/254
(`-R "span[hosts=1]"`, `-n` = `[N/8]+1`, т.е. 3 для 16 нитей и 5 для 32; либо
`affinity[core(N)]` + `launchOpenMP.py`): `bash scripts/run_stage1_bsub_smt.sh`.
Такие задания система курса не засчитывает (проверено 28.10.2026), поэтому их
логи лежат в отдельном `logs_extra/`, результаты — в §4.4 и табл. 4 отчёта
с пометкой «доп. эксперимент, не засчитывается», а в комплект `stage1_*` они
не входят.

## Актуальные Job ID

| Файл | Job ID | Постановка |
|------|--------|-----------|
<!-- JOBS_AUTO -->
| logs/stage1_seq_20.out | 1618439 | `-n 1, OMP_NUM_THREADS=1 mpiexec ./bin/poisson_seq 20 20 1e-8 /dev/null` |
| logs/stage1_seq_40.out | 1618440 | `-n 1, OMP_NUM_THREADS=1 mpiexec ./bin/poisson_seq 40 40 1e-8 /dev/null` |
| logs/stage1_seq_80.out | 1618441 | `-n 1, OMP_NUM_THREADS=1 mpiexec ./bin/poisson_seq 80 80 1e-8 solution_seq_80.vtk` |
| logs/stage1_seq_400.out | 1618442 | `-n 1, OMP_NUM_THREADS=1 mpiexec ./bin/poisson_seq 400 600 1e-8 /dev/null` |
| logs/stage1_seq_800.out | 1618443 | `-n 1, OMP_NUM_THREADS=1 mpiexec ./bin/poisson_seq 800 1200 1e-8 /dev/null` |
| logs/stage1_omp_t1.out | 1618444 | `-n 1, OMP_NUM_THREADS=1 mpiexec ./bin/poisson_omp 80 80 1e-8 1 /dev/null` |
| logs/stage1_omp_t4.out | 1618445 | `-n 1, OMP_NUM_THREADS=4 mpiexec ./bin/poisson_omp 80 80 1e-8 4 /dev/null` |
| logs/stage1_omp_t8.out | 1618446 | `-n 1, OMP_NUM_THREADS=8 mpiexec ./bin/poisson_omp 80 80 1e-8 8 /dev/null` |
| logs/stage1_omp_400_t2.out | 1618447 | `-n 1, OMP_NUM_THREADS=2 mpiexec ./bin/poisson_omp 400 600 1e-8 2 /dev/null` |
| logs/stage1_omp_400_t4.out | 1618448 | `-n 1, OMP_NUM_THREADS=4 mpiexec ./bin/poisson_omp 400 600 1e-8 4 /dev/null` |
| logs/stage1_omp_400_t8.out | 1618449 | `-n 1, OMP_NUM_THREADS=8 mpiexec ./bin/poisson_omp 400 600 1e-8 8 /dev/null` |
| logs/stage1_omp_800_t2.out | 1618450 | `-n 1, OMP_NUM_THREADS=2 mpiexec ./bin/poisson_omp 800 1200 1e-8 2 /dev/null` |
| logs/stage1_omp_800_t4.out | 1618451 | `-n 1, OMP_NUM_THREADS=4 mpiexec ./bin/poisson_omp 800 1200 1e-8 4 /dev/null` |
| logs/stage1_omp_800_t8.out | 1618452 | `-n 1, OMP_NUM_THREADS=8 mpiexec ./bin/poisson_omp 800 1200 1e-8 8 /dev/null` |
| logs/stage1_core_400_t4.out | 1618453 | `-n 4, OMP_NUM_THREADS=4 mpiexec ./scripts/omp_rank0.sh 400 600 1e-8 4 /dev/null` |
| logs/stage1_core_400_t8.out | 1618454 | `-n 8, OMP_NUM_THREADS=8 mpiexec ./scripts/omp_rank0.sh 400 600 1e-8 8 /dev/null` |
| logs/stage1_core_800_t8.out | 1618455 | `-n 8, OMP_NUM_THREADS=8 mpiexec ./scripts/omp_rank0.sh 800 1200 1e-8 8 /dev/null` |
| logs/stage1_omp_400_t16.out | 1621259 | `-n 8, OMP_NUM_THREADS=16 mpiexec -npernode 1 ./scripts/omp_rank0.sh 400 600 1e-8 16 /dev/null` |
| logs/stage1_omp_800_t16.out | 1621260 | `-n 8, OMP_NUM_THREADS=16 mpiexec -npernode 1 ./scripts/omp_rank0.sh 800 1200 1e-8 16 /dev/null` |
| logs/stage1_omp_800_t32.out | 1621261 | `-n 16, OMP_NUM_THREADS=32 mpiexec -npernode 1 ./scripts/omp_rank0.sh 800 1200 1e-8 32 /dev/null` |
| logs_extra/stage1_bsub_400_t16.out | 1621276 | не mpisubmit.pl (bsub; курсом не засчитывается) |
| logs_extra/stage1_bsub_800_t16.out | 1621277 | не mpisubmit.pl (bsub; курсом не засчитывается) |
| logs_extra/stage1_bsub_800_t32.out | 1621278 | не mpisubmit.pl (bsub; курсом не засчитывается) |
<!-- /JOBS_AUTO -->

Таблицу обновляет `python scripts/generate_report_tables.py` (он же обновляет
таблицы 1, 2 и §7 отчёта из этих же логов).

## История прогонов

| Дата | Задания | Примечание |
|------|---------|------------|
| 20.10.2026 | jobs 1597451–1597456 | первичный прогон, часть заданий через `bsub` |
| 28.10.2026 | jobs 1606684–1606701 | полный набор; OpenMP-задания через `bsub` — системой курса не засчитаны |
| 11.2026 | перезапуск всего набора (17 заданий) | **только `mpisubmit.pl`**: серия A `-p 1 -t N` (14 заданий) + серия B `-p N -t N` (3 задания); актуальные ID — в таблице выше |
| 11.2026 | задания 1621235–1621237 (`-p 4 -t 16/32`) | серия C: PEND («Not enough hosts to meet the job's spanning requirement» — нужно 4 узла, доступны 3). Ранее были сняты через `bkill` (потерянное время) — теперь эти задания ставятся через `--with-smt --force` и **ждут в очереди**, снимать их нельзя |
| 11.2026 22:19 | задания 1621259–1621261 (`-p 4 -t 16/32`) | повторная постановка серии C (`run_stage1_polus_full.sh --with-smt --force`) перед сдачей: снова PEND, причина та же — в LSF доступны только `polus-c2`, `polus-c3` (`polus-c1` unavail, `polus-c4` closed, на c4 чужие 16 ядер). `bkill` не делаем |
| 11.2026 22:23 | задания 1621263–1621265 (`bsub`, один узел) | доп. эксперимент 16/32 нитей: **все DONE за 5–6 с** на `polus-c2` (`-R "span[hosts=1]"`, `-n 3` для 16 нитей и `-n 5` для 32). Логи в `logs_extra/`; позже заменены чистыми прогонами 1621276–1621278 (см. ниже), т.к. `bsub -o` дописывает файл. Курсом не засчитывается (§4.4 отчёта) |
| 11.2026 09:41 | задания 1621276–1621278 (`bsub`, один узел) | доп. эксперимент перезапущен после очистки логов (`bsub -o` дописывает файл, поэтому старые `.out`/`.err` удалены до постановки — в каждом файле снова ровно один запуск): **все DONE** на `polus-c2` (Run time 7/26/21 с), `check_logs.py --extra` → 3/3 OK |
| 11.2026 22:52 | проверка очереди (`bjobs -a`, `bjobs -p`, `bjobs -l`, `bhosts`, `bqueues`) | `polus-c1` — unavail, `polus-c2` и `polus-c3` — `ok` и пусты (0/20), `polus-c4` — closed (20/20 RUN), очередь `short` — **242 PEND / 0 RUN**. Причина PEND подтверждена: задание просит `#BSUB -n 8` + `span[ptile=2]`, т.е. 4 узла. Серия C стартует только после восстановления c1 и открытия c4; `bkill` не делаем |
| 21.11.2026 00:15 | повторная проверка очереди | `polus-c1` — unavail, `polus-c2`, `polus-c3`, `polus-c4` — `ok` и пусты (0/20), очередь `short` — **266 PEND / 0 RUN**. C4 восстановлен, но для `span[ptile=2/4]` всё ещё нужны 4 узла; c1 недоступен, поэтому jobs 1621235–1621237 и 1621259–1621261 остаются в PEND. Зачётный комплект 17/17 полный; `bkill` не делаем |
| 21.11.2026 00:20 | jobs 1621259–1621261 (`-p 4 -t 16/32`, C) | для запуска на трёх доступных узлах span уменьшен через `bmod`: 16 нитей — `span[ptile=3]`, 32 нити — `span[ptile=6]`; `-n` (8/8/16) и число OpenMP-нитей не изменились. Все три задания **DONE** на c2/c3/c4: 400×600 t16 — 1,5461 с, 800×1200 t16 — 12,9200 с, 800×1200 t32 — 10,1159 с; δ < 10⁻⁸, `.err` пустые. Старые дубликаты 1621235–1621237 остаются PEND, `bkill` не делаем |

### Результаты доп. эксперимента (bsub, один узел)

| Сетка | Нитей | Ядер (`-n`) | Время, с | $S_p$ от `stage1_seq_*` |
|-------|-------|-------------|----------|--------------------------|
| 400×600 | 16 | 3 | 2,6533 | 5,306 |
| 800×1200 | 16 | 3 | 19,2149 | 4,221 |
| 800×1200 | 32 | 5 | 14,8235 | 5,471 |

Все три задания завершились успешно (`Successfully completed.`),
δ = 8,8e-9 / 9,6e-9 / 1,0e-8, `.err` пустые. Вывод: при трёх ядрах 16 нитей уже
упираются в железо, а 32 нити на пяти ядрах дают +30 % (14,82 с против 19,21 с)
при росте числа ядер в 1,67 раза — ускорение растёт медленнее числа ядер,
поэтому точки 16/32 имеют смысл только в постановке
серии C (`mpisubmit.pl -p 4 -t N`, четыре узла).

## Повторный запуск

```bash
cd ~/poisson_v16
bash scripts/build_polus.sh && bash scripts/run_stage1_polus_full.sh
bjobs                      # ждать DONE
bash scripts/check_logs.sh # проверка: mpisubmit.pl, сетки, δ < 1e-8, пустой .err
```

Если нужно поставить только 16/32 нити (серия C), используйте
`bash scripts/run_stage1_polus_full.sh --with-smt --force`: прежние 17 логов и
Job ID остаются на месте, а три задания просто ждут в очереди. Снимать их через
`bkill` **нельзя** — они стартуют сами, когда в LSF появится 4-й узел
(состояние: `bash scripts/poll_smt.sh --watch`). Ускорить ожидание нельзя:
`-p 4 -t 16/32` принципиально требует 4 узла (`span[ptile=⌈cores/4⌉]`).

Если нужны данные 16/32 нитей прямо сейчас, запустите дополнительный
одноузловой эксперимент через `bsub` — `bash scripts/run_stage1_bsub_smt.sh`
(логи в `logs_extra/`, в зачёт не идут, см. §4.4 отчёта):

```bash
bash scripts/run_stage1_bsub_smt.sh --dry-run   # показать команды bsub
bash scripts/run_stage1_bsub_smt.sh             # 3 задания, span[hosts=1]
python scripts/check_logs.py --extra            # проверка logs_extra/ (Windows)
```

Скачать логи (Windows): `powershell -File scripts/fetch_polus_logs.ps1`
(и отдельно `-Extra` — для `logs_extra/`)
