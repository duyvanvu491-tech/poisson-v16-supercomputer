#!/usr/bin/env python3
r"""Convert a small Markdown subset (as used by docs/report_zh.md) to LaTeX.

Supported: `#`/`##`/`###` headings, paragraphs, bullet and numbered lists,
fenced code blocks, pipe tables, `**bold**`, `` `code` `` and TeX math
(`$...$`, `$$...$$`), plus a standalone `<!-- newpage -->` line for an explicit
`\clearpage` (used to keep the conclusions of a report on one page).  The
generated file is meant for `xelatex` + `ctex`, which is what produces
`docs/report_zh.pdf`.

Usage:
    python scripts/md_to_tex.py docs/report_zh.md docs/report_zh.tex
"""

import re
import sys

PREAMBLE = r"""\documentclass[12pt,a4paper]{ctexart}
\usepackage[margin=2.2cm]{geometry}
\usepackage{amsmath,amssymb}
\usepackage{booktabs}
\usepackage{array}
\usepackage{tabularx}
\usepackage{graphicx}
\usepackage{caption}
\usepackage{float}
\usepackage{enumitem}
\setmainfont{Times New Roman}
\setmonofont{Consolas}
\setlist{nosep,leftmargin=1.4em,itemsep=0.15em}
\renewcommand{\tablename}{\textnormal{表}}
\renewcommand{\figurename}{图}
\captionsetup{font=small,labelfont=bf,labelsep=colon,justification=centering}
\setlength{\parindent}{1.25cm}
\setlength{\parskip}{0.1em}
\setlength{\intextsep}{6pt plus 2pt minus 1pt}
\setlength{\textfloatsep}{10pt plus 2pt minus 2pt}
\setlength{\emergencystretch}{3em}
\tolerance=3000
\pagestyle{plain}
\renewcommand{\arraystretch}{1.0}
\newcommand{\codeind}[1]{\hspace*{\dimexpr#1\fontdimen2\font\relax}}
\begin{document}
"""

# The Russian version mirrors otchet/etap1_openmp_ru.tex and etap2_mpi_ru.tex:
# plain `article` + babel russian, indentfirst, the same table/figure captions.
PREAMBLE_RU = r"""\documentclass[12pt,a4paper]{article}
\usepackage{fontspec}
\usepackage[russian]{babel}
\usepackage{indentfirst}
\setmainfont{Times New Roman}
\setmonofont{Consolas}
\usepackage[margin=2.2cm]{geometry}
\usepackage{amsmath,amssymb}
\usepackage{booktabs}
\usepackage{array}
\usepackage{tabularx}
\usepackage{graphicx}
\usepackage{caption}
\usepackage{float}
\usepackage{enumitem}
\setlist{nosep,leftmargin=1.4em,itemsep=0.15em}
\captionsetup{font=small,labelfont=bf,labelsep=colon,justification=centering}
\setlength{\parindent}{1.25cm}
\setlength{\parskip}{0.1em}
\setlength{\intextsep}{6pt plus 2pt minus 1pt}
\setlength{\textfloatsep}{10pt plus 2pt minus 2pt}
\setlength{\emergencystretch}{3em}
\tolerance=3000
\pagestyle{plain}
\renewcommand{\arraystretch}{1.0}
\newcommand{\codeind}[1]{\hspace*{\dimexpr#1\fontdimen2\font\relax}}
\begin{document}
"""

PREAMBLES = {"zh": PREAMBLE, "ru": PREAMBLE_RU}

POSTAMBLE = r"""
\end{document}
"""

_ESCAPES = [
    ("&", r"\&"),
    ("%", r"\%"),
    ("$", r"\$"),
    ("#", r"\#"),
    ("_", r"\_"),
    ("{", r"\{"),
    ("}", r"\}"),
    ("~", r"\textasciitilde{}"),
    ("^", r"\textasciicircum{}"),
    ("<", r"\textless{}"),
    (">", r"\textgreater{}"),
]

MATH_INLINE = re.compile(r"\$([^$]+)\$")
CODE_INLINE = re.compile(r"`([^`]+)`")
STASH = re.compile("\x00(\\d+)\x00")
BACKSLASH = "\x01"


def escape(text):
    # the backslash is stashed first: its replacement \textbackslash{} must not
    # have its braces escaped by the rules below (that produced "\{}" in the PDF)
    text = text.replace("\\", BACKSLASH)
    for src, dst in _ESCAPES:
        text = text.replace(src, dst)
    return text.replace(BACKSLASH, r"\textbackslash{}")


def inline(text):
    """Escape `text` for LaTeX, keeping TeX math and ``code`` intact."""
    stash = []

    def keep(fmt, body):
        stash.append(fmt % body)
        return "\x00%d\x00" % (len(stash) - 1)

    text = MATH_INLINE.sub(lambda m: keep("$%s$", m.group(1)), text)
    text = CODE_INLINE.sub(lambda m: keep(r"\texttt{%s}", escape(m.group(1))), text)
    text = escape(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"\\textbf{\1}", text)
    return STASH.sub(lambda m: stash[int(m.group(1))], text)


SPACE_RUN = re.compile(r"  +")


def code_block(lines):
    rows = []
    for line in lines:
        raw = line.expandtabs(4)
        stripped = raw.strip()
        indent = len(raw) - len(raw.lstrip(" "))
        head = "\\codeind{%d}" % indent if indent else ""
        if not stripped:
            rows.append(head + r"\mbox{}" if head else r"\mbox{}")
            continue
        # runs of two or more spaces are column alignment in the source (program
        # output, usage strings); LaTeX would collapse them into one space, so
        # they are emitted as explicit horizontal space
        body = SPACE_RUN.sub(lambda m: "\\codeind{%d}" % len(m.group(0)),
                             escape(stripped))
        rows.append(head + body)
    tex = "\\\\\n".join(rows)
    # \footnotesize (8 pt) keeps the long command lines of Appendix A inside the
    # 16.6 cm text width; code lines are not breakable, so the size matters.
    return "{\\footnotesize\\ttfamily\n\\begin{flushleft}\n%s\n\\end{flushleft}\n}" % tex


def table(rows, wrap_in_center=True):
    def cells(row):
        return [c.strip() for c in row.strip().strip("|").split("|")]

    head = cells(rows[0])
    align = cells(rows[1])
    body = [cells(r) + [""] * (len(head) - len(cells(r))) for r in rows[2:]]
    widths = [max([len(head[i])] + [len(r[i]) for r in body]) for i in range(len(head))]

    spec = []
    wide = False
    for i, a in enumerate(align):
        if a.startswith(":") and a.endswith(":"):
            spec.append("c")
        elif a.endswith(":"):
            spec.append("r")
        elif widths[i] > 22:                      # long text column -> wrap it
            spec.append(r">{\raggedright\arraybackslash}X")
            wide = True
        else:
            spec.append("l")

    env = "tabularx"
    arg = r"{\linewidth}"
    if not wide:
        env, arg = "tabular", ""
    narrow = len(head) >= 5                        # wide tables: smaller type
    out = []
    if narrow:
        out += [r"\begingroup\footnotesize\setlength{\tabcolsep}{3.5pt}"]
    # inside a float the caller already supplies \centering: a nested `center`
    # would add another \topsep above and below the table (two wasted lines)
    if wrap_in_center:
        out += [r"\begin{center}"]
    out += [r"\begin{%s}%s{%s}" % (env, arg, "".join(spec)), r"\toprule"]
    out.append(" & ".join(inline(c) for c in head) + r" \\")
    out.append(r"\midrule")
    for r in body:
        out.append(" & ".join(inline(c) for c in r[: len(head)]) + r" \\")
    out += [r"\bottomrule", r"\end{%s}" % env]
    if wrap_in_center:
        out.append(r"\end{center}")
    if narrow:
        out.append(r"\endgroup")
    return "\n".join(out)


def is_table_start(lines, i):
    return (
        lines[i].lstrip().startswith("|")
        and i + 1 < len(lines)
        and re.match(r"^\|[\s:|-]+\|$", lines[i + 1].strip()) is not None
    )


LIST_BULLET = re.compile(r"^\s*[*+-]\s+")
LIST_ORDERED = re.compile(r"^\s*\d+\.\s+")
# "**表 1.** caption" / "**图 1.** caption" (and the Russian labels of stages 1-2)
# -- the caption is handed to \caption{}
CAPTION = re.compile(r"^\*\*(表|图|Таблица|Табл\.|Рис\.?|Рисунок)\s*(\d+)\s*[.．]?\*\*\s*(.+)$")
TABLE_LABELS = ("表", "Таблица", "Табл.")
IMAGE = re.compile(r"^!\[([^\]]*)\]\(\s*([^)\s]+)\s*\)(?:\{width=([0-9.]+)\})?$")
IMAGE = re.compile(r"^!\[([^\]]*)\]\(\s*([^)\s]+)\s*\)(?:\{width=([0-9.]+)\})?$")


def paragraph(buf):
    """Join Markdown lines; two trailing spaces are a hard line break."""
    if not buf:
        return ""
    out = []
    for k, line in enumerate(buf):
        hard = line.endswith("  ")
        out.append(inline(line.rstrip()))
        if k + 1 < len(buf):
            out.append("\\\\" if hard else " ")
    return "".join(out)


def table_float(tbl, caption):
    if caption is None:
        return tbl
    return "\n".join([
        r"\begin{table}[H]",
        r"\centering",
        r"\caption{%s}" % inline(caption),
        tbl,
        r"\end{table}",
    ])


def image_float(path, caption, scale="0.60"):
    """Figure float; the Markdown link may carry `{width=f}` to set the scale."""
    out = [r"\begin{figure}[htbp]", r"\centering",
           r"\includegraphics[width=%s\linewidth]{%s}" % (scale, path)]
    if caption:
        out.append(r"\caption{%s}" % inline(caption))
    out.append(r"\end{figure}")
    return "\n".join(out)


def convert(md_text, lang="zh"):
    lines = md_text.replace("\r\n", "\n").split("\n")
    body = []
    title = "Report"
    pending = None                    # caption waiting for a table / figure
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        # ---------------- explicit page break ----------------
        if stripped in ("<!-- newpage -->", "<!--newpage-->"):
            body.append("\\clearpage")
            i += 1
            continue

        # ---------------- caption of the next float ----------------
        m = CAPTION.match(stripped)
        if m:
            nxt = next((l.strip() for l in lines[i + 1:] if l.strip()), "")
            is_table = m.group(1) in TABLE_LABELS
            if (is_table and nxt.startswith("|")) or ((not is_table) and nxt.startswith("![")):
                pending = m.group(3)
                i += 1
                continue

        # ---------------- image ----------------
        m = IMAGE.match(stripped)
        if m:
            body.append(image_float(m.group(2), pending, m.group(3) or "0.78"))
            pending = None
            i += 1
            continue

        # ---------------- fenced code ----------------
        if stripped.startswith("```"):
            i += 1
            buf = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                buf.append(lines[i].rstrip())
                i += 1
            i += 1
            body.append(code_block(buf))
            continue

        # ---------------- display math ----------------
        if stripped.startswith("$$"):
            first = stripped[2:]
            if "$$" in first:                            # $$ ... $$ on one line
                inner, rest = first.split("$$", 1)
                body.append("\\begin{equation*}\n%s\n\\end{equation*}" % inner.strip())
                lines[i] = rest
                if not rest.strip():
                    i += 1
                continue
            buf = [first] if first.strip() else []
            i += 1
            rest = ""
            while i < len(lines):
                if "$$" in lines[i]:
                    head, rest = lines[i].split("$$", 1)
                    if head.strip():
                        buf.append(head.rstrip())
                    i += 1
                    break
                buf.append(lines[i].rstrip())
                i += 1
            body.append("\\begin{equation*}\n%s\n\\end{equation*}" % "\n".join(buf).strip())
            if rest.strip():
                lines.insert(i, rest)
            continue

        # ---------------- heading ----------------
        m = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if m:
            level, text = len(m.group(1)), m.group(2)
            if level == 1:
                title = inline(text)
            else:
                # section numbers are already written in the Markdown headings,
                # so use the starred forms to avoid "5 5 性能测试与结果"
                cmd = {2: "section", 3: "subsection", 4: "subsubsection"}[level]
                body.append("\\%s*{%s}" % (cmd, inline(text)))
            i += 1
            continue

        # ---------------- table ----------------
        if is_table_start(lines, i):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(lines[i].strip())
                i += 1
            body.append(table_float(table(rows, wrap_in_center=pending is None), pending))
            pending = None
            continue

        # ---------------- list ----------------
        if LIST_BULLET.match(line) or LIST_ORDERED.match(line):
            ordered = bool(LIST_ORDERED.match(line))
            pat = LIST_ORDERED if ordered else LIST_BULLET
            env = "enumerate" if ordered else "itemize"
            items = []
            while i < len(lines):
                cur = lines[i].rstrip()
                if pat.match(cur):
                    items.append(inline(pat.sub("", cur, count=1)))
                    i += 1
                elif cur.strip().startswith("$$"):
                    buf = [cur.strip()[2:]]
                    i += 1
                    while i < len(lines) and "$$" not in lines[i]:
                        buf.append(lines[i].rstrip())
                        i += 1
                    if i < len(lines):
                        head, rest = lines[i].split("$$", 1)
                        if head.strip():
                            buf.append(head.strip())
                        lines[i] = rest
                        if not rest.strip():
                            i += 1
                    items[-1] += "\n\\begin{equation*}\n%s\n\\end{equation*}" % (
                        "\n".join(buf).strip()
                    )
                elif not cur.strip():
                    nxt = lines[i + 1] if i + 1 < len(lines) else ""
                    if pat.match(nxt) or (nxt.startswith(("  ", "\t")) and nxt.strip()):
                        i += 1
                        continue
                    break
                elif cur.startswith(("  ", "\t")):
                    items[-1] += " " + inline(cur.strip())
                    i += 1
                else:
                    break
            rendered = "\n".join("  \\item " + it for it in items)
            body.append("\\begin{%s}\n%s\n\\end{%s}" % (env, rendered, env))
            continue

        # ---------------- paragraph ----------------
        buf = [line.lstrip()]           # trailing spaces are kept: hard break
        i += 1
        while i < len(lines):
            cur = lines[i]
            if not cur.strip():
                break
            if (
                cur.lstrip().startswith(("```", "$$", "#", "|", "!["))
                or LIST_BULLET.match(cur)
                or LIST_ORDERED.match(cur)
            ):
                break
            buf.append(cur.lstrip())
            i += 1
        body.append(paragraph(buf))

    return PREAMBLES[lang].replace("%TITLE%", title) + "\n".join(body) + POSTAMBLE


def main(argv):
    args = [a for a in argv[1:] if not a.startswith("--")]
    lang = "zh"
    for a in argv[1:]:
        if a.startswith("--lang"):
            lang = a.split("=", 1)[1] if "=" in a else "zh"
    if len(args) != 2 or lang not in PREAMBLES:
        print("usage: md_to_tex.py [--lang=zh|ru] INPUT.md OUTPUT.tex")
        return 2
    with open(args[0], encoding="utf-8") as fh:
        md_text = fh.read()
    tex = convert(md_text, lang)
    with open(args[1], "w", encoding="utf-8", newline="\n") as fh:
        fh.write(tex)
    print("wrote %s (%d lines, lang=%s)" % (args[1], tex.count("\n") + 1, lang))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
