#!/usr/bin/env python3
"""Update speedup.svg from Polus log files (two panels like assignment report)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from parse_polus_log import parse_polus_log

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / "logs"
OUT = ROOT / "otchet" / "speedup.svg"


def parse_log(path: Path):
    return parse_polus_log(path)


def panel_svg(title, threads, speedup, x0, y0, pw, ph):
    y_max = max(max(speedup), max(threads), 4.0) * 1.15
    ml, mt = 48, 28

    def xp(t):
        return x0 + ml + (t - min(threads)) / max(max(threads) - min(threads), 1) * (pw - ml - 10)

    def yp(s):
        return y0 + mt + ph - mt - 20 - s / y_max * (ph - mt - 30)

    ideal = " ".join(f"{xp(t):.1f},{yp(float(t)):.1f}" for t in threads)
    meas = " ".join(f"{xp(t):.1f},{yp(s):.1f}" for t, s in zip(threads, speedup))
    labels = []
    for t, s in zip(threads, speedup):
        labels.append(
            f'<text x="{xp(t):.1f}" y="{yp(s) - 6:.1f}" text-anchor="middle" '
            f'font-size="9" font-family="Times New Roman">{s:.2f}</text>'
        )
    xt = []
    for t in threads:
        xt.append(
            f'<text x="{xp(t):.1f}" y="{y0 + ph - 4}" text-anchor="middle" '
            f'font-size="10" font-family="Times New Roman">{t}</text>'
        )
    return f"""
  <g>
    <rect x="{x0}" y="{y0}" width="{pw}" height="{ph}" fill="#fafafa" stroke="#ccc"/>
    <text x="{x0 + pw/2:.0f}" y="{y0 + 14}" text-anchor="middle" font-size="11" font-family="Times New Roman">{title}</text>
    <polyline points="{ideal}" fill="none" stroke="#888" stroke-dasharray="5,3"/>
    <polyline points="{meas}" fill="none" stroke="#111" stroke-width="1.8"/>
    {chr(10).join(labels)}
    {chr(10).join(xt)}
    <text x="{x0 + pw/2:.0f}" y="{y0 + ph + 14}" text-anchor="middle" font-size="10" font-family="Times New Roman">Число OpenMP-нитей, p</text>
  </g>"""


def main() -> None:
    panels = []

    # Sp = T_seq/T_p: база — последовательная версия на той же сетке (как в таблицах).
    # Отсутствие части логов не отменяет панель: Sp каждой точки считается от
    # своей последовательной базы. Панель рисуется, если есть хотя бы 2 точки.
    for title, seq_log, prefix, threads in (
        ("Сетка 80×80", "stage1_seq_80.out", "stage1_omp", (1, 4, 8)),
        # 16/32 нити — серия C (-p 4): требуют 4 узла LSF; пока их нет, точек
        # нет и панель строится по 2/4/8 (см. README и §3 отчёта).
        ("Сетка 400×600", "stage1_seq_400.out", "stage1_omp_400", (2, 4, 8, 16)),
        ("Сетка 800×1200", "stage1_seq_800.out", "stage1_omp_800", (2, 4, 8, 16, 32)),
    ):
        seq = parse_log(LOGS / seq_log)
        if not seq:
            print(f"!! нет {seq_log} - панель '{title}' пропущена")
            continue
        t_seq = seq["time"]
        th, sp = [], []
        for t in threads:
            p = parse_log(LOGS / f"{prefix}_t{t}.out")
            if not p:
                print(f"!! нет {prefix}_t{t}.out - точка p={t} пропущена для '{title}'")
                continue
            th.append(t)
            sp.append(t_seq / p["time"])
        if len(th) >= 2:
            panels.append((title, th, sp))
        else:
            print(f"!! для '{title}' меньше двух точек - панель пропущена")

    if not panels:
        threads, speedup = [1, 4, 8], [1.0, 1.0, 1.0]
        body = panel_svg("Сетка 80×80 (fallback)", threads, speedup, 10, 40, 500, 220)
        w, h = 520, 300
    elif len(panels) == 1:
        title, th, sp = panels[0]
        body = panel_svg(title, th, sp, 10, 40, 500, 220)
        w, h = 520, 300
    else:
        parts = []
        y = 30
        for title, th, sp in panels[:2]:
            parts.append(panel_svg(title, th, sp, 10, y, 500, 200))
            y += 230
        body = "\n".join(parts)
        w, h = 520, max(y + 20, 480)

    svg = f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}">
  <rect width="100%" height="100%" fill="white"/>
  <text x="{w/2:.0f}" y="18" text-anchor="middle" font-size="12" font-family="Times New Roman">
    Ускорение Sp = T₁/Tp (IBM Polus, вариант 16)
  </text>
  {body}
  <text x="{w - 20}" y="32" text-anchor="end" font-size="9" font-family="Times New Roman">— S = p</text>
  <text x="{w - 20}" y="44" text-anchor="end" font-size="9" font-family="Times New Roman">— расчёт</text>
</svg>
"""
    OUT.write_text(svg, encoding="utf-8")
    drawn = 1 if len(panels) <= 1 else 2
    print(
        f"Wrote {OUT} ({drawn} panel(s) из {len(panels) or 1} с данными; "
        "SVG рисует первые две панели, полный набор — в speedup.pdf для LaTeX)"
    )
    # speedup.pdf (рисунок LaTeX-отчёта) строит plot_speedup_pdf.py по matplotlib.
    # Здесь его НЕ перезаписываем: иначе SVG-версия молча заменит рисунок отчёта.


if __name__ == "__main__":
    main()
