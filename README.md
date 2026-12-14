# Вариант 16: уравнение Пуассона на ПВС IBM Polus

Учебный проект по курсу «Суперкомпьютерное моделирование и технологии», 2026 г.
Студент: Лю Чжичэнь, группа 601, вариант 16.

В репозитории последовательно представлены этапы: OpenMP, MPI, MPI + OpenMP и MPI + CUDA.

- `stage1_OpenMP/` — последовательная программа и OpenMP-версия;
- `stage2_MPI/` — MPI-версия;
- `stage3_MPI_OpenMP/` — MPI + OpenMP;
- `stage4_MPI_CUDA/` — итоговая MPI + CUDA-версия, Makefile и отчёт `docs/report_ru.pdf`.

Сборка этапа 4 на Polus:

```bash
cd stage4_MPI_CUDA
bash scripts/build_polus.sh
```

Makefile использует `ARCH=sm_60` и `HOST_COMP=mpicc`; CUDA компилируется через nvcc с этими переменными.
