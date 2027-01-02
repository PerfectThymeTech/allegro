"""Contract of `POST /v1/conversations/text`: one turn per request, streamed as server-sent events.

The tests run the composed runtime (permit verification, admission, the model runner and the
history repository) against controlled doubles; nothing reaches a network or a cloud service.
"""

import asyncio
import json
import time
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from caller_runtime.adapters.foundry_judge import Tokens
from caller_runtime.services import conversation_summary
from caller_runtime.services.conversation import ConversationExecutor
from tests.contract.test_permit_vector import CONTRACT
from tests.doubles import LOOKUP, ContainerDouble, answer_lookup, parse_sse
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.record_doubles import RecordStore
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_conversation import text_execution_case as text_execution_case

PATH = "/v1/conversations/text"
WORKLOAD = {"Authorization": "Bearer synthetic-management-workload"}
REPLY = "Synthetic shared streamed reply"
# The first answer of a conversation without a greeting says once that it is an AI (feature 604).
FIRST_REPLY = f"I'm your digital assistant \u2013 {REPLY}"


def text_runtime(
    reviewed_runtime_options,
    signed_test_permit,
    container,
    text_execution_case,
    runtime_revision_v2,
    records,
):
    import httpx

    from caller_runtime.composition import ConversationRuntime, RuntimeOptions

    public, _, clock, assertion = signed_test_permit
    adapter = text_execution_case[-1]
    history = ContainerDouble(partition_field="ownerKey")

    class Credentials:
        async def get_token(self, scope):
            return SimpleNamespace(token="synthetic-endpoint-token", expires_on=time.time() + 900)

        async def close(self):
            pass

    class Identity:
        async def require_runtime(self, request):
            if request.headers.get("authorization") != WORKLOAD["Authorization"]:
                raise HTTPException(401, "synthetic-private-auth")
            return "management-workload-fixture"

    async def configuration(request):
        if request.headers.get("If-None-Match") == '"current-fixture"':
            return httpx.Response(304, headers={"etag": '"current-fixture"'})
        return httpx.Response(
            200, json=runtime_revision_v2(), headers={"etag": '"current-fixture"'}
        )

    async def containers(name):
        if name == "conversation-records":
            return records.replica("text")
        return {"call-sessions": container, "text-conversations": history}[name]

    async def projection(sproc, *, partition_key, parameters, enable_script_logging):
        assert sproc == "textOrder" and not enable_script_logging
        key, etag = parameters
        doc = history.records[key]
        assert partition_key == doc["ownerKey"]
        return {
            "current": doc["_etag"] == etag,
            "saved": doc.get("savedOrder"),
            "goodbye": doc.get("goodbyeOrder"),
        }

    scripts = SimpleNamespace(execute_stored_procedure=projection)
    options = RuntimeOptions(
        **(
            reviewed_runtime_options
            | {"records_enabled": records is not None}
            | {"summaries_enabled": getattr(records, "summaries", False)}
            | {"manager_issuer": assertion.issuer, "manager_audience": assertion.audience}
        )
    )
    runtime = ConversationRuntime(
        options=options,
        owner_id="runtime-fixture-owner",
        container_factory=containers,
        history_scripts=lambda: scripts,
        credential_factory=AsyncMock(return_value=Credentials()),
        workload_identity=Identity(),
        verification_keys={"manager-fixture-key": public},
        utc_now=clock.utc_now,
        monotonic=clock.monotonic,
        configuration_transport=httpx.MockTransport(configuration),
        text_transport=adapter._transport,
    )
    return runtime, history, scripts


@pytest.fixture
def endpoint(
    request,
    endpoint_records,
    reviewed_runtime_options,
    signed_test_permit,
    admission_case,
    text_execution_case,
    runtime_revision_v2,
):
    from caller_runtime.main import create_app

    public, sign, clock, assertion = signed_test_permit
    service, repository, container, controlled_clock, permit, cache = admission_case
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    records = endpoint_records(request)
    runtime, history, scripts = text_runtime(
        reviewed_runtime_options,
        signed_test_permit,
        container,
        text_execution_case,
        runtime_revision_v2,
        records,
    )

    async def initialize():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )

    asyncio.run(initialize())
    application = create_app(runtime=runtime)

    def body(number, actor="manager-fixture", mode=None, **fields):
        changes = {
            "actorId": actor,
            "requestId": f"request-{number}",
            "nonce": f"{number:064x}",
            "managementSessionDigest": f"{number:064x}",
        }
        if mode is not None:
            changes["mode"] = mode
        return {
            "permit": sign(changes),
            "requestId": f"request-{number}",
            "text": "Synthetic question",
        } | fields

    with TestClient(application, base_url="https://runtime.fixture.example") as client:

        def post(number, *, headers=WORKLOAD, actor="manager-fixture", mode=None, **fields):
            return client.post(PATH, headers=headers, json=body(number, actor, mode, **fields))

        yield SimpleNamespace(
            client=client,
            post=post,
            body=body,
            history=history,
            scripts=scripts,
            records=records,
            requests=requests,
            controls=controls,
            release=release,
            runtime=runtime,
            repository=repository,
            clock=clock,
            permit=permit,
            service=service,
            application=application,
        )


def error_of(response):
    return response.json()["error"]


def authority_slots(endpoint):
    async def read():
        return (
            await endpoint.repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots

    return asyncio.run(read())


def test_turn_streams_conversation_then_deltas_then_completion(endpoint):
    response = endpoint.post(1)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["cache-control"] == "no-store"
    events = parse_sse(response.text)
    kinds = [kind for kind, _ in events]
    assert kinds[0] == "conversation" and kinds[-1] == "text.completed"
    assert set(kinds) <= {"conversation", "agent.changed", "text.delta", "text.completed"}
    assert events[0][1]["conversationId"]
    assert "".join(data["text"] for kind, data in events if kind == "text.delta") == FIRST_REPLY
    assert events[-1][1]["text"] == ""
    from caller_runtime.domain.ai_introduction import AGENT_RULE, answer_request
    from caller_runtime.services.modality_defaults import TEXT_PLATFORM_RULES

    # Welcome never runs a request: it hands over to Routing first (FR-030).
    expected = f"{TEXT_PLATFORM_RULES}\n{AGENT_RULE}\n\nSynthetic routing prompt"
    assert endpoint.requests[0]["instructions"] == expected + "\n\n" + answer_request()


def test_new_conversation_is_stored_for_its_owner_only_with_item_expiry(endpoint):
    identifier = parse_sse(endpoint.post(1).text)[0][1]["conversationId"]
    record = endpoint.history.records[identifier]
    assert record["id"] == identifier and len(record["ownerKey"]) == 64
    assert record["ttl"] == 2_592_000 and record["historyVersion"] == 2
    assert kinds(record) == ["user_text", "agent_answer"]
    assert record["entries"][0]["content"] == "Synthetic question"


def kinds(record):
    return [entry["kind"] for entry in record["entries"]]


def test_follow_up_continues_from_the_stored_history(endpoint):
    identifier = parse_sse(endpoint.post(1, text="Synthetic first question").text)[0][1][
        "conversationId"
    ]
    second = endpoint.post(2, conversationId=identifier, text="Synthetic second question")
    assert second.status_code == 200
    assert parse_sse(second.text)[0][1]["conversationId"] == identifier
    sent = json.dumps(endpoint.requests[1]["input"])
    assert "Synthetic first question" in sent and REPLY in sent
    assert "Synthetic second question" in sent
    record = endpoint.history.records[identifier]
    assert len(endpoint.history.records) == 1 and len(record["entries"]) == 4
    assert record["ttl"] == 2_592_000


def test_a_later_request_resumes_with_the_tool_and_handover_entries(endpoint, monkeypatch):
    answer_lookup(monkeypatch, {"status": "The order was found."})
    # Routing (after Welcome's move) hands off to beta's entry, which calls its tool.
    endpoint.controls["wire_actions"] = [
        ("handover_1", {}),
        (LOOKUP, {"inputs": {}}),
    ]
    identifier = parse_sse(endpoint.post(1, text="Synthetic order question").text)[0][1][
        "conversationId"
    ]
    record = endpoint.history.records[identifier]
    assert kinds(record) == [
        "user_text",
        "handover",
        "tool_call",
        "tool_result",
        "agent_answer",
    ]
    assert record["activeAgentId"] == "b-entry" and record["activeCommunityId"] == "beta"
    second = endpoint.post(2, conversationId=identifier, text="Synthetic follow-up")
    assert second.status_code == 200
    # The resumed agent sees the earlier handover, tool call and result (US1 AC4).
    sent = endpoint.requests[-1]["input"]
    calls = [item["name"] for item in sent if item.get("type") == "function_call"]
    outputs = [item["output"] for item in sent if item.get("type") == "function_call_output"]
    assert calls == ["handover_1", LOOKUP]
    assert outputs == ["applied", '{"status":"The order was found."}']
    expected = endpoint.requests[-1]["instructions"]
    assert expected.endswith("Synthetic prompt for b-entry")


def test_a_conversation_stored_before_version_2_starts_a_new_one_with_the_greeting(endpoint):
    old = parse_sse(endpoint.post(1, text="Synthetic old question").text)[0][1]["conversationId"]
    record = endpoint.history.records[old]
    for key in ("historyVersion", "entries", "pendingDestination"):
        record.pop(key)
    record["turns"] = [{"role": "user", "content": "Synthetic old question"}]
    before = json.dumps(record, sort_keys=True)
    endpoint.controls["greeting"] = "Hello and welcome again."
    response = endpoint.post(2, conversationId=old, text="Synthetic new question")
    assert response.status_code == 200
    events = parse_sse(response.text)
    # The stream's first event carries the new conversation id (FR-025).
    assert events[0][0] == "conversation" and events[0][1]["conversationId"] != old
    identifier = events[0][1]["conversationId"]
    texts = [data["text"] for kind, data in events if kind == "text.delta"]
    assert texts[0] == "Hello and welcome again, I'm your digital assistant."
    assert "".join(texts[1:]) == REPLY
    assert "Synthetic old question" not in json.dumps(endpoint.requests[-1]["input"])
    assert kinds(endpoint.history.records[identifier]) == [
        "agent_answer",
        "user_text",
        "agent_answer",
    ]
    # The old document is left to its expiry.
    assert json.dumps(endpoint.history.records[old], sort_keys=True) == before


def test_a_stored_agent_that_was_removed_restarts_at_welcome_with_all_entries(endpoint):
    identifier = parse_sse(endpoint.post(1, text="Synthetic earlier fact").text)[0][1][
        "conversationId"
    ]
    endpoint.history.records[identifier]["activeAgentId"] = "a-disabled"
    endpoint.history.records[identifier]["activeCommunityId"] = "alpha"
    endpoint.controls["greeting"] = "Unused greeting"
    response = endpoint.post(2, conversationId=identifier, text="Synthetic next question")
    assert response.status_code == 200
    events = parse_sse(response.text)
    # Welcome moves straight to Routing without a new greeting (FR-030), entries kept.
    assert not endpoint.controls.get("greeting_requests")
    assert [data["agentId"] for kind, data in events if kind == "agent.changed"] == ["routing"]
    sent = json.dumps(endpoint.requests[-1]["input"])
    assert "Synthetic earlier fact" in sent and "Synthetic next question" in sent
    assert endpoint.requests[-1]["instructions"].endswith("Synthetic routing prompt")
    assert len(endpoint.history.records[identifier]["entries"]) == 4


def test_unknown_expired_and_foreign_ids_fail_identically(endpoint):
    identifier = parse_sse(endpoint.post(1).text)[0][1]["conversationId"]
    foreign = endpoint.post(2, actor="manager-other", conversationId=identifier)
    unknown = endpoint.post(3, conversationId="a" * 32)
    stored = endpoint.history.records.pop(identifier)
    expired = endpoint.post(4, conversationId=identifier)
    assert stored["id"] == identifier
    for response in (foreign, unknown, expired):
        assert response.status_code == 400
        assert response.json() == {
            "error": {"code": "invalid_request", "reason": "conversation_not_found"}
        }
    assert len(endpoint.requests) == 1


def test_missing_workload_credential_and_invalid_permit_are_unauthorized(endpoint):
    missing = endpoint.post(1, headers={})
    assert missing.status_code == 401 and error_of(missing)["reason"] == "permit_invalid"
    tampered = endpoint.client.post(
        PATH, headers=WORKLOAD, json=endpoint.body(2) | {"permit": "not-a-signed-permit"}
    )
    assert tampered.status_code == 401 and error_of(tampered)["reason"] == "permit_invalid"
    assert "synthetic-private" not in missing.text + tampered.text
    assert not endpoint.requests and not endpoint.history.records


def test_replayed_permit_is_refused(endpoint):
    document = endpoint.body(1)
    assert endpoint.client.post(PATH, headers=WORKLOAD, json=document).status_code == 200
    replay = endpoint.client.post(PATH, headers=WORKLOAD, json=document)
    assert replay.status_code == 401 and error_of(replay)["reason"] == "permit_replayed"
    assert len(endpoint.requests) == 1


def test_voice_permit_is_forbidden_on_the_text_endpoint(endpoint):
    response = endpoint.post(1, mode="speech")
    assert response.status_code == 403
    assert response.json() == {"error": {"code": "forbidden", "reason": "mode_mismatch"}}
    assert not endpoint.requests and not endpoint.history.records


@pytest.mark.parametrize("actor", CONTRACT["CALLER_IDENTITIES"])
def test_an_identity_of_a_simulated_caller_has_no_text_conversation(endpoint, actor):
    response = endpoint.post(1, actor=actor)
    assert response.status_code == 401 and error_of(response)["reason"] == "permit_invalid"
    assert not endpoint.requests and not endpoint.history.records


def test_plain_http_and_query_strings_are_refused(endpoint):
    insecure = TestClient(endpoint.application, base_url="http://runtime.fixture.example")
    refused = insecure.post(PATH, headers=WORKLOAD, json=endpoint.body(1))
    assert refused.status_code == 403 and error_of(refused)["reason"] == "insecure_transport"
    queried = endpoint.client.post(PATH + "?debug=1", headers=WORKLOAD, json=endpoint.body(2))
    assert queried.status_code == 403
    assert not endpoint.requests


def test_one_slot_is_taken_per_request_and_released_after_cleanup(endpoint):
    assert endpoint.post(1).status_code == 200
    assert not authority_slots(endpoint)
    assert endpoint.post(2).status_code == 200
    assert not authority_slots(endpoint)


def test_second_in_flight_turn_for_the_same_manager_is_capacity_unavailable(endpoint):
    async def occupy():
        return await endpoint.service.reserve(endpoint.permit(90))

    asyncio.run(occupy())
    response = endpoint.post(1)
    assert response.status_code == 503
    assert error_of(response)["code"] == "capacity_unavailable"
    assert not endpoint.requests and not endpoint.history.records
    assert len(authority_slots(endpoint)) == 1


def test_two_people_get_a_slot_beside_three_conversations_of_a_run(endpoint, signed_test_permit):
    def of_a_run(number):
        digest = f"{number:064x}"
        return signed_test_permit[1](
            {
                "actorId": f"evaluation-{number}",
                "requestId": f"request-{number}",
                "nonce": digest,
                "managementSessionDigest": digest,
                "origin": "quality_run",
            }
        )

    def wait_for_slots(count):
        deadline = time.monotonic() + 5
        while len(authority_slots(endpoint)) != count and time.monotonic() < deadline:
            time.sleep(0.05)
        assert len(authority_slots(endpoint)) == count

    async def release():
        endpoint.release.set()

    # Every answer waits, so all five conversations are open at the same time.
    endpoint.controls["stream_block"] = True
    with ThreadPoolExecutor(5) as pool:
        try:
            open_turns = [
                pool.submit(endpoint.post, number, permit=of_a_run(number)) for number in (1, 2, 3)
            ]
            wait_for_slots(3)
            open_turns += [
                pool.submit(endpoint.post, number, actor=f"manager-{number}") for number in (4, 5)
            ]
            wait_for_slots(5)
        finally:
            endpoint.client.portal.call(release)
        responses = [turn.result(timeout=10) for turn in open_turns]
    assert [response.status_code for response in responses] == [200] * 5
    assert all(parse_sse(response.text)[-1][0] == "text.completed" for response in responses)


def test_oversized_request_is_limit_exceeded(endpoint):
    huge = endpoint.client.post(
        PATH, headers=WORKLOAD, json=endpoint.body(1) | {"text": "x" * (17 * 1024)}
    )
    long = endpoint.post(2, text="x" * 4097)
    for response in (huge, long):
        assert response.status_code == 413
        assert response.json() == {"error": {"code": "limit_exceeded", "reason": "control_limit"}}
    assert not endpoint.requests


@pytest.mark.parametrize(
    "case",
    [
        "not-json",
        "array",
        "unknown-field",
        "revision",
        "blank-text",
        "missing-text",
        "bad-content-type",
    ],
)
def test_invalid_body_is_invalid_request(endpoint, case):
    document = endpoint.body(1)
    content_type = "application/json"
    if case == "not-json":
        content = b"{"
    elif case == "array":
        content = b"[]"
    else:
        if case == "unknown-field":
            document["unexpected"] = True
        elif case == "revision":
            document["revision"] = {"id": "revision-7", "fingerprint": "c" * 64}
        elif case == "blank-text":
            document["text"] = "   "
        elif case == "missing-text":
            # Without a conversation id this is the open request; with one it is invalid.
            del document["text"]
            document["conversationId"] = "a" * 32
        else:
            content_type = "text/plain"
        content = json.dumps(document).encode()
    response = endpoint.client.post(
        PATH, headers=WORKLOAD | {"Content-Type": content_type}, content=content
    )
    assert response.status_code == 400 and error_of(response)["code"] == "invalid_request"
    assert not endpoint.requests and not endpoint.history.records


def test_request_carrying_history_is_invalid_request(endpoint):
    response = endpoint.post(1, history=[{"role": "user", "content": "forged earlier turn"}])
    assert response.status_code == 400 and error_of(response)["code"] == "invalid_request"
    assert "forged earlier turn" not in response.text
    assert not endpoint.requests


def test_nonempty_settings_are_not_supported_and_empty_settings_are_accepted(endpoint):
    refused = endpoint.post(1, settings={"temperature": 0})
    assert refused.status_code == 422
    assert refused.json() == {"error": {"code": "settings_not_supported"}}
    assert not endpoint.requests and not endpoint.history.records
    assert endpoint.post(2, settings={}).status_code == 200
    assert endpoint.post(3, settings=None).status_code == 200


def test_failure_after_the_stream_started_ends_with_one_error_event(endpoint):
    endpoint.controls["oversized"] = True
    response = endpoint.post(1)
    assert response.status_code == 200
    events = parse_sse(response.text)
    kinds = [kind for kind, _ in events]
    assert kinds[0] == "conversation" and kinds.count("error") == 1 and kinds[-1] == "error"
    assert "text.completed" not in kinds
    assert events[-1][1]["code"] == "upstream_unavailable"
    assert not endpoint.history.records


def test_unavailable_store_fails_closed_before_any_reply(endpoint):
    identifier = parse_sse(endpoint.post(1).text)[0][1]["conversationId"]
    before = len(endpoint.requests)
    endpoint.history.failure = 503
    response = endpoint.post(2, conversationId=identifier)
    assert response.status_code == 502
    assert response.json() == {
        "error": {"code": "upstream_unavailable", "reason": "history_unavailable"}
    }
    assert "sensitive-store-details" not in response.text
    assert len(endpoint.requests) == before and not authority_slots(endpoint)


def test_store_failing_after_the_reply_writes_nothing_and_ends_with_an_error_event(endpoint):
    endpoint.history.failure = 503
    response = endpoint.post(1)
    events = parse_sse(response.text)
    assert events[-1][0] == "error"
    assert events[-1][1] == {"code": "upstream_unavailable", "reason": "history_unavailable"}
    assert not endpoint.history.records and "sensitive-store-details" not in response.text
    assert not authority_slots(endpoint)


def test_conversation_beyond_the_context_limit_is_limit_exceeded(endpoint):
    identifier = parse_sse(endpoint.post(1).text)[0][1]["conversationId"]
    record = endpoint.history.records[identifier]
    record["entries"] = [
        {"kind": "user_text" if index % 2 == 0 else "agent_answer", "content": "x" * 65000}
        for index in range(4)
    ]
    response = endpoint.post(2, conversationId=identifier, text="y" * 4000)
    assert response.status_code == 413
    assert error_of(response) == {"code": "limit_exceeded", "reason": "conversation_context_limit"}
    assert len(endpoint.requests) == 1
    assert len(endpoint.history.records[identifier]["entries"]) == 4


@pytest.fixture
def small_limits(endpoint, monkeypatch):
    """The fixture model takes 64 KiB of input, so the condensing thresholds shrink with it."""
    from caller_runtime.services import condensing

    options = endpoint.runtime.options.model_copy(update={"max_input_tokens": 65536})
    monkeypatch.setattr(endpoint.runtime, "options", options)
    monkeypatch.setattr(condensing, "CONDENSE_ABOVE", 48 * 1024)
    monkeypatch.setattr(condensing, "CONDENSE_BELOW", 32 * 1024)


def grown(endpoint, identifier, turns):
    endpoint.history.records[identifier]["entries"] = [
        {"kind": kind, "content": f"{label} {turn} " + "x" * 4000}
        for turn in range(turns)
        for kind, label in (("user_text", "Request"), ("agent_answer", "Answer"))
    ]


def test_history_condensed_comes_before_the_answer_and_is_stored(endpoint, small_limits):
    # Feature 007, R11 and FR-016: older parts are condensed with a visible event.
    identifier = parse_sse(endpoint.post(1).text)[0][1]["conversationId"]
    grown(endpoint, identifier, 8)
    response = endpoint.post(2, conversationId=identifier, text="And the next question?")
    events = parse_sse(response.text)
    kinds = [kind for kind, _ in events]
    assert kinds.index("history.condensed") < kinds.index("text.delta")
    assert events[kinds.index("history.condensed")][1] == {}
    assert kinds[-1] == "text.completed"
    (condense,) = endpoint.controls["condense_requests"]
    assert "Request 0 " in json.dumps(condense["input"]) and not condense.get("tools")
    record = endpoint.history.records[identifier]
    assert record["entries"][0]["kind"] == "condensed"
    assert record["entries"][0]["content"] == "Synthetic condensed account"
    assert "Request 0 " not in json.dumps(record)
    assert record["entries"][-1]["kind"] == "agent_answer"


def test_when_condensing_fails_the_conversation_ends_with_the_limit(endpoint, small_limits):
    identifier = parse_sse(endpoint.post(1).text)[0][1]["conversationId"]
    grown(endpoint, identifier, 8)
    before = json.dumps(endpoint.history.records[identifier], sort_keys=True)
    endpoint.controls["condense_status"] = 400
    response = endpoint.post(2, conversationId=identifier, text="And the next question?")
    events = parse_sse(response.text)
    assert events[-1] == (
        "error",
        {"code": "limit_exceeded", "reason": "conversation_context_limit"},
    )
    assert "text.delta" not in [kind for kind, _ in events]
    assert json.dumps(endpoint.history.records[identifier], sort_keys=True) == before


def test_a_document_over_its_limit_is_condensed_before_it_is_saved(
    endpoint, small_limits, monkeypatch
):
    from caller_runtime.services import text_conversation

    identifier = parse_sse(endpoint.post(1).text)[0][1]["conversationId"]
    grown(endpoint, identifier, 4)
    # Below the condensing threshold for the model, but above the document limit.
    monkeypatch.setattr(text_conversation, "MAX_DOCUMENT_BYTES", 30 * 1024)
    response = endpoint.post(2, conversationId=identifier, text="And the next question?")
    kinds = [kind for kind, _ in parse_sse(response.text)]
    assert kinds.index("text.completed") < kinds.index("history.condensed")
    record = endpoint.history.records[identifier]
    assert record["entries"][0]["kind"] == "condensed"
    assert len(json.dumps(record).encode("utf-8")) < 32 * 1024


def test_update_conflict_is_capacity_unavailable_and_keeps_the_stored_conversation(endpoint):
    identifier = parse_sse(endpoint.post(1).text)[0][1]["conversationId"]
    stored = json.dumps(endpoint.history.records[identifier])
    endpoint.history.conflict_on_replace = True
    response = endpoint.post(2, conversationId=identifier)
    events = parse_sse(response.text)
    assert events[-1][0] == "error"
    assert (
        events[-1][1]["code"] == "capacity_unavailable" and events[-1][1]["reason"] == "work_busy"
    )
    assert json.dumps(endpoint.history.records[identifier]) == stored


def open_conversation(endpoint, number, **fields):
    document = endpoint.body(number) | fields
    document.pop("text")
    return endpoint.client.post(PATH, headers=WORKLOAD, json=document)


def greeting_events(endpoint):
    return [
        event
        for event in endpoint.application.state.telemetry.events
        if event["event"] == "test.greeting"
    ]


# What the Welcome agent wrote, and what a person gets: once that it is an AI, without marks.
INTRODUCTIONS = {
    "default texts": (
        "Hi, this is Allegro, \u27e6your digital assistant\u27e7. How can I help?",
        "Hi, this is Allegro, your digital assistant. How can I help?",
    ),
    "own English prompt, not said": (
        "Welcome to Contoso. How can I help?",
        "Welcome to Contoso, I'm your digital assistant. How can I help?",
    ),
    "own English prompt, said": (
        "Welcome, I'm the Contoso chatbot. How can I help?",
        "Welcome, I'm the Contoso chatbot. How can I help?",
    ),
    "own German prompt, not said": (
        "Guten Tag und willkommen bei Contoso. Wie kann ich Ihnen helfen?",
        "Guten Tag und willkommen bei Contoso, ich bin Ihr digitaler Assistent. "
        "Wie kann ich Ihnen helfen?",
    ),
    "own German prompt, said": (
        "Guten Tag, hier ist Ihr digitaler Assistent. Wie kann ich helfen?",
        "Guten Tag, hier ist Ihr digitaler Assistent. Wie kann ich helfen?",
    ),
    "own Czech prompt, marked": (
        "Dobr\u00fd den, \u27e6jsem v\u00e1\u0161 digit\u00e1ln\u00ed asistent\u27e7. "
        "Jak mohu pomoci?",
        "Dobr\u00fd den, jsem v\u00e1\u0161 digit\u00e1ln\u00ed asistent. Jak mohu pomoci?",
    ),
    "own Czech prompt, not said": (
        "Dobr\u00fd den. Jak mohu pomoci?",
        "Dobr\u00fd den, I'm your digital assistant. Jak mohu pomoci?",
    ),
}


def test_open_request_streams_the_welcome_greeting_and_stores_it_first(endpoint):
    from caller_runtime.services.greeting import greeting_input

    greeting = (
        "Hello and welcome to the service, I'm your digital assistant. How can I help you today?"
    )
    endpoint.controls["greeting"] = greeting.replace(", I'm your digital assistant", "")
    response = open_conversation(endpoint, 1)
    assert response.status_code == 200
    events = parse_sse(response.text)
    # The greeting, then Welcome hands over to Routing without a conversation row (FR-030).
    assert [kind for kind, _ in events] == [
        "conversation",
        "text.delta",
        "text.completed",
        "agent.changed",
    ]
    assert events[3][1]["agentId"] == "routing"
    identifier = events[0][1]["conversationId"]
    assert events[1][1]["text"] == greeting and events[1][1]["messageId"]
    assert events[2][1] == {"messageId": events[1][1]["messageId"], "text": ""}
    asked = endpoint.controls["greeting_requests"]
    assert len(asked) == 1 and asked[0]["input"] == greeting_input("text")
    assert not endpoint.requests
    record = endpoint.history.records[identifier]
    # The greeting is the first entry, an answer of the Welcome agent (FR-002).
    assert [(e["kind"], e["content"], e["agentId"]) for e in record["entries"]] == [
        ("agent_answer", greeting, "welcome")
    ]
    assert record["activeAgentId"] == "routing"
    events = greeting_events(endpoint)
    assert [(e["outcome"], e["reason_code"], e["kind"]) for e in events] == [
        ("success", "ready", "text")
    ]
    assert float(events[0]["value"]) <= 5 and greeting not in json.dumps(events)
    assert not authority_slots(endpoint)
    follow_up = endpoint.post(2, conversationId=identifier, text="Synthetic question")
    assert follow_up.status_code == 200
    sent = endpoint.requests[0]["input"]
    assert sent[0]["role"] == "assistant" and greeting in json.dumps(sent[0])
    assert kinds(endpoint.history.records[identifier]) == [
        "agent_answer",
        "user_text",
        "agent_answer",
    ]


@pytest.mark.parametrize("written,said", INTRODUCTIONS.values(), ids=INTRODUCTIONS)
def test_text_greeting_says_once_that_it_is_an_ai(endpoint, written, said):
    endpoint.controls["greeting"] = written
    events = parse_sse(open_conversation(endpoint, 1).text)
    assert "".join(data["text"] for kind, data in events if kind == "text.delta") == said
    assert len(endpoint.controls["greeting_requests"]) == 1 and not endpoint.requests
    record = endpoint.history.records[events[0][1]["conversationId"]]
    assert [entry["content"] for entry in record["entries"]] == [said]


OWN_WORDS = "your virtual concierge assistant"
own_words = pytest.mark.parametrize(
    "runtime_revision_v2,words",
    [
        ({"aiIntroduction": OWN_WORDS}, OWN_WORDS),
        # A version that management would refuse still says it, in the default words.
        ({"aiIntroduction": "your friendly helper"}, "your digital assistant"),
    ],
    indirect=["runtime_revision_v2"],
    ids=["own", "unclear"],
)


@own_words
def test_own_words_are_said_in_the_greeting(endpoint, words):
    endpoint.controls["greeting"] = "Welcome to Contoso. How can I help?"
    events = parse_sse(open_conversation(endpoint, 1).text)
    said = "".join(data["text"] for kind, data in events if kind == "text.delta")
    assert said == f"Welcome to Contoso, I'm {words}. How can I help?"
    asked = endpoint.controls["greeting_requests"][0]["input"]
    assert (OWN_WORDS in str(asked)) is (words == OWN_WORDS) and "friendly" not in str(asked)


@own_words
def test_own_words_are_said_in_the_fixed_greeting(endpoint, monkeypatch, words):
    from caller_runtime.services import conversation

    monkeypatch.setattr(conversation, "TEXT_GREETING_SECONDS", 0.2)
    endpoint.controls["greeting"], endpoint.controls["greeting_block"] = "Too late", True
    said = f"Hello and welcome, I'm {words}! How can I help you today?"
    assert shown(open_conversation(endpoint, 1)) == said

    async def release():
        endpoint.release.set()

    endpoint.client.portal.call(release)


@own_words
def test_own_words_are_said_in_the_first_answer(endpoint, words):
    # The language of this answer isn't clear, so own words stand without "I'm".
    start = "Your virtual concierge assistant" if words == OWN_WORDS else f"I'm {words}"
    assert shown(endpoint.post(1)) == f"{start} \u2013 {REPLY}"
    instructions = endpoint.requests[-1]["instructions"]
    assert (OWN_WORDS in instructions) is (words == OWN_WORDS) and "friendly" not in instructions


@pytest.mark.parametrize(
    "runtime_revision_v2",
    [{"expectedLanguage": "German", "languageVoices": {"German": "nuri"}}],
    indirect=True,
)
def test_the_expected_language_of_calls_changes_nothing_in_text(endpoint):
    from caller_runtime.services.greeting import greeting_input

    # Too short to show its language, so the words are the ones of text conversations.
    endpoint.controls["greeting"] = "Synthetic greeting."
    said = "Synthetic greeting, I'm your digital assistant."
    assert shown(open_conversation(endpoint, 1)) == said
    asked = endpoint.controls["greeting_requests"][0]
    assert asked["input"] == greeting_input("text")
    assert "Start in English." in asked["instructions"]


def test_slow_greeting_falls_back_to_the_fixed_greeting(endpoint, monkeypatch):
    from caller_runtime.services import conversation

    monkeypatch.setattr(conversation, "TEXT_GREETING_SECONDS", 0.2)
    endpoint.controls["greeting"], endpoint.controls["greeting_block"] = "Too late", True
    response = open_conversation(endpoint, 1)
    events = parse_sse(response.text)
    assert [kind for kind, _ in events] == [
        "conversation",
        "text.delta",
        "text.completed",
        "agent.changed",
    ]
    assert (
        events[1][1]["text"]
        == "Hello and welcome, I'm your digital assistant! How can I help you today?"
    )
    identifier = events[0][1]["conversationId"]
    assert [
        (entry["kind"], entry["content"])
        for entry in endpoint.history.records[identifier]["entries"]
    ] == [
        ("agent_answer", "Hello and welcome, I'm your digital assistant! How can I help you today?")
    ]
    assert [(e["outcome"], e["reason_code"]) for e in greeting_events(endpoint)] == [
        ("success", "fallback")
    ]

    async def release():
        endpoint.release.set()

    # The cancelled request still finishes in the background before the slot is released.
    endpoint.client.portal.call(release)
    deadline = time.monotonic() + 5
    while authority_slots(endpoint) and time.monotonic() < deadline:
        time.sleep(0.05)
    assert not authority_slots(endpoint)


def test_text_without_a_conversation_starts_without_a_greeting(endpoint):
    endpoint.controls["greeting"] = "Unused greeting"
    events = parse_sse(endpoint.post(1).text)
    assert "".join(data["text"] for kind, data in events if kind == "text.delta") == FIRST_REPLY
    assert not endpoint.controls.get("greeting_requests") and not greeting_events(endpoint)


def shown(response):
    return "".join(data["text"] for kind, data in parse_sse(response.text) if kind == "text.delta")


@pytest.mark.parametrize("second", ["Dobr\u00fd den, faktura je zaplacena.", REPLY])
def test_only_the_first_answer_says_that_it_is_an_ai(endpoint, second):
    from caller_runtime.domain.ai_introduction import answer_request

    endpoint.controls["reply"] = "I'm \u27e6your digital assistant\u27e7, and the invoice is paid."
    first = endpoint.post(1)
    said = "I'm your digital assistant, and the invoice is paid."
    assert shown(first) == said
    identifier = parse_sse(first.text)[0][1]["conversationId"]
    assert endpoint.history.records[identifier]["entries"][-1]["content"] == said
    # Another agent answers next, in another language.
    endpoint.controls["wire_actions"] = [("handover_1", {})]
    endpoint.controls["reply"] = second
    assert shown(endpoint.post(2, conversationId=identifier, text="And now?")) == second
    asked = [answer_request() in request["instructions"] for request in endpoint.requests]
    assert asked == [True, False, False]


@pytest.mark.parametrize("call", ["handover", "tool"])
def test_text_before_a_call_says_it_and_the_answer_after_it_does_not(endpoint, call, monkeypatch):
    answer_lookup(monkeypatch, {"status": "The order was found."})
    # Only b-entry has a tool, so Routing hands over to it first, without a word.
    calls = [("handover_1", {}), (LOOKUP, {"inputs": {}})][: 1 if call == "handover" else 2]
    asked = len(calls) + 1

    def route(body):
        endpoint.controls["text_with_call"] = len(calls) == 1
        return calls.pop(0) if calls else None

    endpoint.controls["route"] = route
    first = endpoint.post(1)
    text = shown(first)
    assert text.count("digital assistant") == 1
    assert text.startswith("I'm your digital assistant") and text.endswith(REPLY)
    assert len(endpoint.requests) == asked
    # What the person read before the call is stored before it, by the agent that wrote it.
    before = text.removesuffix(REPLY)
    identifier = parse_sse(first.text)[0][1]["conversationId"]
    entries = endpoint.history.records[identifier]["entries"]
    answers = [(e["content"], e["agentId"]) for e in entries if e["kind"] == "agent_answer"]
    writer = "routing" if call == "handover" else "b-entry"
    assert answers == [(before, writer), (REPLY, "b-entry")]
    after = {"handover": ["handover"], "tool": ["tool_call", "tool_result"]}[call]
    earlier = ["handover"] * (call == "tool")
    stored = kinds({"entries": entries})
    assert stored == ["user_text", *earlier, "agent_answer", *after, "agent_answer"]
    # The model gets its words once, in the same request and in the next one.
    endpoint.post(2, conversationId=identifier, text="And now?")
    written = before.partition(" \u2013 ")[2]
    for request in endpoint.requests[asked - 1 :]:
        assert json.dumps(request["input"]).count(written) == 1
    assert {"role": "assistant", "content": before} in endpoint.requests[-1]["input"]


def test_a_conversation_id_without_text_is_invalid(endpoint):
    identifier = parse_sse(endpoint.post(1).text)[0][1]["conversationId"]
    response = open_conversation(endpoint, 2, conversationId=identifier)
    assert response.status_code == 400
    assert error_of(response)["code"] == "invalid_request"
    assert len(endpoint.history.records[identifier]["entries"]) == 2


SUMMARY = {"reason": "Invoice charged twice", "result": "Refund promised", "mood": "good"}


def recorded(summaries):
    store = RecordStore()
    store.summaries = summaries
    return store


@pytest.mark.parametrize("endpoint", [recorded(False), recorded(True)], indirect=True)
def test_only_the_setting_asks_for_a_summary_after_the_end(endpoint, monkeypatch):
    monkeypatch.setattr(conversation_summary, "POLL_SECONDS", 0.01)
    records, summaries = endpoint.runtime.records, endpoint.runtime.summaries
    asks = endpoint.records.summaries
    assert (summaries is not None) == asks
    identifier = parse_sse(endpoint.post(1).text)[0][1]["conversationId"]
    asked = []

    async def answer(instructions, document, answer_format):
        asked.append(document)
        return json.dumps(SUMMARY | {"next_step": None, "open_question": None}), Tokens(120, 30)

    monkeypatch.setattr(endpoint.runtime._judges._summary_model, "counted_answer", answer)
    if asks:
        [(*_, task)] = summaries._tasks.values()
    endpoint.client.portal.call(records.flush)
    endpoint.clock.advance(120)
    endpoint.client.portal.call(records.sweep)
    endpoint.client.portal.call(records.flush)
    if asks:
        endpoint.client.portal.call(asyncio.wait, [task])
    record = endpoint.records._container.records[identifier]
    assert record["endReason"] == "idle" and len(asked) == asks
    assert record.get("summary") == (SUMMARY if asks else None)
    assert all("Synthetic question" in document for document in asked)


@pytest.mark.parametrize("endpoint", [recorded(True)], indirect=True)
def test_a_text_conversation_keeps_no_copy_of_its_words_for_the_summary(endpoint, monkeypatch):
    """Its summary reads the stored one, also when a turn forgets its words before its end."""
    answer, purge, kept = ConversationExecutor.process_next, ConversationExecutor._purge, []

    async def loses_its_slot(self, **options):
        await answer(self, **options)
        assert self.history.entries and self.policy.observer.summarize
        self.fence()
        raise RuntimeError("synthetic")

    def purged(self):
        purge(self)
        kept.append(self._last_words)

    monkeypatch.setattr(ConversationExecutor, "process_next", loses_its_slot)
    monkeypatch.setattr(ConversationExecutor, "_purge", purged)
    assert parse_sse(endpoint.post(1).text)[-1][0] == "error"
    assert kept and not any(kept)
