#ifndef GRID_H
#define GRID_H

/* Global (whole rectangle) grid used by the sequential reference solver. */
typedef struct {
    int M;
    int N;
    int Mi; /* M + 1 */
    int Nj; /* N + 1 */
    int n_nodes;

    double A1, B1, A2, B2;
    double h1, h2, h, eps;
    double inv_eps2;

    double *Q;
    double *F;
    double *v0;
    double *diag;
    double *w;
} Grid;

#define GRID_IDX(g, i, j) ((i) + (g)->Mi * (j))

Grid *grid_create(int M, int N);
void grid_destroy(Grid *g);
void grid_build_coefficients(Grid *g);
int grid_is_boundary(const Grid *g, int i, int j);
double grid_x(const Grid *g, int i);
double grid_y(const Grid *g, int j);
void grid_set_boundary_values(Grid *g);

#endif
