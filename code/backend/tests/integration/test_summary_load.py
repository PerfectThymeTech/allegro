"""Conversations start, answer, end and are recorded as if there were no summaries."""

import asyncio
import json
from contextlib import ExitStack

import pytest

from caller_runtime.domain.judging import JudgeRefused
from caller_runtime.services import conversation_summary
from caller_runtime.services.judging import MAX_CONVERSATIONS
from tests.contract.test_text_endpoint import admission_case as admission_case
from tests.contract.test_text_endpoint import authority_store as authority_store
from tests.contract.test_text_endpoint import endpoint as text_endpoint  # noqa: F401  (fixture)
from tests.contract.test_text_endpoint import recorded
from tests.contract.test_text_endpoint import reviewed_runtime_options as reviewed_runtime_options
from tests.contract.test_text_endpoint import signed_test_permit as signed_test_permit
from tests.contract.test_text_endpoint import text_execution_case as text_execution_case
from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.contract.test_voice_endpoint import live_case as live_case
from tests.contract.test_voice_endpoint import (
    next_event,
    stop,
    wait_for,
    wait_for_failed_greeting,
)
from tests.doubles import parse_sse

WORDS = json.dumps(
    {
        "type": "session.input_transcript.delta",
        "delta": "Synthetic words",
        "start_ms": 0,
        "end_ms": 20,
        "event_id": "event_words",
    }
)


async def hangs(*question):
    await asyncio.Event().wait()


async def fails(*question):
    raise RuntimeError("synthetic_failure")


async def refused(*question):
    raise JudgeRefused("capacity_unavailable")


def cases(fixture):
    return pytest.mark.parametrize(
        f"{fixture},request_of_a_summary",
        [(recorded(False), None)]
        + [(recorded(True), request) for request in (hangs, fails, refused)],
        ids=["off", "hangs", "fails", "refused"],
        indirect=[fixture],
    )


def asked_for(endpoint, monkeypatch, request):
    """The requests for a summary, which all end as the case says."""
    monkeypatch.setattr(conversation_summary, "POLL_SECONDS", 0.01)
    asked = []

    async def answer(*question):
        asked.append(question)
        return await request(*question)

    monkeypatch.setattr(endpoint.runtime._judges._summary_model, "counted_answer", answer)
    return asked


def check(endpoint, asked, request, identifiers, **expected):
    """Every record is the one without summaries, and a judge still has a place."""
    wait_for(lambda: bool(asked) is (request is not None))
    records = endpoint.records._container.records
    wait_for(lambda: all(records[key]["status"] == "ended" for key in identifiers))
    assert len(set(identifiers)) == len(identifiers)
    fields = ("endReason", "channels", "outcome", "summary", "failedTurns")
    kept = [{name: records[key].get(name) for name in fields} for key in identifiers]
    assert kept == [
        expected | {"outcome": "caller_left", "summary": None, "failedTurns": []}
    ] * len(identifiers)
    assert endpoint.client.portal.call(endpoint.runtime._judges._has_place)


@cases("endpoint")
def test_calls_are_the_same_whatever_happens_to_a_summary(
    endpoint, request_of_a_summary, monkeypatch
):
    asked, ended = asked_for(endpoint, monkeypatch, request_of_a_summary), []
    # After two calls, as many as fit run at once, while the first summaries are on their way.
    for calls_at_once in (1, 1, MAX_CONVERSATIONS):
        with ExitStack() as calls:
            running = []
            for _ in range(calls_at_once):
                socket = calls.enter_context(endpoint.connect())
                socket.send_json(endpoint.message(len(endpoint.provider_sockets) + 1))
                running.append((socket, next_event(socket, "ready")))
                wait_for_failed_greeting(endpoint, len(endpoint.provider_sockets))
                endpoint.client.portal.call(endpoint.provider_sockets[-1].events.put, WORDS)
                next_event(socket, "transcript.delta")
            for socket, ready in running:
                stop(socket, ready)
                ended.append(ready["sessionId"])
    check(endpoint, asked, request_of_a_summary, ended, endReason="stopped", channels=["voice"])


@cases("text_endpoint")
def test_text_conversations_are_the_same_whatever_happens_to_a_summary(
    text_endpoint,  # noqa: F811
    request_of_a_summary,
    monkeypatch,
):
    endpoint, ended = text_endpoint, []
    asked = asked_for(endpoint, monkeypatch, request_of_a_summary)
    for number in range(1, 2 + MAX_CONVERSATIONS):
        response = endpoint.post(number)
        events = parse_sse(response.text)
        assert response.status_code == 200 and events[-1][0] == "text.completed"
        ended.append(events[0][1]["conversationId"])
        endpoint.client.portal.call(endpoint.runtime.records.flush)
        endpoint.clock.advance(120)
        endpoint.client.portal.call(endpoint.runtime.records.sweep)
        endpoint.client.portal.call(endpoint.runtime.records.flush)
    check(endpoint, asked, request_of_a_summary, ended, endReason="idle", channels=["text"])
