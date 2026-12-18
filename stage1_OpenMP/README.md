# Вариант 16 — этап 1 (OpenMP)

**Студент:** Лю Чжичэнь, группа 601  
**Курс:** Суперкомпьютерное моделирование и технологии, Мокин А.Ю.

В архиве только **этап 1**: `poisson_seq` (сравнение) и `poisson_omp`. MPI, гибрид и декомпозиция **не входят**.

## Содержимое

| Папка / файл | Назначение |
|--------------|------------|
| `src/`, `include/` | Исходный код |
| `Makefile` | Сборка `bin/poisson_seq`, `bin/poisson_omp` |
| `otchet/` | Отчёт этапа 1: `etap1_openmp_ru.pdf`, `table1.md`, `speedup.svg`, `solution_seq_80.vtk`, сводка Polus; памятка `reproduce_commands.pdf` — команды, которыми получены табл. 1–3 |
| `scripts/` | Сборка/запуск на Polus, `md_to_pdf.py`, `build_reproduce_pdf.py`, `plot_speedup.py` |
| `logs/` | Копии `stage1_*.out` с Polus (по желанию) |
| `提交说明.txt` | Кратко: что сдавать (PDF + zip) |

Параметр fictitious domain: **ε = h²**, **h = max(h₁, h₂)** (см. задание Мокина).

## IBM Polus

Каталог на кластере (после загрузки): **`~/poisson_v16`**.

```bash
cd ~/poisson_v16
bash scripts/build_polus.sh
bash scripts/run_stage1_polus_full.sh              # 17 основных заданий, все через mpisubmit.pl
bash scripts/run_stage1_polus_full.sh --with-smt --force   # + серия C (16/32 нити):
                                                   # в текущем комплекте C уже DONE;
                                                   # если c1 unavailable, span можно
                                                   # уменьшить через bmod до 3 узлов
bash scripts/poll_smt.sh --watch                   # слежение за очередью (Ctrl+C — выход,
                                                   # задания остаются в LSF)
bash scripts/run_stage1_bsub_smt.sh                # 16/32 на ОДНОМ узле (bsub, не в зачёт):
                                                   # логи в logs_extra/, табл. 4 отчёта
```

Ждать завершения серии C удобно локально, не держа сессию на кластере: скрипт
опрашивает `bjobs -a` по ssh (журнал — `logs/wait_series_c.log`), а после того как
все задания серии C перейдут в DONE и на кластере появятся файлы
`logs/stage1_omp_{400_t16,800_t16,800_t32}.{out,err}`, сам скачивает логи,
проверяет их (`check_logs.py`) и с `-AutoBuild` пересобирает табл. 1–4, рис. 1,
PDF и итоговый zip. Задания при этом не снимаются: ожидание можно прервать
Ctrl+C в любой момент.

```powershell
powershell -File scripts/wait_series_c.ps1              # только дождаться и скачать логи
powershell -File scripts/wait_series_c.ps1 -AutoBuild    # + отчёт и zip
```

**Все задания ставятся только через `mpisubmit.pl`** — по правилам курса запуск,
поставленный через `bsub`, система не засчитывает. Используемые варианты:

| Случай | Постановка |
|--------|------------|
| последовательный `poisson_seq` | `mpisubmit.pl -p 1 -t 1 …` |
| **A.** OpenMP, 1–8 нитей | `mpisubmit.pl -p 1 -t N ./bin/poisson_omp …` |
| **B.** контроль: N ядер | `mpisubmit.pl -p N -t N ./scripts/omp_rank0.sh …` |

Серия **A** — официальная рекомендация Polus для чистого OpenMP
([node/254](http://hpc.cmc.msu.ru/node/254)): `-p 1 -t N`. Формально задание
занимает один слот, но нити не привязаны к одному ядру: ОС распределяет их по
ядрам узла, поэтому ускорение всё же есть (80×80 — до 1,43, 400×600 — до 2,66,
800×1200 — до 2,14), но меньше, чем в серии B с явно запрошенными ядрами.

Серия **B** — контрольная: `-p N -t N`, т.е. запрашивается N ядер и N нитей;
арифметику выполняет только `rank 0` (`scripts/omp_rank0.sh`), остальные ранги
сразу выходят, иначе N копий делили бы ядра и писали в один лог.

**Как получены точки 16 и 32 нитей (серия C).** `mpisubmit.pl` при `-t > 8` печатает
`#BSUB -n cores` (где `cores = p·⌈t/8⌉`) и `#BSUB -R span[ptile=⌈cores/4⌉]`, а
также требует, чтобы `-p` было кратно 4. Поэтому задание `-p 4 -t 16`
превращается в `-n 8` + `span[ptile=2]`, т.е. требует **4 узла LSF**, а
`-p 4 -t 32` — тоже 4 узла (`span[ptile=4]`). В ноябре 2026 на Polus были
доступны не более трёх узлов: `polus-c1` — unavail, `polus-c2`, `polus-c3` и
`polus-c4` — ok. Поэтому задания 1621235–1621237 и 1621259–1621261 сначала
стояли в PEND с причиной `Not enough hosts to meet the job's spanning
requirement`. Для jobs 1621259–1621261 21.11.2026 span был уменьшен через
`bmod` (16 нитей — `span[ptile=3]`, 32 нити — `span[ptile=6]`), чтобы
использовать три доступных узла; число ядер `-n` и число нитей не изменились.
Все три задания завершились (`DONE`), результаты:
400×600 / 16 нитей — 1,5461 с (Sp = 9,105), 800×1200 / 16 нитей — 12,9200 с
(Sp = 6,277), 800×1200 / 32 нити — 10,1159 с (Sp = 8,017).

Постановка серии C —
`--with-smt` (проверяет `bhosts`) или
`--with-smt --force` (ставит заранее, не проверяя `bhosts`, — задание просто
ждёт в очереди); состояние — `bash scripts/poll_smt.sh --watch`. После
завершения логи `logs/stage1_omp_*_t16/t32.out` подхватываются сами:
`python scripts/generate_report_tables.py && python scripts/plot_speedup_pdf.py`.

Дополнительно те же 16 и 32 нити измерены на **одном** узле, как в
node/254 (`-R "span[hosts=1]"`, причём `-n` там считается как `[N/8]+1`, т.е. 3
для 16 нитей и 5 для 32; либо `affinity[core(N)]` + `launchOpenMP.py`):
`bash scripts/run_stage1_bsub_smt.sh`. Это возможно только через `bsub`, а
задания, поставленные через `bsub`, система курса не засчитывает (проверено
28.10.2026), поэтому их логи лежат в отдельном каталоге `logs_extra/`, они
приведены в §4.4 и табл. 4 отчёта как дополнительный материал и в комплект
`stage1_*` не входят.

Эти задания (1621276–1621278, все `DONE`, узел `polus-c2`, 15.11.2026 09:41)
дали: 16 нитей на 3 ядрах — 2,6533 с на 400×600 (Sp = 5,31) и 19,2149 с на
800×1200 (Sp = 4,22); 32 нити на 5 ядрах — 14,8235 с (Sp = 5,47), т.е. +30 %
к 16 нитям при росте числа ядер в 1,67 раза.
Вывод: на одном узле 16/32 нитей упираются в число выделенных ядер; серия C
на трёх доступных узлах даёт существенно большее ускорение (Sp = 6,28–9,11).

Каждое задание пишет `logs/stage1_<tag>.out` и `.err` (один запуск на файл;
прежние логи скрипт переносит в `logs/prev_<дата>/`). Проверка комплекта:

```bash
bash scripts/check_logs.sh          # на кластере, после bjobs DONE
bash scripts/check_logs.sh --extra  # дополнительный комплект logs_extra/ (bsub)
python scripts/check_logs.py        # на Windows, после скачивания
python scripts/check_logs.py --extra
```

Скачать логи на свой ПК:

```powershell
powershell -File scripts/fetch_polus_logs.ps1     # в logs\ (старые — в logs\prev_*)
powershell -File scripts/fetch_polus_logs.ps1 -Extra   # в logs_extra\ (bsub, §4.4)
```

Если `scp`/`sftp` зависает после аутентификации (на одной из машин так и было),
логи качаются по ssh: файл кодируется на кластере в base64, локально
декодируется побайтово, соединение при обрыве повторяется —

```powershell
powershell -File scripts/fetch_logs_over_ssh.ps1       # logs\
powershell -File scripts/fetch_logs_over_ssh.ps1 -Dir poisson_v16/logs_extra -Local logs_extra
```

`check_logs.py` проверяет по каждому файлу: наличие строки
`automaticly created by mpisubmit.pl`, сетку, число нитей, `δ < 1e-8` и пустой
`.err`; при проблемах печатает причину и возвращает код 1. В режиме `--extra`
проверяется `logs_extra/` (там `bsub`-задания, поэтому строка `mpisubmit.pl` не
требуется), а отсутствие незавершённой серии C не считается ошибкой — она
показывается как «в очереди». В текущем комплекте C уже 3/3.

## Отчёт и график ускорения

Исходники отчёта: `otchet/etap1_openmp_ru.md` (markdown) и `otchet/etap1_openmp_ru.tex`
(LaTeX, из него собирается сдаваемый PDF). Таблицы 1, 2, 3, 4 и §7 обновляются из
`logs/` (а табл. 4 — из `logs_extra/`) скриптом `python scripts/generate_report_tables.py`:
он переписывает блоки в `otchet/etap1_openmp_ru.md`, пишет `otchet/table1.md` и
фрагменты `otchet/generated_table1.tex`, `generated_table2.tex`,
`generated_table3.tex`, `generated_table4.tex` для LaTeX-версии.

Полная сборка PDF (таблицы + оба рисунка + два прохода `pdflatex`):

```bash
python scripts/build_report_latex.py       # otchet/etap1_openmp_ru.pdf
```

Отдельные шаги, если нужно обновить только часть:

```bash
python scripts/generate_report_tables.py   # таблицы 1, 2, 3 и 4, §7 (logs/, logs_extra/)
python scripts/plot_speedup_pdf.py         # otchet/speedup.pdf — рисунок для LaTeX
python scripts/plot_speedup.py             # otchet/speedup.svg — рисунок для .md
python scripts/md_to_pdf.py                # otchet/etap1_openmp_ru_md.pdf (запасной вариант,
                                           # LaTeX-PDF etap1_openmp_ru.pdf не перезаписывает)
python scripts/build_reproduce_pdf.py      # otchet/reproduce_commands.pdf — памятка для преподавателя:
                                           # какие именно команды mpisubmit.pl дают табл. 1–3
```

Если части логов нет, ничего не падает: в таблицах остаётся пометка о пропуске
(табл. 3 при полном отсутствии серии B не печатается; пустой `logs_extra/` даёт
в табл. 4 строку «доп. эксперимент не запускался»), а на графике рисуются
только сетки, где есть хотя бы две точки; `Sp` каждой строки считается от
последовательного времени на той же сетке. Недостающие точки 16/32 нитей
(серия C) тоже не ошибка — они появляются автоматически после скачивания логов.

Для сдачи этапа 1: **PDF** + **zip** всего проекта (см. `提交说明.txt`); пошаговый
список действий и запретов — `CHECKLIST.md`. Итоговый отчёт по всему практикуму сдаётся позже; на этапе преподу группы показывают материалы этапа (таблица 1, график Sp, логи Polus).

## Локально (MSYS2 / Linux)

```bash
make seq omp
./bin/poisson_seq 80 80 1e-8 solution_seq.vtk
./bin/poisson_omp 80 80 1e-8 4 solution_omp.vtk
```

Windows: `mingw32-make seq omp`, затем `bin\poisson_seq.exe` / `bin\poisson_omp.exe`.

В zip для сдачи **не кладите** `bin/`, кэши IDE (`.cache`, `.vscode`).

## Демонстрация на Windows (локально)

```powershell
mingw32-make seq omp                        # Release (-O3); цели `dbg` — сборка с -O0 -g
.\bin\poisson_seq.exe 80 80 1e-8 solution_seq.vtk
.\bin\poisson_omp.exe 80 80 1e-8 4 solution_omp.vtk
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\demo_local.ps1
```

`scripts\demo_local.ps1` собирает проект, прогоняет seq на 20×20/40×40/80×80 и
OpenMP на 80×80 с 1/4/8 нитями (берётся лучшее из 3 запусков), печатает таблицу
`solve_time` и `Sp` (относительно seq 80×80), а затем для каждого числа нитей
печатает отклонение от последовательного решения (`max |u_seq − u_omp|` по VTK):
при 1 нити оно равно нулю бит-в-бит, при 4 и 8 нитях — порядка 10⁻⁸ (разница
только за счёт порядка суммирования в OpenMP-редукции). VTK пишутся в `%TEMP%`.

Проверка на кластере/Linux: `bash scripts/smoke_test_linux.sh` — собирает проект с
нуля, прогоняет те же случаи, что и `scripts/run_stage1_polus_full.sh`, и проверяет
коды возврата, сходимость (`delta < 1e-8`), формат вывода и совпадение
последовательного и OpenMP-решения (`max |u_seq − u_omp| < 1e-5` на 80×80).
Скрипт печатает `ok/FAIL` по каждому пункту и завершается с ненулевым кодом,
если что-то не так.

Печатная «шпаргалка» для показа этапа: `python scripts/make_demo_docx.py` собирает
`Polus演示流程.docx` — пошаговый сценарий демонстрации работы на Polus: проверка
за 30 минут до показа, команды `build_polus.sh` / `mpisubmit.pl` / `bjobs` /
`check_logs.sh`, тайминг на 8–10 минут, ответы на вопросы преподавателя и план
на случай очереди или обрыва VPN. Нужен пакет `python-docx`; все команды в
документе взяты из реальных скриптов проекта.

Для показа «с листа» есть короткая версия: `python scripts/make_demo_docx_simple.py`
собирает `Polus演示说明书-简单版.docx` — те же 11 действий, но каждая команда
разобрана по кусочкам (`mpisubmit.pl`, `-p`, `-t`, `-w`, `--stdout`, `--` …)
простым языком, плюс таблица «что делать, если …» и страница «запомнить только
эти 4 команды». Тоже требует `python-docx`.

В VS Code (каталог `.vscode/`): `Ctrl+Shift+B` — задача `build`;
`Ctrl+Shift+P` → «Tasks: Run Task» для `build (debug)` / `clean` /
`run: seq 80x80` / `run: omp 80x80 4 threads` / `demo: speedup table`;
`F5` — отладка `poisson_seq_dbg` / `poisson_omp_dbg` через gdb из MSYS2 UCRT64.

Замечание про ускорение: при 80×80 в цикле CG всего 5 параллельных областей по
~6600 элементов на итерацию, а часть векторных операций пока последовательна,
поэтому накладные расходы libgomp (~30 мкс на барьер) сравнимы с полезной
работой и локальный `Sp` может быть меньше 1. Эталонные замеры этапа 1 — на
Polus (`logs/stage1_*.out`); таблицы 1 и 2 и график ускорения строятся из них
скриптами (`generate_report_tables.py`, `plot_speedup.py`).

Архив для сдачи: `powershell -NoProfile -ExecutionPolicy Bypass -File scripts\make_zip.ps1`
(исключает `bin/`, `.vscode/`, `.cache/`, `.git/`, `*.exe`, `*.o`, `logs/prev_*/`,
`__pycache__`, `otchet/*.aux|*.log|*_md.*`, `compile_commands.json` и локальные
`*.vtk` в корне; имена внутри архива — со стандартным разделителем `/`, так что
zip корректно распаковывается и на Linux).
