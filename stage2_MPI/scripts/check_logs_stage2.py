#!/usr/bin/env python3
"""Verify stage-2 LSF logs before packaging the MPI submission.

Checks for every job:
  * logs/<tag>.out and logs/<tag>.err exist;
  * exactly one run per .out (no appended blocks);
  * the run was submitted through mpisubmit.pl;
  * variant=16, grid, mode (seq/mpi), P=procs, px*py=P, threads=1;
  * delta < 1e-8, iterations > 0, solve_time > 0;
  * .err is empty after the LSF stderr marker.

P=32 (stage2_mpi800_p32) may be absent because it needs four LSF nodes; by
default its absence is reported as PENDING, not as a failure.  Use
--strict-p32 to make it mandatory.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from generate_report_tables import JOBS, OPTIONAL  # noqa: E402
from parse_polus_log import parse_polus_log  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
ERR_MARK = "The standard error (if any) follows:"
TOL = 1e-8


def err_tail(path: Path) -> str | None:
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    if ERR_MARK in text:
        return text.split(ERR_MARK, 1)[1].strip()
    return text.strip()


def check_job(logdir: Path, tag: str, M: int, N: int, P: int) -> list[str]:
    problems: list[str] = []
    p = parse_polus_log(logdir / f"{tag}.out", prefer_mpisubmit=False)
    if p is None:
        problems.append("no .out or no solve_time=/delta= line")
        return problems

    if p["blocks"] > 1:
        problems.append(f"{p['blocks']} runs in one .out - need a clean log")
    if not p["mpisubmit"]:
        problems.append("not submitted through mpisubmit.pl")
    if p["variant"] != 16:
        problems.append(f"variant={p['variant']}, expected 16")
    if (p["M"], p["N"]) != (M, N):
        problems.append(f"grid {p['M']}x{p['N']}, expected {M}x{N}")
    if p["threads"] != 1:
        problems.append(f"threads={p['threads']}, expected 1")
    if not p["delta"] < TOL:
        problems.append(f"delta={p['delta']:.2e} >= {TOL:.0e}")
    if p["iters"] <= 0:
        problems.append(f"iterations={p['iters']}")
    if p["time"] <= 0:
        problems.append(f"solve_time={p['time']}")

    is_mpi = tag.startswith("stage2_mpi")
    if is_mpi:
        if p["mode"] != "mpi":
            problems.append(f"mode={p['mode']}, expected mpi")
        if p["procs"] != P:
            problems.append(f"procs={p['procs']}, expected {P}")
        if p["px"] is None or p["py"] is None or p["px"] * p["py"] != P:
            problems.append(f"decomposition {p['px']}x{p['py']} != {P}")
    else:
        if p["mode"] != "seq":
            problems.append(f"mode={p['mode']}, expected seq")

    if p["bsub_n"] is not None and p["bsub_n"] != P:
        problems.append(f"#BSUB -n {p['bsub_n']}, expected {P}")

    et = err_tail(logdir / f"{tag}.err")
    if et is None:
        problems.append(".err is missing")
    elif et:
        problems.append(".err is not empty")
    return problems


def main() -> int:
    strict = "--strict-p32" in sys.argv[1:]
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    logdir = Path(args[0]).resolve() if args else ROOT / "logs"
    if not logdir.is_dir():
        print(f"log directory not found: {logdir}", file=sys.stderr)
        return 2

    print(f"Log directory: {logdir}")
    print(f"{'':6}{'file':30}{'job':>10}{'P':>4}{'time, s':>12}{'delta':>11}")
    fails = 0
    missing_required = 0
    pending = 0
    for tag, M, N, P in JOBS:
        if not (logdir / f"{tag}.out").is_file():
            if tag in OPTIONAL and not strict:
                print(f"{'PEND':6}{tag:30}{'---':>10}{P:>4}{'---':>12}{'---':>11}")
                pending += 1
                continue
            print(f"{'MISS':6}{tag:30}{'---':>10}{P:>4}{'---':>12}{'---':>11}")
            missing_required += 1
            continue
        problems = check_job(logdir, tag, M, N, P)
        p = parse_polus_log(logdir / f"{tag}.out", prefer_mpisubmit=False)
        job = p["job"] if p and p["job"] is not None else "---"
        t = f"{p['time']:.4f}" if p else "---"
        d = f"{p['delta']:.2e}" if p else "---"
        status = "ok" if not problems else "FAIL"
        print(f"{status:6}{tag:30}{job:>10}{P:>4}{t:>12}{d:>11}")
        for problem in problems:
            print(f"      -> {problem}")
        fails += 1 if problems else 0

    print()
    total = len(JOBS)
    print(f"OK {total - fails - missing_required - pending}/{total}; "
          f"pending P=32: {pending}; missing: {missing_required}")
    if fails == 0 and missing_required == 0:
        if pending:
            print("The required set is complete; P=32 is still pending (optional).")
        else:
            print("Complete set: all runs via mpisubmit.pl, delta < 1e-8, .err empty.")
        return 0
    print("Fix the listed problems (see scripts/run_stage2_polus.sh) and retry.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
