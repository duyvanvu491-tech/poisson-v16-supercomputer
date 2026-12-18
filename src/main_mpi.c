#include "decompose.h"
#include "grid.h"
#include "io.h"
#include "mpi_solver.h"
#include "problem.h"
#include "timing.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void print_usage(const char *prog) {
    fprintf(stderr,
            "Usage: mpirun -np P %s [M] [N] [tol] [output_vtk]\n", prog);
    fprintf(stderr, "  Defaults: M=80 N=80 tol=%g vtk=solution_mpi.vtk\n",
            DEFAULT_TOL);
    fprintf(stderr, "  Use /dev/null (Linux) or NUL (Windows) to skip VTK.\n");
}

static int is_null_path(const char *path) {
    return !path || !path[0] ||
           strcmp(path, "/dev/null") == 0 ||
           strcmp(path, "NUL") == 0 ||
           strcmp(path, "nul") == 0;
}

int main(int argc, char **argv) {
    int M = 80;
    int N = 80;
    double tol = DEFAULT_TOL;
    const char *vtk_path = "solution_mpi.vtk";
    int rank = 0;
    int nprocs = 1;
    int want_vtk;
    int exit_code = 0;
    MpiGrid mg;
    CgStats stats;
    double t0;
    double build_time;
    double t_fin;

    MPI_Init(&argc, &argv);
    MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    MPI_Comm_size(MPI_COMM_WORLD, &nprocs);

    if (argc > 1) {
        if (argc < 3) {
            if (rank == 0) {
                print_usage(argv[0]);
            }
            MPI_Finalize();
            return 1;
        }
        M = atoi(argv[1]);
        N = atoi(argv[2]);
    }
    if (argc > 3) {
        tol = atof(argv[3]);
    }
    if (argc > 4) {
        vtk_path = argv[4];
    }

    if (M < 2 || N < 2) {
        if (rank == 0) {
            fprintf(stderr, "M and N must be >= 2\n");
        }
        MPI_Finalize();
        return 1;
    }

    MPI_Barrier(MPI_COMM_WORLD);
    t0 = timing_wtime();
    if (mpi_grid_create(&mg, M, N, MPI_COMM_WORLD) != 0) {
        if (rank == 0) {
            fprintf(stderr, "mpi_grid_create failed\n");
        }
        MPI_Finalize();
        return 1;
    }
    mpi_grid_build_coefficients(&mg);
    MPI_Barrier(MPI_COMM_WORLD);
    build_time = timing_wtime() - t0;

    if (mpi_pcg_solve(&mg, tol, MAX_CG_ITERS, &stats) != 0) {
        if (rank == 0) {
            fprintf(stderr, "mpi_pcg_solve failed\n");
        }
        mpi_grid_destroy(&mg);
        MPI_Finalize();
        return 1;
    }

    want_vtk = !is_null_path(vtk_path);
    if (want_vtk) {
        Grid *global = NULL;

        if (rank == 0) {
            global = grid_create(M, N);
            if (!global) {
                fprintf(stderr, "grid_create (global gather) failed\n");
            }
        }
        if (mpi_gather_solution(&mg, global) != 0) {
            if (rank == 0) {
                fprintf(stderr, "warning: mpi_gather_solution failed\n");
            }
            exit_code = 1;
        } else if (rank == 0 && global) {
            if (write_solution_vtk(global, vtk_path) != 0) {
                fprintf(stderr, "warning: failed to write %s\n", vtk_path);
                exit_code = 1;
            }
        }
        if (rank == 0) {
            grid_destroy(global);
        }
    }

    if (rank == 0) {
        printf("variant=16 mode=mpi M=%d N=%d procs=%d px=%d py=%d "
               "h1=%.6e h2=%.6e eps=%.6e\n",
               M, N, nprocs, mg.part.px, mg.part.py,
               mg.h1, mg.h2, mg.eps);
        printf("threads=1\n");
        printf("build_time=%.6f solve_time=%.6f iterations=%d "
               "residual=%.6e delta=%.6e restarts=0\n",
               build_time, stats.solve_time, stats.iterations,
               stats.residual_norm, stats.last_delta);
        printf("vtk=%s\n", vtk_path);
    }

    t_fin = timing_wtime();
    mpi_grid_destroy(&mg);
    if (rank == 0) {
        printf("finalize_time=%.6f\n", timing_wtime() - t_fin);
    }
    MPI_Finalize();
    return exit_code;
}
