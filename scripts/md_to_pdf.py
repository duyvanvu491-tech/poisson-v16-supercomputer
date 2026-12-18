#!/usr/bin/env python3
"""Convert otchet markdown to PDF via temporary HTML and Edge headless."""
import re
import subprocess
import sys
from pathlib import Path

import markdown


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    otchet = root / "otchet"
    md_path = otchet / "etap1_openmp_ru.md"
    # Важно: это отдельный файл. Раньше скрипт писал otchet/etap1_openmp_ru.pdf и
    # молча затирал PDF из LaTeX (сдаваемый документ) — теперь он не пересекается
    # с build_report_latex.py.
    pdf_path = otchet / "etap1_openmp_ru_md.pdf"
    if len(sys.argv) > 1:
        md_path = Path(sys.argv[1]).resolve()
        pdf_path = md_path.with_name(md_path.stem + "_md.pdf")

    text = md_path.read_text(encoding="utf-8")
    # table1.md больше не подмешивается: таблицы в основном тексте отчёта

    html_path = pdf_path.with_suffix(".html")
    text = re.sub(r"\\\(|\\\)", "", text)
    text = re.sub(r"\\\[|\\\]", "", text)

    body = markdown.markdown(
        text,
        extensions=["tables", "fenced_code"],
    )
    html = f"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<title>Этап 1 OpenMP</title>
<style>
@page {{ margin: 2cm; }}
body {{ font-family: "Segoe UI", "DejaVu Sans", Arial, sans-serif;
        margin: 1.5cm; line-height: 1.45; font-size: 11pt; color: #111; }}
h1 {{ font-size: 18pt; border-bottom: 1px solid #ccc; padding-bottom: 0.3em; }}
h2 {{ font-size: 14pt; margin-top: 1.2em; }}
h3 {{ font-size: 12pt; }}
table {{ border-collapse: collapse; margin: 0.8em 0; width: 100%; }}
th, td {{ border: 1px solid #444; padding: 5px 8px; text-align: left; }}
th {{ background: #f0f0f0; }}
code, pre {{ font-family: Consolas, monospace; font-size: 9pt;
             background: #f5f5f5; }}
pre {{ padding: 8px; overflow-x: auto; }}
hr {{ border: none; border-top: 1px solid #ccc; margin: 1.5em 0; }}
img {{ max-width: 100%; height: auto; margin: 0.6em 0; }}
</style>
</head>
<body>
{body}
</body>
</html>
"""
    html_path.write_text(html, encoding="utf-8")

    edge_paths = [
        Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    ]
    edge = next((p for p in edge_paths if p.is_file()), None)
    if not edge:
        print("msedge not found", file=sys.stderr)
        return 1

    uri = html_path.as_uri()
    cmd = [
        str(edge),
        "--headless",
        "--disable-gpu",
        "--no-pdf-header-footer",
        f"--print-to-pdf={pdf_path}",
        uri,
    ]
    subprocess.run(cmd, check=True, timeout=120)
    print(f"Wrote {pdf_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
