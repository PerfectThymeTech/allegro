"""The console passes on when a tool of a text test starts and ends, and checks each event."""

import pytest

from tests.unit.test_backend_connection import run_text_session, sse

STARTED = {"toolId": "lookup", "state": "started"}


def run(*events, v2=True):
    async def handler(_request):
        return sse(
            ("conversation", {"conversationId": "conversation-1"}),
            *events,
            ("text.delta", {"messageId": "message-1", "text": "Synthetic reply"}),
            ("text.completed", {"messageId": "message-1", "text": ""}),
        )

    browser, _requests, _tokens = run_text_session(handler, ["Question"], v2=v2)
    return browser


def test_both_values_reach_the_browser_unchanged():
    ended = STARTED | {"state": "ended"}
    browser = run(("tool.status", STARTED), ("tool.status", ended))

    shown = [message for message in browser.displayed if message["type"] == "tool.status"]
    head = {"type", "sessionId", "sequence", "generation"}
    assert [message.keys() for message in shown] == [head | STARTED.keys()] * 2
    assert [{key: message[key] for key in STARTED} for message in shown] == [STARTED, ended]
    assert browser.closed == (1000, "stopped")


@pytest.mark.parametrize(
    "value",
    [
        STARTED | {"state": "failed"},
        STARTED | {"state": ["started"]},
        STARTED | {"toolId": "look up"},
        STARTED | {"toolId": None},
        STARTED | {"arguments": "4711"},
        {"toolId": "lookup"},
        "started",
    ],
)
def test_anything_else_ends_the_test(value):
    browser = run(("tool.status", value))

    assert "tool.status" not in [message["type"] for message in browser.displayed]
    assert browser.closed[0] == 1008


def test_an_event_nobody_asked_for_ends_the_test():
    browser = run(("tool.status", STARTED), v2=False)

    assert "tool.status" not in [message["type"] for message in browser.displayed]
    assert browser.closed[0] == 1008


@pytest.mark.parametrize("v2", [False, True])
def test_progress_of_an_older_runtime_is_still_accepted(v2):
    progress = {"messageId": "message-1", "state": "still_working", "text": "Synthetic status"}
    browser = run(("progress", progress), v2=v2)

    shown = [message for message in browser.displayed if message["type"] == "progress"]
    assert [message["text"] for message in shown] == ["Synthetic status"]
    assert browser.closed == (1000, "stopped")
