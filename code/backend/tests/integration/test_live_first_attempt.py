"""A voice start that ends right after its first attempt was stored frees its slot (issue 702)."""

import asyncio
import contextlib
from concurrent.futures import CancelledError

import pytest
from starlette.websockets import WebSocketDisconnect

from tests.contract.test_voice_endpoint import authority_slots, refusal, wait_for
from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.integration.test_live_second_attempt_limits import held_slots
from tests.integration.test_slot_release_failures import released, starts_again
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_conversation import text_execution_case as text_execution_case


@pytest.mark.parametrize("end, failure", [("call-ends", "other"), ("start-cancelled", "browser")])
def test_a_first_attempt_that_is_stored_but_never_sent_frees_the_slot(
    endpoint, monkeypatch, end, failure
):
    container = endpoint.repository._container
    replace = container.replace_item
    ended = []

    async def write(*arguments, **options):
        written = await replace(*arguments, **options)
        slots = held_slots(container)
        if not ended and slots and slots[0]["resources"]["live"]["attempted"]:
            # The first attempt is stored, and `begin_attempt` hasn't returned it yet.
            ended.append(end)
            if end == "call-ends":
                endpoint.runtime.admission.fence_local(slots[0]["sessionId"])
            else:
                (start,) = endpoint.runtime._starting
                start.cancel()
                # The cancellation arrives before the write is confirmed.
                await asyncio.sleep(0)
        return written

    monkeypatch.setattr(container, "replace_item", write)
    with (
        contextlib.suppress(WebSocketDisconnect, asyncio.CancelledError, CancelledError),
        endpoint.connect() as socket,
    ):
        socket.send_json(endpoint.message(1, actor="manager-unsent"))
        while True:
            socket.receive_json()
    assert ended == [end]
    # Nothing was sent, so no end is missing that the log would report.
    released(endpoint, failure=failure, unconfirmed=False)
    assert not endpoint.provider_sockets
    starts_again(endpoint, 2, "manager-unsent")


@pytest.mark.parametrize("stored", [True, False], ids=["stored", "not-stored"])
def test_an_unknown_first_write_frees_the_slot_once_the_store_is_back(
    endpoint, monkeypatch, stored
):
    container = endpoint.repository._container
    replace, read = container.replace_item, container.read_item
    outage = []

    async def unknown(*arguments, **options):
        slots = options["body"]["slots"]
        if not outage and slots and slots[0]["resources"]["live"]["attempted"]:
            outage.append("begins")
            if stored:
                await replace(*arguments, **options)
        if outage == ["begins"]:
            raise RuntimeError("synthetic store outage")
        return await replace(*arguments, **options)

    async def unreadable(**options):
        if outage == ["begins"]:
            raise RuntimeError("synthetic store outage")
        return await read(**options)

    monkeypatch.setattr(container, "replace_item", unknown)
    monkeypatch.setattr(container, "read_item", unreadable)
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1, actor="manager-unknown"))
        errors, _code = refusal(socket)
    assert [error["code"] for error in errors] == ["upstream_unavailable"]
    assert not endpoint.provider_sockets
    outage.append("ends")
    # The sweep would need the clock to move on.
    wait_for(lambda: not authority_slots(endpoint), timeout=5)
    starts_again(endpoint, 2, "manager-unknown")
