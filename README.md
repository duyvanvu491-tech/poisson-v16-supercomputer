# Вариант 16, этап 2: чистый MPI

Двумерная декомпозиция сетки и параллельный метод сопряжённых градиентов
для задачи Пуассона в области $D=\{(x,y):x^2+y^2<2,\ |y|<1\}$.

## Сборка

Linux / Polus (Spectrum MPI):

```bash
bash scripts/build_polus.sh
```

Windows (MS-MPI, из каталога с `mpicc` в PATH):

```powershell
make clean
make all
```

Получаются `bin/poisson_seq` (последовательный эталон) и `bin/poisson_mpi`
(чистый MPI, одна OpenMP-нить на ранг).

## Быстрая проверка

Linux / Polus:

```bash
bash scripts/smoke_test_linux.sh
```

Проверяются P=1/2/4 на сетке 80×80, совпадение с последовательным решением
по VTK и формат вывода. На Windows скрипт также работает из MSYS2/Git Bash;
при необходимости задайте `MPIEXEC` (например,
`MPIEXEC="/c/Program Files/Microsoft MPI/Bin/mpiexec.exe"`).

Ручной запуск:

```bash
mpiexec -n 4 ./bin/poisson_mpi 400 600 1e-8 /dev/null
```

## Полный набор на Polus

```bash
bash scripts/run_stage2_polus.sh
bjobs -a
```

Все 16 заданий ставятся только через `mpisubmit.pl -p P -t 1`. Матрица:
80×80 (P=1,2,4), 400×600 (P=1,2,4,8,16), 800×1200 (P=1,4,8,16,32), плюс
три последовательных базовых запуска. P=32 требует 32 свободных ядер; в
текущем комплекте job 1623828 прошёл на трёх узлах (4+18+10 слотов на
c3/c2/c4). Если ядер недостаточно, задание может остаться в PEND; снимать
его через `bkill` нельзя.

После завершения:

```bash
python3 scripts/check_logs_stage2.py
python3 scripts/generate_report_tables.py
python3 scripts/analyze_nodes.py            # otchet/table_nodes.md, узлы LSF
python3 scripts/plot_speedup_stage2.py      # otchet/speedup_stage2.pdf/.svg
python3 scripts/plot_solution3d.py --run 400 600   # otchet/solution3d.png (рис. 2)
python3 scripts/build_report_stage2.py     # pdflatex
```

На Windows:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\fetch_polus_logs_stage2.ps1
python scripts\check_logs_stage2.py
python scripts\generate_report_tables.py
python scripts\analyze_nodes.py
python scripts\plot_speedup_stage2.py
python scripts\plot_solution3d.py --run 400 600
python scripts\build_report_stage2.py
```

## Структура

- `src/mpi_solver.c` — декомпозиция, halo-обмены, PCG;
- `src/decompose.c` — разбиение сетки и `decompose_create_at`;
- `scripts/` — сборка, smoke-тест, постановка заданий, проверка логов,
  таблицы и отчёт;
- `logs/stage2_*.out/.err` — логи LSF (после запуска на Polus);
- `otchet/etap2_mpi_ru.md/.tex/.pdf` — отчёт;
- `otchet/speedup_stage2.pdf/.svg` — график ускорения MPI (официальное
  $T(P=1)/T(P)$ и справочное $T_{\mathrm{seq}}/T(P)$);
- `otchet/solution3d.png` — поверхность решения $u(x,y)$ для отчёта (рис. 2),
  строится скриптом `scripts/plot_solution3d.py` из VTK-файла;
- `提交说明.txt` — краткая инструкция по сдаче, проверке и составу архива.

## Важное замечание о локальном запуске

MS-MPI при числе рангов больше числа физических ядер использует активное
ожидание. На ноутбуке с 14 ядрами/20 потоками запуск P=32 выглядит как
зависание: 32 ранга конкурируют за 20 потоков, а не ждут сообщений.
Это не ошибка алгоритма; P=32 следует измерять на Polus на реальных ядрах.
Локально для проверки корректности используйте P≤8 (или P=16 при
необходимости) и не запускайте другие команды параллельно с MPI-заданием.
