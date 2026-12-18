#ifndef DECOMPOSE_H
#define DECOMPOSE_H

/*
 * Two-dimensional decomposition of the grid M x N into px x py blocks.
 * Only the interior nodes i = 1..M-1, j = 1..N-1 are split; the block
 * dimensions of any two processes differ by at most one node.
 */
typedef struct {
    int rank;
    int nprocs;
    int px;
    int py;

    /* Global interior index ranges [i_start, i_end], [j_start, j_end]. */
    int i_start;
    int i_end;
    int j_start;
    int j_end;

    int local_i;
    int local_j;
} Decompose;

int decompose_create_at(Decompose *d, int M, int N, int rx, int ry, int rank, int nprocs);
int decompose_choose_factors(int nprocs, int *px, int *py);

#endif
