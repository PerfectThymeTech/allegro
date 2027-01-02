"""A blocked log output never holds up the runtime (issue 775)."""

import io
import json
import logging
import time
from threading import Event

import pytest
from fastapi.testclient import TestClient

from caller_runtime.background_log import WaitingStream, background_log
from caller_runtime.main import create_app


class Output(io.StringIO):
    """The output of the container; while it is blocked, a write waits."""

    def __init__(self):
        super().__init__()
        self.open = Event()

    def write(self, text):
        self.open.wait(10)
        return super().write(text)


@pytest.fixture
def output():
    output = Output()
    yield output
    output.open.set()


@pytest.fixture
def handler(output):
    handler = logging.StreamHandler(output)
    handler.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
    logging.getLogger().addHandler(handler)
    yield handler
    logging.getLogger().removeHandler(handler)


def test_lines_wait_in_their_order_while_the_output_is_blocked(output, handler):
    started = time.monotonic()
    with background_log():
        for number in range(200):
            logging.getLogger("caller-runtime.events").warning("line %d", number)
        assert time.monotonic() - started < 1
        assert output.getvalue() == ""
        output.open.set()
    # The end wrote all of them, each in its own format.
    assert output.getvalue() == "".join(f"WARNING line {number}\n" for number in range(200))
    assert handler.stream is output


def test_the_oldest_lines_stay_and_one_line_says_how_many_are_missing(output):
    stream = WaitingStream(output, room=3)
    stream.write("first\n")
    # The thread holds the first line, so there is room for three more.
    while stream._lines.qsize():
        time.sleep(0.001)
    for number in range(8):
        stream.write(f"{number}\n")
    output.open.set()
    stream.close(time.monotonic() + 5)
    *kept, missing = output.getvalue().splitlines()
    assert kept == ["first", "0", "1", "2"]
    entry = json.loads(missing)
    assert (entry["event"], entry["severity"], entry["count"]) == ("log.dropped", "WARNING", "5")


def test_the_end_gives_up_on_an_output_that_stays_blocked(output):
    stream = WaitingStream(output, room=2)
    for number in range(4):
        stream.write(f"{number}\n")
    started = time.monotonic()
    stream.close(started + 0.2)
    assert time.monotonic() - started < 1
    # Once the output works again, the thread ends with the line that it was writing.
    output.open.set()
    stream._writer.join(5)
    assert not stream._writer.is_alive() and output.getvalue() == "0\n"


def test_the_runtime_starts_and_answers_while_its_output_is_blocked(output, handler):
    logging.getLogger("caller-runtime.events").setLevel(logging.INFO)
    started = time.monotonic()
    with TestClient(create_app()) as client:
        assert client.get("/healthz").status_code == 200
        assert time.monotonic() - started < 9 and output.getvalue() == ""
        output.open.set()
    lines = [line.partition(" ")[2] for line in output.getvalue().splitlines()]
    events = [json.loads(line)["event"] for line in lines]
    assert events[0] == "startup" and events[-1] == "shutdown"
