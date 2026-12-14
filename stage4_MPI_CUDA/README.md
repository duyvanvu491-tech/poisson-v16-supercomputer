# Вариант 16. Этап 4: MPI + CUDA

Решение задачи Пуассона методом фиктивных областей (`eps = h^2`,
`h = max(h1, h2)`) с гибридной MPI + CUDA-реализацией. В проект входят также
CPU-реализации этапов 1–3 (`poisson_seq`, `poisson_hybrid`).

## Сборка

На Polus:

```bash
bash scripts/build_polus.sh
```

Makefile использует обязательные переменные `ARCH=sm_60` и `HOST_COMP=mpicc`;
CUDA компилируется через `nvcc -arch=$(ARCH) -ccbin $(HOST_COMP)`.

## Запуск

Одна GPU:

```bash
mpisubmit.pl -p 1 -t 1 -g 1 -w 00:15 \
  --stdout logs/cuda_p1.out --stderr logs/cuda_p1.err \
  ./bin/poisson_cuda -- 2048 2048 1e-8 /dev/null
```

Две GPU:

```bash
mpisubmit.pl -p 2 -t 1 -g 2 -w 00:15 \
  --stdout logs/cuda_p2.out --stderr logs/cuda_p2.err \
  ./bin/poisson_cuda -- 2048 2048 1e-8 /dev/null
```

Последний аргумент — путь к VTK; `/dev/null` отключает вывод.

## Проверка корректности

```bash
bash scripts/smoke_test_cuda.sh
```

Отчёт: `docs/report_ru.pdf`.
