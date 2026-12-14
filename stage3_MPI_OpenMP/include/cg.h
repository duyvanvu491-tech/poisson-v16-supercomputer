#ifndef CG_H
#define CG_H

#include "grid.h"

typedef struct {
    int iterations;
    double residual_norm;
    double solve_time;
    double last_delta;
} CgStats;

/* Sequential PCG with a diagonal preconditioner (reference solution). */
int pcg_solve(Grid *g, double tol, int max_iter, CgStats *stats);

#endif
