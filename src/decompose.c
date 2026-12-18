#include "decompose.h"

#include <stdlib.h>

/* Pick px * py = nprocs with px and py as close to each other as possible. */
int decompose_choose_factors(int nprocs, int *px, int *py) {
    int best_px = 1;
    int best_py = nprocs;
    int best_score = nprocs + 1;
    int p;

    if (!px || !py || nprocs < 1) {
        return -1;
    }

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

/* Split 0..n-1 into `parts` ranges; the sizes differ by at most one. */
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

    decompose_choose_factors(nprocs, &px, &py);
    if (rx < 0 || rx >= px || ry < 0 || ry >= py) {
        return -1;
    }

    d->rank = rank;
    d->nprocs = nprocs;
    d->px = px;
    d->py = py;

    /* Only the interior nodes 1..M-1 and 1..N-1 are distributed. */
    split_range(M - 1, px, rx, &d->i_start, &d->i_end);
    split_range(N - 1, py, ry, &d->j_start, &d->j_end);
    d->i_start += 1;
    d->i_end += 1;
    d->j_start += 1;
    d->j_end += 1;

    d->local_i = d->i_end - d->i_start + 1;
    d->local_j = d->j_end - d->j_start + 1;

    return 0;
}
