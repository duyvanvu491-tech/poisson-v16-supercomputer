#include "operator.h"

#include <math.h>
#include <stdlib.h>
#include <string.h>

void apply_A(const Grid *g, const double *w, double *Aw) {
    const double inv_h1_2 = 1.0 / (g->h1 * g->h1);
    const double inv_h2_2 = 1.0 / (g->h2 * g->h2);
    int j;

    memset(Aw, 0, (size_t)g->n_nodes * sizeof(double));

    /* One row of the grid is contiguous, therefore the loop is parallel over j. */
#ifdef _OPENMP
#pragma omp parallel for default(none) shared(g, w, Aw, inv_h1_2, inv_h2_2) \
    schedule(static)
#endif
    for (j = 1; j < g->N; ++j) {
        int i;
        for (i = 1; i < g->M; ++i) {
            const int id = GRID_IDX(g, i, j);
            const double lap =
                (2.0 * w[id] - w[GRID_IDX(g, i - 1, j)] - w[GRID_IDX(g, i + 1, j)]) * inv_h1_2 +
                (2.0 * w[id] - w[GRID_IDX(g, i, j - 1)] - w[GRID_IDX(g, i, j + 1)]) * inv_h2_2;

            Aw[id] = -lap + g->Q[id] * w[id];
        }
    }
}

void build_rhs(const Grid *g, double *B) {
    int j;

    memset(B, 0, (size_t)g->n_nodes * sizeof(double));

#ifdef _OPENMP
#pragma omp parallel for default(none) shared(g, B) schedule(static)
#endif
    for (j = 1; j < g->N; ++j) {
        int i;
        for (i = 1; i < g->M; ++i) {
            const int id = GRID_IDX(g, i, j);
            B[id] = g->F[id] + g->Q[id] * g->v0[id];
        }
    }
}

void apply_D_inv(const Grid *g, const double *r, double *z) {
    int j;

#ifdef _OPENMP
#pragma omp parallel for default(none) shared(g, r, z) schedule(static)
#endif
    for (j = 1; j < g->N; ++j) {
        int i;
        for (i = 1; i < g->M; ++i) {
            const int id = GRID_IDX(g, i, j);
            z[id] = r[id] / g->diag[id];
        }
    }
}

double dot_E(const Grid *g, const double *u, const double *v) {
    double sum = 0.0;
    int j;

#ifdef _OPENMP
#pragma omp parallel for default(none) shared(g, u, v) reduction(+ : sum) \
    schedule(static)
#endif
    for (j = 1; j < g->N; ++j) {
        int i;
        for (i = 1; i < g->M; ++i) {
            const int id = GRID_IDX(g, i, j);
            sum += u[id] * v[id];
        }
    }

    return g->h1 * g->h2 * sum;
}

double norm_E(const Grid *g, const double *u) {
    return sqrt(dot_E(g, u, u));
}
