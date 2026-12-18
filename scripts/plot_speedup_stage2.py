#!/usr/bin/env python3
"""Speedup figure for stage 2 (pure MPI).

The official curve uses the same definition as tables 1 and 2:

    S_p = T_mpi(P=1) / T_mpi(P).

A second, dashed curve is shown only as a reference:

    S_p^seq = T_seq / T_mpi(P).

It makes the comparison with the sequential program visible without changing
the official definition in the tables.  The ideal line S_p = p is drawn for
both panels.  Points above the ideal line are caused by the MPI overhead at
P=1 and by the fact that the short queue may place different runs on different
nodes; the report caption says this explicitly.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from parse_polus_log import parse_polus_log

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / "logs"
OTCHET = ROOT / "otchet"
OUT_PDF = OTCHET / "speedup_stage2.pdf"
OUT_SVG = OTCHET / "speedup_stage2.svg"

PANELS = [
    ("Сетка $400\\times 600$", "stage2_seq_400", "stage2_mpi400", [1, 2, 4, 8, 16]),
    ("Сетка $800\\times 1200$", "stage2_seq_800", "stage2_mpi800", [1, 4, 8, 16, 32]),
]


def collect(seq_tag: str, prefix: str, ps: list[int]):
    """Return (rows, missing) where rows = (P, S_mpi, S_seq, time)."""
    seq = parse_polus_log(LOGS / f"{seq_tag}.out")
    base = parse_polus_log(LOGS / f"{prefix}_p1.out")
    if not seq:
        return None, [f"{seq_tag}.out"]
    if not base:
        return None, [f"{prefix}_p1.out"]

    rows = []
    missing = []
    for p in ps:
        run = parse_polus_log(LOGS / f"{prefix}_p{p}.out")
        if not run:
            missing.append(f"{prefix}_p{p}.out")
            continue
        rows.append((p, base["time"] / run["time"], seq["time"] / run["time"], run["time"]))
    return rows, missing


def main() -> int:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    OTCHET.mkdir(exist_ok=True)
    panels = []
    errors = []

    for title, seq_tag, prefix, ps in PANELS:
        rows, missing = collect(seq_tag, prefix, ps)
        if not rows:
            errors.extend(missing)
            print(f"!! панель '{title}': нет данных: {', '.join(missing)}", file=sys.stderr)
            continue
        for name in missing:
            print(f"!! панель '{title}': нет лога {name} - точка пропущена", file=sys.stderr)
        panels.append((title, rows))

    if not panels:
        print(
            "Не удалось построить speedup_stage2.pdf: нужны логи stage2_seq_400/800 "
            "и stage2_mpi*_p*.out.  Нет: " + ", ".join(errors),
            file=sys.stderr,
        )
        return 1

    fig, axes = plt.subplots(1, len(panels), figsize=(4.4 * len(panels) + 1.0, 4.5), squeeze=False)
    for ax, (title, rows) in zip(axes[0], panels):
        ps = [r[0] for r in rows]
        s_mpi = [r[1] for r in rows]
        s_seq = [r[2] for r in rows]

        ax.plot(ps, ps, "--", color="#777777", linewidth=1.2,
                label="Идеальное $S_p=P$")
        ax.plot(ps, s_mpi, "o-", color="#1f77b4", linewidth=1.6, markersize=5,
                label="Официально: $T(P=1)/T(P)$")
        ax.plot(ps, s_seq, "s--", color="#d62728", linewidth=1.2, markersize=4,
                label="Справочно: $T_{\\mathrm{seq}}/T(P)$")

        for p, s in zip(ps, s_mpi):
            ax.annotate(f"{s:.2f}", (p, s), textcoords="offset points", xytext=(0, 7),
                        ha="center", fontsize=8)

        ax.set_title(title, fontsize=11)
        ax.set_xlabel("Число MPI-процессов, $P$")
        ax.set_ylabel("Ускорение,\n$S_p$")
        ax.set_xticks(ps)
        ymax = max(ps + s_mpi + s_seq) * 1.08
        ax.set_ylim(0, ymax)
        ax.grid(True, alpha=0.3)
        ax.legend(loc="upper left", fontsize=8)

    fig.tight_layout()
    fig.savefig(OUT_PDF, format="pdf")
    fig.savefig(OUT_SVG, format="svg")
    plt.close(fig)

    print(f"Wrote {OUT_PDF}")
    print(f"Wrote {OUT_SVG}")
    for title, rows in panels:
        print(f"  {title}: " + ", ".join(
            f"P={p} S_mpi={s_mpi:.3f} S_seq={s_seq:.3f}" for p, s_mpi, s_seq, _ in rows
        ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
