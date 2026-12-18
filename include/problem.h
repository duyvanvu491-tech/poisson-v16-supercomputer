#ifndef PROBLEM_H
#define PROBLEM_H

/*
 * Variant 16: the Poisson problem
 *
 *   -Laplace u = 1                        in D = {x^2 + y^2 < 2} /\ {|y| < 1}
 *    u         = sin(x + y)               on gamma = boundary of D
 *
 * solved by the fictitious domain method in the bounding rectangle
 * Pi = [-sqrt(2), sqrt(2)] x [-1, 1].
 */

#define DOMAIN_RADIUS_SQ 2.0
#define DOMAIN_Y_MAX     1.0

#define PI_A1 (-1.4142135623730951) /* -sqrt(2) */
#define PI_B1 ( 1.4142135623730951) /*  sqrt(2) */
#define PI_A2 (-1.0)
#define PI_B2 ( 1.0)

/* Sub-sampling of a cell used to compute the area of the cell inside D. */
#define CELL_SAMPLES 32

/* Default stopping criterion: ||w^(k+1) - w^(k)||_E < DEFAULT_TOL. */
#define DEFAULT_TOL  1.0e-8
#define MAX_CG_ITERS 50000

#endif
