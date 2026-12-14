#!/usr/bin/env python3
"""Compare two legacy ASCII VTK files produced by the solver.

Usage:
    python compare_vtk.py solution_seq.vtk solution_hybrid.vtk

Both files must contain the same points (same grid and same domain mask), so
the scalars are compared node by node.  The maximal absolute difference and the
relative L2 difference are printed; the exit code is 0 when the difference is
below the tolerance (relative L2 < 1e-8 by default), 1 otherwise.
"""

import argparse
import math
import sys


def read_vtk(path):
    """Return (coords, values) of a legacy ASCII VTK unstructured grid."""
    with open(path, "r", encoding="ascii", errors="strict") as fp:
        lines = [line.strip() for line in fp]

    coords = []
    values = []
    i = 0
    npoints = None
    scalars_seen = False

    while i < len(lines):
        line = lines[i]
        if line.startswith("POINTS"):
            npoints = int(line.split()[1])
            for k in range(npoints):
                i += 1
                x, y, z = (float(v) for v in lines[i].split()[:3])
                coords.append((x, y, z))
        elif line.startswith("SCALARS"):
            scalars_seen = True
        elif scalars_seen and line.startswith("LOOKUP_TABLE"):
            for k in range(npoints):
                i += 1
                values.append(float(lines[i].split()[0]))
            scalars_seen = False
        i += 1

    if npoints is None or not values:
        raise ValueError("%s: no POINTS/SCALARS data found" % path)
    return coords, values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", help="reference VTK file (sequential)")
    parser.add_argument("candidate", help="VTK file to check (parallel)")
    parser.add_argument("--tol", type=float, default=1e-8,
                        help="tolerance on the relative L2 difference")
    args = parser.parse_args()

    coords_ref, values_ref = read_vtk(args.reference)
    coords_new, values_new = read_vtk(args.candidate)

    if len(coords_ref) != len(coords_new):
        print("FAIL: different number of points: %d vs %d"
              % (len(coords_ref), len(coords_new)))
        return 1

    max_diff = 0.0
    max_at = None
    sq_diff = 0.0
    sq_ref = 0.0

    for (p_ref, u_ref), (p_new, u_new) in zip(zip(coords_ref, values_ref),
                                              zip(coords_new, values_new)):
        if p_ref != p_new:
            print("FAIL: points differ at %s vs %s" % (p_ref, p_new))
            return 1
        diff = abs(u_ref - u_new)
        if diff > max_diff:
            max_diff = diff
            max_at = p_ref
        sq_diff += diff * diff
        sq_ref += u_ref * u_ref

    rel_l2 = math.sqrt(sq_diff / sq_ref) if sq_ref > 0.0 else math.sqrt(sq_diff)

    print("points=%d max_abs_diff=%.6e at=%s rel_l2_diff=%.6e"
          % (len(values_ref), max_diff, max_at, rel_l2))

    if rel_l2 <= args.tol:
        print("OK: the two solutions agree (rel_l2_diff <= %.1e)" % args.tol)
        return 0

    print("FAIL: rel_l2_diff > %.1e" % args.tol)
    return 1


if __name__ == "__main__":
    sys.exit(main())
