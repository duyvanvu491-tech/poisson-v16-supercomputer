#ifndef CUDA_SOLVER_H
#define CUDA_SOLVER_H

#ifdef __cplusplus
extern "C" {
#endif

#include "cg.h"
#include "hybrid_solver.h"

typedef struct {
    double init_time;
    double h2d_time;
    double d2h_time;
    double solve_time;
    double halo_time;
    double comm_time;
    double kernel_time;
    double apply_time;
    double dot_time;
    double update_time;
    double precond_time;
    double pupdate_time;
} CudaTiming;

int cuda_pcg_solve(MpiGrid *mg, double tol, int max_iter, CgStats *stats,
                   CudaTiming *timing, int profile);

#ifdef __cplusplus
}
#endif

#endif
