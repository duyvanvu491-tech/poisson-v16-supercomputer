#include <mpi.h>
#include <cuda_runtime.h>

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

extern "C" {
#include "grid.h"
#include "hybrid_solver.h"
#include "io.h"
#include "problem.h"
#include "cuda_solver.h"
}

int main(int argc, char **argv) {
    int M = 1024;
    int N = 1024;
    double tol = DEFAULT_TOL;
    int vtk_arg = 0;
    const char *vtk = "solution_cuda.vtk";
    int rank;
    int nprocs;
    int ndev = 0;
    MpiGrid mg;
    CgStats st;
    CudaTiming ct;
    Grid *global = NULL;
    double t0;
    double t_build;
    double t_total;
    double t_fin0;
    double t_fin;
    int status = 0;
    int profile;

    MPI_Init(&argc, &argv);
    MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    MPI_Comm_size(MPI_COMM_WORLD, &nprocs);

    if (argc >= 3) {
        M = atoi(argv[1]);
        N = atoi(argv[2]);
    } else if (argc == 2) {
        if (rank == 0) {
            fprintf(stderr, "usage: %s M N [tol] [vtk]\n", argv[0]);
        }
        MPI_Finalize();
        return 1;
    }
    if (argc >= 4) {
        tol = atof(argv[3]);
    }
    if (argc >= 5) {
        vtk_arg = 1;
        vtk = argv[4];
    }
    profile = (getenv("CUDA_PROFILE") != NULL);

    if (M < 4 || N < 4) {
        if (rank == 0) {
            fprintf(stderr, "M and N must be >= 4\n");
        }
        MPI_Finalize();
        return 1;
    }

    if (cudaGetDeviceCount(&ndev) != cudaSuccess || ndev < 1) {
        if (rank == 0) {
            fprintf(stderr, "no CUDA device found\n");
        }
        MPI_Finalize();
        return 1;
    }
    if (cudaSetDevice(rank % ndev) != cudaSuccess) {
        if (rank == 0) {
            fprintf(stderr, "cudaSetDevice failed\n");
        }
        MPI_Finalize();
        return 1;
    }

    t0 = MPI_Wtime();
    if (mpi_grid_create(&mg, M, N, MPI_COMM_WORLD) != 0) {
        if (rank == 0) {
            fprintf(stderr, "cannot build decomposition\n");
        }
        MPI_Finalize();
        return 1;
    }
    mpi_grid_build_coefficients(&mg);
    t_build = MPI_Wtime() - t0;

    memset(&ct, 0, sizeof(ct));
    if (cuda_pcg_solve(&mg, tol, MAX_CG_ITERS, &st, &ct, profile) != 0) {
        if (rank == 0) {
            fprintf(stderr, "cuda_pcg_solve failed\n");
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

    t_total = MPI_Wtime() - t0;
    if (rank == 0 && status == 0) {
        printf("variant=16 mode=mpi+cuda M=%d N=%d h1=%.6e h2=%.6e eps=%.6e\n",
               M, N, mg.h1, mg.h2, mg.eps);
        printf("procs=%d dims=%dx%d devices=%d\n", nprocs, mg.dims[0], mg.dims[1],
               ndev);
        printf("build_time=%.6f solve_time=%.6f total_time=%.6f iterations=%d residual=%.6e delta=%.6e\n",
               t_build, st.solve_time, t_total, st.iterations, st.residual_norm,
               st.last_delta);
        printf("cuda_timing init=%.6f h2d=%.6f d2h=%.6f solve=%.6f halo=%.6f comm=%.6f kernel=%.6f profile=%d\n",
               ct.init_time, ct.h2d_time, ct.d2h_time, ct.solve_time,
               ct.halo_time, ct.comm_time, ct.kernel_time, profile);
        printf("kernel_parts apply=%.6f dot=%.6f update=%.6f precond=%.6f pupdate=%.6f\n",
               ct.apply_time, ct.dot_time, ct.update_time, ct.precond_time,
               ct.pupdate_time);
        printf("vtk=%s\n", vtk);
    }

    t_fin0 = MPI_Wtime();
    mpi_grid_destroy(&mg);
    grid_destroy(global);
    t_fin = MPI_Wtime() - t_fin0;
    if (rank == 0 && status == 0) {
        printf("finalize_time=%.6f\n", t_fin);
    }
    MPI_Finalize();
    return status;
}
