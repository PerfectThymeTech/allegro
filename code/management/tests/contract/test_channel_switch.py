"""The console carries a switch from voice to text, and only for the person who talked."""

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from starlette.datastructures import Headers

from tests.contract.test_browser_tests import (
    browser_headers,
    browser_identity,
    earlier,
    ticket_api,
)
from tests.unit.test_backend_connection import reply, run_text_session
from tests.unit.test_security import security, signing_key
from tests.unit.test_test_console import build_active_relay_case, run_relay

__all__ = ["browser_identity", "earlier", "security", "signing_key", "ticket_api"]
STORED = "conversation-from-the-call"


def call(answers, *, authorization=None, then=(), case=None, v2=True):
    """Run one call in which the page sends `switch` and the runtime gives these answers."""
    client, browser, runtime, permit, _, sent, shown, *_, envelope = (
        case or build_active_relay_case(v2=v2)
    )
    browser.headers = Headers({"authorization": authorization} if authorization else {})
    pages = [{"type": "switch"}, *then]
    asked, refused, stopped = asyncio.Event(), asyncio.Event(), asyncio.Event()
    first, number = runtime.recv, [0]
    forward, show = runtime.send, browser.send_text

    async def display(raw):
        await show(raw)
        if shown[-1]["type"] == "switch.failed":
            refused.set()

    async def send(raw):
        await forward(raw)
        if len(sent) > 1:
            asked.set()
        if json.loads(raw)["type"] == "stop":
            stopped.set()

    async def recv():
        number[0] += 1
        if number[0] <= 2:
            return await first()
        await asked.wait()
        answer = answers.pop(0)
        if answer["type"] == "ended" and then:
            await stopped.wait()
        if answer["type"] == "pong":
            answer = answer | {"nonce": json.loads(sent[-1])["nonce"]}
        return json.dumps(
            answer
            | {"sessionId": envelope["sessionId"], "sequence": number[0] + 20, "generation": 1}
        )

    async def receive():
        if not pages:
            await asyncio.Event().wait()
        value = pages.pop(0)
        sequence = 1 + len(then) - len(pages)
        if sequence > 1:
            await refused.wait()
        return {
            "type": "websocket.receive",
            "text": json.dumps(value | {"sessionId": envelope["sessionId"], "sequence": sequence}),
        }

    runtime.send, runtime.recv = send, recv
    browser.receive, browser.send_text = receive, display
    run_relay(client, browser, permit, close=case is None)
    return [json.loads(raw) for raw in sent[1:]], shown, browser.close.await_args.kwargs


def ended(**fields):
    return {
        "type": "ended",
        "code": "stopped",
        "cleanupStatus": "complete",
        "correlationId": "correlation-fixture",
    } | fields


def test_the_switch_reaches_the_runtime_and_the_id_reaches_the_page():
    sent, shown, closed = call([ended(conversationId=STORED)])
    assert [(value["type"], value["sequence"]) for value in sent] == [("switch", 1)]
    assert shown[-1]["type"] == "ended" and shown[-1]["conversationId"] == STORED
    assert closed == {"code": 1000, "reason": "stopped"}


@pytest.mark.parametrize("kept", [True, False])
def test_a_failed_switch_reaches_the_page_and_the_call_goes_on(kept):
    failed = {"type": "switch.failed", "mayBeKept": kept}
    _sent, shown, closed = call([failed, ended()])
    assert [value["type"] for value in shown[-2:]] == ["switch.failed", "ended"]
    assert shown[-2]["mayBeKept"] is kept and "conversationId" not in shown[-1]
    assert closed == {"code": 1000, "reason": "stopped"}


@pytest.mark.parametrize(
    "answer",
    [
        {"type": "switch.failed"},
        {"type": "switch.failed", "mayBeKept": "yes"},
        {"type": "switch.failed", "mayBeKept": 1},
        {"type": "switch.failed", "mayBeKept": True, "text": "synthetic"},
        ended(conversationId="not an id"),
        ended(conversationId=None),
        {"type": "error", "code": "unavailable", "cleanupStatus": "complete"}
        | {"correlationId": "correlation-fixture", "conversationId": STORED},
    ],
)
def test_an_answer_outside_the_contract_never_reaches_the_page(answer):
    _sent, shown, closed = call([answer])
    assert not {"switch.failed", "ended", "error"} & {value["type"] for value in shown}
    assert closed["code"] != 1000


@pytest.mark.parametrize(
    "asked", [{"authorization": "******"}, {"v2": False}], ids=["application", "no console v2"]
)
def test_who_may_not_switch_is_refused_and_the_call_goes_on(asked):
    """The runtime can't tell an application or the former console apart, and never sees this."""
    sent, shown, closed = call([{"type": "pong"}, ended()], then=[{"type": "stop"}], **asked)
    assert [(value["type"], value["sequence"]) for value in sent] == [("ping", 1), ("stop", 2)]
    failed = next(value for value in shown if value["type"] == "switch.failed")
    assert failed["mayBeKept"] is False and "nonce" not in failed
    assert shown[-1]["type"] == "ended" and closed == {"code": 1000, "reason": "stopped"}


def ticket(api, **fields):
    client, identity, session, *_ = api
    return client.post(
        "/v1/console/tickets",
        json={"mode": "text", "requestId": "switched"} | fields,
        headers=browser_headers(identity, session),
    )


def test_only_a_text_test_of_a_named_version_can_go_on(ticket_api, earlier):
    version = {"kind": "published", "revisionId": earlier.first["id"]}
    valid = {"revision": version, "conversationId": STORED}
    for refused in (
        {"conversationId": STORED},
        valid | {"mode": "speech"},
        valid | {"conversationId": None},
        valid | {"conversationId": "not an id"},
    ):
        assert ticket(ticket_api, **refused).status_code == 422, refused
    first = ticket(ticket_api, **valid)
    assert first.status_code == 200 and ticket(ticket_api, **valid).json() == first.json()
    for other in (valid | {"conversationId": "another"}, {"revision": version}):
        conflict = ticket(ticket_api, **other)
        assert (conflict.status_code, conflict.json()["code"]) == (409, "test_request_conflict")


@pytest.mark.parametrize("conversation", [None, STORED])
def test_the_text_test_gets_the_id_of_its_own_ticket(ticket_api, earlier, conversation):
    from starlette.websockets import WebSocketDisconnect

    client, identity, session, *_ = ticket_api
    relayed = []

    async def run(socket, **fields):
        relayed.append(fields)
        await socket.close(code=1000)

    client.app.state.test_relay.delegate = SimpleNamespace(run=run)
    version = {"kind": "published", "revisionId": earlier.first["id"]}
    fields = {"conversationId": conversation} if conversation else {}
    permit = ticket(ticket_api, revision=version, **fields).json()["permit"]
    headers = browser_headers(identity, session)
    headers.pop("X-CSRF-Token")
    with client.websocket_connect(
        "wss://management.example.invalid/v1/console/sessions",
        subprotocols=["caller.console.v1"],
        headers=headers,
    ) as socket:
        socket.send_json({"type": "authenticate", "permit": permit, "requestId": "switched"})
        with pytest.raises(WebSocketDisconnect):
            socket.receive_json()
    today = {"permit", "signed_permit", "validate_current", "deadline"}
    assert set(relayed[0]) == (today | {"conversation_id"} if conversation else today)
    assert relayed[0].get("conversation_id") == conversation


@pytest.mark.parametrize("conversation", [STORED, "typed-conversation"])
def test_text_goes_on_only_with_a_call_that_the_console_switched(conversation):
    """A typed conversation keeps no version, so a handmade request can't name one (FR-010)."""
    case = build_active_relay_case()
    client, permit = case[0], case[3].model_copy(update={"mode": "text"})
    call([ended(conversationId=STORED)], case=case)
    client._text = SimpleNamespace(run=AsyncMock())
    page = SimpleNamespace(headers=Headers(), close=AsyncMock())
    run_relay(client, page, permit, conversation_id=conversation)
    assert client._text.run.await_count == (1 if conversation == STORED else 0)
    assert [item.kwargs["code"] for item in page.close.await_args_list] == (
        [] if conversation == STORED else [1008]
    )


@pytest.mark.parametrize("conversation", [None, STORED])
def test_text_goes_on_without_a_request_for_a_greeting(conversation):
    async def handler(_request):
        return reply(conversation or "conversation-1")

    browser, requests, _tokens = run_text_session(
        handler, ["What did I say?"], named="revision-1", conversation_id=conversation, v2=True
    )
    body = json.loads(requests[0].content)
    assert body["conversationId"] == (conversation or "conversation-1")
    assert len(browser.opened) == (0 if conversation else 1)
    texts = [value["text"] for value in browser.displayed if value["type"] == "text.delta"]
    assert texts == ([] if conversation else ["Synthetic greeting"]) + ["Synthetic reply"]
    assert browser.closed == (1000, "stopped")
