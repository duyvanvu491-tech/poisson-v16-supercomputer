#include "io.h"
#include "geometry.h"

#include <stdio.h>

int write_solution_vtk(const Grid *g, const char *path) {
    FILE *fp = fopen(path, "w");
    int i;
    int j;
    int npoints = 0;

    if (!fp) {
        return -1;
    }

    for (j = 0; j <= g->N; ++j) {
        for (i = 0; i <= g->M; ++i) {
            const double x = grid_x(g, i);
            const double y = grid_y(g, j);
            if (in_domain(x, y)) {
                npoints++;
            }
        }
    }

    fprintf(fp, "# vtk DataFile Version 3.0\n");
    fprintf(fp, "Poisson variant 16\n");
    fprintf(fp, "ASCII\n");
    fprintf(fp, "DATASET UNSTRUCTURED_GRID\n");
    fprintf(fp, "POINTS %d float\n", npoints);

    for (j = 0; j <= g->N; ++j) {
        for (i = 0; i <= g->M; ++i) {
            const double x = grid_x(g, i);
            const double y = grid_y(g, j);
            if (in_domain(x, y)) {
                fprintf(fp, "%.8e %.8e 0.0\n", x, y);
            }
        }
    }

    fprintf(fp, "CELLS %d %d\n", npoints, 2 * npoints);
    for (i = 0; i < npoints; ++i) {
        fprintf(fp, "1 %d\n", i);
    }

    fprintf(fp, "CELL_TYPES %d\n", npoints);
    for (i = 0; i < npoints; ++i) {
        fprintf(fp, "1\n");
    }

    fprintf(fp, "POINT_DATA %d\n", npoints);
    fprintf(fp, "SCALARS u float 1\n");
    fprintf(fp, "LOOKUP_TABLE default\n");

    for (j = 0; j <= g->N; ++j) {
        for (i = 0; i <= g->M; ++i) {
            const double x = grid_x(g, i);
            const double y = grid_y(g, j);
            if (in_domain(x, y)) {
                fprintf(fp, "%.8e\n", g->w[GRID_IDX(g, i, j)]);
            }
        }
    }

    fclose(fp);
    return 0;
}

int write_solution_csv(const Grid *g, const char *path) {
    FILE *fp = fopen(path, "w");
    int i;
    int j;

    if (!fp) {
        return -1;
    }

    fprintf(fp, "x,y,u,in_domain\n");
    for (j = 0; j <= g->N; ++j) {
        for (i = 0; i <= g->M; ++i) {
            const double x = grid_x(g, i);
            const double y = grid_y(g, j);
            fprintf(fp, "%.8e,%.8e,%.8e,%d\n",
                    x, y, g->w[GRID_IDX(g, i, j)], in_domain(x, y));
        }
    }

    fclose(fp);
    return 0;
}
