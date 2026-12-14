#include "geometry.h"
#include "problem.h"

#include <math.h>

int in_domain(double x, double y) {
    return (x * x + y * y < DOMAIN_RADIUS_SQ) && (fabs(y) < DOMAIN_Y_MAX);
}

double v0(double x, double y) {
    /* Smooth continuation of the boundary data to the whole rectangle. */
    return sin(x + y);
}

double f_rhs(double x, double y) {
    (void)x;
    (void)y;
    return 1.0;
}

double cell_area_in_domain(double x_lo, double y_lo, double x_hi, double y_hi) {
    const int K = CELL_SAMPLES;
    const double dx = (x_hi - x_lo) / (double)K;
    const double dy = (y_hi - y_lo) / (double)K;
    const double cell_area = (x_hi - x_lo) * (y_hi - y_lo);
    int inside = 0;
    int s;
    int t;

    for (s = 0; s < K; ++s) {
        const double x = x_lo + (s + 0.5) * dx;
        for (t = 0; t < K; ++t) {
            const double y = y_lo + (t + 0.5) * dy;
            if (in_domain(x, y)) {
                inside++;
            }
        }
    }

    return cell_area * ((double)inside / (double)(K * K));
}
