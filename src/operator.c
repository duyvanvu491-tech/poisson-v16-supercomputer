#include "operator.h"

#include <math.h>

#ifdef _OPENMP
#include <omp.h>
#endif
void apply_A(const Grid *g, const double *w, double *Aw) {
    int i, j;
    const double a1 = 1.0 / (g->h1 * g->h1);
    const double a2 = 1.0 / (g->h2 * g->h2);

#ifdef _OPENMP
#pragma omp parallel for collapse(2) schedule(static)
#endif
    for (j = 1; j < g->N; j++) {
        for (i = 1; i < g->M; i++) {
            int k = GRID_IDX(g, i, j);
            double wx = (2.0 * w[k] - w[GRID_IDX(g, i - 1, j)] - w[GRID_IDX(g, i + 1, j)]) * a1;
            double wy = (2.0 * w[k] - w[GRID_IDX(g, i, j - 1)] - w[GRID_IDX(g, i, j + 1)]) * a2;
            Aw[k] = -(wx + wy) + g->Q[k] * w[k];
        }
    }
}

void build_rhs(const Grid *g, double *B) {
    int i, j;

#ifdef _OPENMP
#pragma omp parallel for collapse(2) schedule(static)
#endif
    for (j = 1; j < g->N; j++) {
        for (i = 1; i < g->M; i++) {
            int k = GRID_IDX(g, i, j);
            B[k] = g->F[k] + g->Q[k] * g->v0[k];
        }
    }
}
void apply_D_inv(const Grid *g, const double *r, double *z) {
    int i, j;

#ifdef _OPENMP
#pragma omp parallel for collapse(2) schedule(static)
#endif
    for (j = 1; j < g->N; j++) {
        for (i = 1; i < g->M; i++) {
            int k = GRID_IDX(g, i, j);
            z[k] = r[k] / g->diag[k];
        }
    }
}

double dot_E(const Grid *g, const double *u, const double *v) {
    int i, j;
    double s = 0.0;

#ifdef _OPENMP
#pragma omp parallel for collapse(2) reduction(+ : s) schedule(static)
#endif
    for (j = 1; j < g->N; j++) {
        for (i = 1; i < g->M; i++) {
            int k = GRID_IDX(g, i, j);
            s += u[k] * v[k];
        }
    }
    return g->h1 * g->h2 * s;
}

double norm_E(const Grid *g, const double *u) {
    return sqrt(dot_E(g, u, u));
}
