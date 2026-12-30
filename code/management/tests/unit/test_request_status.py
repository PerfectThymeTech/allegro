"""The console passes on when a voice request starts and ends, and refuses anything else."""

import pytest

from tests.unit.test_backend_connection import run_text_session, sse
from tests.unit.test_turn_timing import PLANTED, run_voice


def status(state, **more):
    return {"type": "request.status", "state": state} | more


def test_the_start_and_the_end_of_a_request_reach_the_browser_unchanged():
    shown, _events, browser = run_voice(status("started"), status("ended"))

    received = [message for message in shown if message["type"] == "request.status"]
    assert [message["state"] for message in received] == ["started", "ended"]
    assert all(
        message.keys() == {"type", "state", "sessionId", "sequence", "generation"}
        for message in received
    )
    assert browser.close.await_args.kwargs == {"code": 1000, "reason": "stopped"}


@pytest.mark.parametrize(
    ("value", "asked"),
    [
        (status("paused"), True),
        (status(None), True),
        (status(["started"]), True),
        ({"type": "request.status"}, True),
        (status("started", text=PLANTED), True),
        (status("started"), False),
    ],
    ids=["other state", "no state", "list", "missing", "words", "nobody asked"],
)
def test_any_other_request_status_ends_the_test(value, asked):
    shown, events, browser = run_voice(value, asked=asked)

    assert "request.status" not in [message["type"] for message in shown]
    assert browser.close.await_args.kwargs["code"] == 1008
    assert PLANTED not in str(events)


def test_a_text_test_refuses_the_status_of_a_request():
    async def handler(_request):
        return sse(
            ("conversation", {"conversationId": "conversation-1"}),
            ("request.status", {"state": "started"}),
        )

    browser, _requests, _tokens = run_text_session(handler, ["Question"], v2=True)

    assert "request.status" not in [message["type"] for message in browser.displayed]
