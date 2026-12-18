#!/usr/bin/env python3
"""Speedup figure: Sp = T_seq/T_p (must match table 2 and sample report).

Основные точки — серия A (-p 1) и серия C (-p 4, 16/32 нити), а также контроль
серии B. Если есть логи дополнительного эксперимента logs_extra/ (bsub, один
узел), они рисуются полыми маркерами с пунктиром: такие задания курсом не
засчитываются и в таблицы 1-3 не входят.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from parse_polus_log import parse_polus_log

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / "logs"
LOGS_EXTRA = ROOT / "logs_extra"
OUT = ROOT / "otchet" / "speedup.pdf"

# Доп. эксперимент (bsub, span[hosts=1]): сетка -> [(tag, нитей), ...]
EXTRA_TAGS = {
    400: [("stage1_bsub_400_t16", 16)],
    800: [("stage1_bsub_800_t16", 16), ("stage1_bsub_800_t32", 32)],
}


def panel(seq_log: str, prefix: str, threads: list[int], grid: int):
    """(данные панели | None, список отсутствующих логов, доп. точки).

    Отсутствие части логов не отменяет панель: Sp каждой точки считается от
    последовательной базы, поэтому оставшиеся точки корректны.
    """
    seq = parse_polus_log(LOGS / seq_log)
    if not seq:
        return None, [seq_log], []
    t_seq = seq["time"]
    th, sp, missing = [], [], []
    for t in threads:
        p = parse_polus_log(LOGS / f"{prefix}_t{t}.out")
        if not p:
            missing.append(f"{prefix}_t{t}.out")
            continue
        th.append(t)
        sp.append(t_seq / p["time"])
    extra = []
    for tag, t in EXTRA_TAGS.get(grid, []):
        q = parse_polus_log(LOGS_EXTRA / f"{tag}.out", prefer_mpisubmit=False)
        if q:
            extra.append((t, t_seq / q["time"]))
    if not th:
        return None, missing, extra
    return (th, sp, t_seq), missing, extra


def main() -> int:
    import matplotlib.pyplot as plt

    panels = []
    errors = []
    for title, seq_f, prefix, threads, grid in (
        # 16/32 нити (серия C, -p 4) требуют 4 узла LSF; пока их нет, точки
        # отсутствуют и панель строится по 2/4/8 (см. README и §3 отчёта).
        ("Сетка $400\\times 600$", "stage1_seq_400.out", "stage1_omp_400", [2, 4, 8, 16], 400),
        ("Сетка $800\\times 1200$", "stage1_seq_800.out", "stage1_omp_800", [2, 4, 8, 16, 32], 800),
        # Контроль: -p N -t N, т.е. N явно выделенных ядер (считает только rank 0).
        ("Контроль $400\\times 600$, $-p\\,N$", "stage1_seq_400.out", "stage1_core_400", [4, 8], 0),
    ):
        data, problems, extra = panel(seq_f, prefix, threads, grid)
        if data:
            th, sp, _ = data
            panels.append((title, th, sp, extra))
            for name in problems:
                print(f"!! панель '{title}': нет лога {name} - точка пропущена", file=sys.stderr)
        else:
            errors.extend(problems)

    if len(panels) < 2:
        msg = (
            "Не удалось построить speedup.pdf: нужны Polus-логи stage1_seq_400.out, "
            "stage1_seq_800.out и соответствующие stage1_omp_400/800. "
            + "; ".join(f"нет {e}" for e in errors)
        )
        print(msg, file=sys.stderr)
        return 1

    n = len(panels)
    fig, axes = plt.subplots(1, n, figsize=(4.4 * n + 1.0, 4.5))
    if n == 1:
        axes = [axes]
    for ax, (title, threads, speedup, extra) in zip(axes, panels):
        ideal = [float(t) for t in threads]
        ax.plot(threads, ideal, "--", color="#666666", linewidth=1.2, label="Идеальное $S_p=p$")
        ax.plot(
            threads,
            speedup,
            "o-",
            color="#1f77b4",
            linewidth=1.5,
            markersize=5,
            label="По результатам таблицы",
        )
        for t, s in zip(threads, speedup):
            ax.annotate(f"{s:.3f}", (t, s), textcoords="offset points", xytext=(0, 7), ha="center", fontsize=8)
        if extra:
            xs = [t for t, _ in extra]
            ys = [s for _, s in extra]
            ax.plot(
                xs,
                ys,
                "s",
                markerfacecolor="none",
                markeredgecolor="#d62728",
                linestyle="none",
                markersize=6,
                label="Доп. эксперимент, bsub (не засчитывается)",
            )
            for t, s in extra:
                ax.annotate(f"{s:.2f}", (t, s), textcoords="offset points", xytext=(0, -13),
                            ha="center", fontsize=7, color="#d62728")
        ax.set_title(title, fontsize=11)
        ax.set_xlabel("Число OpenMP-нитей, $p$")
        ax.set_ylabel("Ускорение,\n$S_p=T_1/T_p$")
        ticks = sorted(set(threads) | {t for t, _ in extra})
        ax.set_xticks(ticks)
        ymax = max([max(ideal), max(speedup)] + [s for _, s in extra]) * 1.08
        ax.set_ylim(0, ymax)
        ax.grid(True, alpha=0.3)
        ax.legend(loc="upper left", fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT, format="pdf")
    plt.close(fig)
    print(f"Wrote {OUT}")
    for title, th, sp, extra in panels:
        line = f"  {title}: p={th} Sp={[round(s, 3) for s in sp]}"
        if extra:
            line += f" | доп. (bsub): {[(t, round(s, 2)) for t, s in extra]}"
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
