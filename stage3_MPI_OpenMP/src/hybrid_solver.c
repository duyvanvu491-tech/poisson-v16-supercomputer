#include "hybrid_solver.h"
#include "geometry.h"
#include "grid.h"
#include "problem.h"
#include "timing.h"

#include <stdio.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>

#define LIDX(mg, i, j) ((i) + (mg)->nx * (j))

static double ph_init = 0.0;
static double ph_halo = 0.0;
static double ph_comm = 0.0;

/* Tags of the four face exchanges. */
#define TAG_X 10
#define TAG_Y 11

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

/* Nodes that this process owns (halo nodes are not owned). */
static int owned(const MpiGrid *mg, int li, int lj) {
    return li >= 1 && li <= mg->part.local_i && lj >= 1 && lj <= mg->part.local_j;
}

/* Nodes of the outer boundary Gamma = d(Pi): Dirichlet data is prescribed. */
static int on_gamma(const MpiGrid *mg, int gi, int gj) {
    return gi == 0 || gi == mg->M || gj == 0 || gj == mg->N;
}

/*
 * Exchange one halo layer of `u` with the four neighbours.
 * Rows are contiguous in memory, so the y-faces need no packing; the x-faces
 * are packed into halo_send / halo_recv.  Corners are not needed by the
 * five-point stencil.
 */
static void exchange_halo(MpiGrid *mg, double *u) {
    MPI_Status status;
    int left;
    int right;
    int down;
    int up;
    int j;

    MPI_Cart_shift(mg->cart, 0, 1, &left, &right);
    MPI_Cart_shift(mg->cart, 1, 1, &down, &up);

    if (left != MPI_PROC_NULL) {
        for (j = 1; j <= mg->part.local_j; ++j) {
            mg->halo_send[j - 1] = u[LIDX(mg, 1, j)];
        }
        MPI_Sendrecv(mg->halo_send, mg->part.local_j, MPI_DOUBLE, left, TAG_X,
                     mg->halo_recv, mg->part.local_j, MPI_DOUBLE, left, TAG_X,
                     mg->cart, &status);
        for (j = 1; j <= mg->part.local_j; ++j) {
            u[LIDX(mg, 0, j)] = mg->halo_recv[j - 1];
        }
    }
    if (right != MPI_PROC_NULL) {
        for (j = 1; j <= mg->part.local_j; ++j) {
            mg->halo_send[j - 1] = u[LIDX(mg, mg->part.local_i, j)];
        }
        MPI_Sendrecv(mg->halo_send, mg->part.local_j, MPI_DOUBLE, right, TAG_X,
                     mg->halo_recv, mg->part.local_j, MPI_DOUBLE, right, TAG_X,
                     mg->cart, &status);
        for (j = 1; j <= mg->part.local_j; ++j) {
            u[LIDX(mg, mg->nx - 1, j)] = mg->halo_recv[j - 1];
        }
    }

    if (down != MPI_PROC_NULL) {
        MPI_Sendrecv(&u[LIDX(mg, 1, 1)], mg->part.local_i, MPI_DOUBLE, down, TAG_Y,
                     &u[LIDX(mg, 1, 0)], mg->part.local_i, MPI_DOUBLE, down, TAG_Y,
                     mg->cart, &status);
    }
    if (up != MPI_PROC_NULL) {
        MPI_Sendrecv(&u[LIDX(mg, 1, mg->part.local_j)], mg->part.local_i, MPI_DOUBLE, up, TAG_Y,
                     &u[LIDX(mg, 1, mg->ny - 1)], mg->part.local_i, MPI_DOUBLE, up, TAG_Y,
                     mg->cart, &status);
    }
}

int mpi_grid_create(MpiGrid *mg, int M, int N, MPI_Comm comm) {
    int rank;
    int nprocs;

    MPI_Comm_rank(comm, &rank);
    MPI_Comm_size(comm, &nprocs);

    memset(mg, 0, sizeof(*mg));
    mg->cart = MPI_COMM_NULL;

    mg->M = M;
    mg->N = N;
    mg->A1 = PI_A1;
    mg->B1 = PI_B1;
    mg->A2 = PI_A2;
    mg->B2 = PI_B2;
    mg->h1 = (mg->B1 - mg->A1) / (double)M;
    mg->h2 = (mg->B2 - mg->A2) / (double)N;
    mg->h = (mg->h1 > mg->h2) ? mg->h1 : mg->h2;
    /* Assignment, variant 16: epsilon = h^2, h = max(h1, h2). */
    mg->eps = mg->h * mg->h;
    mg->inv_eps2 = 1.0 / (mg->eps * mg->eps);

    /* px x py process grid: the most square factorisation of P. */
    if (decompose_choose_factors(nprocs, &mg->dims[0], &mg->dims[1]) != 0) {
        return -1;
    }
    if (mg->dims[0] > M - 1 || mg->dims[1] > N - 1) {
        return -1; /* more processes than interior nodes in some direction */
    }
    mg->periods[0] = 0;
    mg->periods[1] = 0;

    if (MPI_Cart_create(comm, 2, mg->dims, mg->periods, 0, &mg->cart) != MPI_SUCCESS) {
        return -1;
    }
    MPI_Comm_rank(mg->cart, &rank);
    MPI_Cart_coords(mg->cart, rank, 2, mg->coords);

    /*
     * MPI does not guarantee that the rank order of a Cartesian communicator
     * is row-major, therefore the block is derived from the coordinates of
     * the process and not from its rank in MPI_COMM_WORLD.
     */
    if (decompose_create_at(&mg->part, M, N, mg->coords[0], mg->coords[1],
                            rank, nprocs) != 0) {
        mpi_grid_destroy(mg);
        return -1;
    }
    if (mg->part.local_i < 1 || mg->part.local_j < 1) {
        mpi_grid_destroy(mg);
        return -1;
    }

    mg->nx = mg->part.local_i + 2;
    mg->ny = mg->part.local_j + 2;
    mg->n_local = mg->nx * mg->ny;
    mg->halo_cap = (mg->part.local_i > mg->part.local_j) ? mg->part.local_i
                                                         : mg->part.local_j;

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
}

void mpi_grid_build_coefficients(MpiGrid *mg) {
    const double inv_h1_2 = 1.0 / (mg->h1 * mg->h1);
    const double inv_h2_2 = 1.0 / (mg->h2 * mg->h2);
    const double cell_area = mg->h1 * mg->h2;
    int li;
    int lj;

    /* One pass over the local block, so it is left outside the OpenMP region. */
    for (lj = 0; lj < mg->ny; ++lj) {
        for (li = 0; li < mg->nx; ++li) {
            const int id = LIDX(mg, li, lj);

            mg->v0[id] = v0(gx(mg, li), gy(mg, lj));
            mg->w[id] = mg->v0[id];

            if (!owned(mg, li, lj)) {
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
                const double area_D = cell_area_in_domain(x_lo, y_lo, x_hi, y_hi);
                const double frac = area_D / cell_area;

                mg->Q[id] = (1.0 - frac) * mg->inv_eps2;
                mg->F[id] = frac * f_rhs(gx(mg, li), gy(mg, lj));
                mg->diag[id] = 2.0 * inv_h1_2 + 2.0 * inv_h2_2 + mg->Q[id];
            }
        }
    }
}

/*
 * Au = -Laplace(u) + Q u on the owned nodes; the halo of u must be up to date.
 * Only owned rows are written, therefore the halo of Au keeps whatever it had:
 * every kernel below reads Au on owned nodes only.
 */
static void apply_A_local(const MpiGrid *mg, const double *u, double *Au) {
    const double inv_h1_2 = 1.0 / (mg->h1 * mg->h1);
    const double inv_h2_2 = 1.0 / (mg->h2 * mg->h2);
    int lj;

#ifdef _OPENMP
#pragma omp parallel for default(none) \
    shared(mg, u, Au, inv_h1_2, inv_h2_2) schedule(static)
#endif
    for (lj = 1; lj <= mg->part.local_j; ++lj) {
        int li;
        for (li = 1; li <= mg->part.local_i; ++li) {
            const int id = LIDX(mg, li, lj);
            const double lap =
                (2.0 * u[id] - u[LIDX(mg, li - 1, lj)] - u[LIDX(mg, li + 1, lj)]) * inv_h1_2 +
                (2.0 * u[id] - u[LIDX(mg, li, lj - 1)] - u[LIDX(mg, li, lj + 1)]) * inv_h2_2;

            Au[id] = -lap + mg->Q[id] * u[id];
        }
    }
}

static void build_rhs_local(const MpiGrid *mg, double *B) {
    int lj;

    memset(B, 0, (size_t)mg->n_local * sizeof(double));

#ifdef _OPENMP
#pragma omp parallel for default(none) shared(mg, B) schedule(static)
#endif
    for (lj = 1; lj <= mg->part.local_j; ++lj) {
        int li;
        for (li = 1; li <= mg->part.local_i; ++li) {
            const int id = LIDX(mg, li, lj);
            B[id] = mg->F[id] + mg->Q[id] * mg->v0[id];
        }
    }
}

/* Scalar product with the energy weights h1*h2 over the owned nodes. */
static double dot_E_local(const MpiGrid *mg, const double *u, const double *v) {
    double sum = 0.0;
    double global = 0.0;
    int lj;

#ifdef _OPENMP
#pragma omp parallel for default(none) shared(mg, u, v) reduction(+ : sum) \
    schedule(static)
#endif
    for (lj = 1; lj <= mg->part.local_j; ++lj) {
        int li;
        for (li = 1; li <= mg->part.local_i; ++li) {
            const int id = LIDX(mg, li, lj);
            sum += u[id] * v[id];
        }
    }

    MPI_Allreduce(&sum, &global, 1, MPI_DOUBLE, MPI_SUM, mg->cart);
    return mg->h1 * mg->h2 * global;
}

static void apply_D_inv_local(const MpiGrid *mg, const double *r, double *z) {
    int lj;

#ifdef _OPENMP
#pragma omp parallel for default(none) shared(mg, r, z) schedule(static)
#endif
    for (lj = 1; lj <= mg->part.local_j; ++lj) {
        int li;
        for (li = 1; li <= mg->part.local_i; ++li) {
            const int id = LIDX(mg, li, lj);
            z[id] = r[id] / mg->diag[id];
        }
    }
}

/* Keep the Dirichlet data on Gamma = d(Pi) on the blocks that touch it. */
static void set_gamma_node(MpiGrid *mg, int li, int lj) {
    if (on_gamma(mg, global_i(mg, li), global_j(mg, lj))) {
        const int id = LIDX(mg, li, lj);
        mg->w[id] = mg->v0[id];
    }
}

/*
 * Only the perimeter of a block can contain nodes of Gamma, so the cost of
 * this procedure is O(perimeter) and not O(area); it is called every iteration.
 */
static void restore_boundary(MpiGrid *mg) {
    int li;
    int lj;

    for (li = 0; li < mg->nx; ++li) {
        set_gamma_node(mg, li, 0);
        set_gamma_node(mg, li, mg->ny - 1);
    }
    for (lj = 1; lj < mg->ny - 1; ++lj) {
        set_gamma_node(mg, 0, lj);
        set_gamma_node(mg, mg->nx - 1, lj);
    }
}

static void copy_interior(const MpiGrid *mg, const double *src, double *dst) {
    int lj;

#ifdef _OPENMP
#pragma omp parallel for default(none) shared(mg, src, dst) schedule(static)
#endif
    for (lj = 1; lj <= mg->part.local_j; ++lj) {
        int li;
        for (li = 1; li <= mg->part.local_i; ++li) {
            const int id = LIDX(mg, li, lj);
            dst[id] = src[id];
        }
    }
}

/*
 * Preconditioned conjugate gradients on the MPI blocks.
 *
 * Every iteration needs two global scalar products: (A p, p) together with
 * (p, p) in one sweep, and (D^{-1} r, r) together with the application of
 * D^{-1} in another sweep.  That is two MPI_Allreduce calls per iteration
 * instead of three, and both are fused with the kernel that produces the
 * vectors they consume.
 */
int mpi_pcg_solve(MpiGrid *mg, double tol, int max_iter, CgStats *stats) {
    double *B = NULL;
    double *r = NULL;
    double *z = NULL;
    double *p = NULL;
    double *Au = NULL;
    double rz_old;
    double t0, tp, t_start;

    if (!stats) {
        return -1;
    }
    memset(stats, 0, sizeof(*stats));
    t_start = timing_wtime();
    ph_init = ph_halo = ph_comm = 0.0;

    B = (double *)calloc((size_t)mg->n_local, sizeof(double));
    r = (double *)calloc((size_t)mg->n_local, sizeof(double));
    z = (double *)calloc((size_t)mg->n_local, sizeof(double));
    p = (double *)calloc((size_t)mg->n_local, sizeof(double));
    Au = (double *)calloc((size_t)mg->n_local, sizeof(double));

    if (!B || !r || !z || !p || !Au) {
        free(B);
        free(r);
        free(z);
        free(p);
        free(Au);
        return -1;
    }

    /* w^(0) = 0 inside D(Pi), w = v0 on Gamma. */
    memset(mg->w, 0, (size_t)mg->n_local * sizeof(double));
    restore_boundary(mg);
    build_rhs_local(mg, B);

    MPI_Barrier(mg->cart);

    /* r^(0) = B - A w^(0) on the owned nodes; the halo of r is never read. */
    exchange_halo(mg, mg->w);
    apply_A_local(mg, mg->w, Au);
    {
        int lj;
#ifdef _OPENMP
#pragma omp parallel for default(none) shared(mg, B, r, Au) schedule(static)
#endif
        for (lj = 1; lj <= mg->part.local_j; ++lj) {
            int li;
            for (li = 1; li <= mg->part.local_i; ++li) {
                const int id = LIDX(mg, li, lj);
                r[id] = B[id] - Au[id];
            }
        }
    }

    apply_D_inv_local(mg, r, z);
    copy_interior(mg, z, p);
    rz_old = dot_E_local(mg, z, r);
    /* Time only the CG iterations; the initial residual is setup. */
    t0 = timing_wtime();
    ph_init = t0 - t_start;

    /*
     * One CG iteration needs two global scalar products; the increments of the
     * solution are not stored, because ||w^(k+1) - w^(k)||_E = |alpha_k| *
     * ||p^(k)||_E holds exactly (the boundary nodes never change), so (p,p) is
     * accumulated in the same sweep as (Ap,p).
     *
     * The whole loop runs inside ONE OpenMP parallel region: the kernels are
     * `omp for` loops, the halo exchange and the two MPI_Allreduce calls run in
     * `omp master` blocks.  `master` rather than `single` is used on purpose:
     * MPI_THREAD_FUNNELED allows MPI calls only from the thread that called
     * MPI_Init, and only `master` guarantees that it is thread 0 that executes
     * the block (`single` may be picked up by any thread).  A `master` block
     * emits no barrier of its own, so each one is followed by an explicit
     * `omp barrier`; the number of synchronisation points is therefore the same
     * as with `single`: 4 master/barrier pairs plus the 4 implicit barriers of
     * the `for` loops = 8 per iteration (the matrix-vector loop is `nowait`).
     * One fork/join per solve instead of one per kernel keeps that cost out of
     * the inner loop.
     */
    {
        int stop = 0; /* the iteration must not change the solution */
        int last = 0; /* the solution was updated, the tolerance is met */
        double alpha = 0.0;
        double beta = 0.0;
        double delta = 0.0;
        double rz_new = 0.0;
        double ap = 0.0; /* (A p, p), reduction accumulator */
        double pp = 0.0; /* (p, p),   reduction accumulator */
        double zr = 0.0; /* (z, r),   reduction accumulator */
        const double cell_area = mg->h1 * mg->h2;

#ifdef _OPENMP
#pragma omp parallel default(none)                                            \
    shared(mg, stats, r, z, p, Au, tol, max_iter, stop, last, alpha, beta,     \
               delta, rz_old, rz_new, ap, pp, zr, cell_area)
#endif
        {
            const double inv_h1_2 = 1.0 / (mg->h1 * mg->h1);
            const double inv_h2_2 = 1.0 / (mg->h2 * mg->h2);
            int k; /* private copy of the iteration counter: every thread */
                   /* runs the same number of passes, none of them owns `k` */
            int lj;

            /*
             * `master` was deprecated in OpenMP 5.1 in favour of `masked`, but
             * `masked` is not accepted by the older compilers the cluster
             * modules provide, so `master` stays and the (harmless) diagnostic
             * is switched off around the four blocks below.  GCC < 12 does not
             * know the warning at all, hence the version guard.
             */
#if defined(__GNUC__) && !defined(__clang__) && __GNUC__ >= 12
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wdeprecated-openmp"
#endif

            for (k = 0; k < max_iter && !stop && !last; ++k) {
                /*
                 * Reset the accumulators and refresh the halo of p.
                 *
                 * The two assignments are load-bearing, not cosmetic: gcc
                 * lowers `reduction(+ : ap, pp)` so that the thread copies are
                 * *added* to whatever the original variable already holds.  A
                 * missing reset therefore makes the products grow from one
                 * iteration to the next, alpha collapses, and CG stops
                 * converging (verified: 50 000 iterations, delta ~ 6e-2).
                 */
#ifdef _OPENMP
#pragma omp master
#endif
                {
                    ap = 0.0;
                    pp = 0.0;
                    tp = timing_wtime();
                    exchange_halo(mg, p);
                    ph_halo += timing_wtime() - tp;
                }
#ifdef _OPENMP
#pragma omp barrier
#endif

                /* Au = A p on the owned nodes. */
#ifdef _OPENMP
#pragma omp for schedule(static) nowait
#endif
                for (lj = 1; lj <= mg->part.local_j; ++lj) {
                    int li;
                    for (li = 1; li <= mg->part.local_i; ++li) {
                        const int id = LIDX(mg, li, lj);
                        const double lap =
                            (2.0 * p[id] - p[LIDX(mg, li - 1, lj)] -
                             p[LIDX(mg, li + 1, lj)]) * inv_h1_2 +
                            (2.0 * p[id] - p[LIDX(mg, li, lj - 1)] -
                             p[LIDX(mg, li, lj + 1)]) * inv_h2_2;

                        Au[id] = -lap + mg->Q[id] * p[id];
                    }
                }

                /* The two scalar products in one sweep over the block. */
#ifdef _OPENMP
#pragma omp for schedule(static) reduction(+ : ap, pp)
#endif
                for (lj = 1; lj <= mg->part.local_j; ++lj) {
                    int li;
                    for (li = 1; li <= mg->part.local_i; ++li) {
                        const int id = LIDX(mg, li, lj);
                        ap += Au[id] * p[id];
                        pp += p[id] * p[id];
                    }
                }

#ifdef _OPENMP
#pragma omp master
#endif
                {
                    double local[2];
                    double global[2];

                    local[0] = ap;
                    local[1] = pp;
                    tp = timing_wtime();
                    MPI_Allreduce(local, global, 2, MPI_DOUBLE, MPI_SUM, mg->cart);
                    ph_comm += timing_wtime() - tp;

                    if (fabs(cell_area * global[0]) < 1e-30) {
                        stop = 1;
                    } else {
                        alpha = rz_old / (cell_area * global[0]);
                        delta = fabs(alpha) * sqrt(cell_area * global[1]);
                        stats->last_delta = delta;
                        stats->iterations = k + 1;
                        if (delta < tol) {
                            last = 1; /* still apply this step, then exit */
                        }
                    }
                }
#ifdef _OPENMP
#pragma omp barrier
#endif
                if (stop) {
                    continue;
                }
                /* w += alpha p and r -= alpha Au. */
#ifdef _OPENMP
#pragma omp for schedule(static)
#endif
                for (lj = 1; lj <= mg->part.local_j; ++lj) {
                    int li;
                    for (li = 1; li <= mg->part.local_i; ++li) {
                        const int id = LIDX(mg, li, lj);
                        mg->w[id] += alpha * p[id];
                        r[id] -= alpha * Au[id];
                    }
                }

                /* Dirichlet data on Gamma = d(Pi): perimeter only. */
#ifdef _OPENMP
#pragma omp master
#endif
                {
                    restore_boundary(mg);
                    zr = 0.0; /* load-bearing, see the note above the loop */
                }
#ifdef _OPENMP
#pragma omp barrier
#endif
                if (last) {
                    continue;
                }

                /* z = D^{-1} r together with (z, r). */
#ifdef _OPENMP
#pragma omp for schedule(static) reduction(+ : zr)
#endif
                for (lj = 1; lj <= mg->part.local_j; ++lj) {
                    int li;
                    for (li = 1; li <= mg->part.local_i; ++li) {
                        const int id = LIDX(mg, li, lj);
                        const double zi = r[id] / mg->diag[id];
                        z[id] = zi;
                        zr += zi * r[id];
                    }
                }

#ifdef _OPENMP
#pragma omp master
#endif
                {
                    double global = 0.0;

                    tp = timing_wtime();
                    MPI_Allreduce(&zr, &global, 1, MPI_DOUBLE, MPI_SUM, mg->cart);
                    ph_comm += timing_wtime() - tp;
                    rz_new = cell_area * global;

                    if (fabs(rz_old) < 1e-30) {
                        stop = 1;
                    } else {
                        beta = rz_new / rz_old;
                        rz_old = rz_new;
                    }
                }
#ifdef _OPENMP
#pragma omp barrier
#endif
                if (stop) {
                    continue;
                }

                /* p = z + beta p. */
#ifdef _OPENMP
#pragma omp for schedule(static)
#endif
                for (lj = 1; lj <= mg->part.local_j; ++lj) {
                    int li;
                    for (li = 1; li <= mg->part.local_i; ++li) {
                        const int id = LIDX(mg, li, lj);
                        p[id] = z[id] + beta * p[id];
                    }
                }
            }
#if defined(__GNUC__) && !defined(__clang__) && __GNUC__ >= 12
#pragma GCC diagnostic pop
#endif
        }
    }

    stats->residual_norm = sqrt(dot_E_local(mg, r, r));
    stats->solve_time = timing_wtime() - t0;
    if (getenv("PHASE") != NULL) {
        int rank = 0;
        double compute;
        MPI_Comm_rank(MPI_COMM_WORLD, &rank);
        compute = stats->solve_time - ph_halo - ph_comm;
        if (rank == 0) {
            printf("phase_init=%.6f phase_halo=%.6f phase_comm=%.6f phase_compute=%.6f\n",
                   ph_init, ph_halo, ph_comm, compute);
        }
    }

    free(B);
    free(r);
    free(z);
    free(p);
    free(Au);
    return 0;
}

/*
 * Collect the interior of the solution on rank 0 into the global grid.
 * The description of every block is gathered together with the data, so the
 * result does not depend on the rank order of the Cartesian communicator.
 */
int mpi_gather_solution(const MpiGrid *mg, Grid *global) {
    int rank;
    int nprocs;
    const int count = mg->part.local_i * mg->part.local_j;
    int meta[4];
    int *all_meta = NULL;
    int *sizes = NULL;
    int *displs = NULL;
    double *buf = NULL;
    double *all_data = NULL;
    int li;
    int lj;

    MPI_Comm_rank(mg->cart, &rank);
    MPI_Comm_size(mg->cart, &nprocs);

    meta[0] = mg->part.i_start;
    meta[1] = mg->part.j_start;
    meta[2] = mg->part.local_i;
    meta[3] = mg->part.local_j;

    buf = (double *)malloc((size_t)count * sizeof(double));
    if (!buf) {
        return -1;
    }

    for (lj = 0; lj < mg->part.local_j; ++lj) {
        for (li = 0; li < mg->part.local_i; ++li) {
            buf[li + mg->part.local_i * lj] = mg->w[LIDX(mg, li + 1, lj + 1)];
        }
    }

    if (rank == 0) {
        all_meta = (int *)calloc((size_t)(4 * nprocs), sizeof(int));
        sizes = (int *)calloc((size_t)nprocs, sizeof(int));
        displs = (int *)calloc((size_t)nprocs, sizeof(int));
        if (!all_meta || !sizes || !displs) {
            free(buf);
            free(all_meta);
            free(sizes);
            free(displs);
            return -1;
        }
    }

    MPI_Gather(meta, 4, MPI_INT, all_meta, 4, MPI_INT, 0, mg->cart);

    if (rank == 0) {
        int proc;
        int offset = 0;

        for (proc = 0; proc < nprocs; ++proc) {
            sizes[proc] = all_meta[4 * proc + 2] * all_meta[4 * proc + 3];
            displs[proc] = offset;
            offset += sizes[proc];
        }

        all_data = (double *)malloc((size_t)offset * sizeof(double));
        if (!all_data) {
            free(buf);
            free(all_meta);
            free(sizes);
            free(displs);
            return -1;
        }
    }

    MPI_Gatherv(buf, count, MPI_DOUBLE, all_data, sizes, displs, MPI_DOUBLE, 0, mg->cart);

    if (rank == 0 && global) {
        int proc;

        for (proc = 0; proc < nprocs; ++proc) {
            const int i_start = all_meta[4 * proc + 0];
            const int j_start = all_meta[4 * proc + 1];
            const int l_i = all_meta[4 * proc + 2];
            const int l_j = all_meta[4 * proc + 3];

            for (lj = 0; lj < l_j; ++lj) {
                for (li = 0; li < l_i; ++li) {
                    const int gi = i_start + li;
                    const int gj = j_start + lj;
                    global->w[GRID_IDX(global, gi, gj)] =
                        all_data[displs[proc] + li + l_i * lj];
                }
            }
        }
        /* The nodes of d(Pi) are not distributed, they are restored here. */
        grid_set_boundary_values(global);
    }

    free(buf);
    free(all_meta);
    free(sizes);
    free(displs);
    if (rank == 0) {
        free(all_data);
    }
    return 0;
}
