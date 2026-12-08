"""Performance metrics for the runtime summary: time per stage and peak memory."""

from __future__ import annotations

import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager

import psutil


class Stopwatch:
    """Adds up the wall-clock time spent in each named stage of a run.

    timer = Stopwatch()
    with timer("parse"):
        ...
    timer.seconds  # {"parse": 0.012}
    """

    def __init__(self) -> None:
        self.seconds: dict[str, float] = {}

    @contextmanager
    def __call__(self, stage: str) -> Iterator[None]:
        start = time.perf_counter()
        try:
            yield
        finally:
            elapsed = time.perf_counter() - start
            self.seconds[stage] = self.seconds.get(stage, 0.0) + elapsed


def peak_memory_mib() -> float:
    """The most memory this process has used so far (peak resident set), in MiB.

    It includes the Python interpreter and the libraries, not only the document.
    """
    if sys.platform == "win32":
        peak = psutil.Process().memory_info().peak_wset
    else:
        import resource  # POSIX only

        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        if sys.platform != "darwin":  # Linux reports KiB, macOS bytes
            peak *= 1024
    return peak / 2**20
