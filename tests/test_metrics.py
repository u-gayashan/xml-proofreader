"""Tests for the performance metrics in the runtime summary."""

import pytest

from xml_proofreader.metrics import Stopwatch, peak_memory_mib


def test_stopwatch_adds_up_time_per_stage() -> None:
    timer = Stopwatch()
    for stage in ("parse", "parse", "write"):
        with timer(stage):
            pass
    assert list(timer.seconds) == ["parse", "write"]
    assert all(seconds >= 0 for seconds in timer.seconds.values())


def test_stopwatch_still_records_a_stage_that_fails() -> None:
    timer = Stopwatch()
    with pytest.raises(ValueError), timer("parse"):
        raise ValueError
    assert "parse" in timer.seconds


def test_peak_memory_is_plausible() -> None:
    assert 1 < peak_memory_mib() < 100_000  # MiB
