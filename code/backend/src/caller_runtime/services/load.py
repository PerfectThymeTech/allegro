"""How busy this runtime is: numbers of the process, without content or identities."""

import asyncio
import os
import time
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path

from caller_runtime.observability import Telemetry

PROCESSOR_LIMIT = Path("/sys/fs/cgroup/cpu.max")
MEMORY = Path("/proc/self/statm")
EVERY_SECONDS = 30.0
CHECK_SECONDS = 0.1
# The log takes no larger share or delay.
MOST = 600.0


def processor_limit() -> float | None:
    """The processors that this container may use, or `None` if it can't be read."""
    try:
        quota, period = PROCESSOR_LIMIT.read_text().split()
        limit = int(quota) / int(period)
    except OSError, ValueError, ZeroDivisionError:
        return None
    return limit if limit > 0 else None


def memory_mib() -> int | None:
    try:
        return int(MEMORY.read_text().split()[1]) * os.sysconf("SC_PAGE_SIZE") // 2**20
    except AttributeError, IndexError, OSError, ValueError:
        return None


def write_load(
    telemetry: Telemetry, conversations: int, *, used: float, passed: float, longest: float
) -> None:
    fields = load_of(conversations, used=used, passed=passed, longest=longest)
    telemetry.event("runtime.load", "success", fields=fields)


def load_of(
    conversations: int, *, used: float, passed: float, longest: float
) -> dict[str, str | bool | int | float]:
    """The fields of one line: 100 % is all that the app may use, or one whole processor."""
    limit, memory = processor_limit(), memory_mib()
    fields: dict[str, str | bool | int | float] = {
        "conversations": conversations,
        "processor_percent": min(MOST, round(100 * used / (passed * (limit or 1)), 1)),
        "processor_limit_known": limit is not None,
        "longest_delay_seconds": min(MOST, round(longest, 3)),
    }
    return fields if memory is None else fields | {"memory_mib": memory}


async def watch_load(conversations: Callable[[], int], telemetry: Telemetry) -> None:
    """Write one line per interval while conversations run."""
    while True:
        began, used, longest = time.monotonic(), time.process_time(), 0.0
        while (now := time.monotonic()) - began < EVERY_SECONDS:
            await asyncio.sleep(CHECK_SECONDS)
            longest = max(longest, time.monotonic() - now - CHECK_SECONDS)
        with suppress(Exception):
            if running := conversations():
                used = time.process_time() - used
                # Neither the files of the system nor a slow log may hold up a conversation.
                await asyncio.to_thread(
                    write_load, telemetry, running, used=used, passed=now - began, longest=longest
                )
