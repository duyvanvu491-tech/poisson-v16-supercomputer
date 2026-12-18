#ifndef MPI_SOLVER_H
#define MPI_SOLVER_H

#include "cg.h"
#include "decompose.h"

#include <mpi.h>

typedef struct {
    Decompose part;
    int M;
    int N;
    int Mi;
    int Nj;
    double A1, B1, A2, B2;
    double h1, h2, h, eps, inv_eps2;

    MPI_Comm cart;
    int dims[2];
    int periods[2];
    int coords[2];

    int nx;
    int ny;
    int n_local;

    /* Packed halo buffers.  The 5-point stencil needs only the four faces;
     * corners are never touched, so four MPI_Sendrecv calls per exchange are
     * enough.  send/recv are reused sequentially for the x and y faces. */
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
