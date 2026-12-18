#!/bin/bash
# Проверка комплекта логов на самом Polus (после того как bjobs показал DONE).
# Вызывается из ~/poisson_v16: bash scripts/check_logs.sh
cd "$(dirname "$0")/.."
exec python3 scripts/check_logs.py "$@"
