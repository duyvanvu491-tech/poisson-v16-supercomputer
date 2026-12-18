#include "cg.h"
#include "operator.h"
#include "timing.h"

#include <math.h>
#include <stdlib.h>
#include <string.h>

static void copy_interior(const Grid *g, const double *src, double *dst) {
    int j;

#ifdef _OPENMP
#pragma omp parallel for default(none) shared(g, src, dst) schedule(static)
#endif
    for (j = 1; j < g->N; ++j) {
        int i;
        for (i = 1; i < g->M; ++i) {
            const int id = GRID_IDX(g, i, j);
            dst[id] = src[id];
        }
    }
}

static void axpy_interior(const Grid *g, double alpha, const double *x, double *y) {
    int j;

#ifdef _OPENMP
#pragma omp parallel for default(none) shared(g, x, y, alpha) schedule(static)
#endif
    for (j = 1; j < g->N; ++j) {
        int i;
        for (i = 1; i < g->M; ++i) {
            const int id = GRID_IDX(g, i, j);
            y[id] += alpha * x[id];
        }
    }
}

static void update_p(const Grid *g, const double *z, double beta, double *p) {
    int j;

#ifdef _OPENMP
#pragma omp parallel for default(none) shared(g, z, p, beta) schedule(static)
#endif
    for (j = 1; j < g->N; ++j) {
        int i;
        for (i = 1; i < g->M; ++i) {
            const int id = GRID_IDX(g, i, j);
            p[id] = z[id] + beta * p[id];
        }
    }
}

static void restore_boundary(Grid *g) {
    int i;
    int j;

    for (j = 0; j <= g->N; ++j) {
        for (i = 0; i <= g->M; ++i) {
            if (grid_is_boundary(g, i, j)) {
                const int id = GRID_IDX(g, i, j);
                g->w[id] = g->v0[id];
            }
        }
    }
}

static double update_delta_norm(const Grid *g, const double *w_old) {
    double diff = 0.0;
    int j;

#ifdef _OPENMP
#pragma omp parallel for default(none) shared(g, w_old) reduction(+ : diff) \
    schedule(static)
#endif
    for (j = 1; j < g->N; ++j) {
        int i;
        for (i = 1; i < g->M; ++i) {
            const int id = GRID_IDX(g, i, j);
            const double d = g->w[id] - w_old[id];
            diff += d * d;
        }
    }

    return sqrt(g->h1 * g->h2 * diff);
}

int pcg_solve(Grid *g, double tol, int max_iter, CgStats *stats) {
    double t0;
    double *B = NULL;
    double *r = NULL;
    double *z = NULL;
    double *p = NULL;
    double *Aw = NULL;
    double *w_old = NULL;
    double rz_old;
    int iter;
    int k;

    if (!stats) {
        return -1;
    }
    memset(stats, 0, sizeof(*stats));

    B = (double *)calloc((size_t)g->n_nodes, sizeof(double));
    r = (double *)calloc((size_t)g->n_nodes, sizeof(double));
    z = (double *)calloc((size_t)g->n_nodes, sizeof(double));
    p = (double *)calloc((size_t)g->n_nodes, sizeof(double));
    Aw = (double *)calloc((size_t)g->n_nodes, sizeof(double));
    w_old = (double *)calloc((size_t)g->n_nodes, sizeof(double));

    if (!B || !r || !z || !p || !Aw || !w_old) {
        free(B);
        free(r);
        free(z);
        free(p);
        free(Aw);
        free(w_old);
        return -1;
    }

    memset(g->w, 0, (size_t)g->n_nodes * sizeof(double));
    restore_boundary(g);
    build_rhs(g, B);

    apply_A(g, g->w, Aw);
    for (k = 0; k < g->n_nodes; ++k) {
        r[k] = B[k] - Aw[k];
    }

    apply_D_inv(g, r, z);
    copy_interior(g, z, p);
    rz_old = dot_E(g, z, r);
    /* Time only the CG iterations, as in stages 1 and 2. */
    t0 = timing_wtime();

    for (iter = 0; iter < max_iter; ++iter) {
        double Ap_dot;
        double alpha;
        double beta;
        double rz_new;

        apply_A(g, p, Aw);
        Ap_dot = dot_E(g, Aw, p);
        if (fabs(Ap_dot) < 1e-30) {
            break;
        }
        alpha = rz_old / Ap_dot;

        copy_interior(g, g->w, w_old);
        axpy_interior(g, alpha, p, g->w);
        restore_boundary(g);

        stats->last_delta = update_delta_norm(g, w_old);
        for (k = 0; k < g->n_nodes; ++k) {
            r[k] -= alpha * Aw[k];
        }
        stats->residual_norm = norm_E(g, r);
        stats->iterations = iter + 1;

        if (stats->last_delta < tol) {
            break;
        }

        apply_D_inv(g, r, z);
        rz_new = dot_E(g, z, r);
        if (fabs(rz_old) < 1e-30) {
            break;
        }

        beta = rz_new / rz_old;
        update_p(g, z, beta, p);
        rz_old = rz_new;
    }

    stats->solve_time = timing_wtime() - t0;

    free(B);
    free(r);
    free(z);
    free(p);
    free(Aw);
    free(w_old);
    return 0;
}
