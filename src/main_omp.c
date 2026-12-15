#include "cg.h"
#include "grid.h"
#include "io.h"
#include "problem.h"
#include "timing.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifdef _OPENMP
#include <omp.h>
#endif

int main(int argc, char **argv) {
    int M = 80, N = 80;
    double tol = DEFAULT_TOL;
    int nth = 0;
    const char *vtk = "solution_omp.vtk";
    Grid *g;
    CgStats st;
    double t_build, t0, t_fin;

    if (argc >= 3) {
        M = atoi(argv[1]);
        N = atoi(argv[2]);
    } else if (argc == 2) {
        fprintf(stderr, "need M and N\n");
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
#ifdef _OPENMP
    omp_set_dynamic(0);
    if (nth > 0) {
        omp_set_num_threads(nth);
    }
#endif
    if (M < 2 || N < 2) {
        return 1;
    }

    t0 = timing_wtime();
    g = grid_create(M, N);
    if (!g) {
        return 1;
    }
    grid_build_coefficients(g);
    t_build = timing_wtime() - t0;

    if (pcg_solve(g, tol, MAX_CG_ITERS, &st) != 0) {
        grid_destroy(g);
        return 1;
    }
    if (vtk && vtk[0] && strcmp(vtk, "/dev/null") != 0) {
        write_solution_vtk(g, vtk);
    }

    printf("variant=16 mode=omp M=%d N=%d h1=%.6e h2=%.6e eps=%.6e\n",
           M, N, g->h1, g->h2, g->eps);
#ifdef _OPENMP
    printf("threads=%d\n", omp_get_max_threads());
#else
    printf("threads=1\n");
#endif
    printf("build_time=%.6f solve_time=%.6f iterations=%d residual=%.6e delta=%.6e restarts=%d\n",
           t_build, st.solve_time, st.iterations, st.residual_norm, st.last_delta, st.restarts);
    printf("vtk=%s\n", vtk);

    t_fin = timing_wtime();
    grid_destroy(g);
    printf("finalize_time=%.6f\n", timing_wtime() - t_fin);
    return 0;
}
