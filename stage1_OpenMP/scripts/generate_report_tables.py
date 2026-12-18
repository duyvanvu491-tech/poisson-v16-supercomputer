#!/usr/bin/env python3
"""Generate LaTeX table fragments and refresh md tables; Sp = T_seq/T_p.

Источник данных — логи Polus в logs/. Все задания ставятся через mpisubmit.pl,
поэтому для каждого файла дополнительно проверяется наличие его заголовка
(«automaticly created by mpisubmit.pl»); если его нет, скрипт предупреждает.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from parse_polus_log import parse_polus_log  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / "logs"
# Дополнительный эксперимент: 16/32 нити на одном узле через bsub (курсом
# такие запуски не засчитываются) — см. scripts/run_stage1_bsub_smt.sh.
LOGS_EXTRA = ROOT / "logs_extra"
OTCHET = ROOT / "otchet"
MD = ROOT / "otchet" / "etap1_openmp_ru.md"

SUPERS = str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")

# A. Официальная постановка для чистого OpenMP (node/254): -p 1 -t N.
TABLE1_THREADS = (1, 4, 8)
# Серия A (-p 1): 400x600 — 2/4/8 нитей, 800x1200 — 2/4/8; плюс серия C (-p 4)
# с 16 и 32 нитями. При -t > 8 mpisubmit.pl печатает
#   #BSUB -n cores,  cores = p*ceil(t/8);  #BSUB -R span[ptile=ceil(cores/4)]
# и требует -p кратно 4, поэтому задание -p 4 -t 16/32 обычно занимает ЧЕТЫРЕ
# узла LSF. В текущем комплекте C завершена на трёх узлах (span уменьшен через
# bmod): строки 16/32 берутся из логов, ничего не интерполируется.
TABLE2_400_THREADS = (2, 4, 8, 16)
TABLE2_800_THREADS = (2, 4, 8, 16, 32)
# B. Контроль: -p N -t N — N выделенных ядер, считает только rank 0.
CORES_THREADS = (4, 8)

# (tag, M, N, threads, -p, -t): ровно то, что поставлено через mpisubmit.pl.
JOBS = [
    ("stage1_seq_20", 20, 20, 1, 1, 1),
    ("stage1_seq_40", 40, 40, 1, 1, 1),
    ("stage1_seq_80", 80, 80, 1, 1, 1),
    ("stage1_seq_400", 400, 600, 1, 1, 1),
    ("stage1_seq_800", 800, 1200, 1, 1, 1),
    ("stage1_omp_t1", 80, 80, 1, 1, 1),
    ("stage1_omp_t4", 80, 80, 4, 1, 4),
    ("stage1_omp_t8", 80, 80, 8, 1, 8),
    ("stage1_omp_400_t2", 400, 600, 2, 1, 2),
    ("stage1_omp_400_t4", 400, 600, 4, 1, 4),
    ("stage1_omp_400_t8", 400, 600, 8, 1, 8),
    # C (16/32 нити, -p 4) вынесена в SMT_JOBS: в текущем комплекте она
    # завершена на трёх узлах (span уменьшен через bmod), см. комментарий ниже.
    ("stage1_omp_800_t2", 800, 1200, 2, 1, 2),
    ("stage1_omp_800_t4", 800, 1200, 4, 1, 4),
    ("stage1_omp_800_t8", 800, 1200, 8, 1, 8),
    ("stage1_core_400_t4", 400, 600, 4, 4, 4),
    ("stage1_core_400_t8", 400, 600, 8, 8, 8),
    ("stage1_core_800_t8", 800, 1200, 8, 8, 8),
]

# C. 16/32 нити: mpisubmit.pl -p 4 -t N превращает задание в
# #BSUB -n 8/16 + span[ptile=2/4] (обычно 4 узла LSF).
# Входят в зачётный комплект, но ставятся отдельно (--with-smt [--force]).
# В кортеже последний элемент — фактическое #BSUB -n (8/8/16), а не -p:
# именно его проверяет check_logs.py. При нехватке c1 span был уменьшен
# через bmod (16 нитей — 3 узла, 32 нити — 3 узла), но число ядер -n
# осталось прежним. (tag, M, N, threads, -n, -t)
SMT_JOBS = [
    ("stage1_omp_400_t16", 400, 600, 16, 8, 16),
    ("stage1_omp_800_t16", 800, 1200, 16, 8, 16),
    ("stage1_omp_800_t32", 800, 1200, 32, 16, 32),
]

# Дополнительный эксперимент (bsub, ОДИН узел, node/254): в зачёт курса не
# идёт, логи лежат в logs_extra/. (tag, M, N, threads, -n)
EXTRA_JOBS = [
    ("stage1_bsub_400_t16", 400, 600, 16, 3),
    ("stage1_bsub_800_t16", 800, 1200, 16, 3),
    ("stage1_bsub_800_t32", 800, 1200, 32, 5),
]

# Заголовок LaTeX-фрагмента таблицы 3 (контрольные задания -p N -t N).
TABLE3_TEX_HEADER = (
    "\\begin{tabular}{@{}lcccc@{}}\n\\toprule\n"
    "\\makecell{Число точек\\\\сетки $(M\\times N)$} & "
    "\\makecell{Ядер и нитей\\\\($-p=-t$)} & "
    "\\makecell{Время\\\\решения, с} & Ускорение & $E=S_p/p$ \\\\\n\\midrule\n"
)
NO_TABLE3_ROW = "\\multicolumn{5}{c}{\\textit{нет логов stage1\\_core\\_*}} \\\\"
# Дубликат таблицы 1 для быстрых правок (otchet/table1.md) — те же строки, что в отчёте.
TABLE1_MD_HEADER = (
    "## Таблица 1 (Polus)\n\n"
    "Файл формируется `python scripts/generate_report_tables.py` из `logs/`;\n"
    "те же строки — в разделе 4 файла `etap1_openmp_ru.md`.\n\n"
    "| Режим | M×N | Итераций | Время, с | Sp (T_seq/Tp) | δ |\n"
    "|-------|-----|----------|----------|---------------|---|\n"
)


def md_missing_row(cols: int, note: str) -> str:
    """Строка-заглушка для md-таблицы, когда нужных логов нет."""
    # '*' внутри курсива сломал бы разметку, поэтому убираем его из текста.
    safe = note.replace("*", "")
    return "| " + " | ".join([f"*{safe}*"] + ["—"] * (cols - 1)) + " |"


def fmt_delta_md(d: float) -> str:
    exp = int(f"{d:.0e}".split("e")[1])
    mant = d / (10**exp)
    return f"{mant:.1f}".replace(".", ",") + f"×10{str(exp).translate(SUPERS)}"


def fmt_delta_tex(d: float) -> str:
    exp = int(f"{d:.0e}".split("e")[1])
    mant = d / (10**exp)
    return f"${mant:.1f}\\times 10^{{{exp}}}$"


def fmt_time_md(t: float) -> str:
    s = f"{t:.6f}" if t < 0.1 else f"{t:.4f}"
    return s.replace(".", ",")


def fmt_time_tex(t: float) -> str:
    s = f"{t:.6f}" if t < 0.1 else f"{t:.4f}"
    return s.replace(".", "{,}")


def fmt_sp_md(v: float) -> str:
    return f"{v:.3f}".replace(".", ",")


def fmt_sp_tex(v: float) -> str:
    return f"{v:.3f}".replace(".", "{,}")


def table1_rows() -> tuple[list[str], list[str]]:
    """Малые сетки: 20/40/80 последовательно + 80x80 OpenMP на 1/4/8 нитях."""
    specs = [
        ("stage1_seq_20.out", "Последовательный"),
        ("stage1_seq_40.out", "Последовательный"),
        ("stage1_seq_80.out", "Последовательный"),
        ("stage1_omp_t1.out", "OpenMP, 1 нить"),
        ("stage1_omp_t4.out", "OpenMP, 4 нити"),
        ("stage1_omp_t8.out", "OpenMP, 8 нитей"),
    ]
    seq80 = parse_polus_log(LOGS / "stage1_seq_80.out")
    t_seq80 = seq80["time"] if seq80 else None

    md_rows, tex_rows = [], []
    for fname, mode in specs:
        p = parse_polus_log(LOGS / fname)
        if not p:
            continue
        if fname.startswith("stage1_omp") and t_seq80:
            sp = t_seq80 / p["time"]
            sp_md, sp_tex = fmt_sp_md(sp), fmt_sp_tex(sp)
        else:
            sp_md, sp_tex = "—", "---"
        md_rows.append(
            f"| {mode} | {p['M']}×{p['N']} | {p['iters']} | "
            f"{fmt_time_md(p['time'])} | {sp_md} | {fmt_delta_md(p['delta'])} |"
        )
        tex_rows.append(
            f"{mode} & {p['M']}$\\times${p['N']} & {p['iters']} & "
            f"{fmt_time_tex(p['time'])} & {sp_tex} & {fmt_delta_tex(p['delta'])} \\\\"
        )
    return md_rows, tex_rows


def table2_block(seq_name: str, omp_prefix: str, threads: tuple[int, ...]):
    """Rows for one grid: Sp = T_seq/T_p (последовательный — база).

    Возвращает (md-строки, tex-строки, число отсутствующих логов). Часть
    логов может отсутствовать — оставшиеся строки всё равно корректны, так
    как Sp считается от последовательной базы, а не от соседних нитей.
    """
    seq = parse_polus_log(LOGS / seq_name)
    if not seq:
        return [], [], len(threads)
    t_seq = seq["time"]
    md, tex = [], []
    missing = 0
    for t in threads:
        p = parse_polus_log(LOGS / f"{omp_prefix}_t{t}.out")
        if not p:
            missing += 1
            continue
        sp = t_seq / p["time"]
        md.append(
            f"| {t} | {p['M']}×{p['N']} | {p['iters']} | "
            f"{fmt_time_md(p['time'])} | {fmt_sp_md(sp)} | {fmt_delta_md(p['delta'])} |"
        )
        tex.append(
            f"{t} & {p['M']}$\\times${p['N']} & {p['iters']} & "
            f"{fmt_time_tex(p['time'])} & {fmt_sp_tex(sp)} & {fmt_delta_tex(p['delta'])} \\\\"
        )
    return md, tex, missing


def table2_rows() -> tuple[list[str], list[str], bool]:
    """Таблица 2 по сеткам 400×600 и 800×1200; отсутствие логов — не фатально."""
    md, tex = [], []
    ok = True
    for seq_name, prefix, threads in (
        ("stage1_seq_400.out", "stage1_omp_400", TABLE2_400_THREADS),
        ("stage1_seq_800.out", "stage1_omp_800", TABLE2_800_THREADS),
    ):
        m, t, missing = table2_block(seq_name, prefix, threads)
        if missing:
            ok = False
        if t:
            md.extend(m)
            tex.extend(t)
            continue
        # Нет последовательной базы: показываем времена, Sp = --- .
        for th in threads:
            p = parse_polus_log(LOGS / f"{prefix}_t{th}.out")
            if not p:
                continue
            md.append(
                f"| {th} | {p['M']}×{p['N']} | {p['iters']} | "
                f"{fmt_time_md(p['time'])} | — | {fmt_delta_md(p['delta'])} |"
            )
            tex.append(
                f"{th} & {p['M']}$\\times${p['N']} & {p['iters']} & "
                f"{fmt_time_tex(p['time'])} & --- & {fmt_delta_tex(p['delta'])} \\\\"
            )
    return md, tex, ok


def table3_rows() -> tuple[list[str], list[str], bool]:
    """Контроль «много ядер»: -p N -t N (считает только rank 0). E = Sp/N."""
    md, tex = [], []
    ok = True
    control_rows = 0
    for seq_name, prefix, cores in (
        ("stage1_seq_400.out", "stage1_core_400", (4, 8)),
        ("stage1_seq_800.out", "stage1_core_800", (8,)),
    ):
        seq = parse_polus_log(LOGS / seq_name)
        if not seq:
            ok = False
            continue
        t_seq = seq["time"]
        unit = fmt_sp_md(1.0)
        unit_tex = fmt_sp_tex(1.0)
        md.append(
            f"| {seq['M']}×{seq['N']} | 1 (последовательный) | "
            f"{fmt_time_md(t_seq)} | {unit} | {unit} |"
        )
        tex.append(
            f"{seq['M']}$\\times${seq['N']} & 1 (посл.) & "
            f"{fmt_time_tex(t_seq)} & {unit_tex} & {unit_tex} \\\\"
        )
        for c in cores:
            p = parse_polus_log(LOGS / f"{prefix}_t{c}.out")
            if not p:
                ok = False
                continue
            sp = t_seq / p["time"]
            eff = sp / c
            control_rows += 1
            md.append(
                f"| {p['M']}×{p['N']} | {c} | {fmt_time_md(p['time'])} | "
                f"{fmt_sp_md(sp)} | {fmt_sp_md(eff)} |"
            )
            tex.append(
                f"{p['M']}$\\times${p['N']} & {c} & {fmt_time_tex(p['time'])} & "
                f"{fmt_sp_tex(sp)} & {fmt_sp_tex(eff)} \\\\"
            )
    # Без единого лога серии B таблица не имеет смысла: одни строки-базы
    # («1 (последовательный)») выглядели бы как обрезанная таблица.
    if control_rows == 0:
        return [], [], False
    return md, tex, ok


def jobs_row_one(tag: str, logdir: Path, label: str) -> tuple[str, str]:
    """(строка md-таблицы, статус: ok | missing | bsub | other)."""
    p = parse_polus_log(logdir / f"{tag}.out", prefer_mpisubmit=False)
    if not p:
        return f"| {label} | — | *(лога нет)* |", "missing"
    if not p["mpisubmit"]:
        return (
            f"| {label} | {p['job'] or '—'} | "
            "не mpisubmit.pl (bsub; курсом не засчитывается) |",
            "bsub",
        )
    cores = f"-n {p['bsub_n']}, " if p["bsub_n"] else ""
    cmd = p["cmd"] or "(команда не распознана)"
    return f"| {label} | {p['job'] or '—'} | `{cores}{cmd}` |", "ok"


def jobs_rows() -> tuple[list[str], bool]:
    """Таблица §7: файл — Job ID — фактическая команда из заголовка лога.

    ok = True только если все зачётные задания (JOBS) поставлены через
    mpisubmit.pl. Серия C (SMT_JOBS) и доп. эксперимент (EXTRA_JOBS) --
    отдельные строки со своим статусом, они не ломают проверку комплекта.
    """
    rows, ok = [], True
    for tag, *_ in JOBS:
        row, st = jobs_row_one(tag, LOGS, f"logs/{tag}.out")
        if st != "ok":
            ok = False
        rows.append(row)
    for tag, *_ in SMT_JOBS:
        row, st = jobs_row_one(tag, LOGS, f"logs/{tag}.out")
        if st == "missing":
            row = f"| logs/{tag}.out | — | *(в очереди: нужно 4 узла LSF)* |"
        rows.append(row)
    for tag, *_ in EXTRA_JOBS:
        row, st = jobs_row_one(tag, LOGS_EXTRA, f"logs_extra/{tag}.out")
        if st == "missing":
            row = f"| logs_extra/{tag}.out | — | *(доп. эксперимент не запускался)* |"
        rows.append(row)
    return rows, ok


def table4_extras_rows() -> tuple[list[str], list[str], bool]:
    """Доп. эксперимент: 16/32 нити на ОДНОМ узле (bsub), Sp от T_seq той же сетки.

    Эти задания поставлены не через mpisubmit.pl и курсом не засчитываются:
    таблица нужна только как дополнительный материал (§4.4 отчёта).
    """
    md, tex = [], []
    ok = True
    for tag, M, N, _threads, cores in EXTRA_JOBS:
        p = parse_polus_log(LOGS_EXTRA / f"{tag}.out", prefer_mpisubmit=False)
        if not p:
            ok = False
            continue
        seq = parse_polus_log(LOGS / f"stage1_seq_{M}.out")
        sp = seq["time"] / p["time"] if seq else None
        md.append(
            f"| {p['M']}×{p['N']} | {p['threads']} | {p['bsub_n'] or cores} | "
            f"{fmt_time_md(p['time'])} | "
            f"{fmt_sp_md(sp) if sp else '—'} |"
        )
        tex.append(
            f"{p['M']}$\\times${p['N']} & {p['threads']} & {p['bsub_n'] or cores} & "
            f"{fmt_time_tex(p['time'])} & "
            f"{fmt_sp_tex(sp) if sp else '---'} \\\\"
        )
    return md, tex, ok


def replace_md_block(text: str, name: str, body: str) -> tuple[str, bool]:
    start, end = f"<!-- {name} -->", f"<!-- /{name} -->"
    if start not in text or end not in text:
        return text, False
    pattern = rf"{re.escape(start)}.*?{re.escape(end)}"
    return re.sub(pattern, f"{start}\n{body}\n{end}", text, flags=re.S), True


def write_tex_fragment(path: Path, header: str, body_lines: list[str]) -> None:
    content = header + "\n".join(body_lines) + "\n\\bottomrule\n\\end{tabular}\n"
    path.write_text(content, encoding="utf-8")


def main() -> None:
    md1, tex1 = table1_rows()
    md2, tex2, ok2 = table2_rows()
    md3, tex3, ok3 = table3_rows()
    mdj, okj = jobs_rows()
    mdx, texx, okx = table4_extras_rows()

    write_tex_fragment(
        OTCHET / "generated_table1.tex",
        "\\begin{tabular}{@{}lccccc@{}}\n\\toprule\n"
        "Режим вычисления & "
        "\\makecell{Число точек\\\\сетки $(M\\times N)$} & "
        "\\makecell{Число\\\\итераций} & "
        "\\makecell{Время\\\\решения, с} & Ускорение & $\\delta$ \\\\\n\\midrule\n",
        tex1,
    )
    (OTCHET / "table1.md").write_text(
        TABLE1_MD_HEADER
        + ("\n".join(md1) if md1 else md_missing_row(6, "нет логов stage1_seq и stage1_omp"))
        + "\n",
        encoding="utf-8",
    )
    write_tex_fragment(
        OTCHET / "generated_table2.tex",
        "\\begin{tabular}{@{}cccccc@{}}\n\\toprule\n"
        "\\makecell{Число\\\\OpenMP-нитей} & "
        "\\makecell{Число точек\\\\сетки $(M\\times N)$} & "
        "\\makecell{Число\\\\итераций} & "
        "\\makecell{Время\\\\решения, с} & Ускорение & $\\delta$ \\\\\n\\midrule\n",
        tex2 if tex2 else ["\\multicolumn{6}{c}{\\textit{нет логов stage1\\_seq\\_400/800}} \\\\"],
    )

    write_tex_fragment(
        OTCHET / "generated_table3.tex",
        TABLE3_TEX_HEADER,
        tex3 if tex3 else [NO_TABLE3_ROW],
    )

    write_tex_fragment(
        OTCHET / "generated_table4.tex",
        "\\begin{tabular}{@{}ccccc@{}}\n\\toprule\n"
        "\\makecell{Число точек\\\\сетки $(M\\times N)$} & "
        "\\makecell{Число\\\\нитей $t$} & "
        "\\makecell{Ядер\\\\($-n$)} & "
        "\\makecell{Время\\\\решения, с} & Ускорение \\\\\n\\midrule\n",
        texx if texx else ["\\multicolumn{5}{c}{\\textit{доп. эксперимент не "
                           "запускался (logs\\_extra пуст)}} \\\\"],
    )

    if not MD.is_file():
        print(f"{MD} не найден", file=sys.stderr)
        raise SystemExit(1)

    text = MD.read_text(encoding="utf-8")
    text, ok_md1 = replace_md_block(
        text,
        "TABLE1_POLUS_AUTO",
        "\n".join(md1) if md1 else md_missing_row(6, "нет логов stage1_seq и stage1_omp"),
    )
    text, ok_md2 = replace_md_block(
        text,
        "TABLE2_POLUS_AUTO",
        "\n".join(md2) if md2 else md_missing_row(6, "нет логов stage1_seq_400 и stage1_seq_800"),
    )
    text, ok_md3 = replace_md_block(
        text,
        "TABLE3_CORES_AUTO",
        "\n".join(md3) if md3 else md_missing_row(5, "нет логов серии B (stage1_core)"),
    )
    text, ok_mdj = replace_md_block(
        text, "TABLE7_JOBS_AUTO", "\n".join(mdj) if mdj else md_missing_row(3, "логов нет")
    )
    text, ok_mdx = replace_md_block(
        text,
        "TABLE4_EXTRA_AUTO",
        "\n".join(mdx) if mdx else md_missing_row(5, "доп. эксперимент не запускался"),
    )
    MD.write_text(text, encoding="utf-8")

    # Та же таблица заданий — в otchet/polus_run_log.md
    run_log = OTCHET / "polus_run_log.md"
    if run_log.is_file():
        rl_text = run_log.read_text(encoding="utf-8")
        rl_new, ok_run = replace_md_block(
            rl_text, "JOBS_AUTO", "\n".join(mdj) if mdj else "| --- | | |"
        )
        if not ok_run:
            print(f"!! маркер JOBS_AUTO не найден в {run_log.name}")
        elif rl_new != rl_text:
            run_log.write_text(rl_new, encoding="utf-8")

    for name, found in (
        ("TABLE1_POLUS_AUTO", ok_md1),
        ("TABLE2_POLUS_AUTO", ok_md2),
        ("TABLE3_CORES_AUTO", ok_md3),
        ("TABLE7_JOBS_AUTO", ok_mdj),
        ("TABLE4_EXTRA_AUTO", ok_mdx),
    ):
        if not found:
            print(f"!! маркер {name} не найден в {MD.name} — таблица не обновлена")

    print(f"Wrote generated_table1.tex ({len(tex1)} rows)")
    print(f"Wrote table1.md ({len(md1)} rows)")
    print(f"Wrote generated_table2.tex ({len(tex2)} rows, seq-baseline ok={ok2})")
    print(f"Wrote generated_table3.tex ({len(tex3)} rows, ok={ok3})")
    print(f"Wrote generated_table4.tex ({len(texx)} rows, ok={okx})")
    print(f"Обновлены таблицы в {MD.name} (jobs ok={okj})")
    if not okj:
        print("!! часть логов отсутствует или поставлена не через mpisubmit.pl")
    if not texx:
        print(
            "!! logs_extra пуст: доп. эксперимент (16/32 нити на одном узле) "
            "не запускался — см. scripts/run_stage1_bsub_smt.sh"
        )
    missing_smt = [t for t, *_ in SMT_JOBS if not (LOGS / f"{t}.out").is_file()]
    if missing_smt:
        print(
            "!! серия C ещё не считалась (нужно 4 узла LSF): "
            + ", ".join(missing_smt)
            + " — ставьте scripts/run_stage1_polus_full.sh --with-smt [--force]"
        )


if __name__ == "__main__":
    main()
