# Вариант 16: уравнение Пуассона на ПВС IBM Polus

Учебный проект по курсу «Суперкомпьютерное моделирование и технологии», 2026 г.
Студент: Лю Чжичэнь, группа 601, вариант 16.

В репозитории последовательно представлены этапы: OpenMP, MPI, MPI + OpenMP и MPI + CUDA.

Ветки:

- `sequential` — чистая последовательная версия;
- `parallel` — итоговая MPI + CUDA-версия;
- `stage1-openmp`, `stage2-mpi`, `stage3-mpi-openmp`, `stage4-mpi-cuda` — ветки этапов с историей;
- `main` — все этапы, скрипты и итоговый отчёт.

Итоговый отчёт: `stage4_MPI_CUDA/docs/report_ru.pdf`.
Ссылка на репозиторий: https://github.com/duyvanvu491-tech/poisson-v16-supercomputer
Зеркало на Polus: `/home_edu/edu-cmc-skmodel26-601/edu-cmc-skmodel26-601-04/poisson-v16-supercomputer.git`.

Рабочий каталог этапа 4 на Polus: `/home_edu/edu-cmc-skmodel26-601/edu-cmc-skmodel26-601-04/poisson_v16_etap4_MPI_CUDA` (код, `logs/`, `results/`, `docs/report_ru.pdf`).

- `stage1_OpenMP/` — последовательная программа и OpenMP-версия;
- `stage2_MPI/` — MPI-версия;
- `stage3_MPI_OpenMP/` — MPI + OpenMP;
- `stage4_MPI_CUDA/` — итоговая MPI + CUDA-версия, Makefile и отчёт `docs/report_ru.pdf`.

Отчёты по этапам:

- `stage1_OpenMP/otchet/etap1_openmp_ru.pdf`
- `stage2_MPI/otchet/etap2_mpi_ru.pdf`
- `stage3_MPI_OpenMP/docs/report_ru.pdf`
- `stage4_MPI_CUDA/docs/report_ru.pdf` (итоговый отчёт по всем этапам)

Сборка этапа 4 на Polus:

```bash
cd stage4_MPI_CUDA
bash scripts/build_polus.sh
```

Makefile использует `ARCH=sm_60` и `HOST_COMP=mpicc`; CUDA компилируется через nvcc с этими переменными.
