#include "grid.h"
#include "geometry.h"
#include "problem.h"

#include <math.h>
#include <stdlib.h>
#include <string.h>

Grid *grid_create(int M, int N) {
    Grid *g = (Grid *)calloc(1, sizeof(Grid));

    if (!g) {
        return NULL;
    }

    g->M = M;
    g->N = N;
    g->Mi = M + 1;
    g->Nj = N + 1;
    g->n_nodes = g->Mi * g->Nj;

    g->A1 = PI_A1;
    g->B1 = PI_B1;
    g->A2 = PI_A2;
    g->B2 = PI_B2;

    g->h1 = (g->B1 - g->A1) / (double)M;
    g->h2 = (g->B2 - g->A2) / (double)N;
    g->h = (g->h1 > g->h2) ? g->h1 : g->h2;
    /*
     * Assignment, variant 16: the fictitious-domain parameter is
     * epsilon = h^2, where h = max(h1, h2).  Stage 1 and stage 2 use
     * the same definition; this file must stay consistent with them.
     */
    g->eps = g->h * g->h;
    g->inv_eps2 = 1.0 / (g->eps * g->eps);

    g->Q = (double *)calloc((size_t)g->n_nodes, sizeof(double));
    g->F = (double *)calloc((size_t)g->n_nodes, sizeof(double));
    g->v0 = (double *)calloc((size_t)g->n_nodes, sizeof(double));
    g->diag = (double *)calloc((size_t)g->n_nodes, sizeof(double));
    g->w = (double *)calloc((size_t)g->n_nodes, sizeof(double));

    if (!g->Q || !g->F || !g->v0 || !g->diag || !g->w) {
        grid_destroy(g);
        return NULL;
    }

    return g;
}

void grid_destroy(Grid *g) {
    if (!g) {
        return;
    }
    free(g->Q);
    free(g->F);
    free(g->v0);
    free(g->diag);
    free(g->w);
    free(g);
}

int grid_is_boundary(const Grid *g, int i, int j) {
    return i == 0 || i == g->M || j == 0 || j == g->N;
}

double grid_x(const Grid *g, int i) {
    return g->A1 + (double)i * g->h1;
}

double grid_y(const Grid *g, int j) {
    return g->A2 + (double)j * g->h2;
}

void grid_set_boundary_values(Grid *g) {
    int i;
    int j;

    for (j = 0; j <= g->N; ++j) {
        for (i = 0; i <= g->M; ++i) {
            const int id = GRID_IDX(g, i, j);
            g->v0[id] = v0(grid_x(g, i), grid_y(g, j));
            if (grid_is_boundary(g, i, j)) {
                g->w[id] = g->v0[id];
            }
        }
    }
}

void grid_build_coefficients(Grid *g) {
    const double inv_h1_2 = 1.0 / (g->h1 * g->h1);
    const double inv_h2_2 = 1.0 / (g->h2 * g->h2);
    const double cell_area = g->h1 * g->h2;
    int i;
    int j;

    grid_set_boundary_values(g);

    for (j = 1; j < g->N; ++j) {
        for (i = 1; i < g->M; ++i) {
            const double x_lo = grid_x(g, i) - 0.5 * g->h1;
            const double x_hi = grid_x(g, i) + 0.5 * g->h1;
            const double y_lo = grid_y(g, j) - 0.5 * g->h2;
            const double y_hi = grid_y(g, j) + 0.5 * g->h2;
            const int id = GRID_IDX(g, i, j);
            const double area_D = cell_area_in_domain(x_lo, y_lo, x_hi, y_hi);
            const double frac = area_D / cell_area;

            g->Q[id] = (1.0 - frac) * g->inv_eps2;
            g->F[id] = frac * f_rhs(grid_x(g, i), grid_y(g, j));
            g->diag[id] = 2.0 * inv_h1_2 + 2.0 * inv_h2_2 + g->Q[id];
        }
    }
}
