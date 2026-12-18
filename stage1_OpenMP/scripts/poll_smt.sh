#!/bin/bash
# Слежение за тремя заданиями серии C (16/32 нити, -p 4, mpisubmit.pl).
#
# Задания НЕ снимаются: пока в LSF нет четырёх узлов, они стоят в PEND с
# причиной «Not enough hosts to meet the job's spanning requirement» и
# стартуют сами, как только четыре узла освободятся. Снимать их через bkill
# нельзя -- так в 11.2026 было потеряно время (jobs 1621235-1621237).
#
# Использование (на Polus, из ~/poisson_v16):
#   bash scripts/poll_smt.sh              # один снимок bhosts/bjobs
#   bash scripts/poll_smt.sh --watch      # опрос каждые 600 с до завершения
#   bash scripts/poll_smt.sh --watch 300  # интервал 300 с
set -uo pipefail
cd "$(dirname "$0")/.."
mkdir -p logs
LOG=logs/smt_poll.log
WATCH=0
INTERVAL=600
for arg in "$@"; do
  case "$arg" in
    --watch) WATCH=1 ;;
    -h|--help) awk 'NR>1 && /^set -u/{exit} NR>1{print}' "$0"; exit 0 ;;
    *[!0-9]*) echo "Неизвестный аргумент: $arg (--watch [секунды])" >&2; exit 2 ;;
    *) INTERVAL="$arg" ;;
  esac
done

# Имена заданий в LSF -- это командная строка (mpisubmit.pl пишет её в -J),
# поэтому ищем по аргументам программы, а не по имени файла лога.
TAGS=(stage1_omp_400_t16 stage1_omp_800_t16 stage1_omp_800_t32)
PATS=("400 600 1e-8 16 /dev/null" "800 1200 1e-8 16 /dev/null" "800 1200 1e-8 32 /dev/null")

report() {
  {
    echo "=== $(date '+%F %T') ==="
    bhosts 2>/dev/null | awk '$1 ~ /^polus-c[0-9]+$/ {print "  bhosts " $1 " " $2}' || true
    # `bjobs -o "…"` поддерживается не всеми версиями LSF: на Polus (2026)
    # такой вызов молча печатает пустоту. Поэтому берём формат по умолчанию
    # (JOBID USER STAT QUEUE ... JOB_NAME): STAT — третье поле, а имя задания
    # у mpisubmit.pl — это командная строка, по ней и ищем (см. PATS).
    bjobs -a -w 2>/dev/null | awk 'NR==1 || /\/dev\/null/' || true
  } | tee -a "$LOG"
}

# Возвращает 0, когда все три задания уже завершены (DONE) и есть логи.
status() {
  local out line st pend=0 run=0 done=0 gone=0 i
  out=$(bjobs -a -w 2>/dev/null || true)
  for i in "${!TAGS[@]}"; do
    line=$(printf '%s\n' "$out" | grep -F -- "${PATS[$i]}" | head -1 || true)
    if [[ -z "$line" ]]; then
      if [[ -f "logs/${TAGS[$i]}.out" ]]; then
        done=$((done + 1))
      else
        gone=$((gone + 1))
      fi
      continue
    fi
    st=$(printf '%s\n' "$line" | awk '{print $3}')
    case "$st" in
      PEND) pend=$((pend + 1)) ;;
      RUN|SSUSP|USUSP|PSUSP) run=$((run + 1)) ;;
      DONE) done=$((done + 1)) ;;
      *) gone=$((gone + 1)) ;;
    esac
  done
  echo "Итог: PEND=${pend} RUN=${run} DONE=${done} нет_в_очереди=${gone} (всего ${#TAGS[@]})"
  if (( pend > 0 && run == 0 )); then
    echo "Подсказка: PEND с «Not enough hosts ...» = ждём 4-й узел; это нормально,"
    echo "задания начнутся сами. bkill НЕ нужен."
  fi
  (( done == ${#TAGS[@]} ))
}

report
if (( ! WATCH )); then
  status
  exit 0
fi

while true; do
  if status; then
    echo "Все три задания завершены. Скачать логи:"
    echo "  powershell -File scripts/fetch_polus_logs.ps1   (Windows)"
    break
  fi
  echo "Следующая проверка через ${INTERVAL} с (Ctrl+C -- выйти, задания остаются в очереди)"
  sleep "$INTERVAL"
  report
done
