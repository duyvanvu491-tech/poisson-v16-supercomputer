#ifndef DECOMPOSE_H
#define DECOMPOSE_H

typedef struct {
    int rank;
    int nprocs;
    int px;
    int py;

    int gM;
    int gN;
    int gMi;
    int gNj;

    /* Global interior index ranges [i_start, i_end], [j_start, j_end] */
    int i_start;
    int i_end;
    int j_start;
    int j_end;

    int local_i;
    int local_j;
    int li;
    int lj;
} Decompose;

int decompose_create(Decompose *d, int M, int N, int rank, int nprocs);
int decompose_create_at(Decompose *d, int M, int N, int rx, int ry, int rank, int nprocs);
void decompose_print(const Decompose *d);

#endif
