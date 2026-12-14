#include "cg.h"
#include "operator.h"
#include "timing.h"

#include <math.h>
#include <stdlib.h>
#include <string.h>

#ifdef _OPENMP
#include <omp.h>
#endif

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
    double t0;

    if (!stats) {
        return -1;
    }
    memset(stats, 0, sizeof(*stats));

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

    t0 = timing_wtime();
    for (it = 0; it < max_iter; it++) {
        apply_A(g, p, Ap);
        ApAp = dot_E(g, Ap, p);
        if (fabs(ApAp) < 1e-30) {
            break;
        }
        alpha = rz0 / ApAp;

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

        if (stats->last_delta < tol) {
            break;
        }

        apply_D_inv(g, r, z);
        rz1 = dot_E(g, z, r);
        if (fabs(rz0) < 1e-30) {
            break;
        }
        beta = rz1 / rz0;
#ifdef _OPENMP
#pragma omp parallel for collapse(2) schedule(static)
#endif
        for (j = 1; j < g->N; j++) {
            for (i = 1; i < g->M; i++) {
                int k = GRID_IDX(g, i, j);
                p[k] = z[k] + beta * p[k];
            }
        }
        rz0 = rz1;
    }

    stats->solve_time = timing_wtime() - t0;
    stats->residual_norm = norm_E(g, r);
    stats->restarts = 0;

    free(B);
    free(r);
    free(z);
    free(p);
    free(Ap);
    return 0;
}
