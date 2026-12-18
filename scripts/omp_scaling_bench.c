/*
 * Pure-compute OpenMP scaling micro-benchmark.
 *
 * Section 5.5 of the report uses it to show that the workstation and the
 * OpenMP runtime *do* scale: a fixed total number of additions is distributed
 * over the threads in a purely arithmetic loop, so there is no memory traffic
 * and no synchronisation except one fork/join (and one reduction) per
 * measurement.  Comparing its speed-up with the speed-up of the CG solver
 * isolates the cost of the eight barriers per iteration.
 *
 * Build and run (Windows / MSYS2, same tool chain as the solvers):
 *
 *   gcc -O3 -fopenmp scripts/omp_scaling_bench.c -o bin/omp_scaling_bench.exe
 *   bin/omp_scaling_bench.exe              # threads 1,2,4,8; 1.155e8 adds total
 *   bin/omp_scaling_bench.exe 4 115500000 3
 *
 * Arguments: [threads] [total additions] [repeat]
 *   threads    number of OpenMP threads (default: run 1, 2, 4 and 8)
 *   total      additions in the whole measurement, split over the threads
 *              (default 115500000)
 *   repeat     measurements per thread count, the minimum is printed (default 3)
 *
 * The total work is constant, so the time must go down when the speed-up is
 * real; the printed speed-up is T(1)/T(t).
 *
 * The loop counter enters the body, so the compiler can neither fold the loop
 * into a closed form nor vectorise it into a widening sum of a constant.
 */
#include <omp.h>

#include <stdio.h>
#include <stdlib.h>

#define DEFAULT_N 115500000L
#define DEFAULT_REPEAT 3

/* Four independent accumulator chains: the latency of one add is hidden by the
 * other three, so the loop runs close to the throughput limit of the core. */
static double accumulate(long n) {
    double s0 = 0.0;
    double s1 = 0.0;
    double s2 = 0.0;
    double s3 = 0.0;
    long i;

    for (i = 0; i < n; ++i) {
        s0 += 1.0e-9 * (double)(i & 1);
        s1 += 1.0e-9 * (double)(i & 3);
        s2 += 1.0e-9 * (double)(i & 7);
        s3 += 1.0e-9 * (double)(i & 15);
    }
    return s0 + s1 + s2 + s3;
}

/* Split `total` additions over `threads` workers: every worker gets the same
 * number +- 1, so the measurement stays balanced for arbitrary thread counts. */
static long per_thread(long total, int threads, int tid) {
    long base = total / threads;
    return base + (tid < (int)(total % threads) ? 1 : 0);
}

static double run_once(int threads, long total, double *sum) {
    double t0;
    double dt;
    double all = 0.0;

    omp_set_dynamic(0);
    omp_set_num_threads(threads);

    t0 = omp_get_wtime();
#pragma omp parallel reduction(+ : all)
    {
        /* the team size is constant inside the region, so the chunk of every
         * thread is known without any communication */
        long n_t = per_thread(total, omp_get_num_threads(),
                              omp_get_thread_num());
        all += accumulate(n_t);
    }
    dt = omp_get_wtime() - t0;

    *sum = all;
    return dt;
}

int main(int argc, char **argv) {
    long total = DEFAULT_N;
    int repeat = DEFAULT_REPEAT;
    int given = 0;
    int list[4] = {1, 2, 4, 8};
    int count = 4;
    int i;
    int k;
    double base = 0.0;
    volatile double sink = 0.0;

    if (argc >= 2) {
        given = atoi(argv[1]);
    }
    if (argc >= 3) {
        total = atol(argv[2]);
        if (total < 1) {
            total = DEFAULT_N;
        }
    }
    if (argc >= 4) {
        repeat = atoi(argv[3]);
        if (repeat < 1) {
            repeat = 1;
        }
    }
    if (given > 0) {
        list[0] = given;
        count = 1;
    }

    printf("pure-compute OpenMP benchmark: %ld additions in total, "
           "best of %d\n", total, repeat);
    printf("%8s %14s %10s %14s %10s\n",
           "threads", "adds/thread", "time, s", "Gadd/s", "speed-up");

    for (i = 0; i < count; ++i) {
        double best = 0.0;
        double sum = 0.0;

        for (k = 0; k < repeat; ++k) {
            double dt;
            double s = 0.0;

            dt = run_once(list[i], total, &s);
            sum = s;
            if (best == 0.0 || dt < best) {
                best = dt;
            }
        }
        sink = sink + sum;                 /* keep the loop from being removed */
        if (i == 0) {
            base = best;
        }
        printf("%8d %14.3e %10.4f %14.2f %10.2f\n",
               list[i], (double)per_thread(total, list[i], 0), best,
               1.0e-9 * (double)total / best,
               base > 0.0 ? base / best : 1.0);
    }
    if ((double)sink == 0.123456789) {
        printf("(unreachable, prevents dead-code elimination)\n");
    }
    return 0;
}
