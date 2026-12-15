#include "cg.h"
#include "operator.h"
#include "timing.h"

#include <stdio.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>

#ifdef _OPENMP
#include <omp.h>
#endif

static double ph_init = 0.0;
static double ph_apply = 0.0;
static double ph_dot = 0.0;
static double ph_precond = 0.0;
static double ph_update = 0.0;

static void fix_boundary(Grid *g) {
    int i, j;
    for (j = 0; j <= g->N; j++) {
        g->w[GRID_IDX(g, 0, j)] = g->v0[GRID_IDX(g, 0, j)];
        g->w[GRID_IDX(g, g->M, j)] = g->v0[GRID_IDX(g, g->M, j)];
    }
    for (i = 0; i <= g->M; i++) {
        g->w[GRID_IDX(g, i, 0)] = g->v0[GRID_IDX(g, i, 0)];
        g->w[GRID_IDX(g, i, g->N)] = g->v0[GRID_IDX(g, i, g->N)];
    }
}
int pcg_solve(Grid *g, double tol, int max_iter, CgStats *stats) {
    double *B, *r, *z, *p, *Ap;
    double rz0, rz1, alpha, beta, ApAp, d2;
    int it, i, j;
    double t0, tp, t_start;

    if (!stats) {
        return -1;
    }
    memset(stats, 0, sizeof(*stats));
    t_start = timing_wtime();
    ph_init = ph_apply = ph_dot = ph_precond = ph_update = 0.0;

    B = (double *)calloc((size_t)g->n_nodes, sizeof(double));
    r = (double *)calloc((size_t)g->n_nodes, sizeof(double));
    z = (double *)calloc((size_t)g->n_nodes, sizeof(double));
    p = (double *)calloc((size_t)g->n_nodes, sizeof(double));
    Ap = (double *)calloc((size_t)g->n_nodes, sizeof(double));
    if (!B || !r || !z || !p || !Ap) {
        free(B);
        free(r);
        free(z);
        free(p);
        free(Ap);
        return -1;
    }

    memset(g->w, 0, (size_t)g->n_nodes * sizeof(double));
    fix_boundary(g);
    build_rhs(g, B);

    apply_A(g, g->w, Ap);
#ifdef _OPENMP
#pragma omp parallel for collapse(2) schedule(static)
#endif
    for (j = 1; j < g->N; j++) {
        for (i = 1; i < g->M; i++) {
            int k = GRID_IDX(g, i, j);
            r[k] = B[k] - Ap[k];
        }
    }

    apply_D_inv(g, r, z);
#ifdef _OPENMP
#pragma omp parallel for collapse(2) schedule(static)
#endif
    for (j = 1; j < g->N; j++) {
        for (i = 1; i < g->M; i++) {
            int k = GRID_IDX(g, i, j);
            p[k] = z[k];
        }
    }
    rz0 = dot_E(g, z, r);
    ph_init = timing_wtime() - t_start;

    t0 = timing_wtime();
    for (it = 0; it < max_iter; it++) {
        tp = timing_wtime();
        apply_A(g, p, Ap);
        ph_apply += timing_wtime() - tp;
        tp = timing_wtime();
        ApAp = dot_E(g, Ap, p);
        ph_dot += timing_wtime() - tp;
        if (fabs(ApAp) < 1e-30) {
            break;
        }
        alpha = rz0 / ApAp;

        tp = timing_wtime();
        d2 = 0.0;
#ifdef _OPENMP
#pragma omp parallel for collapse(2) reduction(+ : d2) schedule(static)
#endif
        for (j = 1; j < g->N; j++) {
            for (i = 1; i < g->M; i++) {
                int k = GRID_IDX(g, i, j);
                double dw = alpha * p[k];
                g->w[k] += dw;
                r[k] -= alpha * Ap[k];
                d2 += dw * dw;
            }
        }
        stats->last_delta = sqrt(g->h1 * g->h2 * d2);
        stats->iterations = it + 1;
        ph_update += timing_wtime() - tp;

        if (stats->last_delta < tol) {
            break;
        }

        tp = timing_wtime();
        apply_D_inv(g, r, z);
        ph_precond += timing_wtime() - tp;
        tp = timing_wtime();
        rz1 = dot_E(g, z, r);
        ph_dot += timing_wtime() - tp;
        if (fabs(rz0) < 1e-30) {
            break;
        }
        beta = rz1 / rz0;
        tp = timing_wtime();
#ifdef _OPENMP
#pragma omp parallel for collapse(2) schedule(static)
#endif
        for (j = 1; j < g->N; j++) {
            for (i = 1; i < g->M; i++) {
                int k = GRID_IDX(g, i, j);
                p[k] = z[k] + beta * p[k];
            }
        }
        ph_update += timing_wtime() - tp;
        rz0 = rz1;
    }

    stats->solve_time = timing_wtime() - t0;
    stats->residual_norm = norm_E(g, r);
    stats->restarts = 0;
    if (getenv("PHASE") != NULL) {
        printf("phase_init=%.6f phase_apply=%.6f phase_dot=%.6f phase_precond=%.6f phase_update=%.6f\n",
               ph_init, ph_apply, ph_dot, ph_precond, ph_update);
    }

    free(B);
    free(r);
    free(z);
    free(p);
    free(Ap);
    return 0;
}
