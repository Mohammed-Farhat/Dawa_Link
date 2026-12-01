"""The worker's sign of life: a file touched after every clock-check pass (docs/12 §6).

The container's health check reads it, so a worker that is stuck (not only one that crashed)
gets restarted (FX-13). This is real time on purpose: it's about the process, not the business.
"""

import time
from pathlib import Path

from dawalink.domain.numbers import CLOCK_CHECK_LATE_AFTER_S


def beat(heartbeat_file: Path) -> None:
    heartbeat_file.write_text(str(time.time()), encoding="utf-8")


def agent_heartbeat_file(heartbeat_file: Path) -> Path:
    """The agent turns' own sign of life, next to the clock check's.

    That loop writes it after every turn, not only after a pass: a pass of 10 waiting turns,
    a few at a time, may rightly take longer than the 2 minutes, while one turn ends within
    its own limit (N-37). The file exists only on a worker that runs agent turns.
    """
    return heartbeat_file.with_name(heartbeat_file.name + "-agent")


def worker_is_alive(heartbeat_file: Path, *, now: float | None = None) -> bool:
    """The health check: the clock check beats, and so do the agent turns if they run.

    A hung agent turn (stuck on the model past its limit) used to go unseen: the clock check
    kept beating, and no client's request was worked on until someone restarted the worker.
    """
    if not is_alive(heartbeat_file, now=now):
        return False
    agent_file = agent_heartbeat_file(heartbeat_file)
    return not agent_file.exists() or is_alive(agent_file, now=now)


def is_alive(
    heartbeat_file: Path,
    *,
    now: float | None = None,
    max_age_s: float = CLOCK_CHECK_LATE_AFTER_S,
) -> bool:
    try:
        last_beat = heartbeat_file.stat().st_mtime
    except FileNotFoundError:
        return False
    current = time.time() if now is None else now
    return current - last_beat <= max_age_s
