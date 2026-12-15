#ifndef IO_H
#define IO_H

#include "grid.h"

int write_solution_vtk(const Grid *g, const char *path);
int write_solution_csv(const Grid *g, const char *path);

#endif
