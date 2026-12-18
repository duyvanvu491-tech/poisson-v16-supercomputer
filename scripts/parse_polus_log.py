#!/usr/bin/env python3
"""Parse poisson stdout blocks inside LSF log files (stage 2, pure MPI).

A single .out file can contain several job blocks if mpisubmit.pl appended a
new run to an old log.  Blocks are parsed separately; by default the last
block submitted through mpisubmit.pl is returned, because only such runs are
counted by the course.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

MPISUBMIT_MARK = "automaticly created by mpisubmit.pl"
HOST_KEY = "Job was executed on host(s)"
HOST_END = "was used as the home directory"
NODE_RE = re.compile(r"(?:(\d+)\*)?(polus-[a-z0-9]+)-ib", re.I)


def parse_hosts(block: str) -> tuple[dict[str, int], str | None]:
    """Map LSF node -> slot count for one job, plus a short human label.

    The LSF line ``Job was executed on host(s) <12*polus-c4-ib...>`` may wrap
    onto the following lines, so everything up to the home-directory line is
    scanned.  Several nodes mean a job that had to be spread over the cluster
    (e.g. P=32 needs more cores than a single node has free).
    """
    i = block.find(HOST_KEY)
    if i < 0:
        return {}, None
    j = block.find(HOST_END, i)
    segment = block[i:j] if j > 0 else block[i:i + 600]
    hosts: dict[str, int] = {}
    for m in NODE_RE.finditer(segment):
        slots = int(m.group(1)) if m.group(1) else 1
        node = m.group(2).lower()
        hosts[node] = hosts.get(node, 0) + slots
    if not hosts:
        return {}, None
    ordered = sorted(hosts.items(), key=lambda kv: (-kv[1], kv[0]))
    label = " + ".join(
        f"{count}×{node.replace('polus-', '')}" if count > 1
        else node.replace("polus-", "")
        for node, count in ordered
    )
    return hosts, label


def log_body(text: str) -> str:
    marker = "The output (if any) follows:"
    if marker in text:
        return text.rsplit(marker, 1)[1]
    return text


def _last(pattern: str, text: str, flags: int = 0):
    matches = list(re.finditer(pattern, text, flags))
    return matches[-1] if matches else None


def split_blocks(text: str) -> list[str]:
    starts = [m.start() for m in re.finditer(r"^Sender: LSF System", text, re.M)]
    if not starts:
        return [text]
    return [text[a:b] for a, b in zip(starts, starts[1:] + [len(text)])]


def parse_block(block: str) -> dict[str, Any] | None:
    body = log_body(block)

    m_grid = _last(r"variant=(\d+) mode=(\w+) M=(\d+) N=(\d+)", body)
    m_proc = _last(r"procs=(\d+) px=(\d+) py=(\d+)", body)
    m_time = _last(r"solve_time=([0-9.eE+-]+)", body)
    m_iter = _last(r"iterations=(\d+)", body)
    m_delta = _last(r"delta=([0-9.eE+-]+)", body)
    if not all([m_grid, m_time, m_iter, m_delta]):
        return None

    th = _last(r"^threads=(\d+)", body, re.M)
    jm = _last(r"Job <(\d+)>", block) or _last(r"Subject: Job (\d+)", block)
    cm = _last(r"([^;\n>]*mpiexec[^>\n]*)", block)
    nm = _last(r"#BSUB -n (\d+)", block)
    hosts, host_label = parse_hosts(block)

    return {
        "variant": int(m_grid.group(1)),
        "mode": m_grid.group(2),
        "M": int(m_grid.group(3)),
        "N": int(m_grid.group(4)),
        "procs": int(m_proc.group(1)) if m_proc else None,
        "px": int(m_proc.group(2)) if m_proc else None,
        "py": int(m_proc.group(3)) if m_proc else None,
        "time": float(m_time.group(1)),
        "iters": int(m_iter.group(1)),
        "delta": float(m_delta.group(1)),
        "threads": int(th.group(1)) if th else 1,
        "job": int(jm.group(1)) if jm else None,
        "mpisubmit": MPISUBMIT_MARK in block,
        "bsub_n": int(nm.group(1)) if nm else None,
        "cmd": cm.group(1).strip() if cm else None,
        "hosts": hosts,
        "host_label": host_label,
        "nnodes": len(hosts),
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
