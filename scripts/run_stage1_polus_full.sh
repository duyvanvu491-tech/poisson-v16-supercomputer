#!/bin/bash
# Этап 1 (OpenMP): полный набор заданий на IBM Polus.
#
# ВАЖНО: по требованию преподавателя ВСЕ задания ставятся только через mpisubmit.pl.
# При постановке через bsub система курса не видит запусков («иначе система
# считает, что запусков не было»), и этап не засчитывается.
#
# mpisubmit.pl (http://hpc.cmc.msu.ru/node/243):
#   -p  число MPI-процессов, т.е. число выделяемых ядер (LSF -n)
#   -t  число OpenMP-нитей на процесс (mpisubmit сам экспортирует OMP_NUM_THREADS)
#   -w  лимит времени.
#
# Три серии OpenMP (все — только через mpisubmit.pl):
#   A. Официальная рекомендация Polus для чистого OpenMP (node/254): -p 1 -t N.
#      Формально задание занимает один слот, но нити не привязаны к одному ядру:
#      ОС распределяет их по ядрам узла, поэтому ускорение всё же есть (§4 отчёта).
#   B. Контрольный эксперимент: -p N -t N, т.е. запрашиваем N ядер и N нитей.
#      Считает только rank 0 (scripts/omp_rank0.sh), остальные ранги выходят
#      сразу. Показывает реальную эффективность OpenMP на N выделенных ядрах.
#   C. 16 и 32 нити в комплект НЕ входят. При -t > 8 mpisubmit.pl (см. его
#      исходник, /usr/local/bin/mpisubmit.pl) печатает
#        #BSUB -n cores          (cores = p * ceil(t/8))
#        #BSUB -R span[ptile=ceil(cores/4)]
#      и требует, чтобы -p было кратно 4. Значит, задание с -t 16/32 всегда
#      требует 4 узла LSF: например -p 4 -t 16 -> -n 8, span[ptile=2] -> 4 узла.
#      В ноябре 2026 на Polus одновременно доступны не более трёх узлов:
#      polus-c1 — unavail, а c2/c3/c4 — ok. Поэтому задания -p 4 -t 16/32
#      остаются в PEND с причиной «Not enough hosts to meet the job's
#      spanning requirement» (jobs 1621235-1621237 и 1621259-1621261
#      ждут восстановления c1; bkill не делать — они стартуют сами).
#      Режим --with-smt оставлен на случай, когда в LSF доступны 4 узла:
#      он ставит только эти три задания и не перезапускает прежние 17.
#      Если 4 узлов пока нет, задания можно поставить заранее (--with-smt
#      --force): они будут ждать в PEND и стартуют сами, как только узлы
#      освободятся, -- поэтому их НЕЛЬЗЯ снимать через bkill (так уже было
#      потеряно время в 11.2026). Слежение: bash scripts/poll_smt.sh --watch.
#
# Постановка строго на одном узле по node/254 (-R "span[hosts=1]", причём
# -n = [N/8] + 1, т.е. 3 для 16 нитей и 5 для 32; либо affinity[core(N)] +
# launchOpenMP.py) возможна только через bsub, а задания, поставленные через
# bsub, система курса не засчитывает (проверено 28.10.2026). Поэтому такие
# задания — только дополнительный эксперимент: их ставит отдельный скрипт
# scripts/run_stage1_bsub_smt.sh, логи идут в logs_extra/ и в комплект
# stage1_* не входят.
#
# Использование:
#   bash scripts/run_stage1_polus_full.sh             # все 17 заданий
#   bash scripts/run_stage1_polus_full.sh --with-smt  # только 3 задания с 16/32
#                                                     # нитями; прежние логи и
#                                                     # Job ID остаются на месте
#   bash scripts/run_stage1_polus_full.sh --with-smt --force
#                                                     # то же без проверки bhosts:
#                                                     # задания остаются в PEND и
#                                                     # стартуют сами, когда в LSF
#                                                     # появятся 4 узла
#
# ВАЖНО: задания серии C, стоящие в PEND, НЕ снимать через bkill -- они
# начнутся автоматически. Слежение: bash scripts/poll_smt.sh --watch
set -euo pipefail

WITH_SMT=0
FORCE=0
for arg in "$@"; do
  case "$arg" in
    --with-smt) WITH_SMT=1 ;;
    --force) FORCE=1 ;;
    -h|--help) awk 'NR>1 && /^set -euo/{exit} NR>1{print}' "$0"; exit 0 ;;
    *) echo "Неизвестный аргумент: $arg (поддерживаются --with-smt и --force)" >&2; exit 2 ;;
  esac
done
if (( FORCE && ! WITH_SMT )); then
  echo "--force имеет смысл только вместе с --with-smt" >&2
  exit 2
fi

cd "$(dirname "$0")/.."

mkdir -p logs

STAMP="$(date +%Y%m%d_%H%M%S)"
SUBMIT_LOG="logs/submit_${STAMP}.log"
submitted=0

echo "=== build ==="
bash scripts/build_polus.sh

# mpisubmit.pl требует права на исполнение у запускаемого файла.
chmod +x scripts/omp_rank0.sh 2>/dev/null || true

# В каждом stage1_*.out должен быть заголовок ровно одного задания, поэтому логи
# прошлых запусков не дописываем, а убираем в logs/prev_<дата>/.
# logs/rank.log пишет только контрольная серия B и под шаблон не подпадает,
# поэтому при nullglob он остаётся в массиве, даже если файла ещё нет; отбираем
# только реально существующие файлы -- иначе mv упадёт и set -e оборвёт скрипт
# до первого задания (так и случилось при первом запуске).
if (( ! WITH_SMT )); then
  shopt -s nullglob
  old=(logs/stage1_*.out logs/stage1_*.err logs/probe_*.out logs/probe_*.err logs/rank.log)
  shopt -u nullglob
  existing=()
  if (( ${#old[@]} )); then
    for f in "${old[@]}"; do
      if [[ -e "$f" ]]; then existing+=("$f"); fi
    done
  fi
  if (( ${#existing[@]} )); then
    prev="logs/prev_${STAMP}"
    mkdir -p "$prev"
    mv "${existing[@]}" "$prev"/
    echo "old logs moved to ${prev}/"
  fi
else
  echo "--with-smt: логи прежних заданий не переносим (${STAMP})"
fi

# submit <tag> <exec> <-p> <-t> <wall> [аргументы программы...]
submit() {
  local tag="$1" exe="$2" p="$3" t="$4" wall="$5"
  shift 5
  local out="logs/${tag}.out" err="logs/${tag}.err"
  echo "--- ${tag}: mpisubmit.pl -p ${p} -t ${t} -w ${wall} ${exe} $*" \
    | tee -a "$SUBMIT_LOG"
  local resp
  # mpisubmit.pl ждёт аргументы программы только после «--»
  # (mpisubmit.pl -w 00:15 -p 32 a.out -- 0.01), иначе они трактуются как его
  # собственные опции.
  if ! resp=$(mpisubmit.pl -p "$p" -t "$t" -w "$wall" \
                --stdout "$out" --stderr "$err" "$exe" -- "$@" 2>&1); then
    echo "FAIL  mpisubmit.pl отклонил ${tag}:" | tee -a "$SUBMIT_LOG"
    echo "$resp" | tee -a "$SUBMIT_LOG"
    return 1
  fi
  echo "$resp" | tee -a "$SUBMIT_LOG"
  submitted=$((submitted + 1))
}

# A. Официальная рекомендация Polus для чистого OpenMP: 1 ядро, N нитей.
submit_omp() { # submit_omp <tag> <M> <N> <threads> <wall>
  local tag="$1" M="$2" N="$3" th="$4" wall="${5:-00:15}"
  submit "$tag" ./bin/poisson_omp 1 "$th" "$wall" "$M" "$N" 1e-8 "$th" /dev/null
}

# B. Контроль: запрашиваем N ядер (LSF -n N) и N нитей, считает только rank 0.
submit_cores() { # submit_cores <tag> <M> <N> <cores> <wall>
  local tag="$1" M="$2" N="$3" c="$4" wall="${5:-00:15}"
  submit "$tag" ./scripts/omp_rank0.sh "$c" "$c" "$wall" "$M" "$N" 1e-8 "$c" /dev/null
}

# C. 16/32 нити: -p 4 -t N — минимально допустимое значение при -t > 8.
# ВНИМАНИЕ: такое задание требует 4 узла LSF (span[ptile=ceil(cores/4)]),
# поэтому на кластере с тремя доступными узлами оно остаётся в PEND навсегда.
# Ставится только по явному запросу --with-smt.
submit_smt() { # submit_smt <tag> <M> <N> <threads> [wall]
  local tag="$1" M="$2" N="$3" th="$4" wall="${5:-00:30}"
  submit "$tag" ./scripts/omp_rank0.sh 4 "$th" "$wall" "$M" "$N" 1e-8 "$th" /dev/null
}

# Три задания серии C — их же ставит режим --with-smt.
submit_smt_set() {
  submit_smt stage1_omp_400_t16 400 600 16 00:30
  submit_smt stage1_omp_800_t16 800 1200 16 00:30
  submit_smt stage1_omp_800_t32 800 1200 32 00:30
}

submit_seq() { # submit_seq <tag> <M> <N> [vtk] [wall]
  local tag="$1" M="$2" N="$3" vtk="${4:-/dev/null}" wall="${5:-00:15}"
  submit "$tag" ./bin/poisson_seq 1 1 "$wall" "$M" "$N" 1e-8 "$vtk"
}

# Число вычислительных узлов Polus в состоянии ok (login-узел polus-ib не
# считаем: он не входит в тип local, по которому LSF выбирает хосты).
have_hosts() {
  bhosts 2>/dev/null | awk '$1 ~ /^polus-c[0-9]+$/ && $2 == "ok" {n++} END {print n+0}'
}

# --with-smt: 17 заданий не перезапускаем (их Job ID и логи уже в отчёте),
# ставим только 16/32 нити — и только если в LSF реально доступны 4 узла.
if (( WITH_SMT )); then
  hosts=$(have_hosts)
  echo "bhosts: узлов polus-c* в состоянии ok = ${hosts} (для -t 16/32 нужно 4)"
  if (( hosts < 4 )); then
    if (( FORCE )); then
      echo "!! ВНИМАНИЕ: узлов ${hosts} < 4. Задания будут поставлены и останутся"
      echo "!! в PEND («Not enough hosts ...») до появления 4 узлов. НЕ снимайте"
      echo "!! их через bkill: они начнутся сами. Слежение: bash scripts/poll_smt.sh --watch"
    else
      echo "Отказ: при -t > 8 mpisubmit.pl формирует span[ptile=ceil(cores/4)] и" >&2
      echo "требует -p кратно 4, поэтому задания -p 4 -t 16/32 занимают 4 узла LSF." >&2
      echo "Сейчас доступно ${hosts}. Задания НЕ поставлены. Варианты:" >&2
      echo "  1) подождать, пока освободятся 4 узла (bhosts), и повторить;" >&2
      echo "  2) поставить в очередь заранее:  ... --with-smt --force" >&2
      echo "     (задания будут ждать в PEND и стартуют сами; не снимать!);" >&2
      echo "  3) данные 16/32 нитей на ОДНОМ узле (bsub, курсом не засчитывается):" >&2
      echo "     bash scripts/run_stage1_bsub_smt.sh" >&2
      exit 3
    fi
  fi
  echo "=== C. только 16/32 нити: -p 4 -t N (нужны 4 узла LSF) ==="
  submit_smt_set
  echo
  echo "Поставлено заданий через mpisubmit.pl: ${submitted} (ожидается 3: 400x600 t16, 800x1200 t16, 800x1200 t32)"
  echo "Проверка очереди: bjobs -a — если в PEND_REASON написано"
  echo "«Not enough hosts to meet the job's spanning requirement», задания ждут"
  echo "4 узла. НЕ снимайте их через bkill: они начнутся автоматически."
  echo "Слежение: bash scripts/poll_smt.sh --watch"
  echo "Лог постановки: ${SUBMIT_LOG}"
  echo "После DONE: bash scripts/check_logs.sh   (на Windows: python scripts/check_logs.py)"
  echo "Затем скачать логи: powershell -File scripts/fetch_polus_logs.ps1"
  exit 0
fi

echo "=== последовательная версия: 20, 40, 80, 400x600, 800x1200 ==="
submit_seq stage1_seq_20 20 20 /dev/null 00:15
submit_seq stage1_seq_40 40 40 /dev/null 00:15
submit_seq stage1_seq_80 80 80 solution_seq_80.vtk 00:15
submit_seq stage1_seq_400 400 600 /dev/null 00:30
submit_seq stage1_seq_800 800 1200 /dev/null 00:30

echo "=== A. OpenMP по node/254 (-p 1 -t N): 80x80, 1/4/8 нитей ==="
submit_omp stage1_omp_t1 80 80 1 00:15
submit_omp stage1_omp_t4 80 80 4 00:15
submit_omp stage1_omp_t8 80 80 8 00:15

echo "=== A. 400x600: 2, 4, 8 нитей ==="
submit_omp stage1_omp_400_t2 400 600 2 00:30
submit_omp stage1_omp_400_t4 400 600 4 00:30
submit_omp stage1_omp_400_t8 400 600 8 00:30

echo "=== A. 800x1200: 2, 4, 8 нитей ==="
submit_omp stage1_omp_800_t2 800 1200 2 00:30
submit_omp stage1_omp_800_t4 800 1200 4 00:30
submit_omp stage1_omp_800_t8 800 1200 8 00:30

echo "=== B. Контроль: -p N -t N (N выделенных ядер), считает только rank 0 ==="
submit_cores stage1_core_400_t4 400 600 4 00:30
submit_cores stage1_core_400_t8 400 600 8 00:30
submit_cores stage1_core_800_t8 800 1200 8 00:30

echo
echo "Поставлено заданий через mpisubmit.pl: ${submitted} (ожидается 17: 5 seq + 9 A + 3 B)"
echo "Лог постановки: ${SUBMIT_LOG}"
echo "После DONE: bash scripts/check_logs.sh   (на Windows: python scripts/check_logs.py)"
echo "Затем скачать логи: powershell -File scripts/fetch_polus_logs.ps1"
