#include "grid.h"
#include "hybrid_solver.h"
#include "io.h"
#include "problem.h"
#include "timing.h"

#include <mpi.h>

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifdef _OPENMP
#include <omp.h>
#endif

/*
 * MPI + OpenMP solver.
 *
 *   mpiexec -n P ./poisson_hybrid M N [tol] [threads] [vtk]
 *
 * Every MPI process owns one block of the grid and works on it with
 * `threads` OpenMP threads; the halo layers are exchanged with MPI.
 */
int main(int argc, char **argv) {
    int M = 80;
    int N = 80;
    double tol = DEFAULT_TOL;
    int nth = 0;
    const char *vtk = "solution_hybrid.vtk";
    int rank;
    int nprocs;
    int provided = MPI_THREAD_SINGLE;
    int status = 0;
    MpiGrid mg;
    CgStats st;
    Grid *global = NULL;
    double t_build;
    double t_total;
    double t0;
    double t_fin;

    /*
     * Only the master thread ever calls MPI (the halo exchange and the two
     * Allreduce calls sit in `omp master` blocks), so MPI_THREAD_FUNNELED is
     * the level we ask for; the runtime may give us less, in which case the
     * program still runs because of the same restriction.  `master` (not
     * `single`) is what makes the FUNNELED promise hold: thread 0 is the one
     * that called MPI_Init_thread().
     */
#ifdef _WIN32
    _putenv_s("OMP_PROC_BIND", "false");
#else
    /*
     * Polus/Spectrum MPI: with the default OpenMP thread binding the
     * collectives of a multi-process run become two orders of magnitude
     * slower (about 60 ms per iteration at p=2).  Disabling the binding
     * restores the normal behaviour and is safe for all p and t.
     */
    setenv("OMP_PROC_BIND", "false", 0);
#endif
    MPI_Init_thread(&argc, &argv, MPI_THREAD_FUNNELED, &provided);
    MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    MPI_Comm_size(MPI_COMM_WORLD, &nprocs);

    if (provided < MPI_THREAD_FUNNELED && rank == 0) {
        fprintf(stderr,
                "warning: MPI provides thread level %d (< MPI_THREAD_FUNNELED); "
                "all MPI calls come from the master thread anyway\n",
                provided);
    }

    if (argc >= 3) {
        M = atoi(argv[1]);
        N = atoi(argv[2]);
    } else if (argc == 2) {
        if (rank == 0) {
            fprintf(stderr, "usage: %s M N [tol] [threads] [vtk]\n", argv[0]);
        }
        MPI_Finalize();
        return 1;
    }
    if (argc >= 4) {
        tol = atof(argv[3]);
    }
    if (argc >= 5) {
        nth = atoi(argv[4]);
    }
    if (argc >= 6) {
        vtk = argv[5];
    }

    if (M < 4 || N < 4) {
        if (rank == 0) {
            fprintf(stderr, "M and N must be >= 4 for the parallel version\n");
        }
        MPI_Finalize();
        return 1;
    }

#ifdef _OPENMP
    omp_set_dynamic(0);
    if (nth > 0) {
        omp_set_num_threads(nth);
    }
#endif

    t0 = timing_wtime();

    if (mpi_grid_create(&mg, M, N, MPI_COMM_WORLD) != 0) {
        if (rank == 0) {
            fprintf(stderr,
                    "cannot build the decomposition: %d processes for a %dx%d grid\n",
                    nprocs, M, N);
        }
        MPI_Finalize();
        return 1;
    }

    mpi_grid_build_coefficients(&mg);
    t_build = timing_wtime() - t0;

    if (mpi_pcg_solve(&mg, tol, MAX_CG_ITERS, &st) != 0) {
        if (rank == 0) {
            fprintf(stderr, "mpi_pcg_solve failed\n");
        }
        status = 1;
    }

    if (status == 0 && vtk && vtk[0] && strcmp(vtk, "/dev/null") != 0) {
        if (rank == 0) {
            global = grid_create(M, N);
            if (!global) {
                status = 1;
            }
        }
        if (status == 0 && mpi_gather_solution(&mg, global) != 0) {
            status = 1;
        }
        if (rank == 0 && status == 0) {
            write_solution_vtk(global, vtk);
        }
    }

    t_total = timing_wtime() - t0;

    if (rank == 0 && status == 0) {
        printf("variant=16 mode=mpi+omp M=%d N=%d h1=%.6e h2=%.6e eps=%.6e\n",
               M, N, mg.h1, mg.h2, mg.eps);
#ifdef _OPENMP
        printf("procs=%d dims=%dx%d threads=%d\n", nprocs, mg.dims[0], mg.dims[1],
               omp_get_max_threads());
#else
        printf("procs=%d dims=%dx%d threads=1\n", nprocs, mg.dims[0], mg.dims[1]);
#endif
        printf("rank0_block i=[%d,%d] j=[%d,%d] local=%dx%d\n",
               mg.part.i_start, mg.part.i_end, mg.part.j_start, mg.part.j_end,
               mg.part.local_i, mg.part.local_j);
        printf("mpi_thread_level=%d requested=%d\n", provided,
               (int)MPI_THREAD_FUNNELED);
        printf("build_time=%.6f solve_time=%.6f total_time=%.6f iterations=%d residual=%.6e delta=%.6e\n",
               t_build, st.solve_time, t_total, st.iterations, st.residual_norm,
               st.last_delta);
        printf("vtk=%s\n", vtk);
    }

    t_fin = timing_wtime();
    mpi_grid_destroy(&mg);
    grid_destroy(global);
    if (rank == 0) {
        printf("finalize_time=%.6f\n", timing_wtime() - t_fin);
    }

    MPI_Finalize();
    return status;
}
