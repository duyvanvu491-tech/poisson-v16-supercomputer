#!/bin/bash
# Дополнительный эксперимент: 16/32 OpenMP-нити на ОДНОМ узле (вариант bsub).
#
# Зачем. Штатная постановка на курсе -- mpisubmit.pl, но при -t > 8 он печатает
#   #BSUB -n cores              (cores = p * ceil(t/8))
#   #BSUB -R span[ptile=ceil(cores/4)]
# и требует, чтобы -p было кратно 4, поэтому задание -p 4 -t 16/32 занимает
# ЧЕТЫРЕ узла LSF (подробности -- в шапке scripts/run_stage1_polus_full.sh).
# Пока на Polus доступно меньше четырёх узлов, измерить 16/32 нити можно только
# постановкой на один узел по node/254:
#   * -R "span[hosts=1]" и -n = [N/8]+1  -->  3 ядра на 16 нитей, 5 на 32;
#   * либо -R "affinity[core(N)]" + launchOpenMP.py (нити прибиты к N ядрам,
#     N <= 20 -- по числу ядер узла).
#
# ВАЖНО: задания, поставленные через bsub, система курса НЕ засчитывает
# (проверено 28.10.2026, задания 1606684-1606701). Поэтому этот скрипт --
# только дополнительный эксперимент: логи пишутся в logs_extra/, а не в logs/,
# и в отчёте идут отдельной таблицей (§4.4), а не в основном комплекте.
#
# Использование (на Polus, из ~/poisson_v16):
#   bash scripts/build_polus.sh
#   bash scripts/run_stage1_bsub_smt.sh              # 3 задания span[hosts=1]
#   bash scripts/run_stage1_bsub_smt.sh --affinity   # + 400x600 t16 на 16 ядрах
#   bash scripts/run_stage1_bsub_smt.sh --dry-run    # только показать .lsf
set -euo pipefail
cd "$(dirname "$0")/.."

WITH_AFFINITY=0
DRY=0
for arg in "$@"; do
  case "$arg" in
    --affinity) WITH_AFFINITY=1 ;;
    --dry-run) DRY=1 ;;
    -h|--help) awk 'NR>1 && /^set -euo/{exit} NR>1{print}' "$0"; exit 0 ;;
    *) echo "Неизвестный аргумент: $arg (поддерживаются --affinity и --dry-run)" >&2; exit 2 ;;
  esac
done

mkdir -p logs_extra
STAMP="$(date +%Y%m%d_%H%M%S)"
SUB_LOG="logs_extra/submit_${STAMP}.log"
EXE=./bin/poisson_omp
# Путь из node/254; можно переопределить: LAUNCH_OMP=... bash scripts/run_stage1_bsub_smt.sh --affinity
LAUNCH_OMP="${LAUNCH_OMP:-/polusfs/lsf/openmp/launchOpenMP.py}"
WALL=00:30
submitted=0

if [[ ! -x "$EXE" ]]; then
  echo "!! нет $EXE -- сначала bash scripts/build_polus.sh" >&2
fi

# gen <tag> <threads> <cores> <M> <N> [1 -- вариант affinity[core(cores)]]
gen() {
  local tag="$1" th="$2" cores="$3" M="$4" N="$5" affinity="${6:-0}"
  local lsf="logs_extra/${tag}.lsf"
  local res="#BSUB -R \"span[hosts=1]\""
  local runner="$EXE"
  if (( affinity )); then
    res="#BSUB -R \"affinity[core(${cores})]\""
    runner="$LAUNCH_OMP $EXE"
  fi
  cat > "$lsf" <<EOF
#BSUB -J ${tag}
#BSUB -W ${WALL}
#BSUB -n ${cores}
${res}
#BSUB -o logs_extra/${tag}.out
#BSUB -e logs_extra/${tag}.err
export OMP_NUM_THREADS=${th}
${runner} ${M} ${N} 1e-8 ${th} /dev/null
EOF
  if (( DRY )); then
    echo "--- logs_extra/${tag}.lsf"
    cat "$lsf"
    return 0
  fi
  local resp
  if ! resp=$(bsub < "$lsf" 2>&1); then
    echo "FAIL  bsub отклонил ${tag}:" | tee -a "$SUB_LOG"
    echo "$resp" | tee -a "$SUB_LOG"
    return 1
  fi
  echo "--- ${tag}: ${resp}" | tee -a "$SUB_LOG"
  submitted=$((submitted + 1))
}

# -n = [N/8]+1 и span[hosts=1] -- ровно как в node/254 для одного узла.
gen stage1_bsub_400_t16 16 3 400 600
gen stage1_bsub_800_t16 16 3 800 1200
gen stage1_bsub_800_t32 32 5 800 1200
if (( WITH_AFFINITY )); then
  # Контроль: 16 нитей прибиты к 16 ядрам (максимум -- 20 ядер узла Polus).
  gen stage1_bsub_400_c16 16 16 400 600 1
fi

echo
if (( DRY )); then
  echo "(--dry-run: задания не поставлены; файлы .lsf выше)"
  exit 0
fi
echo "Поставлено через bsub: ${submitted} (logs_extra/, курсом не засчитывается)"
echo "Лог постановки: ${SUB_LOG}"
echo "Состояние: bjobs -a -w     Логи: logs_extra/stage1_bsub_*.out"
echo "Скачать (Windows): powershell -File scripts/fetch_polus_logs.ps1 -Extra"
echo "Проверить: python scripts/check_logs.py --extra"
