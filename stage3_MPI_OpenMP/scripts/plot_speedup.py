#!/usr/bin/env python3
"""Speedup figure for the report (one row, two panels).

Panels
------
(a) workstation, MPI:  S_p = T(1,1)/T(p,1) for 64^2, 256^2, 512^2 on linear
    axes together with the ideal S_p = p — a straight line means "scales";
(b) Polus: time of one CG iteration in ms on a log axis, one group of bars per
    configuration (p x t), three colours = three grids, the value is printed
    above every bar. All filled bars are medians of one and the same batch, so
    two bars of the same colour may be divided by each other; the hatched
    hollow bar is the same 1x1 configuration submitted on its own (the batch
    nodes were not exclusive, so the two differ by a factor two), and "x" marks
    a configuration that was never measured.

The OpenMP runs of the workstation are deliberately not plotted: their speedup
stays between 0.06 and 1.04 (table 2 has the numbers) and one sentence in the
text is enough.

Data sources: bench64.csv / bench256.csv / bench512.csv (Windows, MSYS2),
timings_linux.csv (Polus medians) and logs/stage3_512x512_p1t1.out, the
single uncontended 512^2 run that serves as the 512^2 baseline.

Usage:
    python scripts/plot_speedup.py docs/fig/speedup.png
    python scripts/plot_speedup.py --lang=ru docs/fig/speedup_ru.png
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# The figure is authored at 7.0 in and placed at 0.99\linewidth (16.4 cm =
# 6.5 in), so it is scaled by 0.92 in the PDF: a nominal size here is the
# size on paper times 1.08. Sizes below are chosen so that nothing on paper
# drops under 6.9 pt (the bar labels and the legends are the smallest ink).
plt.rcParams.update({
    "font.size": 9.0,
    "axes.titlesize": 9.5,
    "axes.labelsize": 9.0,
    "xtick.labelsize": 8.5,
    "ytick.labelsize": 8.5,
    "legend.fontsize": 8.0,
})

ROOT = Path(__file__).resolve().parent.parent
CLEAN512 = ROOT / "logs" / "stage3_512x512_p1t1.out"
GRID_STYLE = {
    64: dict(marker="o", color="#1f77b4", label="$64^2$"),
    256: dict(marker="s", color="#d62728", label="$256^2$"),
    512: dict(marker="^", color="#2ca02c", label="$512^2$"),
}

# Axis/legend texts; `--lang=ru` switches to the Russian report figure.
TEXTS = {
    "zh": dict(
        a="(a) 工作站 MPI：加速比",
        b="(b) Polus：每步耗时（含通信等待）",
        x_p="$p$（MPI 进程数）",
        y_sp="$S_p=T_1/T_p$（每步耗时之比）",
        x_cfg="进程 × 线程",
        y_ms="每步耗时, ms",
        ideal_p="理想 $S_p=p$",
        ref="$1\\times1$ 单独提交",
    ),
    "ru": dict(
        a="(а) MPI, рабочая станция",
        b="(б) Polus: время итерации (с обменом)",
        x_p="$p$ (процессы MPI)",
        y_sp="$S_p=T_1/T_p$ (за итерацию)",
        x_cfg="процессы × нити",
        y_ms="мс на итерацию",
        ideal_p="идеальное $S_p=p$",
        ref="$1\\times1$ отдельно",
    ),
}
T = TEXTS["zh"]

# x-positions of the bar groups in panel (b), in this order.
CFG_ORDER = ("1×1", "1×2", "1×4", "2×1", "2×2", "4×1")


def read_csv(path: Path):
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return [dict(r) for r in csv.DictReader(fh)]


def us_per_iter(procs: int, threads: int, grids=(64, 256, 512)):
    """{grid: microseconds per CG iteration} for the requested configuration."""
    out = {}
    for g in grids:
        try:
            data = read_csv(ROOT / f"bench{g}.csv")
        except FileNotFoundError:
            continue
        for r in data:
            if int(r["procs"]) == procs and int(r["threads"]) == threads:
                out[g] = 1.0e6 * float(r["solve_s"]) / int(r["iterations"])
    return out


def solve_time(path: Path) -> float:
    m = re.search(r"solve_time\s*=\s*([0-9.eE+-]+)", path.read_text(errors="replace"))
    if not m:
        raise SystemExit(f"{path}: no solve_time")
    return float(m.group(1))


def panel_mpi(ax):
    base = us_per_iter(1, 1)
    xs = {g: [] for g in (64, 256, 512)}
    ys = {g: [] for g in (64, 256, 512)}
    for p in (1, 2, 4):
        for g, us in us_per_iter(p, 1).items():
            xs[g].append(p)
            ys[g].append(base[g] / us)
    # the ideal is drawn first and lighter: 256^2 lies within 3 % of it, so the
    # dashes must sit *under* the red curve instead of cutting it into pieces
    ax.plot([1, 4], [1, 4], "--", color="#999999", lw=1.1, zorder=1,
            label=T["ideal_p"])
    for g in (64, 256, 512):
        st = GRID_STYLE[g]
        ax.plot(xs[g], ys[g], marker=st["marker"], color=st["color"], ls="-",
                lw=1.3, ms=5.5, zorder=3, label=st["label"])
    ax.set_xlabel(T["x_p"])
    ax.set_ylabel(T["y_sp"])
    ax.set_xticks([1, 2, 4])
    ax.set_ylim(0, 4.6)
    ax.set_title(T["a"], fontsize=9.5)
    ax.set_axisbelow(True)          # grid behind the curves, not over them
    ax.grid(True, alpha=0.3)
    ax.legend(loc="upper left", handlelength=1.4, borderpad=0.4)


def polus_ms():
    """({grid: {config: ms per iteration}}, ms of the same 1x1 config alone).

    Every value comes from the medians of one batch, so two bars of the same
    colour are directly comparable; the 512^2 1x1 point is *not* patched with
    the separate submission — that run is returned apart and drawn as a hollow
    reference bar, because mixing the two would make 1x1 look twice as good as
    it is next to 1x2/1x4 of the batch.
    """
    data = read_csv(ROOT / "timings_linux.csv")
    out = {}
    for g in (64, 256, 512):
        got = {}
        for r in data:
            if int(r["M"]) != g:
                continue
            p, t = int(r["procs"]), int(r["threads"])
            if p < 1:
                continue
            got[f"{p}×{t}"] = 1.0e3 * float(r["solve_s"]) / int(r["iterations"])
        out[g] = got
    ref = 1.0e3 * solve_time(CLEAN512) / 39804 if CLEAN512.exists() else None
    return out, ref


def fmt(v: float) -> str:
    """Three significant digits, never in exponent form."""
    if v >= 100:
        return f"{v:.0f}"
    if v >= 10:
        return f"{v:.1f}"
    if v >= 1:
        return f"{v:.2f}"
    if v >= 0.1:
        return f"{v:.3f}"
    return f"{v:.4f}"


BAR_W = 0.20          # width of one bar, in x units
PITCH = 0.22          # distance between the centres of neighbouring bars
X_NA = 0.045          # height at which the "not measured" crosses sit


def panel_polus(ax):
    """Grouped bars: configuration on x, ms per iteration on a log y axis.

    Every group keeps the same bar pitch; the 1x1 group holds one bar more than
    the others (the batch median and the lone run of the same 512^2), so it is
    widened symmetrically around its tick instead of being pushed right.
    """
    ms, ref = polus_ms()
    wide_ok = ref is not None and "1×1" in ms[512]
    three = (-PITCH, 0.0, PITCH)
    four = (-1.5 * PITCH, -0.5 * PITCH, 0.5 * PITCH, 1.5 * PITCH)
    num = dict(ha="center", va="bottom", fontsize=7.5, rotation=90,
               color="#333333")

    def tag(x, y):
        """Value above a bar; rotated text grows upwards by its own length, so
        the tall bars need a smaller factor to stay inside the axes."""
        ax.text(x, y * (1.06 if y > 50 else 1.30), fmt(y), **num)

    seen = set()

    for j, lab in enumerate(CFG_ORDER):
        wide = wide_ok and lab == "1×1"
        slot = four if wide else three
        for k, g in enumerate((64, 256, 512)):
            st = GRID_STYLE[g]
            x = j + slot[k]
            if wide and g == 512:
                continue  # drawn below as the filled/hollow pair
            if lab not in ms[g]:
                # never measured: no job for this (grid, p, t) in the CSV
                ax.text(x, X_NA, "×", ha="center", va="bottom", fontsize=8.0,
                        color="#b0b0b0")
                continue
            y = ms[g][lab]
            ax.bar(x, y, width=BAR_W, color=st["color"],
                   label=None if g in seen else st["label"])
            tag(x, y)
            seen.add(g)
        if wide:
            # two bars of the same 1x1: the batch median (filled) and the same
            # configuration submitted on its own (hollow, hatched). Only the
            # pair may be compared with each other -- both are 1x1 on 512^2.
            st = GRID_STYLE[512]
            y = ms[512][lab]
            ax.bar(j + slot[2], y, width=BAR_W, color=st["color"],
                   label=None if 512 in seen else st["label"])
            tag(j + slot[2], y)
            seen.add(512)
            ax.bar(j + slot[3], ref, width=BAR_W, facecolor="none",
                   edgecolor=st["color"], lw=1.1, hatch="///", label=T["ref"])
            tag(j + slot[3], ref)

    ax.set_yscale("log")
    ax.set_ylim(0.03, 400)
    ax.set_xlim(-0.72, len(CFG_ORDER) - 0.28)
    ax.set_xticks(range(len(CFG_ORDER)))
    ax.set_xticklabels(CFG_ORDER, fontsize=8.5)
    ax.set_xlabel(T["x_cfg"])
    ax.set_ylabel(T["y_ms"])
    ax.set_title(T["b"], fontsize=9.5)
    ax.set_axisbelow(True)          # grid behind the bars, not across them
    ax.grid(True, axis="y", which="major", alpha=0.35)
    ax.grid(True, axis="y", which="minor", alpha=0.18, lw=0.5)
    ax.grid(True, axis="x", alpha=0.12, lw=0.6)
    ax.legend(loc="upper left", ncols=2, handlelength=1.0, handletextpad=0.45,
              columnspacing=0.7, borderpad=0.3, borderaxespad=0.25,
              fontsize=7.5)


def main(argv):
    global T
    args = [a for a in argv[1:] if not a.startswith("--")]
    lang = "zh"
    for a in argv[1:]:
        if a.startswith("--lang"):
            lang = a.split("=", 1)[1] if "=" in a else "zh"
    if lang not in TEXTS:
        raise SystemExit(f"unknown --lang={lang} (use zh or ru)")
    T = TEXTS[lang]
    if lang == "zh":
        # the default DejaVu Sans has no CJK glyphs; SimHei/YaHei are present on
        # the Windows box the Chinese figure is built on
        plt.rcParams["font.family"] = "sans-serif"
        plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "SimSun",
                                          "DejaVu Sans"]
        plt.rcParams["axes.unicode_minus"] = False
    default = "speedup.png" if lang == "zh" else "speedup_ru.png"
    out = Path(args[0]) if args else ROOT / "docs" / "fig" / default
    out.parent.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(
        1, 2, figsize=(7.0, 2.85), gridspec_kw=dict(width_ratios=[1.0, 1.5])
    )
    panel_mpi(axes[0])
    panel_polus(axes[1])
    fig.tight_layout(pad=0.3)
    fig.savefig(out, dpi=300)
    plt.close(fig)
    print(f"wrote {out}")


if __name__ == "__main__":
    sys.exit(main(sys.argv))
