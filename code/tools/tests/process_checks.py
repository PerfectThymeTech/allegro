"""Checks of real processes that the tooling tests share."""

import os
from contextlib import suppress

import psutil


def assert_stopped(process: psutil.Process) -> None:
    """Accept a process that is gone, a zombie on POSIX, or briefly still listed on Windows."""
    with suppress(psutil.NoSuchProcess):
        if os.name == "nt":
            process.wait(timeout=5)
        else:
            assert process.status() == psutil.STATUS_ZOMBIE
