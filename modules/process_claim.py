"""Which process a claim names, and whether it still runs (C2844; moved here from
`modules.ai.heal_analysis` for C3820, so a saved script's claim names its process without
reaching the AI analysis: tests/test_read_loop_never_read.py keeps that analysis's readers to
its notifier and the pages that draw it).

A claim records ``"<pid>:<start>"`` (`process_id`); a later reader asks `claimer_alive`. The
start, in clock ticks since boot, tells a later process given the same pid from the one that
claimed. Reads of ``/proc`` only; nothing here writes.
"""
import os


def process_id() -> str:
    """This process as a claim names it (C2844): ``"<pid>:<start>"``, its start in clock ticks
    since boot (`/proc/<pid>/stat`'s field 22), so a later process given the same pid is not
    taken for the one that claimed. ``""`` where that cannot be read."""
    pid = os.getpid()
    start = _start_ticks(pid)
    return f"{pid}:{start}" if start else ""


def _start_ticks(pid: int) -> str:
    """*pid*'s start in clock ticks since boot, or ``""`` when it runs no longer or cannot be
    read. The command's name (field 2) may hold spaces and parentheses, so the fields are read
    after its last ``)``."""
    try:
        with open(f"/proc/{int(pid)}/stat", encoding="ascii", errors="replace") as fh:
            stat = fh.read()
    except (OSError, ValueError):
        return ""
    rest = stat[stat.rfind(")") + 2:].split()
    return rest[19] if len(rest) > 19 else ""       # field 22, the 20th after the name


def claimer_alive(proc: str) -> bool:
    """Whether the process a claim names (*proc*, `process_id`'s) still runs (C2844). A claim
    naming none (written before C2844, or where `/proc` could not be read) is taken as alive,
    as is one this process cannot check: a notice is never told twice for want of a read. Only
    a pid that runs no longer, or runs as a process started at another time, is gone."""
    pid, _sep, start = str(proc or "").partition(":")
    if not pid.isdigit() or not start:
        return True
    if not os.path.isdir("/proc/self"):
        return True
    return _start_ticks(int(pid)) == start
