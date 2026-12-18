#!/usr/bin/env python3
"""Parse poisson stdout blocks inside LSF log files.

Один файл лога может содержать несколько блоков заданий (файл дописывался
предыдущими запусками). Блоки разбираются по отдельности; по умолчанию
возвращается последний блок, поставленный через mpisubmit.pl: система курса
засчитывает только такие запуски, а старые блоки от bsub мог оставить
прежний скрипт.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

MPISUBMIT_MARK = "automaticly created by mpisubmit.pl"


def log_body(text: str) -> str:
    marker = "The output (if any) follows:"
    if marker in text:
        return text.rsplit(marker, 1)[1]
    return text


def _last(pattern: str, text: str, flags: int = 0):
    matches = list(re.finditer(pattern, text, flags))
    return matches[-1] if matches else None


def split_blocks(text: str) -> list[str]:
    """Split an LSF log into per-job blocks (each starts with 'Sender: LSF System')."""
    starts = [m.start() for m in re.finditer(r"^Sender: LSF System", text, re.M)]
    if not starts:
        return [text]
    return [text[a:b] for a, b in zip(starts, starts[1:] + [len(text)])]


def parse_block(block: str) -> dict[str, Any] | None:
    body = log_body(block)

    m_grid = _last(r"variant=\S+ mode=\S+ M=(\d+) N=(\d+)", body)
    m_time = _last(r"solve_time=([0-9.eE+-]+)", body)
    m_iter = _last(r"iterations=(\d+)", body)
    m_delta = _last(r"delta=([0-9.eE+-]+)", body)
    m_mode = _last(r"mode=(\w+)", body)
    if not all([m_grid, m_time, m_iter, m_delta]):
        return None

    th = _last(r"^threads=(\d+)", body, re.M)
    jm = _last(r"Job <(\d+)>", block) or _last(r"Subject: Job (\d+)", block)
    # Команда, которую mpisubmit.pl записал в заголовок задания (для отчёта §7).
    cm = _last(r"([^;\n>]*mpiexec[^>\n]*)", block)
    nm = _last(r"#BSUB -n (\d+)", block)

    return {
        "M": int(m_grid.group(1)),
        "N": int(m_grid.group(2)),
        "time": float(m_time.group(1)),
        "iters": int(m_iter.group(1)),
        "delta": float(m_delta.group(1)),
        "threads": int(th.group(1)) if th else 1,
        "mode": m_mode.group(1) if m_mode else "?",
        "job": int(jm.group(1)) if jm else None,
        "mpisubmit": MPISUBMIT_MARK in block,
        "bsub_n": int(nm.group(1)) if nm else None,
        "cmd": cm.group(1).strip() if cm else None,
    }


def parse_polus_log(path: Path, prefer_mpisubmit: bool = True) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8", errors="replace")
    blocks = split_blocks(text)
    parsed = [p for p in (parse_block(b) for b in blocks) if p]
    if not parsed:
        return None
    if prefer_mpisubmit:
        via_mpi = [p for p in parsed if p["mpisubmit"]]
        if via_mpi:
            parsed = via_mpi
    result = dict(parsed[-1])
    result["file"] = path.name
    result["blocks"] = len(blocks)
    return result
