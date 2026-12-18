#!/usr/bin/env python3
"""Turn the LSF logs of the stage-3 cluster run into ``timings_linux.csv``.

``scripts/run_stage3_polus.sh`` submits one job per configuration and every job
writes one ``logs/stage3_*.out`` holding the usual program report::

    variant=16 mode=mpi+omp M=512 N=512 h1=... h2=... eps=...
    procs=4 dims=2x2 threads=2
    rank0_block i=[...] j=[...] local=...
    mpi_thread_level=1 requested=1
    build_time=0.0019 solve_time=0.0316 total_time=0.0379 iterations=313
    residual=5.408888e-06 delta=9.970471e-09

The sequential reference has ``mode=seq`` and no ``procs=...`` line.

Repeated measurements
---------------------
A configuration measured ``REPS`` times carries a ``_r1``, ``_r2``, ... suffix
and is reduced to the **median** of ``solve_time``.  ``reps`` says how many runs
went into that median and ``spread`` is ``max/min`` of those runs, so the reader
can see how noisy the machine was.  Iteration count, residual and delta are
taken from the run that provided the median time - never from another run, so a
table row can not pair a time with an iteration count that does not belong to
it.

A configuration measured *both* inside a repeated batch (``..._r1.out``) and
once on its own (``stage3_512x512_p1t1.out``, no suffix) holds two different
experiments.  Letting the lone run into the median of the batch would make a
two-run median out of a single measurement, so runs without a suffix never take
part in the median: they are written to a separate file,
``timings_linux_solo.csv``.

Output columns (the ones ``scripts/make_tables.py`` expects) ::

    M,N,procs,threads,iterations,solve_s,wall_s,residual,delta,reps,spread

The sequential reference is stored as ``procs=0,threads=0`` - exactly as
``scripts/run_polus.sh`` does it - so that ``make_tables.py`` can never mistake
it for the ``1x1`` baseline.  ``wall_s`` is the whole program run
(``total_time`` of the hybrid solver, ``build_time + solve_time`` for the
sequential one), because LSF does not record the job duration in the log.

Usage
-----
    python scripts/parse_polus_log_stage3.py
    python scripts/parse_polus_log_stage3.py --check
    python scripts/parse_polus_log_stage3.py --logs logs --out timings_linux.csv
"""
from __future__ import annotations

import argparse
import glob
import os
import re
import statistics
import sys
from typing import Dict, List, Optional, Tuple

NUM = r"([0-9]+\.?[0-9]*(?:[eE][+-]?[0-9]+)?)"

RE_MODE = re.compile(r"mode=(seq|mpi\+omp)\s+M=(\d+)\s+N=(\d+)")
RE_DECOMP = re.compile(r"procs=(\d+)\s+dims=(\d+)x(\d+)\s+threads=(\d+)")
RE_SOLVE = re.compile(
    r"solve_time=" + NUM +
    r".*?iterations=(\d+)\s+residual=" + NUM + r"\s+delta=" + NUM
)
RE_BUILD = re.compile(r"build_time=" + NUM)
RE_TOTAL = re.compile(r"total_time=" + NUM)
# ``stage3_512x512_p1t1_r2.out`` -> repeated run of a batch,
# ``stage3_512x512_p1t1.out``    -> standalone run of the same configuration.
RE_REPEAT = re.compile(r"_r\d+\.out$")

COLUMNS = ["M", "N", "procs", "threads", "iterations", "solve_s", "wall_s",
           "residual", "delta", "reps", "spread"]


def parse_one(path: str) -> Optional[Dict[str, object]]:
    """Parse one .out file; None when the file is not a program report."""
    with open(path, "r", encoding="utf-8-sig", errors="replace") as fh:
        text = fh.read()

    mode = RE_MODE.search(text)
    solve = RE_SOLVE.search(text)
    if not mode or not solve:
        return None

    kind, m, n = mode.group(1), int(mode.group(2)), int(mode.group(3))
    solve_s = float(solve.group(1))
    iterations = int(solve.group(2))
    residual = float(solve.group(3))
    delta = float(solve.group(4))

    build = RE_BUILD.search(text)
    total = RE_TOTAL.search(text)
    build_s = float(build.group(1)) if build else 0.0
    wall_s = float(total.group(1)) if total else build_s + solve_s

    procs, threads = 0, 0          # sequential reference
    if kind == "mpi+omp":
        decomp = RE_DECOMP.search(text)
        if not decomp:
            return None
        procs, threads = int(decomp.group(1)), int(decomp.group(4))

    return {
        "M": m, "N": n, "procs": procs, "threads": threads,
        "iterations": iterations, "solve_s": solve_s, "wall_s": wall_s,
        "residual": residual, "delta": delta, "file": path,
        "tag": os.path.basename(path),
    }


def aggregate(reps: List[Dict[str, object]]) -> Dict[str, object]:
    """Reduce one configuration to its median run.

    The median *time* is reported together with the residual/delta/iteration
    count **of the run that produced it**, so the columns of one CSV row always
    describe the same measurement.  ``spread`` = max/min of the repetitions is
    the honest noise indicator of a shared cluster node.
    """
    ordered = sorted(reps, key=lambda r: float(r["solve_s"]))
    times = [float(r["solve_s"]) for r in ordered]
    mid = ordered[(len(ordered) - 1) // 2]          # lower median run

    counts = sorted({int(r["iterations"]) for r in reps})
    if len(counts) > 1:
        print(f"warning: M={mid['M']} N={mid['N']} p={mid['procs']} "
              f"t={mid['threads']} stopped after different iteration counts "
              f"{counts}; the median run ({int(mid['iterations'])}) is reported, "
              f"the times are not directly comparable", file=sys.stderr)

    lo, hi = min(times), max(times)
    return {
        "M": mid["M"], "N": mid["N"],
        "procs": mid["procs"], "threads": mid["threads"],
        "iterations": int(mid["iterations"]),
        "solve_s": statistics.median(times),
        "wall_s": statistics.median([float(r["wall_s"]) for r in reps]),
        "residual": mid["residual"], "delta": mid["delta"],
        "reps": len(reps),
        "spread": hi / lo if lo > 0.0 else 1.0,
        "tag": mid["tag"],
    }


def collect(logs_dir: str) -> Tuple[List[Dict[str, object]],
                                   List[Dict[str, object]]]:
    """Return ``(batch_rows, standalone_rows)``.

    Runs are grouped by ``(M, N, procs, threads)``.  Inside a group the file
    name decides which experiment a run belongs to: ``..._r<N>.out`` are the
    repetitions of one batch, a name without that suffix is a run on its own.
    A group may hold both - the ``512x512`` sequential-baseline job was
    repeated and a lone run of the same configuration exists as well - and the
    lone one must not be folded into the median of the batch.
    """
    files = sorted(glob.glob(os.path.join(logs_dir, "stage3_*.out")))
    if not files:
        raise SystemExit(f"{logs_dir}: no stage3_*.out files found")

    groups: Dict[tuple, List[Dict[str, object]]] = {}
    unparsed: List[str] = []
    for path in files:
        row = parse_one(path)
        if row is None:
            unparsed.append(path)
            continue
        key = (row["M"], row["N"], row["procs"], row["threads"])
        groups.setdefault(key, []).append(row)

    for path in unparsed:
        print(f"warning: {path} holds no solve_time report "
              f"(failed or aborted job?)", file=sys.stderr)

    batch: List[Dict[str, object]] = []
    solo: List[Dict[str, object]] = []
    for key in sorted(groups):
        reps = groups[key]
        repeated = [r for r in reps if RE_REPEAT.search(str(r["tag"]))]
        standalone = [r for r in reps if not RE_REPEAT.search(str(r["tag"]))]
        if repeated and standalone:
            solo.extend(aggregate([r]) for r in standalone)
            reps = repeated
        elif len(standalone) > 1:
            print(f"warning: M={key[0]} N={key[1]} p={key[2]} t={key[3]} has "
                  f"{len(standalone)} runs without a _r<N> suffix "
                  f"(one job per repetition?); they are still averaged",
                  file=sys.stderr)
        batch.append(aggregate(reps))
    return batch, solo


def write_csv(path: str, rows: List[Dict[str, object]]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(",".join(COLUMNS) + "\n")
        for r in rows:
            fh.write("{M},{N},{procs},{threads},{iterations},{solve_s:.6f},"
                     "{wall_s:.6f},{residual:.6e},{delta:.6e},{reps},{spread:.4f}\n"
                     .format(**r))



def check(logs_dir: str) -> int:
    """Verify that every submitted job produced a usable report."""
    files = sorted(glob.glob(os.path.join(logs_dir, "stage3_*.out")))
    if not files:
        print(f"FAIL: no stage3_*.out in {logs_dir}", file=sys.stderr)
        return 1
    bad = [p for p in files if parse_one(p) is None]
    print(f"checked {len(files)} job(s), {len(files) - len(bad)} usable")
    for path in bad:
        print(f"  BAD  {os.path.basename(path)}")
        with open(path, "r", encoding="utf-8-sig", errors="replace") as fh:
            head = fh.read(400).strip().splitlines()
        for line in head[:4]:
            # The Windows console is often GBK: never let an exotic byte of a
            # failed job log abort the check itself.
            safe = line.encode("ascii", "replace").decode("ascii")
            print(f"       | {safe}")
    if bad:
        print("Some jobs did not finish correctly; inspect the .out/.err files "
              "listed above.", file=sys.stderr)
        return 1

    batch, solo = collect(logs_dir)
    print(f"{len(batch)} configuration row(s), {len(solo)} standalone run(s)")
    for r in solo:
        print(f"  solo {r['M']}x{r['N']} p={r['procs']} t={r['threads']} "
              f"solve={float(r['solve_s']):.6f}s ({r['tag']})")
    return 0


def main(argv: List[str]) -> int:
    # Failed jobs may leave bytes the local console cannot encode; replace them
    # instead of dying with UnicodeEncodeError.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except AttributeError:          # Python < 3.7
            pass

    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--logs", default="logs", help="directory with stage3_*.out")
    ap.add_argument("--out", default="timings_linux.csv", help="CSV to write")
    ap.add_argument("--solo-out", default="timings_linux_solo.csv",
                    help="CSV for runs that were not part of a repeated batch")
    ap.add_argument("--check", action="store_true",
                    help="only verify the logs, write no CSV")
    args = ap.parse_args(argv)

    if args.check:
        return check(args.logs)

    rows, solo = collect(args.logs)
    if not rows:
        print("FAIL: no usable job log found", file=sys.stderr)
        return 1

    write_csv(args.out, rows)
    print(f"{len(rows)} configuration(s) written to {args.out}")
    if solo:
        write_csv(args.solo_out, solo)
        print(f"{len(solo)} standalone run(s) written to {args.solo_out}")
        for r in solo:
            print(f"  solo {r['M']}x{r['N']} p={r['procs']} t={r['threads']} "
                  f"solve={float(r['solve_s']):.6f}s ({r['tag']})")
    print(f"tables:  python scripts/make_tables.py {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
