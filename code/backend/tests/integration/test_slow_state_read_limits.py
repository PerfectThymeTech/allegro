"""What a running call survives, what still ends it, and what the log says (issue 709).

`test_slow_state_read.py` holds the proof that one bad check itself doesn't end the call.
"""

import asyncio
import time
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest

from caller_runtime.adapters.admission_repository import AUTHORITY_ID
from caller_runtime.adapters.workload_identity import IdentityUnavailable
from tests.contract import test_caller_voice_endpoint as caller_voice
from tests.contract import test_text_endpoint as text_contract
from tests.contract.test_voice_endpoint import authority_slots, provider_event, refusal, wait_for
from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.doubles import parse_sse
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.integration.test_slot_release_failures import slot_events
from tests.integration.test_slow_state_read import SOUND, disturbed, piece, voice_call
from tests.integration.test_slow_state_read import patient_clients as patient_clients
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_conversation import text_execution_case as text_execution_case

text_endpoint = text_contract.endpoint


def in_runtime(endpoint, operation):
    async def run():
        return operation()

    return endpoint.client.portal.call(run)


def refuse(endpoint, kind):
    """Let another replica release or fence the slot of the only call."""
    (slot,) = authority_slots(endpoint)
    admission, clock = endpoint.runtime.admission, endpoint.clock

    def change():
        document = admission.repository._container.records[AUTHORITY_ID]
        now = clock.utc_now()
        document["utcHighWater"] = now.isoformat()
        fenced = admission._ending(slot, now).model_dump(mode="json", by_alias=True)
        document["slots"] = [] if kind == "released" else [fenced]
        # A write of the call that is under way right now conflicts, as in the real store.
        document["_etag"] = '"another-replica"'

    in_runtime(endpoint, change)


def successes(endpoint, monkeypatch):
    """When each successful check of the store began."""
    repository = endpoint.runtime.admission.repository
    read, began = repository.read, []

    async def timed(*, deadline):
        started = time.monotonic()
        check = deadline - asyncio.get_running_loop().time() <= 1.05
        current = await read(deadline=deadline)
        if check:
            began.append(started)
        return current

    monkeypatch.setattr(repository, "read", timed)
    return began


@pytest.mark.parametrize("fault", ["slow", "failed"])
@pytest.mark.parametrize("kind", ["voice", "caller"])
def test_a_call_without_a_successful_check_ends_after_five_seconds(
    endpoint, monkeypatch, kind, fault
):
    store = disturbed(endpoint, monkeypatch)
    began = successes(endpoint, monkeypatch)
    socket, _ = voice_call(endpoint, kind)
    try:
        wait_for(lambda: began)
        store.always = fault
        errors, _ = refusal(socket)
        assert 4.9 <= time.monotonic() - began[-1] <= 6.5
    finally:
        socket.__exit__(None, None, None)
    assert [(error["code"], error["reason"]) for error in errors] == [
        ("upstream_unavailable", "authority_unavailable")
    ]
    wait_for(lambda: not authority_slots(endpoint), timeout=10)
    wait_for(lambda: slot_events(endpoint))
    assert [event["failure"] for event in slot_events(endpoint)] == ["state_store"]


@pytest.mark.parametrize(
    ("refused", "reason"),
    [
        ("released", "session_stale"),
        ("fenced", "session_terminal"),
        ("identity", "permit_invalid"),
    ],
)
@pytest.mark.parametrize("kind", ["voice", "caller"])
def test_a_confirmed_refusal_after_a_slow_check_ends_a_call_at_once(
    endpoint, monkeypatch, kind, refused, reason
):
    store = disturbed(endpoint, monkeypatch)
    socket, _ = voice_call(endpoint, kind)
    try:
        store.bad = ["slow"]
        wait_for(lambda: store.began is not None)
        if refused == "identity":

            async def another(*arguments, **options):
                return "another-workload"

            monkeypatch.setattr(endpoint.runtime._workload_identity, "require_runtime", another)
        else:
            refuse(endpoint, refused)
        errors, _ = refusal(socket)
        # The slow check used 0.9 seconds, and the next one begins 0.25 seconds later.
        assert time.monotonic() - store.began < 2
    finally:
        socket.__exit__(None, None, None)
    assert [error["reason"] for error in errors] == [reason]


def test_the_end_of_the_time_ends_a_call_while_the_store_gives_no_answer(endpoint, monkeypatch):
    store = disturbed(endpoint, monkeypatch)
    socket, _ = voice_call(endpoint, "voice")
    try:
        store.always = "slow"
        wait_for(lambda: store.began is not None)
        # The next bad check begins with a state that is still confirmed.
        (slot,) = authority_slots(endpoint)
        admission = endpoint.runtime.admission

        def over():
            # Without the minutes in between: the state stays as old as it is.
            current, _, writes = admission._confirmed
            clock = endpoint.clock
            clock.advance((slot.idle_expires_at - clock.utc_now()).total_seconds() + 0.1)
            admission._confirmed = (current, admission._monotonic(), writes)

        in_runtime(endpoint, over)
        moved = time.monotonic()
        errors, code = refusal(socket)
        # No longer than the check that waits for the store right now.
        assert time.monotonic() - moved < 1.5
    finally:
        socket.__exit__(None, None, None)
    assert (code, [error["reason"] for error in errors]) == (4401, ["session_expired"])


def test_the_sound_goes_on_while_the_store_gives_no_answer(endpoint, monkeypatch):
    store = disturbed(endpoint, monkeypatch)
    began = successes(endpoint, monkeypatch)
    socket, ready = voice_call(endpoint, "voice")
    try:
        wait_for(lambda: began)
        store.always = "slow"
        waits, first = [], time.monotonic()
        while time.monotonic() - first < 3:
            sent = time.monotonic()
            provider_event(endpoint, SOUND)
            piece(socket)
            waits.append(time.monotonic() - sent)
            number = len(waits)
            caller_voice.send(
                socket, ready, number, "audio.played", audioSequence=number, generation=1
            )
            time.sleep(max(0, 0.1 - waits[-1]))
        store.always, known = None, len(began)
        assert max(waits) < 0.6
        # Only the pieces that asked the store themselves waited for it.
        assert sum(wait > 0.2 for wait in waits) <= 5
        wait_for(lambda: len(began) > known + 1)
        provider_event(endpoint, SOUND)
        piece(socket)
    finally:
        socket.__exit__(None, None, None)


@pytest.mark.parametrize("fault", ["slow", "failed"])
def test_one_bad_check_leaves_the_whole_text(text_endpoint, monkeypatch, fault):
    reply = "Synthetic alpha then bravo then charlie at last."
    store, controls = disturbed(text_endpoint, monkeypatch), text_endpoint.controls

    def written(word):
        """The model writes its answer up to this word and is silent there."""
        pause = SimpleNamespace(
            after=word, reached=asyncio.Event(), go=asyncio.Event(), fails=False
        )
        controls["pause"] = pause
        return pause

    alpha = written("alpha")
    controls["reply"] = reply
    with ThreadPoolExecutor(1) as pool:
        turn = pool.submit(text_endpoint.post, 1)
        bravo = None
        try:
            wait_for(alpha.reached.is_set, timeout=10)
            # The last confirmed state is now too old to be used without a read.
            time.sleep(0.6)
            store.bad = [fault]
            bravo = written("bravo")
            in_runtime(text_endpoint, alpha.go.set)
            wait_for(lambda: bravo.reached.is_set() and not store.bad)
        finally:
            controls.pop("pause", None)
            for pause in (alpha, bravo):
                if pause is not None:
                    in_runtime(text_endpoint, pause.go.set)
        events = parse_sse(turn.result(timeout=10).text)
    assert events[-1][0] == "text.completed"
    assert "".join(data["text"] for _, data in events if "text" in data).endswith(reply)
    assert not authority_slots(text_endpoint)


@pytest.mark.parametrize("fault", ["silent", "no keys"])
def test_one_missing_answer_of_the_sign_in_service_leaves_the_call(endpoint, monkeypatch, fault):
    disturbed(endpoint, monkeypatch)
    socket, _ = voice_call(endpoint, "voice")
    try:
        identity = endpoint.runtime._workload_identity
        require, asked, confirmed = identity.require_runtime, [], []

        async def once(*arguments, **options):
            asked.append(True)
            if len(asked) == 1:
                if fault == "silent":
                    await asyncio.sleep(1.5)
                raise IdentityUnavailable("unverified_workload")
            principal = await require(*arguments, **options)
            confirmed.append(True)
            return principal

        monkeypatch.setattr(identity, "require_runtime", once)
        wait_for(lambda: len(confirmed) >= 2)
        provider_event(endpoint, SOUND)
        piece(socket)
    finally:
        socket.__exit__(None, None, None)
