#ifndef HYBRID_SOLVER_H
#define HYBRID_SOLVER_H

#include "cg.h"
#include "decompose.h"

#include <mpi.h>

/*
 * MPI + OpenMP grid: every process owns a local block of the interior
 * (local_i x local_j nodes) plus one halo layer, i.e. it stores
 * nx x ny = (local_i + 2) x (local_j + 2) nodes.  Index of a local node:
 *
 *     id = i + nx * j,   i = 0..nx-1, j = 0..ny-1
 *
 * so the values of one row are contiguous in memory.
 *
 * The five-point stencil only touches the four faces of the block, therefore
 * corners of the halo are never exchanged.
 */
typedef struct {
    Decompose part;

    int M;
    int N;
    double A1, B1, A2, B2;
    double h1, h2, h;
    double eps;
    double inv_eps2;

    MPI_Comm cart;
    int dims[2];
    int periods[2];
    int coords[2];

    int nx;
    int ny;
    int n_local;

    /* Packing buffers for the x-faces (one column is not contiguous). */
    int halo_cap;
    double *halo_send;
    double *halo_recv;

    double *Q;
    double *F;
    double *v0;
    double *diag;
    double *w;
} MpiGrid;

int mpi_grid_create(MpiGrid *mg, int M, int N, MPI_Comm comm);
void mpi_grid_destroy(MpiGrid *mg);
void mpi_grid_build_coefficients(MpiGrid *mg);
int mpi_pcg_solve(MpiGrid *mg, double tol, int max_iter, CgStats *stats);
int mpi_gather_solution(const MpiGrid *mg, Grid *global);

#endif
