"""Live composition: settings become the reviewed runtime, failures give fixed reason codes."""

import asyncio
import json
import time
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import APIRouter
from fastapi.testclient import TestClient

from caller_runtime.composition import (
    LIVE_DELEGATION_SUFFIX,
    ConversationRuntime,
    RuntimeOptions,
    live_instructions,
)
from caller_runtime.domain.ai_introduction import voice_rule
from caller_runtime.domain.configuration import RevisionSnapshot
from caller_runtime.domain.voice_commands import for_model
from caller_runtime.live import build_live_runtime, runtime_options
from caller_runtime.main import create_app
from caller_runtime.observability import Telemetry
from caller_runtime.services.admission import AdmissionError
from caller_runtime.services.delegation_update import static_delegation_block
from caller_runtime.services.modality_defaults import VOICE_INSTRUCTIONS
from caller_runtime.settings import Settings, StartupError
from tests.contract.test_caller_voice_endpoint import asked as asked
from tests.contract.test_caller_voice_endpoint import connect as connect_caller
from tests.contract.test_caller_voice_endpoint import opened
from tests.contract.test_modality_defaults import EARLIER_VOICE_TEXTS
from tests.contract.test_voice_endpoint import (
    ask_for_work,
    general_commentary,
    next_event,
    opened_voice,
    wait_for,
)
from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.integration.test_voice_session_end import caller_says, forwarded
from tests.integration.test_voice_session_end import start as start_call
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_agent_composition import layered
from tests.unit.test_configuration_cache import rehashed, schema_two_one
from tests.unit.test_conversation import text_execution_case as text_execution_case

PUBLIC_PEM = (
    rsa.generate_private_key(public_exponent=65537, key_size=2048)
    .public_key()
    .public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    .decode()
)
MANAGEMENT = "management.example.azurecontainerapps.io"


def environment() -> dict[str, str]:
    return {
        "CALLER_MODE": "live",
        "AZURE_CLIENT_ID": "00000000-0000-4000-8000-000000000020",
        "CALLER_REVIEW_REFERENCE": "review-2026-001",
        "CALLER_COSMOS_ENDPOINT": "https://cosmos-int.documents.azure.com:443/",
        "CALLER_COSMOS_DATABASE": "caller",
        "CALLER_TEXT_HISTORY_TTL_SECONDS": "86400",
        "CALLER_MANAGEMENT_ENDPOINT": f"https://{MANAGEMENT}",
        "CALLER_MANAGEMENT_AUDIENCE": "00000000-0000-4000-8000-000000000005",
        "CALLER_TEXT_ENDPOINT": "https://model.openai.azure.com",
        "CALLER_TEXT_DEPLOYMENT": "gpt-6.1-text",
        "CALLER_LIVE_ENDPOINT": "https://model.services.ai.azure.com",
        "CALLER_LIVE_REGION": "swedencentral",
        "CALLER_LIVE_VOICE": "alloy",
        "CALLER_APPROVED_HOSTS": f"{MANAGEMENT},model.openai.azure.com,model.services.ai.azure.com",
        "CALLER_MAX_INPUT_TOKENS": "4000",
        "CALLER_MAX_OUTPUT_TOKENS": "1000",
        "CALLER_AVAILABLE_LIVE_SESSIONS": "20",
        "CALLER_MANAGER_ISSUER": f"https://{MANAGEMENT}",
        "CALLER_MANAGER_AUDIENCE": "https://runtime.example.azurecontainerapps.io",
        "CALLER_PERMIT_VERIFICATION_KEYS": json.dumps({"key-1": PUBLIC_PEM}),
        "CALLER_MAX_CLOCK_SKEW_SECONDS": "1",
        "CALLER_TENANT_ID": "00000000-0000-4000-8000-000000000002",
        "CALLER_WORKLOAD_AUDIENCE": "00000000-0000-4000-8000-000000000008",
        "CALLER_WORKLOAD_ROLE": "Management.Caller",
        "CALLER_WORKLOAD_PRINCIPAL_ID": "00000000-0000-4000-8000-000000000031",
    }


def load(monkeypatch: pytest.MonkeyPatch, values: dict[str, str]) -> Settings:
    for name in environment():
        monkeypatch.delenv(name, raising=False)
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    return Settings()


class Credential:
    def __init__(self, **keywords: Any) -> None:
        self.fail = False

    async def get_token(self, *scopes: str, **keywords: Any) -> Any:
        if self.fail:
            raise RuntimeError("synthetic-private-detail")
        return SimpleNamespace(token="synthetic-token", expires_on=time.time() + 900)

    async def close(self) -> None:
        return None


class FailingContainer:
    async def read_item(self, *arguments: Any, **keywords: Any) -> Any:
        raise RuntimeError("synthetic-private-store-detail")

    create_item = replace_item = read_item


class Cosmos:
    def __init__(self, endpoint: str, **keywords: Any) -> None:
        pass

    def get_database_client(self, database: str) -> Cosmos:
        return self

    def get_container_client(self, name: str) -> FailingContainer:
        return FailingContainer()

    async def close(self) -> None:
        return None


def test_a_complete_settings_set_builds_the_reviewed_runtime(monkeypatch) -> None:
    settings = load(monkeypatch, environment())
    composition = build_live_runtime(settings, credential_factory=Credential, cosmos_factory=Cosmos)
    runtime = composition.runtime
    assert isinstance(runtime, ConversationRuntime)
    assert runtime.recording.recorder is None
    assert not runtime.options.records_enabled and runtime._history_scripts is None
    assert composition.dependencies._records is None
    options = runtime.options
    assert isinstance(options, RuntimeOptions)
    assert options.review_reference == "review-2026-001"
    assert options.region_reviewed is options.lifecycle_reviewed is True
    assert options.retention_reviewed is options.identity_reviewed is True
    assert options.private_store_reviewed is True
    assert options.approved_hosts == {
        MANAGEMENT,
        "model.openai.azure.com",
        "model.services.ai.azure.com",
    }
    assert options.text_deployment == "gpt-6.1-text" and options.available_live_sessions == 20
    assert options.max_clock_skew_seconds == 1 and options.text_history_ttl_seconds == 86400
    assert runtime.owner_id == settings.instance_id
    assert set(runtime._permits._keys) == {"key-1"}
    assert callable(runtime._workload_identity.require_runtime)
    assert asyncio.run(composition.dependencies.ready()) is True


@pytest.mark.parametrize(
    "metadata",
    [
        {},
        {"CALLER_RECORDS_ENABLED": "invalid"},
        {"CALLER_RECORDS_ENABLED": "false", "CALLER_RECORD_TEST_TTL_SECONDS": "invalid"},
        {"CALLER_RECORDS_ENABLED": "true", "CALLER_RECORD_PRODUCTION_TTL_SECONDS": "0"},
    ],
)
def test_enabled_int_composition_supplies_a_test_only_recorder(monkeypatch, metadata) -> None:
    monkeypatch.setenv("CALLER_TEST_RECORDING_ENABLED", "true")
    monkeypatch.setenv("CALLER_RECORDING_ENVIRONMENT", "int")
    monkeypatch.setenv("CALLER_RECORDING_ACCOUNT", "synthetic123")
    settings = load(monkeypatch, environment() | metadata)
    composition = build_live_runtime(settings, credential_factory=Credential, cosmos_factory=Cosmos)
    assert not composition.runtime.options.records_enabled
    assert composition.runtime._history_scripts is None
    assert composition.dependencies._records is None
    policy = composition.runtime.recording
    assert policy.origin == "test" and policy.refusal() is None


def test_an_empty_review_reference_stops_the_start_with_review_missing(monkeypatch) -> None:
    settings = load(monkeypatch, {**environment(), "CALLER_REVIEW_REFERENCE": " "})
    with pytest.raises(StartupError) as raised:
        build_live_runtime(settings, credential_factory=Credential, cosmos_factory=Cosmos)
    assert raised.value.code == "review_missing"


def test_the_speech_model_reaches_the_status(monkeypatch) -> None:
    values = environment() | {"CALLER_AUDIO_DEPLOYMENT": "gpt-audio-1.5"}
    composition = build_live_runtime(
        load(monkeypatch, values), credential_factory=Credential, cosmos_factory=Cosmos
    )
    seen: list[Any] = []

    def status_router(**arguments: Any) -> APIRouter:
        seen.append(arguments["bindings"].audio_deployment)
        return APIRouter()

    monkeypatch.setattr("caller_runtime.composition.create_status_router", status_router)
    composition.runtime.router()
    assert seen == ["gpt-audio-1.5"]


def test_calls_simulated_callers_and_the_status_use_one_deployment(
    monkeypatch, endpoint, asked
) -> None:
    settings = {"CALLER_LIVE_DEPLOYMENT": "voice-next", "CALLER_LIVE_MODEL": "gpt-live-1.1"}
    chosen = runtime_options(load(monkeypatch, environment() | settings).live())
    names = {"live_deployment": chosen.live_deployment, "live_model": chosen.live_model}
    monkeypatch.setattr(
        endpoint.runtime, "options", endpoint.runtime.options.model_copy(update=names)
    )
    with endpoint.connect() as call:
        call.send_json(endpoint.message(1))
        assert call.receive_json()["type"] == "ready"
        with connect_caller(endpoint) as caller:
            opened(endpoint, caller, number=2)
            sessions = [socket.start["session"] for socket in endpoint.provider_sockets]
    assert [session["model"] for session in sessions] == ["voice-next", "voice-next"]
    assert not any("<|SpawnThinking|>" in session["instructions"] for session in sessions)
    seen: list[Any] = []

    def status_router(**arguments: Any) -> APIRouter:
        seen.append(arguments["bindings"].live_deployment)
        return APIRouter()

    monkeypatch.setattr("caller_runtime.composition.create_status_router", status_router)
    endpoint.runtime.router()
    assert seen == ["voice-next"]


def test_a_call_works_with_the_voice_model_and_the_input_limit_of_the_settings(
    monkeypatch, endpoint
) -> None:
    values = {"live_model": "gpt-live-1.1", "max_input_tokens": 65536}
    monkeypatch.setattr(
        endpoint.runtime, "options", endpoint.runtime.options.model_copy(update=values)
    )
    with endpoint.connect() as call:
        call.send_json(endpoint.message(1))
        assert call.receive_json()["type"] == "ready"
        (controller,) = endpoint.runtime._sessions.values()
        assert {name: getattr(controller, name) for name in values} == values


def test_the_review_flags_are_never_set_without_a_reference(monkeypatch) -> None:
    live = load(monkeypatch, environment()).live()
    with pytest.raises(StartupError) as raised:
        runtime_options(type(live)(**{**live.__dict__, "review_reference": " "}))
    assert raised.value.code == "review_missing"


@pytest.mark.parametrize("name", [name for name in environment() if name != "CALLER_MODE"])
def test_each_missing_group_stops_the_start_with_the_matching_reason(monkeypatch, name) -> None:
    values = environment()
    del values[name]
    settings = load(monkeypatch, values)
    expected = "review_missing" if name == "CALLER_REVIEW_REFERENCE" else "settings_missing"
    with pytest.raises(StartupError) as raised:
        build_live_runtime(settings, credential_factory=Credential, cosmos_factory=Cosmos)
    assert raised.value.code == expected


def test_a_data_store_that_cannot_be_read_keeps_the_runtime_from_starting(monkeypatch) -> None:
    composition = build_live_runtime(
        load(monkeypatch, environment()), credential_factory=Credential, cosmos_factory=Cosmos
    )

    async def start() -> None:
        async with composition.runtime.running(Telemetry("caller-runtime", "live")):
            pytest.fail("the runtime must not start without its store")

    with pytest.raises(AdmissionError, match="test_runtime_unavailable") as raised:
        asyncio.run(start())
    assert "synthetic-private-store-detail" not in str(raised.value)


def test_readiness_reports_not_ready_when_the_identity_is_unavailable(monkeypatch) -> None:
    settings = load(monkeypatch, environment())
    composition = build_live_runtime(settings, credential_factory=Credential, cosmos_factory=Cosmos)
    composition.dependencies._credential.fail = True
    with TestClient(create_app(settings, dependencies=composition.dependencies)) as client:
        response = client.get("/readyz")
    assert response.status_code == 503
    assert response.json()["reason_codes"] == ["dependency_unavailable"]
    assert "synthetic-private-detail" not in response.text


@pytest.mark.parametrize(
    ("stored", "adapted"),
    [
        (None, True),
        (VOICE_INSTRUCTIONS, True),
        *[(text, True) for text in EARLIER_VOICE_TEXTS],
        ("Synthetic own text. Generate <|SpawnThinking|> for facts.", False),
        (VOICE_INSTRUCTIONS + " ", False),
        *[(text.replace("You are", "you are", 1), False) for text in EARLIER_VOICE_TEXTS],
    ],
)
@pytest.mark.parametrize("own", [None, "your virtual concierge assistant"])
def test_only_a_shipped_voice_text_gets_the_words_for_the_model(
    runtime_revision_v2, stored, adapted, own
) -> None:
    document = runtime_revision_v2()
    if stored is not None:
        words = {} if own is None else {"aiIntroduction": own}
        document = layered(document, voiceInstructions=stored, **words)
    snapshot = RevisionSnapshot.validate(document, etag='"shipped"')
    text = stored or VOICE_INSTRUCTIONS
    # The line about being an AI follows the text and is no part of what is recognized.
    after = LIVE_DELEGATION_SUFFIX + "\n" + voice_rule(None if stored is None else own)
    # The model of today gets exactly the stored text.
    today = text + after + "\n\n" + static_delegation_block(snapshot)
    assert live_instructions(snapshot) == today
    assert live_instructions(snapshot, live_model="gpt-live-1") == today
    for model in ("gpt-live-1.1", "gpt-live-1.2"):
        sent = live_instructions(snapshot, live_model=model)
        block = static_delegation_block(snapshot, live_model=model)
        assert "<|SpawnThinking|>" not in block and sent.endswith("\n\n" + block)
        if adapted:
            assert "<|SpawnThinking|>" not in sent
            assert sent == for_model(text, model) + after + "\n\n" + block
            assert "Delegate to the backend" in sent
        else:
            assert sent.startswith(text + after)


GERMAN = {"voice": "quartz", "expectedLanguage": "German", "languageVoices": {"German": "nuri"}}


def publish(endpoint, document, version="2.6.0", **settings) -> None:
    document = schema_two_one(document, **settings)
    document["schemaVersion"] = version
    rehashed(document)
    endpoint.runtime._configuration._transport = httpx.MockTransport(
        lambda _request: httpx.Response(200, json=document, headers={"etag": '"published"'})
    )
    endpoint.clock.advance(31)


@pytest.mark.parametrize(
    ("settings", "permit", "voice"),
    [
        ({}, {}, "marin"),
        (GERMAN, {}, "nuri"),
        ({"voice": "quartz", "languageVoices": {"German": "nuri"}}, {}, "quartz"),
        (GERMAN, {"voice": "ripple"}, "ripple"),
        (GERMAN, {"language": "English"}, "quartz"),
        (GERMAN | {"expectedLanguage": "English"}, {"language": "German"}, "nuri"),
        (GERMAN, {"language": "German", "voice": "ripple"}, "ripple"),
        (GERMAN | {"languageVoices": {"German": "gone"}}, {}, "quartz"),
        ({"expectedLanguage": "Klingon", "languageVoices": {"Klingon": "gone"}}, {}, "marin"),
        ({"voice": "gone"}, {}, "marin"),
        (GERMAN | {"voice": "gone"}, {}, "nuri"),
        (GERMAN | {"voice": "gone"}, {"language": "English"}, "marin"),
        (GERMAN | {"voice": "gone"}, {"voice": "ripple"}, "ripple"),
    ],
)
def test_a_call_requests_the_voice_of_its_language(
    endpoint, runtime_revision_v2, settings, permit, voice
) -> None:
    publish(endpoint, runtime_revision_v2(2), **settings)
    with endpoint.connect() as call:
        call.send_json(endpoint.message(1, permit=permit))
        assert call.receive_json()["type"] == "ready"
        assert opened_voice(endpoint.provider_sockets[-1]) == voice


def test_the_voice_stays_when_the_caller_speaks_another_language(
    endpoint, runtime_revision_v2
) -> None:
    publish(
        endpoint,
        runtime_revision_v2(2),
        **GERMAN | {"languageVoices": {"English": "willow", "German": "nuri"}},
    )
    with endpoint.connect() as socket:
        call, provider = start_call(endpoint, socket)
        call.capture()
        wait_for(lambda: forwarded(provider))
        caller_says(endpoint, "Can we go on in English, please?", end_ms=20)
        next_event(socket, "transcript.delta")
        call.command({"type": "stop"})
        call.until_ended()
    assert len(endpoint.provider_sockets) == 1 and opened_voice(provider) == "nuri"
    assert not any("willow" in json.dumps(event) for event in provider.sent)


def agent_steps(endpoint) -> list[str]:
    # The readiness check isn't streamed.
    return [body["instructions"] for body in endpoint.requests if body.get("stream")]


def test_a_call_keeps_the_brand_of_its_version_and_language(endpoint, runtime_revision_v2) -> None:
    names = [
        {"word": "Nuvia", "sayAs": "NOO-fia", "language": "German"},
        {"word": "Nuvia", "sayAs": "NOO-via", "language": "English"},
    ]
    brand = {"speakingStyle": "Warm and calm.", "pronunciations": names}
    publish(endpoint, runtime_revision_v2(2), version="2.8.0", **GERMAN | brand)
    endpoint.controls["wire_actions"] = [("handover_1", {})]
    with endpoint.connect() as socket:
        ask_for_work(endpoint, socket)
        provider = endpoint.provider_sockets[0]
        # Publishing moves the clock past the budget of running work, so the handover comes first.
        wait_for(lambda: len(agent_steps(endpoint)) >= 2)
        # A version without both settings, published during the call, changes nothing in it.
        publish(endpoint, runtime_revision_v2(3), **GERMAN)
        with connect_caller(endpoint) as caller:
            opened(endpoint, caller, number=2)
            simulated = endpoint.provider_sockets[-1].start["session"]["instructions"]
        socket.send_json({"type": "stop"})
    instructions = provider.start["session"]["instructions"]
    assert "Speak like this: Warm and calm." in instructions
    assert "NOO-fia" in instructions and "NOO-via" not in instructions
    # The handover sent no other instructions, and the simulated caller isn't the brand's voice.
    assert not any("NOO-fia" in step for step in agent_steps(endpoint))
    assert not any(event["type"].startswith("session.instructions") for event in provider.sent)
    assert "Speak like this" not in simulated and "NOO-fia" not in simulated


@pytest.mark.parametrize(
    ("language", "words"),
    [("English", "I'm your digital assistant"), ("German", "ich bin Ihr digitaler Assistent")],
)
def test_a_call_greets_in_its_language(endpoint, runtime_revision_v2, language, words) -> None:
    from caller_runtime.services.greeting import greeting_input

    publish(endpoint, runtime_revision_v2(2), **GERMAN | {"expectedLanguage": language})
    endpoint.controls["greeting"] = "Synthetic greeting."
    with endpoint.connect() as socket:
        call, provider = start_call(endpoint, socket)
        prompt = greeting_input("speech", language=language)

        def asked():
            requests = endpoint.controls.get("greeting_requests", [])
            return [request for request in requests if request.get("input") == prompt]

        wait_for(asked)
        wait_for(lambda: general_commentary(provider))
        # The history keeps the greeting without the words around it.
        session = endpoint.runtime._sessions[call.ready["sessionId"]]
        wait_for(lambda: session.history.entries)
        assert [entry.content for entry in session.history.entries] == [
            f"Synthetic greeting, {words}."
        ]
    # The model left out that it is an AI: the call says it once, in its language.
    assert [event["content"] for event in general_commentary(provider)] == [
        "Read the following exactly, without an introduction or explanation: "
        f"<say> Synthetic greeting, {words}.</say> "
        "Then stop and listen: the caller has the next turn."
    ]
    start = f"Start in {language}."
    assert start in provider.start["session"]["instructions"]
    assert start in asked()[0]["instructions"]
