#include "mpi_solver.h"
#include "geometry.h"
#include "grid.h"
#include "problem.h"
#include "timing.h"

#include <stdio.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>

#define LIDX(mg, i, j) ((i) + (mg)->nx * (j))

/* __MPI_SOLVER_PART2__ */

static double ph_init = 0.0;
static double ph_apply = 0.0;
static double ph_dot = 0.0;
static double ph_precond = 0.0;
static double ph_update = 0.0;
static double ph_halo = 0.0;
static double ph_comm = 0.0;
static double g_dot_compute = 0.0;
static double g_dot_comm = 0.0;

static int global_i(const MpiGrid *mg, int li) {
    return mg->part.i_start + li - 1;
}

static int global_j(const MpiGrid *mg, int lj) {
    return mg->part.j_start + lj - 1;
}

static double gx(const MpiGrid *mg, int li) {
    return mg->A1 + (double)global_i(mg, li) * mg->h1;
}

static double gy(const MpiGrid *mg, int lj) {
    return mg->A2 + (double)global_j(mg, lj) * mg->h2;
}

static int is_owned_interior(const MpiGrid *mg, int li, int lj) {
    return li >= 1 && li <= mg->part.local_i &&
           lj >= 1 && lj <= mg->part.local_j;
}

static int is_global_boundary(const MpiGrid *mg, int gi, int gj) {
    return gi == 0 || gi == mg->M || gj == 0 || gj == mg->N;
}

/*
 * Exchange the four faces of the local padded array.
 *
 * The old implementation called MPI_Sendrecv once per element, i.e. about
 * 2*(local_i + local_j) messages per CG iteration.  Here the faces are packed
 * into contiguous buffers and exactly four MPI_Sendrecv calls are used.
 * A 5-point stencil never reads the diagonal corners, so corner exchange is
 * unnecessary.
 */
static void exchange_ghosts(MpiGrid *mg, double *field) {
    MPI_Status status;
    int left_rank;
    int right_rank;
    int down_rank;
    int up_rank;
    int i;
    int j;

    MPI_Cart_shift(mg->cart, 0, 1, &left_rank, &right_rank);
    MPI_Cart_shift(mg->cart, 1, 1, &down_rank, &up_rank);

    /* x direction: left and right faces (strided in memory -> pack). */
    if (left_rank != MPI_PROC_NULL) {
        for (j = 1; j <= mg->part.local_j; ++j) {
            mg->halo_send[j - 1] = field[LIDX(mg, 1, j)];
        }
        MPI_Sendrecv(mg->halo_send, mg->part.local_j, MPI_DOUBLE,
                     left_rank, 10,
                     mg->halo_recv, mg->part.local_j, MPI_DOUBLE,
                     left_rank, 10, mg->cart, &status);
        for (j = 1; j <= mg->part.local_j; ++j) {
            field[LIDX(mg, 0, j)] = mg->halo_recv[j - 1];
        }
    }
    if (right_rank != MPI_PROC_NULL) {
        for (j = 1; j <= mg->part.local_j; ++j) {
            mg->halo_send[j - 1] = field[LIDX(mg, mg->part.local_i, j)];
        }
        MPI_Sendrecv(mg->halo_send, mg->part.local_j, MPI_DOUBLE,
                     right_rank, 10,
                     mg->halo_recv, mg->part.local_j, MPI_DOUBLE,
                     right_rank, 10, mg->cart, &status);
        for (j = 1; j <= mg->part.local_j; ++j) {
            field[LIDX(mg, mg->part.local_i + 1, j)] =
                mg->halo_recv[j - 1];
        }
    }

    /* y direction: down and up faces (contiguous rows -> still pack into the
     * shared buffers to keep the code symmetric). */
    if (down_rank != MPI_PROC_NULL) {
        for (i = 1; i <= mg->part.local_i; ++i) {
            mg->halo_send[i - 1] = field[LIDX(mg, i, 1)];
        }
        MPI_Sendrecv(mg->halo_send, mg->part.local_i, MPI_DOUBLE,
                     down_rank, 11,
                     mg->halo_recv, mg->part.local_i, MPI_DOUBLE,
                     down_rank, 11, mg->cart, &status);
        for (i = 1; i <= mg->part.local_i; ++i) {
            field[LIDX(mg, i, 0)] = mg->halo_recv[i - 1];
        }
    }
    if (up_rank != MPI_PROC_NULL) {
        for (i = 1; i <= mg->part.local_i; ++i) {
            mg->halo_send[i - 1] = field[LIDX(mg, i, mg->part.local_j)];
        }
        MPI_Sendrecv(mg->halo_send, mg->part.local_i, MPI_DOUBLE,
                     up_rank, 11,
                     mg->halo_recv, mg->part.local_i, MPI_DOUBLE,
                     up_rank, 11, mg->cart, &status);
        for (i = 1; i <= mg->part.local_i; ++i) {
            field[LIDX(mg, i, mg->part.local_j + 1)] =
                mg->halo_recv[i - 1];
        }
    }
}

int mpi_grid_create(MpiGrid *mg, int M, int N, MPI_Comm comm) {
    int rank;
    int nprocs;

    if (!mg) {
        return -1;
    }
    memset(mg, 0, sizeof(*mg));
    mg->cart = MPI_COMM_NULL;

    MPI_Comm_rank(comm, &rank);
    MPI_Comm_size(comm, &nprocs);

    if (decompose_create(&mg->part, M, N, rank, nprocs) != 0) {
        return -1;
    }

    mg->M = M;
    mg->N = N;
    mg->Mi = M + 1;
    mg->Nj = N + 1;
    mg->A1 = PI_A1;
    mg->B1 = PI_B1;
    mg->A2 = PI_A2;
    mg->B2 = PI_B2;
    mg->h1 = (mg->B1 - mg->A1) / (double)M;
    mg->h2 = (mg->B2 - mg->A2) / (double)N;
    mg->h = (mg->h1 > mg->h2) ? mg->h1 : mg->h2;
    /* Variant 16: epsilon = h^2.  The old MPI code used epsilon = h and
     * therefore a different (weaker) penalty term than the sequential and
     * OpenMP versions. */
    mg->eps = mg->h * mg->h;
    mg->inv_eps2 = 1.0 / (mg->eps * mg->eps);

    mg->dims[0] = mg->part.px;
    mg->dims[1] = mg->part.py;
    mg->periods[0] = 0;
    mg->periods[1] = 0;

    if (MPI_Cart_create(comm, 2, mg->dims, mg->periods, 0,
                        &mg->cart) != MPI_SUCCESS) {
        mg->cart = MPI_COMM_NULL;
        return -1;
    }

    MPI_Comm_rank(mg->cart, &rank);
    MPI_Cart_coords(mg->cart, rank, 2, mg->coords);
    if (decompose_create_at(&mg->part, M, N,
                            mg->coords[0], mg->coords[1],
                            rank, nprocs) != 0) {
        mpi_grid_destroy(mg);
        return -1;
    }

    mg->nx = mg->part.local_i + 2;
    mg->ny = mg->part.local_j + 2;
    mg->n_local = mg->nx * mg->ny;
    mg->halo_cap = (mg->part.local_i > mg->part.local_j)
                       ? mg->part.local_i
                       : mg->part.local_j;
    if (mg->halo_cap < 1) {
        mg->halo_cap = 1;
    }

    mg->Q = (double *)calloc((size_t)mg->n_local, sizeof(double));
    mg->F = (double *)calloc((size_t)mg->n_local, sizeof(double));
    mg->v0 = (double *)calloc((size_t)mg->n_local, sizeof(double));
    mg->diag = (double *)calloc((size_t)mg->n_local, sizeof(double));
    mg->w = (double *)calloc((size_t)mg->n_local, sizeof(double));
    mg->halo_send = (double *)calloc((size_t)mg->halo_cap, sizeof(double));
    mg->halo_recv = (double *)calloc((size_t)mg->halo_cap, sizeof(double));

    if (!mg->Q || !mg->F || !mg->v0 || !mg->diag || !mg->w ||
        !mg->halo_send || !mg->halo_recv) {
        mpi_grid_destroy(mg);
        return -1;
    }

    return 0;
}

void mpi_grid_destroy(MpiGrid *mg) {
    if (!mg) {
        return;
    }
    if (mg->cart != MPI_COMM_NULL) {
        MPI_Comm_free(&mg->cart);
        mg->cart = MPI_COMM_NULL;
    }
    free(mg->Q);
    free(mg->F);
    free(mg->v0);
    free(mg->diag);
    free(mg->w);
    free(mg->halo_send);
    free(mg->halo_recv);
    memset(mg, 0, sizeof(*mg));
    mg->cart = MPI_COMM_NULL;
}

void mpi_grid_build_coefficients(MpiGrid *mg) {
    const double inv_h1_2 = 1.0 / (mg->h1 * mg->h1);
    const double inv_h2_2 = 1.0 / (mg->h2 * mg->h2);
    const double cell_area = mg->h1 * mg->h2;
    int li;
    int lj;

    for (lj = 0; lj < mg->ny; ++lj) {
        for (li = 0; li < mg->nx; ++li) {
            const int gi = global_i(mg, li);
            const int gj = global_j(mg, lj);
            const int id = LIDX(mg, li, lj);

            mg->v0[id] = v0(gx(mg, li), gy(mg, lj));
            mg->w[id] = mg->v0[id];

            if (!is_owned_interior(mg, li, lj)) {
                mg->Q[id] = 0.0;
                mg->F[id] = 0.0;
                mg->diag[id] = 1.0;
                continue;
            }

            {
                const double x_lo = gx(mg, li) - 0.5 * mg->h1;
                const double x_hi = gx(mg, li) + 0.5 * mg->h1;
                const double y_lo = gy(mg, lj) - 0.5 * mg->h2;
                const double y_hi = gy(mg, lj) + 0.5 * mg->h2;
                const double area_D =
                    cell_area_in_domain(x_lo, y_lo, x_hi, y_hi);
                const double frac = area_D / cell_area;

                mg->Q[id] = (1.0 - frac) * mg->inv_eps2;
                mg->F[id] = frac * f_rhs(gx(mg, li), gy(mg, lj));
                mg->diag[id] = 2.0 * inv_h1_2 + 2.0 * inv_h2_2 + mg->Q[id];
            }

            if (is_global_boundary(mg, gi, gj)) {
                mg->w[id] = mg->v0[id];
            }
        }
    }
}

static void mpi_apply_A(const MpiGrid *mg, const double *w, double *Aw) {
    const double inv_h1_2 = 1.0 / (mg->h1 * mg->h1);
    const double inv_h2_2 = 1.0 / (mg->h2 * mg->h2);
    int li;
    int lj;

    memset(Aw, 0, (size_t)mg->n_local * sizeof(double));

#ifdef _OPENMP
#pragma omp parallel for collapse(2) default(none) \
    shared(mg, w, Aw, inv_h1_2, inv_h2_2) private(li, lj) schedule(static)
#endif
    for (lj = 1; lj <= mg->part.local_j; ++lj) {
        for (li = 1; li <= mg->part.local_i; ++li) {
            const int id = LIDX(mg, li, lj);
            const double lap =
                (2.0 * w[id] - w[LIDX(mg, li - 1, lj)] -
                 w[LIDX(mg, li + 1, lj)]) * inv_h1_2 +
                (2.0 * w[id] - w[LIDX(mg, li, lj - 1)] -
                 w[LIDX(mg, li, lj + 1)]) * inv_h2_2;

            Aw[id] = -lap + mg->Q[id] * w[id];
        }
    }
}

static void mpi_build_rhs(const MpiGrid *mg, double *B) {
    int li;
    int lj;

    memset(B, 0, (size_t)mg->n_local * sizeof(double));

#ifdef _OPENMP
#pragma omp parallel for collapse(2) default(none) shared(mg, B) \
    private(li, lj) schedule(static)
#endif
    for (lj = 1; lj <= mg->part.local_j; ++lj) {
        for (li = 1; li <= mg->part.local_i; ++li) {
            const int id = LIDX(mg, li, lj);
            B[id] = mg->F[id] + mg->Q[id] * mg->v0[id];
        }
    }
}

static double mpi_dot_E(const MpiGrid *mg, const double *u, const double *v) {
    double local = 0.0;
    double global = 0.0;
    double tp;
    int li;
    int lj;

    tp = timing_wtime();
#ifdef _OPENMP
#pragma omp parallel for collapse(2) default(none) shared(mg, u, v) \
    private(li, lj) reduction(+ : local) schedule(static)
#endif
    for (lj = 1; lj <= mg->part.local_j; ++lj) {
        for (li = 1; li <= mg->part.local_i; ++li) {
            const int id = LIDX(mg, li, lj);
            local += u[id] * v[id];
        }
    }
    g_dot_compute += timing_wtime() - tp;

    tp = timing_wtime();
    MPI_Allreduce(&local, &global, 1, MPI_DOUBLE, MPI_SUM, mg->cart);
    g_dot_comm += timing_wtime() - tp;
    return mg->h1 * mg->h2 * global;
}

static void mpi_apply_D_inv(const MpiGrid *mg, const double *r, double *z) {
    int li;
    int lj;

#ifdef _OPENMP
#pragma omp parallel for collapse(2) default(none) shared(mg, r, z) \
    private(li, lj) schedule(static)
#endif
    for (lj = 1; lj <= mg->part.local_j; ++lj) {
        for (li = 1; li <= mg->part.local_i; ++li) {
            const int id = LIDX(mg, li, lj);
            z[id] = r[id] / mg->diag[id];
        }
    }
}

static void mpi_restore_boundary(MpiGrid *mg) {
    int li;
    int lj;

    for (lj = 0; lj < mg->ny; ++lj) {
        for (li = 0; li < mg->nx; ++li) {
            const int gi = global_i(mg, li);
            const int gj = global_j(mg, lj);
            const int id = LIDX(mg, li, lj);
            if (is_global_boundary(mg, gi, gj)) {
                mg->w[id] = mg->v0[id];
            }
        }
    }
}

static void mpi_copy_interior(const MpiGrid *mg, const double *src,
                              double *dst) {
    int li;
    int lj;

#ifdef _OPENMP
#pragma omp parallel for collapse(2) default(none) shared(mg, src, dst) \
    private(li, lj) schedule(static)
#endif
    for (lj = 1; lj <= mg->part.local_j; ++lj) {
        for (li = 1; li <= mg->part.local_i; ++li) {
            const int id = LIDX(mg, li, lj);
            dst[id] = src[id];
        }
    }
}

static void mpi_update_p_interior(const MpiGrid *mg, const double *z,
                                  double beta, double *p) {
    int li;
    int lj;

#ifdef _OPENMP
#pragma omp parallel for collapse(2) default(none) shared(mg, z, p, beta) \
    private(li, lj) schedule(static)
#endif
    for (lj = 1; lj <= mg->part.local_j; ++lj) {
        for (li = 1; li <= mg->part.local_i; ++li) {
            const int id = LIDX(mg, li, lj);
            p[id] = z[id] + beta * p[id];
        }
    }
}

int mpi_pcg_solve(MpiGrid *mg, double tol, int max_iter, CgStats *stats) {
    double *B = NULL;
    double *r = NULL;
    double *z = NULL;
    double *p = NULL;
    double *Aw = NULL;
    double rz_old = 0.0;
    double t0, tp, t_start, comm_delta = 0.0;
    int iter;
    int li;
    int lj;

    if (!stats) {
        return -1;
    }
    memset(stats, 0, sizeof(*stats));
    t_start = timing_wtime();
    ph_init = ph_apply = ph_dot = ph_precond = ph_update = 0.0;
    ph_halo = ph_comm = g_dot_compute = g_dot_comm = 0.0;

    B = (double *)calloc((size_t)mg->n_local, sizeof(double));
    r = (double *)calloc((size_t)mg->n_local, sizeof(double));
    z = (double *)calloc((size_t)mg->n_local, sizeof(double));
    p = (double *)calloc((size_t)mg->n_local, sizeof(double));
    Aw = (double *)calloc((size_t)mg->n_local, sizeof(double));

    if (!B || !r || !z || !p || !Aw) {
        free(B);
        free(r);
        free(z);
        free(p);
        free(Aw);
        return -1;
    }

    memset(mg->w, 0, (size_t)mg->n_local * sizeof(double));
    mpi_restore_boundary(mg);
    mpi_build_rhs(mg, B);

    exchange_ghosts(mg, mg->w);
    mpi_apply_A(mg, mg->w, Aw);
    for (lj = 1; lj <= mg->part.local_j; ++lj) {
        for (li = 1; li <= mg->part.local_i; ++li) {
            const int id = LIDX(mg, li, lj);
            r[id] = B[id] - Aw[id];
        }
    }

    mpi_apply_D_inv(mg, r, z);
    mpi_copy_interior(mg, z, p);
    rz_old = mpi_dot_E(mg, z, r);

    /* The timer starts after the initial residual, exactly as in the
     * sequential and OpenMP versions, so solve_time is comparable. */
    t0 = timing_wtime();
    ph_init = t0 - t_start;
    g_dot_compute = g_dot_comm = 0.0;
    for (iter = 0; iter < max_iter; ++iter) {
        double alpha;
        double beta;
        double rz_new;
        double Ap_dot;
        double delta_sq = 0.0;
        double global_delta_sq = 0.0;

        tp = timing_wtime();
        exchange_ghosts(mg, p);
        ph_halo += timing_wtime() - tp;
        tp = timing_wtime();
        mpi_apply_A(mg, p, Aw);
        ph_apply += timing_wtime() - tp;
        Ap_dot = mpi_dot_E(mg, Aw, p);
        if (fabs(Ap_dot) < 1e-30) {
            break;
        }

        alpha = rz_old / Ap_dot;

        tp = timing_wtime();
#ifdef _OPENMP
#pragma omp parallel for collapse(2) default(none) \
    shared(mg, p, r, Aw, alpha) private(li, lj) \
    reduction(+ : delta_sq) schedule(static)
#endif
        for (lj = 1; lj <= mg->part.local_j; ++lj) {
            for (li = 1; li <= mg->part.local_i; ++li) {
                const int id = LIDX(mg, li, lj);
                const double d = alpha * p[id];
                mg->w[id] += d;
                r[id] -= alpha * Aw[id];
                delta_sq += d * d;
            }
        }
        ph_update += timing_wtime() - tp;

        tp = timing_wtime();
        MPI_Allreduce(&delta_sq, &global_delta_sq, 1, MPI_DOUBLE,
                      MPI_SUM, mg->cart);
        comm_delta += timing_wtime() - tp;
        stats->last_delta = sqrt(mg->h1 * mg->h2 * global_delta_sq);
        stats->iterations = iter + 1;

        if (stats->last_delta < tol) {
            break;
        }

        tp = timing_wtime();
        mpi_apply_D_inv(mg, r, z);
        ph_precond += timing_wtime() - tp;
        rz_new = mpi_dot_E(mg, z, r);
        if (fabs(rz_old) < 1e-30) {
            break;
        }

        beta = rz_new / rz_old;
        tp = timing_wtime();
        mpi_update_p_interior(mg, z, beta, p);
        ph_update += timing_wtime() - tp;
        rz_old = rz_new;
    }

    stats->solve_time = timing_wtime() - t0;
    ph_dot = g_dot_compute;
    ph_comm = g_dot_comm + comm_delta;
    if (getenv("PHASE") != NULL) {
        int rank = 0;
        MPI_Comm_rank(MPI_COMM_WORLD, &rank);
        if (rank == 0) {
            printf("phase_init=%.6f phase_apply=%.6f phase_dot=%.6f phase_precond=%.6f phase_update=%.6f phase_halo=%.6f phase_comm=%.6f\n",
                   ph_init, ph_apply, ph_dot, ph_precond, ph_update,
                   ph_halo, ph_comm);
        }
    }
    stats->residual_norm = sqrt(mpi_dot_E(mg, r, r));
    stats->restarts = 0;

    free(B);
    free(r);
    free(z);
    free(p);
    free(Aw);
    return 0;
}

int mpi_gather_solution(const MpiGrid *mg, Grid *global) {
    int rank;
    int nprocs;
    int i;
    int li;
    int lj;
    const int count = mg->part.local_i * mg->part.local_j;
    double *buf = NULL;
    int *sizes = NULL;
    int *displs = NULL;
    double *all_data = NULL;
    int local_ok;
    int global_ok;

    MPI_Comm_rank(mg->cart, &rank);
    MPI_Comm_size(mg->cart, &nprocs);

    /* Every rank must take the same collective path; report allocation or
     * argument failures before entering MPI_Gather/Gatherv. */
    local_ok = (rank != 0) || (global != NULL);
    MPI_Allreduce(&local_ok, &global_ok, 1, MPI_INT, MPI_MIN, mg->cart);
    if (!global_ok) {
        return -1;
    }

    buf = (double *)malloc((size_t)count * sizeof(double));
    local_ok = (buf != NULL);
    MPI_Allreduce(&local_ok, &global_ok, 1, MPI_INT, MPI_MIN, mg->cart);
    if (!global_ok) {
        free(buf);
        return -1;
    }

    for (lj = 1; lj <= mg->part.local_j; ++lj) {
        for (li = 1; li <= mg->part.local_i; ++li) {
            const int idx = (li - 1) + mg->part.local_i * (lj - 1);
            buf[idx] = mg->w[LIDX(mg, li, lj)];
        }
    }

    if (rank == 0) {
        sizes = (int *)calloc((size_t)nprocs, sizeof(int));
        displs = (int *)calloc((size_t)nprocs, sizeof(int));
    }
    local_ok = (rank != 0) || (sizes != NULL && displs != NULL);
    MPI_Allreduce(&local_ok, &global_ok, 1, MPI_INT, MPI_MIN, mg->cart);
    if (!global_ok) {
        free(buf);
        free(sizes);
        free(displs);
        return -1;
    }

    MPI_Gather(&count, 1, MPI_INT,
               (rank == 0) ? sizes : NULL, 1, MPI_INT,
               0, mg->cart);

    if (rank == 0) {
        int total = 0;
        displs[0] = 0;
        for (i = 1; i < nprocs; ++i) {
            displs[i] = displs[i - 1] + sizes[i - 1];
        }
        for (i = 0; i < nprocs; ++i) {
            total += sizes[i];
        }
        all_data = (double *)malloc((size_t)total * sizeof(double));
    }
    local_ok = (rank != 0) || (all_data != NULL);
    MPI_Allreduce(&local_ok, &global_ok, 1, MPI_INT, MPI_MIN, mg->cart);
    if (!global_ok) {
        free(buf);
        free(sizes);
        free(displs);
        free(all_data);
        return -1;
    }

    MPI_Gatherv(buf, count, MPI_DOUBLE,
                (rank == 0) ? all_data : NULL,
                (rank == 0) ? sizes : NULL,
                (rank == 0) ? displs : NULL,
                MPI_DOUBLE, 0, mg->cart);

    if (rank == 0) {
        int proc;
        int offset = 0;

        for (proc = 0; proc < nprocs; ++proc) {
            Decompose part;
            int coords[2];
            /* MPI does not guarantee that a Cartesian communicator numbers
             * ranks in row-major order; MS-MPI, for example, uses column-major
             * order.  Always ask the communicator for the actual coordinates
             * instead of reconstructing them from the rank number. */
            MPI_Cart_coords(mg->cart, proc, 2, coords);
            decompose_create_at(&part, mg->M, mg->N,
                                 coords[0], coords[1], proc, nprocs);
            for (lj = 1; lj <= part.local_j; ++lj) {
                for (li = 1; li <= part.local_i; ++li) {
                    const int gi = part.i_start + li - 1;
                    const int gj = part.j_start + lj - 1;
                    const int idx = (li - 1) + part.local_i * (lj - 1);
                    global->w[GRID_IDX(global, gi, gj)] =
                        all_data[offset + idx];
                }
            }
            offset += sizes[proc];
        }
        grid_set_boundary_values(global);
    }

    free(buf);
    free(sizes);
    free(displs);
    free(all_data);
    return 0;
}
