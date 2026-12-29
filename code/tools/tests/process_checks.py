"""Checks of real processes that the tooling tests share."""

from contextlib import suppress

import psutil


def assert_stopped(process: psutil.Process) -> None:
    """Accept a process that is gone or a zombie."""
    with suppress(psutil.NoSuchProcess):
        assert process.status() == psutil.STATUS_ZOMBIE
