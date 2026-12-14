#include "cg.h"
#include "grid.h"
#include "io.h"
#include "problem.h"
#include "timing.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/*
 * Sequential reference solver (one core, no OpenMP).
 *
 *   ./poisson_seq M N [tol] [vtk]
 *
 * The result is used to check that the MPI+OpenMP version converges to the
 * same solution.
 */
int main(int argc, char **argv) {
    int M = 80;
    int N = 80;
    double tol = DEFAULT_TOL;
    const char *vtk = "solution_seq.vtk";
    Grid *g;
    CgStats st;
    double t_build;
    double t0;

    if (argc >= 3) {
        M = atoi(argv[1]);
        N = atoi(argv[2]);
    } else if (argc == 2) {
        fprintf(stderr, "usage: %s M N [tol] [vtk]\n", argv[0]);
        return 1;
    }
    if (argc >= 4) {
        tol = atof(argv[3]);
    }
    if (argc >= 5) {
        vtk = argv[4];
    }
    if (M < 2 || N < 2) {
        fprintf(stderr, "M and N must be >= 2\n");
        return 1;
    }

    t0 = timing_wtime();
    g = grid_create(M, N);
    if (!g) {
        fprintf(stderr, "out of memory\n");
        return 1;
    }
    grid_build_coefficients(g);
    t_build = timing_wtime() - t0;

    if (pcg_solve(g, tol, MAX_CG_ITERS, &st) != 0) {
        fprintf(stderr, "pcg_solve failed\n");
        grid_destroy(g);
        return 1;
    }

    if (vtk && vtk[0] && strcmp(vtk, "/dev/null") != 0) {
        write_solution_vtk(g, vtk);
    }

    printf("variant=16 mode=seq M=%d N=%d h1=%.6e h2=%.6e eps=%.6e\n",
           M, N, g->h1, g->h2, g->eps);
    printf("build_time=%.6f solve_time=%.6f iterations=%d residual=%.6e delta=%.6e\n",
           t_build, st.solve_time, st.iterations, st.residual_norm, st.last_delta);
    printf("vtk=%s\n", vtk);

    grid_destroy(g);
    return 0;
}
