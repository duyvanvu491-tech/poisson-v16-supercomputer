#!/usr/bin/env python3
"""Sanity check of docs/report_zh.pdf and of the LaTeX log behind it.

Checks:
  * no LaTeX errors (`^!`), no Overfull boxes, no undefined references;
  * the PDF is complete (page count, byte size) and its text contains the
    numbers and section titles the report is supposed to contain;
  * the report fits in at most 6 pages (the limit of the assignment).

Usage:
    python scripts/check_report.py                       # docs/report_zh.pdf
    python scripts/check_report.py --lang ru             # docs/report_ru.pdf
    python scripts/check_report.py --log docs/report_zh.log --pdf docs/report_zh.pdf
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent.parent
MAX_PAGES = 6                     # both reports must stay within 6 pages
MARKERS = {
    "zh": [
        "1 问题提法",
        "2 数值方法",
        "3 MPI + OpenMP 并行化",
        "4 正确性",
        "5 Polus 上的结果",
        "6 编译与运行",
        "7 任务清单",
        "8 结论",
        "mpisubmit.pl",
        "1653308",
        "TERM_RUNLIMIT",
        "22–25 ms",
        "39 804",
    ],
    "ru": [
        "1 Постановка задачи",
        "2 Численный метод",
        "3 Распараллеливание MPI + OpenMP",
        "4 Корректность",
        "5 Результаты на Polus",
        "6 Сборка и запуск",
        "7 Перечень заданий",
        "8 Выводы",
        "mpisubmit.pl",
        "1653308",
        "TERM_RUNLIMIT",
        "22–25 мс",
        "39 804",
    ],
}


def main(argv):
    log = ROOT / "docs" / "report_zh.log"
    pdf = ROOT / "docs" / "report_zh.pdf"
    lang = "zh"
    given = set()
    for k, arg in enumerate(argv[1:]):
        if arg == "--log":
            log = Path(argv[k + 2])
            given.add("log")
        elif arg == "--pdf":
            pdf = Path(argv[k + 2])
            given.add("pdf")
        elif arg == "--lang":
            lang = argv[k + 2]
    if lang not in MARKERS:
        print(f"unknown --lang {lang}")
        return 2
    markers = MARKERS[lang]
    if "log" not in given:
        log = ROOT / "docs" / f"report_{lang}.log"
    if "pdf" not in given:
        pdf = ROOT / "docs" / f"report_{lang}.pdf"
    if not log.is_file() or not pdf.is_file():
        print(f"missing {log} or {pdf}")
        return 2

    text = log.read_text(encoding="utf-8", errors="replace")
    errors = len(re.findall(r"(?m)^!", text))
    overfull = text.count("Overfull")
    undef = len(re.findall(r"Undefined control sequence|LaTeX Warning: Reference", text))
    written = [ln for ln in text.splitlines() if "Output written on" in ln]

    reader = PdfReader(str(pdf))
    pages = len(reader.pages)
    body = "\n".join(page.extract_text() or "" for page in reader.pages)
    missing = [m for m in markers if m not in body]

    ok = True
    print(f"log      : errors={errors} overfull={overfull} undefined={undef}")
    print(f"pdf      : {pages} pages, {pdf.stat().st_size} bytes")
    if written:
        print(f"           {written[-1].strip()}")
    if pages > MAX_PAGES:
        ok = False
        print(f"length   : {pages} pages, limit {MAX_PAGES} exceeded")
    else:
        print(f"length   : {pages} pages, limit {MAX_PAGES} OK")
    if missing:
        ok = False
        print("missing in PDF text:")
        for m in missing:
            print(f"           {m}")
    else:
        print(f"text     : all {len(markers)} markers present")
    if errors or overfull or undef or not written:
        ok = False
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
