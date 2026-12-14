#include "decompose.h"

#include <math.h>
#include <stdio.h>
#include <stdlib.h>

static int choose_factors(int nprocs, int *px, int *py) {
    int best_px = 1;
    int best_py = nprocs;
    int best_score = 1000000;
    int p;

    for (p = 1; p <= nprocs; ++p) {
        if (nprocs % p == 0) {
            const int q = nprocs / p;
            const int score = abs(p - q);
            if (score < best_score) {
                best_score = score;
                best_px = p;
                best_py = q;
            }
        }
    }

    *px = best_px;
    *py = best_py;
    return 0;
}

static void split_range(int n, int parts, int rank, int *start, int *end) {
    const int base = n / parts;
    const int rem = n % parts;
    int offset;
    int count;

    if (rank < rem) {
        count = base + 1;
        offset = rank * count;
    } else {
        count = base;
        offset = rem * (base + 1) + (rank - rem) * base;
    }

    *start = offset;
    *end = offset + count - 1;
}

int decompose_create_at(Decompose *d, int M, int N, int rx, int ry, int rank, int nprocs) {
    int px;
    int py;

    if (!d || M < 2 || N < 2 || nprocs < 1 || rank < 0 || rank >= nprocs) {
        return -1;
    }

    choose_factors(nprocs, &px, &py);
    if (rx < 0 || rx >= px || ry < 0 || ry >= py) {
        return -1;
    }

    d->rank = rank;
    d->nprocs = nprocs;
    d->px = px;
    d->py = py;
    d->gM = M;
    d->gN = N;
    d->gMi = M + 1;
    d->gNj = N + 1;

    split_range(M - 1, px, rx, &d->i_start, &d->i_end);
    split_range(N - 1, py, ry, &d->j_start, &d->j_end);

    d->i_start += 1;
    d->i_end += 1;
    d->j_start += 1;
    d->j_end += 1;

    d->local_i = d->i_end - d->i_start + 1;
    d->local_j = d->j_end - d->j_start + 1;
    d->li = d->local_i + 2;
    d->lj = d->local_j + 2;

    return 0;
}

int decompose_create(Decompose *d, int M, int N, int rank, int nprocs) {
    int px;
    int py;
    int rx;
    int ry;

    if (!d || M < 2 || N < 2 || nprocs < 1 || rank < 0 || rank >= nprocs) {
        return -1;
    }

    choose_factors(nprocs, &px, &py);
    rx = rank % px;
    ry = rank / px;
    return decompose_create_at(d, M, N, rx, ry, rank, nprocs);
}

void decompose_print(const Decompose *d) {
    printf("rank=%d/%d px=%d py=%d global i=[%d,%d] j=[%d,%d] local=%dx%d padded=%dx%d\n",
           d->rank, d->nprocs, d->px, d->py,
           d->i_start, d->i_end, d->j_start, d->j_end,
           d->local_i, d->local_j, d->li, d->lj);
}
