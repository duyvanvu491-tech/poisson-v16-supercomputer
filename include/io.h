#ifndef IO_H
#define IO_H

#include "grid.h"

/* Legacy ASCII VTK: only the nodes that belong to D are written. */
int write_solution_vtk(const Grid *g, const char *path);

#endif
