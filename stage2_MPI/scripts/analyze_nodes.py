#!/usr/bin/env python3
"""Node-heterogeneity analysis for the stage-2 (pure MPI) logs.

LSF queue ``short`` placed the stage-2 jobs on different nodes of Polus, and
the measured cost of one CG iteration per grid node differs by a factor of
about 2.5 between those nodes.  The raw speedup ``Sp = T(P=1)/T(P)`` therefore
mixes algorithm scaling with node placement, which is what produces the
non-monotone rows of tables 1 and 2 (P=4 slower than P=8 on 400x600, P=16
slower than P=8 on 800x1200).

For every MPI run this script computes

    q = (T / iterations) / ((M/px) * (N/py))     [ns per node per iteration]

and rescales the run to the speed of the fastest process observed on the same
grid:

    T' = T * q_min / q,   Sp' = T'(P=1) / T'(P),   E' = Sp' / P.

Assumption: q is a property of the node (one rank per core, memory-bound
kernel), so the rescaling removes node placement but not the algorithm.

Outputs: otchet/table_nodes.md, otchet/generated_table_nodes.tex,
otchet/generated_table_norm.tex and the TABLENODES/TABLENORM blocks of
otchet/etap2_mpi_ru.md.
"""
from __future__ import annotations

import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from generate_report_tables import (  # noqa: E402
    LOGS,
    MD,
    MPI_JOBS,
    OTCHET,
    SEQ_JOBS,
    fmt,
    get,
    md_rows_only,
    replace_md_block,
    write_tex,
)
from parse_polus_log import parse_polus_log  # noqa: E402

GRIDS = [(400, 600), (800, 1200)]


def short(node: str) -> str:
    return node.replace("polus-", "")


def local_nodes(p: dict) -> float:
    """Number of interior nodes held by one process."""
    if p["mode"] == "mpi" and p["px"] and p["py"]:
        return (p["M"] / p["px"]) * (p["N"] / p["py"])
    return float(p["M"] * p["N"])


def q_ns(p: dict) -> float:
    """Cost of one CG iteration per local interior node, ns."""
    return (p["time"] / p["iters"]) * 1e9 / local_nodes(p)


def collect() -> list[dict]:
    runs = []
    for tag, M, N, P in MPI_JOBS:
        p = get(tag)
        if p:
            p["tag"] = tag
            p["P"] = P
            runs.append(p)
    return runs


def seq_runs() -> dict[tuple[int, int], dict]:
    out: dict[tuple[int, int], dict] = {}
    for tag, M, N in SEQ_JOBS:
        p = parse_polus_log(LOGS / f"{tag}.out")
        if p:
            out[(M, N)] = p
    return out


def node_table(runs: list[dict]) -> tuple[list[str], list[str]]:
    """One row per node, using only runs that fitted on a single node."""
    per: dict[str, list[float]] = {}
    for p in runs:
        if p["nnodes"] == 1:
            node = short(next(iter(p["hosts"])))
            per.setdefault(node, []).append(q_ns(p))
    if not per:
        return [], []
    best = min(min(v) for v in per.values())
    md = [
        "| Узел | Запусков | q_min, нс | q_мед, нс | Отн. скорость |",
        "|----|---:|---:|---:|---:|",
    ]
    tex = [
        "\\begin{tabular}{@{}lrrrr@{}}",
        "\\toprule",
        "Узел & Запусков & $q_{\\min}$, нс & $q_{\\mathrm{med}}$, нс & "
        "Отн.\\ скорость \\\\",
        "\\midrule",
    ]
    for node in sorted(per, key=lambda n: min(per[n])):
        qs = per[node]
        q_min = min(qs)
        q_med = statistics.median(qs)
        rel = best / q_min
        md.append(
            f"| `{node}` | {len(qs)} | {fmt(q_min, 1)} | {fmt(q_med, 1)} | "
            f"{fmt(rel, 2)} |"
        )
        tex.append(
            f"\\texttt{{{node}}} & {len(qs)} & {fmt(q_min, 1)} & "
            f"{fmt(q_med, 1)} & {fmt(rel, 2)} \\\\"
        )
    tex += ["\\bottomrule", "\\end{tabular}"]
    return md, tex


def norm_table(runs: list[dict]) -> tuple[list[str], list[str], dict]:
    """Speedup before and after removing the node speed factor."""
    md = [
        "| Сетка | P | Узлы | q, нс | T, с | Sp | Sp′ | E′ |",
        "|-------|---:|-------|---:|---:|---:|---:|---:|",
    ]
    tex = [
        "\\begin{tabular}{@{}rlcrrrrr@{}}",
        "\\toprule",
        "Сетка & $P$ & Узлы & $q$, нс & $T$, с & $S_p$ & $S'_p$ & $E'$ \\\\",
        "\\midrule",
    ]
    summary: dict[tuple[int, int, int], dict] = {}
    for M, N in GRIDS:
        group = sorted(
            (p for p in runs if (p["M"], p["N"]) == (M, N)), key=lambda p: p["P"]
        )
        if not group:
            continue
        q_min = min(q_ns(p) for p in group)
        base = next((p for p in group if p["P"] == 1), group[0])
        t_norm_base = base["time"] * q_min / q_ns(base)
        grid_md = f"{M}×{N}"
        grid_tex = f"${M}\\times{N}$"
        for p in group:
            q = q_ns(p)
            t_norm = p["time"] * q_min / q
            sp = base["time"] / p["time"]
            sp_norm = t_norm_base / t_norm
            eff_norm = sp_norm / p["P"]
            hosts = p["host_label"] or "—"
            hosts_tex = (p["host_label"] or "---").replace("×", "$\\times$")
            summary[(M, N, p["P"])] = {
                "q": q,
                "t_norm": t_norm,
                "sp": sp,
                "sp_norm": sp_norm,
                "eff_norm": eff_norm,
                "hosts": hosts,
            }
            md.append(
                f"| {grid_md} | {p['P']} | {hosts} | {fmt(q, 1)} | "
                f"{fmt(p['time'])} | {fmt(sp, 3)} | {fmt(sp_norm, 3)} | "
                f"{fmt(eff_norm, 3)} |"
            )
            tex.append(
                f"{grid_tex} & {p['P']} & {hosts_tex} & {fmt(q, 1)} & "
                f"{fmt(p['time'])} & {fmt(sp, 3)} & {fmt(sp_norm, 3)} & "
                f"{fmt(eff_norm, 3)} \\\\"
            )
    tex += ["\\bottomrule", "\\end{tabular}"]
    return md, tex, summary


def main() -> int:
    OTCHET.mkdir(exist_ok=True)
    runs = collect()
    if not runs:
        print("no stage2 MPI logs found", file=sys.stderr)
        return 1

    node_md, node_tex = node_table(runs)
    norm_md, norm_tex, summary = norm_table(runs)

    write_tex(
        "generated_table_nodes.tex",
        "\\begin{tabular}{@{}lrrrr@{}}\n\\toprule\n"
        "Узел & Запусков & $q_{\\min}$, нс & $q_{\\mathrm{med}}$, нс & "
        "Отн.\\ скорость \\\\\n\\midrule\n",
        node_tex[4:-2] if node_tex else [],
        "\\multicolumn{5}{c}{\\textit{нет данных об узлах}} \\\\",
    )
    write_tex(
        "generated_table_norm.tex",
        "\\begin{tabular}{@{}rlcrrrrr@{}}\n\\toprule\n"
        "Сетка & $P$ & Узлы & $q$, нс & $T$, с & $S_p$ & $S'_p$ & $E'$ \\\\\n"
        "\\midrule\n",
        norm_tex[4:-2] if norm_tex else [],
        "\\multicolumn{8}{c}{\\textit{нет логов}} \\\\",
    )
    (OTCHET / "table_nodes.md").write_text(
        "\n".join(node_md) + "\n\n" + "\n".join(norm_md) + "\n", encoding="utf-8"
    )

    # --- console report ---------------------------------------------------
    print("Node speed (runs that fitted on one node only):")
    print(f"{'node':10}{'runs':>6}{'q_min':>10}{'q_med':>10}{'rel':>8}")
    per: dict[str, list[float]] = {}
    for p in runs:
        if p["nnodes"] == 1:
            per.setdefault(short(next(iter(p["hosts"]))), []).append(q_ns(p))
    best = min(min(v) for v in per.values()) if per else float("nan")
    for node in sorted(per, key=lambda n: min(per[n])):
        print(f"{node:10}{len(per[node]):>6}{min(per[node]):>10.1f}"
              f"{statistics.median(per[node]):>10.1f}"
              f"{best / min(per[node]):>8.2f}")

    print("\nSpeedup before/after node normalisation:")
    print(f"{'grid':10}{'P':>4}{'nodes':>18}{'q,ns':>9}{'Sp':>9}"
          f"{'Sp_norm':>10}{'E_norm':>9}")
    for M, N in GRIDS:
        for (m, n, P), s in summary.items():
            if (m, n) != (M, N):
                continue
            print(f"{f'{M}x{N}':10}{P:>4}{s['hosts']:>18}{s['q']:>9.1f}"
                  f"{s['sp']:>9.3f}{s['sp_norm']:>10.3f}"
                  f"{s['eff_norm']:>9.3f}")

    seq = seq_runs()
    print("\nKernel overhead of one rank vs the sequential code (same node):")
    for M, N in GRIDS:
        s = seq.get((M, N))
        m1 = next((p for p in runs
                   if (p["M"], p["N"]) == (M, N) and p["P"] == 1), None)
        if not s or not m1:
            continue
        qs, qm = q_ns(s), q_ns(m1)
        print(f"  {M}x{N}: seq {qs:.1f} ns/node, MPI P=1 {qm:.1f} ns/node "
              f"on {m1['host_label']}, ratio {qm / qs:.3f}")

    if not MD.is_file():
        print(f"{MD} not found; .tex fragments written", file=sys.stderr)
        return 0
    text = MD.read_text(encoding="utf-8")
    for marker, rows in (("TABLENODES_AUTO", node_md),
                         ("TABLENORM_AUTO", norm_md)):
        body = "\n".join(md_rows_only(rows)) if rows else "_нет данных_"
        text, found = replace_md_block(text, marker, body)
        if not found:
            print(f"!! marker {marker} not found in {MD.name}", file=sys.stderr)
    MD.write_text(text, encoding="utf-8")
    print(f"\nWrote table_nodes.md, generated_table_nodes.tex, "
          f"generated_table_norm.tex")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
