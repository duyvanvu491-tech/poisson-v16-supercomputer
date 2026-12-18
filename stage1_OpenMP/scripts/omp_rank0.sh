#!/bin/bash
# Обёртка для контрольных заданий mpisubmit.pl -p N -t N (N выделенных ядер).
#
# mpisubmit.pl (http://hpc.cmc.msu.ru/node/243) по -p запрашивает N MPI-процессов,
# т.е. N ядер, а по -t задаёт OMP_NUM_THREADS. Программа чисто OpenMP, поэтому
# считает только rank 0, а остальные ранги сразу выходят: иначе N копий печатали
# бы в один лог и делили бы между собой выделенные ядра.
#
# Командную строку формирует сам mpisubmit.pl, например:
#   OMP_NUM_THREADS=8 mpiexec ./scripts/omp_rank0.sh 400 600 1e-8 8 /dev/null
set -uo pipefail

cd "$(dirname "$0")/.."
mkdir -p logs

threads="${4:-1}"
# mpisubmit.pl сам экспортирует OMP_NUM_THREADS, здесь дублируем для надёжности.
# OMP_PROC_BIND/OMP_PLACES не задаём: пусть libgomp сам разложит нити по доступным
# ядрам узла (жёсткая привязка к номерам ядер на Polus только мешает).
export OMP_NUM_THREADS="$threads"

# Spectrum MPI / Open MPI / PMIx выставляют разные переменные с номером ранга.
rank="${OMPI_COMM_WORLD_RANK:-${PMIX_RANK:-${PMI_RANK:-${MPI_LOCALRANKID:-${MP_CHILD:-${AL_PROGRESS_RANK:-0}}}}}}"

cores_all="$(nproc --all 2>/dev/null || nproc 2>/dev/null || echo 1)"
mask="$(taskset -cp $$ 2>/dev/null | sed 's/.*: //')"

printf 'rank=%s host=%s OMP_NUM_THREADS=%s cores_total=%s mask=%s args=%s\n' \
  "$rank" "$(hostname)" "$OMP_NUM_THREADS" "$cores_all" "$mask" "$*" \
  >> "logs/rank.log"

if [ "$rank" != "0" ]; then
  exit 0
fi

# mpiexec (Spectrum MPI) привязывает каждый ранг к одному ядру, а для OpenMP этого
# мало: N нитей оказались бы в одном ядре (на Polus -p 1 -t 8 даёт ≈16 с против
# ≈7 с у последовательной версии). Задание уже получило ровно N ядер по -p, а
# число нитей равно OMP_NUM_THREADS, поэтому расширяем маску rank 0 до всех ядер
# узла — фактическое число нитей остаётся прежним и не превышает выделенных ядер.
if command -v taskset >/dev/null 2>&1; then
  taskset -cp "0-$((cores_all - 1))" $$ >/dev/null 2>&1 || true
fi

# Диагностическая строка попадает в logs/<tag>.out после «The output (if any)
# follows:» и служит доказательством того, сколько ядер реально видит rank 0.
echo "rank=0 cores_total=${cores_all} mask_before=${mask}" \
     "mask_after=$(taskset -cp $$ 2>/dev/null | sed 's/.*: //')" \
     "nproc=$(nproc 2>/dev/null || echo '?')"

exec ./bin/poisson_omp "$@"
