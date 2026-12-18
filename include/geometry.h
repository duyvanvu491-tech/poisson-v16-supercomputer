#ifndef GEOMETRY_H
#define GEOMETRY_H

/* Geometry of variant 16 and the data of the problem. */
int in_domain(double x, double y);
double v0(double x, double y);
double f_rhs(double x, double y);
double cell_area_in_domain(double x_lo, double y_lo, double x_hi, double y_hi);

#endif
