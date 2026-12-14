#ifndef OPERATOR_H
#define OPERATOR_H

#include "grid.h"

void apply_A(const Grid *g, const double *w, double *Aw);
void build_rhs(const Grid *g, double *B);
void apply_D_inv(const Grid *g, const double *r, double *z);
double dot_E(const Grid *g, const double *u, const double *v);
double norm_E(const Grid *g, const double *u);

#endif
