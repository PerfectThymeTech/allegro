"""The load line: numbers of the process, only while conversations run."""

import asyncio
import threading
import time

import pytest

from caller_runtime.observability import Telemetry
from caller_runtime.services import load


@pytest.fixture
def telemetry():
    telemetry = Telemetry("caller-runtime", "local")
    yield telemetry
    telemetry.close()


@pytest.fixture
def quick(monkeypatch):
    monkeypatch.setattr(load, "EVERY_SECONDS", 0.05)
    monkeypatch.setattr(load, "CHECK_SECONDS", 0.005)


async def until(found):
    for _ in range(1000):
        if found():
            return
        await asyncio.sleep(0.005)
    raise AssertionError("not seen in time")


@pytest.mark.parametrize(
    ("limit", "used", "percent", "known"),
    [
        # All of half a processor for 30 seconds.
        ("50000 100000\n", 15, 100, True),
        ("50000 100000\n", 3, 20, True),
        ("200000 100000\n", 15, 25, True),
        ("max 100000\n", 15, 50, False),
        ("0 100000\n", 15, 50, False),
        ("50000 0\n", 15, 50, False),
        ("50000\n", 15, 50, False),
        ("made up\n", 15, 50, False),
        (None, 15, 50, False),
        # The log takes no larger number.
        ("1000 100000\n", 15, 600, True),
    ],
)
def test_full_use_of_what_the_app_may_use_is_100_percent(
    tmp_path, monkeypatch, limit, used, percent, known
):
    file = tmp_path / "cpu.max"
    if limit is not None:
        file.write_text(limit)
    monkeypatch.setattr(load, "PROCESSOR_LIMIT", file)
    fields = load.load_of(5, used=used, passed=30, longest=0.25)
    assert (fields["conversations"], fields["longest_delay_seconds"]) == (5, 0.25)
    assert (fields["processor_percent"], fields["processor_limit_known"]) == (percent, known)


def test_memory_is_left_out_where_the_system_does_not_tell_it(tmp_path, monkeypatch):
    file = tmp_path / "statm"
    monkeypatch.setattr(load, "MEMORY", file)
    assert "memory_mib" not in load.load_of(1, used=0, passed=30, longest=0)
    file.write_text("made up")
    assert "memory_mib" not in load.load_of(1, used=0, passed=30, longest=0)
    monkeypatch.setattr(load.os, "sysconf", lambda name: 4096, raising=False)
    file.write_text("90000 51200 3000 1 0 80000 0\n")
    assert load.load_of(1, used=0, passed=30, longest=0)["memory_mib"] == 200


def test_each_interval_with_conversations_has_one_line_and_one_without_has_none(telemetry, quick):
    running, asked = [0], []

    def conversations():
        asked.append(running[0])
        return running[0]

    async def scenario():
        task = asyncio.create_task(load.watch_load(conversations, telemetry))
        await until(lambda: len(asked) >= 2)
        assert not telemetry.events
        running[0] = 3
        await until(lambda: len(telemetry.events) >= 2)
        running[0] = 0
        seen = len(asked)
        await until(lambda: len(asked) >= seen + 2)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)

    asyncio.run(scenario())
    assert len(telemetry.events) == sum(1 for number in asked if number)
    assert {event["event"] for event in telemetry.events} == {"runtime.load"}
    assert {event["conversations"] for event in telemetry.events} == {"3"}


def test_a_blocked_event_loop_shows_as_a_delay_of_its_own_interval_only(telemetry, quick):
    async def scenario():
        task = asyncio.create_task(load.watch_load(lambda: 1, telemetry))
        await until(lambda: telemetry.events)
        before = len(telemetry.events)
        asyncio.get_running_loop().call_soon(time.sleep, 0.5)
        await until(lambda: len(telemetry.events) >= before + 2)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        return [float(event["longest_delay_seconds"]) for event in telemetry.events][before:]

    blocked, after, *_ = asyncio.run(scenario())
    assert 0.4 <= blocked < 5
    assert after < blocked


def test_a_slow_log_holds_up_no_conversation(telemetry, quick, monkeypatch):
    begun, released, waited = threading.Event(), threading.Event(), []

    def slow(*args, **kwargs):
        begun.set()
        waited.append(released.wait(2))

    monkeypatch.setattr(telemetry, "event", slow)

    async def scenario():
        task = asyncio.create_task(load.watch_load(lambda: 1, telemetry))
        await until(begun.is_set)
        # The line still waits, and everything else goes on.
        released.set()
        await until(lambda: waited)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)

    asyncio.run(scenario())
    assert waited[0]


def test_a_line_that_cannot_be_written_does_not_end_the_task(telemetry, quick, monkeypatch):
    write, failed = telemetry.event, []

    def broken(*args, **kwargs):
        if len(failed) < 2:
            failed.append(args)
            raise OSError("synthetic-private-detail")
        write(*args, **kwargs)

    monkeypatch.setattr(telemetry, "event", broken)

    async def scenario():
        task = asyncio.create_task(load.watch_load(lambda: 1, telemetry))
        await until(lambda: telemetry.events)
        assert not task.done()
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)

    asyncio.run(scenario())
    assert len(failed) == 2
