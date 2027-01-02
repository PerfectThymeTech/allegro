"""A marked key of a tool stays out of everything that the console writes."""

import asyncio
import logging
from types import SimpleNamespace

import httpx2
import pytest
from reflex_base.event import Event
from reflex_base.event.processor import EventProcessor
from reflex_base.registry import RegistrationContext

from management_app import observability

MARKED = "marked-key-7f3a9c"


@pytest.fixture
def key_logs():
    """Turn the protection of the logs on for one test only."""
    libraries = [logging.getLogger(name) for name in observability.KEY_LOGGERS]
    page = logging.getLogger(observability.PAGE_EVENTS_LOGGER)
    levels, filters = [library.level for library in libraries], page.filters[:]
    yield observability.keep_keys_out_of_logs
    for library, level in zip(libraries, levels, strict=True):
        library.setLevel(level)
    page.filters[:] = filters


async def call_server_that_writes_the_key_into_its_status_line() -> int:
    async def answer(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        await reader.readuntil(b"\r\n\r\n")
        writer.write(f"HTTP/1.1 401 {MARKED}\r\nContent-Length: 0\r\n\r\n".encode())
        await writer.drain()
        writer.close()

    server = await asyncio.start_server(answer, "127.0.0.1", 0)
    async with server, httpx2.AsyncClient(trust_env=False) as client:
        port = server.sockets[0].getsockname()[1]
        return (await client.get(f"http://127.0.0.1:{port}/mcp")).status_code


async def fail_in_the_queue_of_the_page_framework() -> None:
    processor = EventProcessor()
    processor.configure(state_manager=SimpleNamespace())
    async with processor:
        await processor.enqueue("token", Event(name="unknown.event", payload={"secret": MARKED}))
        await processor.join(timeout=5)


@pytest.mark.parametrize("protected", [True, False])
def test_a_key_in_a_status_line_is_logged_only_without_the_setting(key_logs, caplog, protected):
    caplog.set_level(logging.INFO)
    if protected:
        key_logs()
    assert asyncio.run(call_server_that_writes_the_key_into_its_status_line()) == 401
    assert (MARKED in caplog.text) is not protected


@pytest.mark.parametrize("protected", [True, False])
def test_a_key_in_a_failed_event_is_logged_only_without_the_setting(key_logs, caplog, protected):
    caplog.set_level(logging.INFO)
    if protected:
        key_logs()
        key_logs()
    with RegistrationContext():
        asyncio.run(fail_in_the_queue_of_the_page_framework())
    assert (MARKED in caplog.text) is not protected
    assert "Error processing event queue entry" in caplog.text
    assert "KeyError" in caplog.text
