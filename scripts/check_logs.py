#!/usr/bin/env python3
"""Проверка комплекта LSF-логов перед сдачей (Windows и Polus).

Для каждого задания проверяется:
  * наличие logs/<tag>.out и logs/<tag>.err;
  * в файле ровно один запуск (иначе в одном логе смешаны разные задания);
  * последний (то есть отчётный) запуск поставлен через mpisubmit.pl — иначе
    система курса его не видит (задание ставили через bsub);
  * строки variant= / iterations= / solve_time= / delta= и δ < 1e-8;
  * сетка и число OpenMP-нитей совпадают с ожидаемыми;
  * в .err после "The standard error (if any) follows:" ничего нет.

Использование:
    python scripts/check_logs.py            # зачётный комплект: logs/ (17 заданий),
                                            # плюс серия C (16/32 нити), если она
                                            # уже посчиталась — отсутствие C пока
                                            # не ошибка (нужно 4 узла LSF)
    python scripts/check_logs.py --extra    # доп. эксперимент: logs_extra/
                                            # (bsub, один узел; курсом не засчитывается)
Код возврата 1, если хотя бы одна проверка не прошла.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from generate_report_tables import EXTRA_JOBS, JOBS, SMT_JOBS  # noqa: E402
from parse_polus_log import parse_polus_log  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
ERR_MARK = "The standard error (if any) follows:"
TOL = 1e-8
HEADER = f"{'':6}{'файл':30}{'job':>10}{'нити':>6}{'время, с':>13}{'delta':>11}"


def err_tail(path: Path) -> str | None:
    """None — файла нет; '' — stderr пуст; иначе текст ошибки."""
    if not path.is_file():
        return None
    # utf-8-sig: логи, скачанные через base64/разные утилиты, могут начинаться
    # с BOM; без этого пустой .err выглядел бы как «в .err есть текст».
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    if ERR_MARK in text:
        return text.split(ERR_MARK, 1)[1].strip()
    return text.strip()


def check_job(
    logdir: Path,
    tag: str,
    M: int,
    N: int,
    threads: int,
    nproc: int,
    allow_bsub: bool = False,
) -> tuple[list[str], dict | None]:
    """Проверить одно задание: (список проблем, разобранный лог | None)."""
    problems: list[str] = []
    # prefer_mpisubmit=False: берём именно последний запуск в файле, т.е. тот,
    # из которого берутся числа для отчёта.
    p = parse_polus_log(logdir / f"{tag}.out", prefer_mpisubmit=False)
    if p is None:
        problems.append("нет .out или в нём нет строк solve_time= / delta=")
    else:
        if p["blocks"] > 1:
            problems.append(
                f"в файле {p['blocks']} запусков подряд — нужен чистый лог (перезапуск)"
            )
        if not p["mpisubmit"] and not allow_bsub:
            problems.append("последний запуск поставлен не через mpisubmit.pl")
        if (p["M"], p["N"]) != (M, N):
            problems.append(f"сетка {p['M']}x{p['N']} вместо {M}x{N}")
        if p["threads"] != threads:
            problems.append(f"threads={p['threads']} вместо {threads}")
        if p["bsub_n"] is not None and p["bsub_n"] != nproc:
            problems.append(
                f"задание получило -n {p['bsub_n']}, ожидалось {nproc}"
                + ("" if allow_bsub else " (число ядер по -p)")
            )
        if not p["delta"] < TOL:
            problems.append(f"delta={p['delta']:.2e} >= {TOL:.0e}")
    tail = err_tail(logdir / f"{tag}.err")
    if tail is None:
        problems.append("нет .err")
    elif tail:
        problems.append(f"в .err есть текст: {tail.splitlines()[0][:70]}")
    return problems, p


def print_row(tag: str, problems: list[str], p: dict | None) -> None:
    if p is None:
        job, th, t, d = "—", "—", "—", "—"
    else:
        job, th = p["job"] or "—", p["threads"]
        t, d = f"{p['time']:.4f}", f"{p['delta']:.1e}"
    print(f"{'OK' if not problems else 'FAIL':6}{tag:30}{str(job):>10}{str(th):>6}{t:>13}{d:>11}")
    for msg in problems:
        print(f"      -> {msg}")

def check_extra() -> int:
    """Доп. эксперимент (bsub, один узел): в зачёт курса не идёт."""
    logdir = ROOT / "logs_extra"
    print(f"Каталог логов (доп. эксперимент, bsub): {logdir}")
    if not logdir.is_dir() or not any(logdir.glob("stage1_bsub_*.out")):
        print("Логов нет: доп. эксперимент не запускался — это не ошибка,")
        print("он необязателен и в зачёт курса не идёт (раздел 4.4 отчёта).")
        print("На Polus: bash scripts/run_stage1_bsub_smt.sh   (нужен один узел)")
        return 0
    print(HEADER)
    fails = 0
    present = 0
    skipped = 0
    for tag, M, N, threads, cores in EXTRA_JOBS:
        if not (logdir / f"{tag}.out").is_file():
            print(f"{'skip':6}{tag:30}{'—':>10}{'—':>6}{'—':>13}{'—':>11}")
            print("      -> лога нет (задание не ставилось)")
            skipped += 1
            continue
        present += 1
        problems, p = check_job(logdir, tag, M, N, threads, cores, allow_bsub=True)
        if problems:
            fails += 1
        print_row(tag, problems, p)
    print()
    ok = present - fails
    print(f"Доп. эксперимент: OK {ok}/{present} "
          f"(логов нет: {skipped} из {len(EXTRA_JOBS)} — это не ошибка)")
    print("ВНИМАНИЕ: задания поставлены через bsub и курсом не засчитываются;")
    print("в отчёт идут только как дополнительный материал (раздел 4.4).")
    return 0 if fails == 0 else 1


def main() -> int:
    if "--extra" in sys.argv[1:]:
        return check_extra()
    rest = [a for a in sys.argv[1:] if a != "--extra"]
    logdir = Path(rest[0]).resolve() if rest else ROOT / "logs"

    fails = 0
    print(f"Каталог логов: {logdir}")
    print(HEADER)
    for tag, M, N, threads, nproc, _t in JOBS:
        problems, p = check_job(logdir, tag, M, N, threads, nproc)
        if problems:
            fails += 1
        print_row(tag, problems, p)

    # Серия C (16/32 нити, -p 4): зачётная, но требует 4 узлов LSF. Пока логов
    # нет — это не ошибка комплекта, а ожидание очереди.
    pending, c_present, c_fail = 0, 0, 0
    for tag, M, N, threads, nproc, _t in SMT_JOBS:
        if not (logdir / f"{tag}.out").is_file():
            pending += 1
            continue
        c_present += 1
        problems, p = check_job(logdir, tag, M, N, threads, nproc)
        if problems:
            c_fail += 1
            fails += 1
        print_row(tag, problems, p)

    total = len(JOBS)
    print()
    print(f"Итого (зачётный комплект): OK {total - fails}/{total}"
          + ("" if fails == 0 else f", проблем: {fails}"))
    if pending:
        print(f"Серия C (16/32 нити, -p 4): посчитано {c_present}/{len(SMT_JOBS)}, "
              f"ждут 4 узла LSF: {pending}.")
        print("Это не ошибка: ставить `bash scripts/run_stage1_polus_full.sh "
              "--with-smt --force`,")
        print("задания в PEND НЕ снимать (bkill) — они стартуют сами; "
              "слежение `bash scripts/poll_smt.sh --watch`.")
        print("Пока узлов меньше четырёх, данные 16/32 нитей можно получить "
              "только через")
        print("bsub на одном узле: `bash scripts/run_stage1_bsub_smt.sh` "
              "(logs_extra/, курсом не засчитывается).")
    elif c_fail == 0:
        print(f"Серия C (16/32 нити): OK {c_present}/{len(SMT_JOBS)}")
    extra_dir = ROOT / "logs_extra"
    if extra_dir.is_dir() and any(extra_dir.glob("stage1_bsub_*.out")):
        print("Есть доп. эксперимент logs_extra/ — проверка: "
              "python scripts/check_logs.py --extra")

    if fails:
        print(
            "Подсказка: перезапустить на Polus `bash scripts/run_stage1_polus_full.sh`\n"
            "(все задания ставятся через mpisubmit.pl) и снова скачать логи."
        )
        return 1
    print("Комплект готов к сдаче: все задания через mpisubmit.pl, δ < 1e-8, .err пустые.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
