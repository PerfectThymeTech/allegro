"""What still ends a running call at once, and what the log says about its checks (issue 709).

`test_slow_state_read.py` holds the proof that a bad check itself doesn't end the call.
"""

import time

import pytest

from tests.contract.test_voice_endpoint import authority_slots, refusal, release_model, wait_for
from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.integration.test_answer_delivery import (
    REQUEST,
    given_text,
    long_reply,
)
from tests.integration.test_answer_delivery import quick_delivery as quick_delivery
from tests.integration.test_answer_delivery import results as results
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.integration.test_slow_state_read import (
    disturbed,
    outdated,
    text_call,
    voice_call,
)
from tests.integration.test_slow_state_read import patient_clients as patient_clients
from tests.integration.test_slow_state_read import text_endpoint as text_endpoint
from tests.integration.test_voice_session_end import caller_says, speak, start
from tests.integration.test_voice_wait_feedback import asked, commentary, hang_up
from tests.unit.test_admission import AUTHORITY
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_conversation import text_execution_case as text_execution_case


def in_runtime(endpoint, operation):
    async def run():
        return operation()

    return endpoint.client.portal.call(run)


def refuse(endpoint, kind):
    """Let another replica release or fence the slot of the only call."""
    (slot,) = authority_slots(endpoint)
    admission, clock = endpoint.runtime.admission, endpoint.clock

    def change():
        # Each write of the call puts a new document in its place, so fetch it only now.
        document = admission.repository._container.records[AUTHORITY]
        now = clock.utc_now()
        document["utcHighWater"] = now.isoformat()
        fenced = admission._ending(slot, now).model_dump(mode="json", by_alias=True)
        document["slots"] = [] if kind == "released" else [fenced]
        # A write of the call that is under way right now conflicts, as in the real store.
        document["_etag"] = '"another-replica"'

    in_runtime(endpoint, change)


@pytest.mark.parametrize("refusal_kind", ["released", "identity"])
@pytest.mark.parametrize("kind", ["voice", "caller"])
def test_a_confirmed_refusal_after_a_slow_check_ends_a_call_at_once(
    endpoint, monkeypatch, kind, refusal_kind
):
    store = disturbed(endpoint, monkeypatch)
    socket, _ = voice_call(endpoint, kind)
    try:
        store.bad = ["slow"]
        wait_for(lambda: store.began is not None)
        if refusal_kind == "released":
            refuse(endpoint, "released")
        else:
            identity = endpoint.runtime._workload_identity

            async def another(*arguments, **options):
                return "another-workload"

            monkeypatch.setattr(identity, "require_runtime", another)
        errors, _ = refusal(socket)
        # The slow check used 0.9 seconds, and the next one begins 0.25 seconds later.
        assert time.monotonic() - store.began < 2
    finally:
        socket.__exit__(None, None, None)
    reason = "session_stale" if refusal_kind == "released" else "permit_invalid"
    assert [error["reason"] for error in errors] == [reason]


@pytest.mark.parametrize("kind", ["released", "fenced"])
def test_a_confirmed_refusal_ends_a_text_call_while_the_model_is_silent(
    text_endpoint, monkeypatch, kind
):
    store = disturbed(text_endpoint, monkeypatch)
    with text_call(text_endpoint) as writing:
        store.always = "failed"
        outdated()
        writing.until("bravo")
        wait_for(lambda: store.reads >= 2)
        refuse(text_endpoint, kind)
        store.always, answered = None, time.monotonic()
        events = writing.events()
        assert time.monotonic() - answered < 1
    assert events[-1][0] == "error"
    assert events[-1][1]["reason"] == (
        "session_stale" if kind == "released" else "session_terminal"
    )


@pytest.mark.parametrize("fault", [None, "failed"])
def test_a_failure_of_the_model_has_the_same_error_during_a_disturbance(
    text_endpoint, monkeypatch, fault
):
    store = disturbed(text_endpoint, monkeypatch)
    with text_call(text_endpoint) as writing:
        store.always = fault
        outdated()
        writing.until("bravo", fails=True)
        writing.reached()
        if fault:
            wait_for(lambda: store.reads >= 2)
        writing.go()
        name, data = writing.events()[-1]
    assert (name, data["code"], data["reason"]) == (
        "error",
        "upstream_unavailable",
        "runtime_unavailable",
    )


def test_the_end_of_the_time_ends_a_call_while_the_store_is_silent(endpoint, monkeypatch):
    store = disturbed(endpoint, monkeypatch)
    socket, _ = voice_call(endpoint, "voice")
    try:
        store.always = "slow"
        wait_for(lambda: store.began is not None)
        (slot,) = authority_slots(endpoint)

        def over():
            clock = endpoint.clock
            clock.advance((slot.idle_expires_at - clock.utc_now()).total_seconds() + 0.1)

        in_runtime(endpoint, over)
        moved = time.monotonic()
        errors, code = refusal(socket)
        # No longer than the check that waits for the store right now.
        assert time.monotonic() - moved < 1.5
    finally:
        socket.__exit__(None, None, None)
    assert (code, [error["reason"] for error in errors]) == (4401, ["session_expired"])


def test_an_interruption_during_a_disturbance_drops_the_later_parts(endpoint, monkeypatch, results):
    store = disturbed(endpoint, monkeypatch)
    reply = long_reply(20)
    endpoint.controls.update(stream_block=True, reply=reply)
    with endpoint.connect() as socket:
        browser, provider = start(endpoint, socket)
        asked(endpoint, browser, provider, REQUEST)
        wait_for(lambda: any(body.get("stream") for body in endpoint.requests))
        store.always = "failed"
        wait_for(lambda: store.began is not None)
        release_model(endpoint)
        wait_for(lambda: commentary(provider, REQUEST))
        speak(endpoint, "This sentence")
        caller_says(endpoint, " about my invoice", end_ms=1000)
        wait_for(lambda: len(results()) == 2, timeout=15)
        # Without the caller's words, the next part would follow after 2 s.
        time.sleep(2.2)
        assert time.monotonic() - store.began < 4.5
        store.always = None
        sent = given_text(provider)
        assert reply.startswith(sent) and len(sent) < len(reply)
        assert results()[1] == f"[Not delivered] {reply[len(sent) :]}"
        assert hang_up(browser)["code"] == "stopped"
