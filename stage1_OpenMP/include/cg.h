#ifndef CG_H
#define CG_H

#include "grid.h"

typedef struct {
    int iterations;
    int restarts;
    double residual_norm;
    double solve_time;
    double last_delta;
} CgStats;

int pcg_solve(Grid *g, double tol, int max_iter, CgStats *stats);

#endif
