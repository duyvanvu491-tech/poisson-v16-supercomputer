#!/usr/bin/env python3
"""Build otchet/reproduce_commands.pdf from otchet/reproduce_commands.md.

Пайплайн тот же, что в scripts/md_to_pdf.py (markdown -> HTML -> Edge/Chrome
headless -> PDF), но имя выходного файла берётся без суффикса *_md: это
отдельная памятка «какими командами воспроизводятся таблицы 1-3 отчёта».

Usage:
    python scripts/build_reproduce_pdf.py
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent.parent
MD_PATH = ROOT / "otchet" / "reproduce_commands.md"
PDF_PATH = ROOT / "otchet" / "reproduce_commands.pdf"

CSS = """
@page { size: A4; margin: 1.5cm 1.3cm; }
body { font-family: "Microsoft YaHei", "Segoe UI", "DejaVu Sans", Arial, sans-serif;
       font-size: 10.5pt; line-height: 1.5; color: #111; margin: 0; }
h1 { font-size: 19pt; margin: 0 0 0.5em 0; padding-bottom: 0.25em;
     border-bottom: 2px solid #4a7; }
h2 { font-size: 13.5pt; margin-top: 1.3em; padding-left: 6px;
     border-left: 4px solid #4a7; page-break-after: avoid; }
h3 { font-size: 11.5pt; margin-top: 1em; page-break-after: avoid; }
p, li { margin: 0.35em 0; }
table { border-collapse: collapse; width: 100%; margin: 0.7em 0; font-size: 9.2pt;
        table-layout: auto; }
th, td { border: 1px solid #777; padding: 4px 6px; vertical-align: top;
         word-break: break-word; overflow-wrap: anywhere; }
th { background: #eef2f7; }
td:nth-child(1), th:nth-child(1) { white-space: normal; }
code { font-family: Consolas, "Cascadia Mono", "Courier New", monospace;
       font-size: 9pt; background: #f4f4f4; padding: 0 2px; }
pre { background: #f7f9fb; border: 1px solid #d8dee6; border-left: 3px solid #4a7;
      padding: 8px 10px; font-size: 8.6pt; line-height: 1.35;
      white-space: pre-wrap; word-break: break-all; page-break-inside: avoid; }
pre code { background: none; padding: 0; font-size: 8.6pt; }
blockquote { margin: 0.6em 0; padding: 6px 10px; background: #fffbe6;
             border-left: 3px solid #e0b400; }
hr { border: none; border-top: 1px solid #ccc; margin: 1.2em 0; }
strong { color: #000; }
"""

BROWSERS = [
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
]


def find_browser() -> Path:
    for candidate in BROWSERS:
        if candidate.is_file():
            return candidate
    for name in ("msedge", "chrome"):
        exe = shutil.which(name)
        if exe:
            return Path(exe)
    raise SystemExit("Neither Edge nor Chrome found; cannot print HTML to PDF")


def main() -> int:
    if not MD_PATH.is_file():
        raise SystemExit(f"missing markdown source: {MD_PATH}")

    text = MD_PATH.read_text(encoding="utf-8")
    # Тот же препроцессинг, что в md_to_pdf.py: убираем одинокие \( \) \[ \],
    # которые markdown не понимает, но LaTeX-версия отчёта использует.
    text = re.sub(r"\\\(|\\\)", "", text)
    text = re.sub(r"\\\[|\\\]", "", text)

    body = markdown.markdown(text, extensions=["tables", "fenced_code"])
    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>复现报告数据的完整命令手册</title>
<style>{CSS}</style>
</head>
<body>
{body}
</body>
</html>
"""

    html_path = PDF_PATH.with_suffix(".html")
    html_path.write_text(html, encoding="utf-8")

    browser = find_browser()
    cmd = [
        str(browser),
        "--headless",
        "--disable-gpu",
        "--no-sandbox",
        "--no-pdf-header-footer",
        f"--print-to-pdf={PDF_PATH}",
        html_path.as_uri(),
    ]
    subprocess.run(cmd, check=True, timeout=180)
    if not PDF_PATH.is_file():
        raise SystemExit("browser did not produce a PDF")
    print(f"Wrote {PDF_PATH} ({PDF_PATH.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
