"""Live settings: every runtime setting of the application-settings contract, fixed reason codes."""

import json
from itertools import product

import pytest

from caller_runtime.settings import LiveSettings, Settings, StartupError

SENTINEL = "synthetic-value-that-must-never-appear"
KEY_PEM = (
    "-----BEGIN PUBLIC KEY-----\n"
    "MFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAEsynthetic\n"  # pragma: allowlist secret
    "-----END PUBLIC KEY-----\n"
)


def complete() -> dict[str, str]:
    return {
        "CALLER_MODE": "live",
        "AZURE_CLIENT_ID": "00000000-0000-4000-8000-000000000020",
        "CALLER_REVIEW_REFERENCE": "review-2026-001",
        "CALLER_COSMOS_ENDPOINT": "https://cosmos-int.documents.azure.com:443/",
        "CALLER_COSMOS_DATABASE": "caller",
        "CALLER_TEXT_HISTORY_TTL_SECONDS": "86400",
        "CALLER_MANAGEMENT_ENDPOINT": "https://management.example.azurecontainerapps.io",
        "CALLER_MANAGEMENT_AUDIENCE": "00000000-0000-4000-8000-000000000005",
        "CALLER_TEXT_ENDPOINT": "https://model.openai.azure.com",
        "CALLER_TEXT_DEPLOYMENT": "gpt-text",
        "CALLER_LIVE_ENDPOINT": "https://model.services.ai.azure.com",
        "CALLER_LIVE_REGION": "swedencentral",
        "CALLER_LIVE_VOICE": "alloy",
        "CALLER_APPROVED_HOSTS": (
            "management.example.azurecontainerapps.io,model.openai.azure.com,"
            "model.services.ai.azure.com"
        ),
        "CALLER_MAX_INPUT_TOKENS": "4000",
        "CALLER_MAX_OUTPUT_TOKENS": "1000",
        "CALLER_AVAILABLE_LIVE_SESSIONS": "20",
        "CALLER_MANAGER_ISSUER": "https://management.example.azurecontainerapps.io",
        "CALLER_MANAGER_AUDIENCE": "https://runtime.example.azurecontainerapps.io",
        "CALLER_PERMIT_VERIFICATION_KEYS": json.dumps({"key-1": KEY_PEM}),
        "CALLER_MAX_CLOCK_SKEW_SECONDS": "1",
        "CALLER_TENANT_ID": "00000000-0000-4000-8000-000000000002",
        "CALLER_WORKLOAD_AUDIENCE": "00000000-0000-4000-8000-000000000008",
        "CALLER_WORKLOAD_ROLE": "Management.Caller",
        "CALLER_WORKLOAD_PRINCIPAL_ID": "00000000-0000-4000-8000-000000000031",
    }


TUNING = (
    "CALLER_RECORDS_ENABLED",
    "CALLER_SUMMARIES_ENABLED",
    "CALLER_RECORD_PRODUCTION_TTL_SECONDS",
    "CALLER_RECORD_TEST_TTL_SECONDS",
    "CALLER_TRANSCRIPTION_WAIT_SECONDS",
    "CALLER_REASONING_EFFORT",
    "CALLER_VOICE_DELEGATION_UPDATES",
    "CALLER_LIVE_DEPLOYMENT",
    "CALLER_LIVE_MODEL",
    "CALLER_LIVE_OTHER_DEPLOYMENT",
    "CALLER_LIVE_OTHER_MODEL",
    "CALLER_TEXT_FAST_DEPLOYMENT",
)


def load(monkeypatch: pytest.MonkeyPatch, values: dict[str, str]) -> Settings:
    for name in [*complete(), *TUNING]:
        monkeypatch.delenv(name, raising=False)
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    return Settings()


def test_a_complete_set_gives_the_frozen_live_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    live = load(monkeypatch, complete()).live()
    assert isinstance(live, LiveSettings)
    assert live.cosmos_database == "caller" and live.text_history_ttl_seconds == 86400
    assert live.live_region == "swedencentral" and live.available_live_sessions == 20
    assert len(live.approved_hosts) == 3 and set(live.permit_verification_keys) == {"key-1"}
    assert live.max_clock_skew_seconds == 1
    with pytest.raises(AttributeError):
        live.cosmos_database = "other"  # type: ignore[misc]


def test_live_startup_accepts_a_complete_set(monkeypatch: pytest.MonkeyPatch) -> None:
    load(monkeypatch, complete()).validate_startup()


def test_record_retention_is_independent_of_text_history(monkeypatch: pytest.MonkeyPatch) -> None:
    from caller_runtime.live import runtime_options

    defaults = runtime_options(load(monkeypatch, complete()).live())
    assert not defaults.records_enabled
    assert defaults.record_production_ttl_seconds == 90 * 86400
    assert defaults.record_test_ttl_seconds == 30 * 86400
    for switch, production, test in (
        ("true", 1800, 600),
        ("false", 1800, 600),
        ("true", 7_776_000, 2_592_000),
    ):
        values = complete() | {
            "CALLER_RECORDS_ENABLED": switch,
            "CALLER_RECORD_PRODUCTION_TTL_SECONDS": str(production),
            "CALLER_RECORD_TEST_TTL_SECONDS": str(test),
        }
        options = runtime_options(load(monkeypatch, values).live())
        assert options.records_enabled is (switch == "true")
        assert options.record_production_ttl_seconds == production
        assert options.record_test_ttl_seconds == test
        assert options.text_history_ttl_seconds == 86400
    for longer in (
        {"record_production_ttl_seconds": 7_776_001},
        {"record_test_ttl_seconds": 2_592_001},
    ):
        with pytest.raises(ValueError, match=next(iter(longer))):
            type(options).model_validate(options.model_dump() | longer)


@pytest.mark.parametrize("switch", ["false", "true"])
@pytest.mark.parametrize(
    ("key", "value"),
    [
        *product(("PRODUCTION", "TEST"), ("-1", "0", "1.5", "2147483648", "invalid", "")),
        ("PRODUCTION", "7776001"),
        ("TEST", "2592001"),
    ],
)
def test_invalid_record_retention_rejects_only_metadata(monkeypatch, caplog, switch, key, value):
    settings = load(
        monkeypatch,
        complete() | {"CALLER_RECORDS_ENABLED": switch, f"CALLER_RECORD_{key}_TTL_SECONDS": value},
    )
    live = settings.live()
    assert not live.records_enabled
    assert (live.record_production_ttl_seconds, live.record_test_ttl_seconds) == (7776000, 2592000)
    assert live.text_history_ttl_seconds == 86400
    assert caplog.messages == ["record_settings_invalid"]


@pytest.mark.parametrize("switch", ["maybe", " true ", "TRUE", "1", SENTINEL])
def test_invalid_record_switch_rejects_only_metadata(monkeypatch, caplog, switch):
    values = complete() | {"CALLER_RECORDS_ENABLED": switch}
    assert not load(monkeypatch, values).live().records_enabled
    assert "record_settings_invalid" in caplog.text and SENTINEL not in caplog.text
    with pytest.raises(StartupError, match="settings_invalid"):
        load(monkeypatch, values | {"CALLER_TEXT_HISTORY_TTL_SECONDS": "0"}).live()


@pytest.mark.parametrize("records", ["true", "false"])
@pytest.mark.parametrize("switch", [None, "false", "true", "TRUE", "", SENTINEL])
def test_summaries_are_on_only_by_their_own_value_and_with_records(
    monkeypatch, caplog, switch, records
):
    from caller_runtime.live import runtime_options

    values = complete() | {"CALLER_RECORDS_ENABLED": records}
    if switch is not None:
        values["CALLER_SUMMARIES_ENABLED"] = switch
    options = runtime_options(load(monkeypatch, values).live())
    assert options.records_enabled is (records == "true")
    assert options.summaries_enabled is (switch == records == "true")
    refused = switch not in (None, "false") and not options.summaries_enabled
    assert caplog.messages == ["summary_settings_invalid"] * refused


def test_summaries_stay_off_with_invalid_record_settings(monkeypatch):
    values = complete() | {"CALLER_RECORDS_ENABLED": "maybe", "CALLER_SUMMARIES_ENABLED": "true"}
    assert not load(monkeypatch, values).live().summaries_enabled


@pytest.mark.parametrize("deployment", ["gpt-6.2-sol", "gpt-6.1-sol"])
def test_a_deployment_name_may_contain_dots(
    monkeypatch: pytest.MonkeyPatch, deployment: str
) -> None:
    # The current text model and its rollback value (feature 008, R1).
    values = {**complete(), "CALLER_TEXT_DEPLOYMENT": deployment}
    assert load(monkeypatch, values).live().text_deployment == deployment


def test_the_speech_deployment_is_optional(monkeypatch: pytest.MonkeyPatch) -> None:
    assert load(monkeypatch, complete()).live().audio_deployment is None
    values = complete() | {"CALLER_AUDIO_DEPLOYMENT": "gpt-audio-1.5"}
    assert load(monkeypatch, values).live().audio_deployment == "gpt-audio-1.5"


@pytest.mark.parametrize("value", ["", " ", "https://model.openai.azure.com", "a" * 129])
def test_an_invalid_speech_deployment_stops_the_start(monkeypatch, value) -> None:
    settings = load(monkeypatch, complete() | {"CALLER_AUDIO_DEPLOYMENT": value})
    with pytest.raises(StartupError, match="^settings_invalid$"):
        settings.live()


def test_the_fast_text_deployment_is_optional(monkeypatch: pytest.MonkeyPatch) -> None:
    from caller_runtime.live import runtime_options

    without = load(monkeypatch, complete()).live()
    assert without.text_fast_deployment is None
    assert runtime_options(without).text_fast_deployment is None
    values = complete() | {"CALLER_TEXT_FAST_DEPLOYMENT": "gpt-6-luna"}
    live = load(monkeypatch, values).live()
    assert live.text_fast_deployment == "gpt-6-luna"
    assert runtime_options(live).text_fast_deployment == "gpt-6-luna"


@pytest.mark.parametrize(
    "value",
    [
        "",
        " ",
        "https://model.openai.azure.com",
        "a" * 129,
        # Names of the text, speech and voice deployments.
        "gpt-text",
        "speech",
        "voice-next",
        "gpt-live-1",
    ],
)
def test_an_invalid_fast_text_deployment_stops_the_start(monkeypatch, value) -> None:
    values = complete() | {
        "CALLER_AUDIO_DEPLOYMENT": "speech",
        "CALLER_TEXT_FAST_DEPLOYMENT": value,
    }
    values |= voice_model("voice-next", "gpt-live-1.1")
    with pytest.raises(StartupError, match="^settings_invalid$"):
        load(monkeypatch, values).live()


def voice_model(deployment: str | None, model: str | None) -> dict[str, str]:
    given = {"CALLER_LIVE_DEPLOYMENT": deployment, "CALLER_LIVE_MODEL": model}
    return {name: value for name, value in given.items() if value is not None}


def test_without_a_voice_deployment_the_runtime_uses_gpt_live_1(monkeypatch) -> None:
    from caller_runtime.live import runtime_options

    live = load(monkeypatch, complete()).live()
    assert (live.live_deployment, live.live_model) == ("gpt-live-1", "gpt-live-1")
    assert runtime_options(live).live_model_version == "2026-09-10"


@pytest.mark.parametrize(
    ("deployment", "model"),
    [
        ("gpt-live-1", "gpt-live-1"),
        ("gpt-live-1.1", "gpt-live-1.1"),
        ("voice-next", "gpt-live-1.1"),
        ("gpt-live-1.2", "gpt-live-1.2"),
    ],
)
def test_the_settings_name_the_voice_deployment_and_its_model(
    monkeypatch, deployment, model
) -> None:
    from caller_runtime.live import runtime_options

    live = load(monkeypatch, complete() | voice_model(deployment, model)).live()
    options = runtime_options(live)
    assert (options.live_deployment, options.live_model) == (deployment, model)
    # The pinned version belongs to `gpt-live-1` only.
    assert options.live_model_version == ("2026-09-10" if model == "gpt-live-1" else None)


@pytest.mark.parametrize(
    ("deployment", "model"),
    [
        ("gpt-live-1.1", None),
        (None, "gpt-live-1.1"),
        ("", ""),
        ("", "gpt-live-1.1"),
        (" ", "gpt-live-1.1"),
        ("gpt-live-1.1", ""),
        ("gpt-live-1.1", "gpt-live-2"),
        ("gpt-live-1.1", " gpt-live-1.1"),
        ("https://model.openai.azure.com", "gpt-live-1.1"),
        ("a" * 129, "gpt-live-1.1"),
        ("gpt-text", "gpt-live-1.1"),
        ("speech", "gpt-live-1.1"),
    ],
)
def test_an_invalid_voice_deployment_stops_the_start(monkeypatch, deployment, model) -> None:
    values = complete() | {"CALLER_AUDIO_DEPLOYMENT": "speech"} | voice_model(deployment, model)
    with pytest.raises(StartupError, match="^settings_invalid$"):
        load(monkeypatch, values).live()


def other_voice(deployment: str | None, model: str | None) -> dict[str, str]:
    given = {"CALLER_LIVE_OTHER_DEPLOYMENT": deployment, "CALLER_LIVE_OTHER_MODEL": model}
    return {name: value for name, value in given.items() if value is not None}


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        ({}, (None, None)),
        (other_voice("voice-next", "gpt-live-1.1"), ("voice-next", "gpt-live-1.1")),
        (
            voice_model("voice-next", "gpt-live-1.1") | other_voice("gpt-live-1", "gpt-live-1"),
            ("gpt-live-1", "gpt-live-1"),
        ),
    ],
)
def test_the_settings_can_name_the_other_voice(monkeypatch, values, expected) -> None:
    live = load(monkeypatch, complete() | values).live()
    assert (live.live_other_deployment, live.live_other_model) == expected


@pytest.mark.parametrize(
    ("deployment", "model"),
    [
        ("voice-next", None),
        (None, "gpt-live-1.1"),
        ("", ""),
        ("voice-next", "gpt-live-2"),
        ("gpt-live-1", "gpt-live-1"),  # The voice in use.
        ("gpt-text", "gpt-live-1.1"),
        ("speech", "gpt-live-1.1"),
        ("fast", "gpt-live-1.1"),
    ],
)
def test_an_invalid_other_voice_stops_the_start(monkeypatch, deployment, model) -> None:
    others = {"CALLER_AUDIO_DEPLOYMENT": "speech", "CALLER_TEXT_FAST_DEPLOYMENT": "fast"}
    with pytest.raises(StartupError, match="^settings_invalid$"):
        load(monkeypatch, complete() | others | other_voice(deployment, model)).live()


def test_the_options_refuse_a_voice_deployment_that_another_model_uses(monkeypatch) -> None:
    from caller_runtime.live import runtime_options

    options = runtime_options(load(monkeypatch, complete()).live())
    for changes in (
        {"live_deployment": options.text_deployment},
        {"audio_deployment": options.live_deployment},
        {"text_fast_deployment": options.text_deployment},
        {"text_fast_deployment": options.live_deployment},
        {"text_fast_deployment": "speech", "audio_deployment": "speech"},
        {"live_model_version": None},
        {"live_model": "gpt-live-1.1"},
    ):
        with pytest.raises(ValueError, match="invalid_reviewed_test_runtime"):
            type(options).model_validate(options.model_dump() | changes)


def test_local_mode_needs_no_other_setting(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = load(monkeypatch, {})
    settings.validate_startup()
    assert settings.mode == "local"


@pytest.mark.parametrize("name", [name for name in complete() if name != "CALLER_MODE"])
def test_each_missing_setting_stops_the_start_with_a_fixed_reason(
    monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    values = complete()
    del values[name]
    expected = "review_missing" if name == "CALLER_REVIEW_REFERENCE" else "settings_missing"
    with pytest.raises(StartupError) as raised:
        load(monkeypatch, values).validate_startup()
    assert raised.value.code == expected and str(raised.value) == expected


def test_an_empty_review_reference_is_review_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    values = {**complete(), "CALLER_REVIEW_REFERENCE": "  "}
    with pytest.raises(StartupError) as raised:
        load(monkeypatch, values).validate_startup()
    assert raised.value.code == "review_missing"


@pytest.mark.parametrize(
    "name,value",
    [
        ("AZURE_CLIENT_ID", "not-a-guid"),
        ("CALLER_COSMOS_ENDPOINT", "http://cosmos.example"),
        ("CALLER_COSMOS_DATABASE", "bad name!"),
        ("CALLER_TEXT_HISTORY_TTL_SECONDS", "0"),
        ("CALLER_TEXT_HISTORY_TTL_SECONDS", "abc"),
        ("CALLER_MANAGEMENT_ENDPOINT", "https://management.example/path"),
        ("CALLER_MANAGEMENT_AUDIENCE", "x"),
        ("CALLER_TEXT_ENDPOINT", "ftp://x"),
        ("CALLER_TEXT_DEPLOYMENT", "bad deployment"),
        ("CALLER_LIVE_ENDPOINT", "https://user@host"),
        ("CALLER_LIVE_REGION", "westeurope"),
        ("CALLER_LIVE_VOICE", "bad voice"),
        ("CALLER_APPROVED_HOSTS", "a.example," * 9 + "b.example"),
        ("CALLER_APPROVED_HOSTS", "not a host"),
        ("CALLER_MAX_INPUT_TOKENS", "-1"),
        ("CALLER_MAX_OUTPUT_TOKENS", "0"),
        ("CALLER_AVAILABLE_LIVE_SESSIONS", "4"),
        ("CALLER_AVAILABLE_LIVE_SESSIONS", "10001"),
        ("CALLER_MANAGER_ISSUER", "management.example"),
        ("CALLER_MANAGER_AUDIENCE", "https://runtime.example/x"),
        ("CALLER_PERMIT_VERIFICATION_KEYS", "not json"),
        ("CALLER_PERMIT_VERIFICATION_KEYS", "{}"),
        ("CALLER_PERMIT_VERIFICATION_KEYS", json.dumps({"k": "not a pem"})),
        ("CALLER_PERMIT_VERIFICATION_KEYS", json.dumps({f"k{n}": KEY_PEM for n in range(5)})),
        ("CALLER_MAX_CLOCK_SKEW_SECONDS", "2"),
        ("CALLER_MAX_CLOCK_SKEW_SECONDS", "-1"),
        ("CALLER_TENANT_ID", "tenant"),
        ("CALLER_WORKLOAD_AUDIENCE", "https://runtime.example"),
        ("CALLER_WORKLOAD_ROLE", "bad role"),
        ("CALLER_WORKLOAD_PRINCIPAL_ID", "principal"),
        ("CALLER_MAX_INPUT_TOKENS", "100"),
        ("CALLER_MAX_OUTPUT_TOKENS", "5000"),
        ("CALLER_TEXT_HISTORY_TTL_SECONDS", "2592001"),
    ],
)
def test_each_invalid_setting_stops_the_start_without_echoing_the_value(
    monkeypatch: pytest.MonkeyPatch, name: str, value: str
) -> None:
    values = {**complete(), name: value}
    with pytest.raises(StartupError) as raised:
        load(monkeypatch, values).validate_startup()
    assert raised.value.code == "settings_invalid"
    assert value not in str(raised.value) and value not in repr(raised.value)


def test_an_invalid_value_never_appears_in_an_error(monkeypatch: pytest.MonkeyPatch) -> None:
    values = {**complete(), "CALLER_COSMOS_ENDPOINT": SENTINEL}
    with pytest.raises(StartupError) as raised:
        load(monkeypatch, values).validate_startup()
    assert SENTINEL not in str(raised.value) and SENTINEL not in repr(raised.value)


def test_the_reason_codes_are_the_fixed_contract_set() -> None:
    from caller_runtime.settings import REASON_CODES

    assert set(REASON_CODES) == {
        "settings_missing",
        "settings_invalid",
        "review_missing",
        "fingerprint_mismatch",
        "identity_unavailable",
        "store_unavailable",
        "key_invalid",
    }


def test_the_tuning_settings_are_optional_with_reviewed_defaults(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from caller_runtime.settings import (
        REASONING_EFFORT,
        TRANSCRIPTION_WAIT_SECONDS,
        VOICE_DELEGATION_UPDATES,
    )

    live = load(monkeypatch, complete()).live()
    assert live.transcription_wait_seconds == TRANSCRIPTION_WAIT_SECONDS == 0.5
    assert live.reasoning_effort == REASONING_EFFORT == "low"
    assert live.voice_delegation_updates is VOICE_DELEGATION_UPDATES


@pytest.mark.parametrize(
    "name,value,field,expected",
    [
        ("CALLER_TRANSCRIPTION_WAIT_SECONDS", "0", "transcription_wait_seconds", 0.0),
        ("CALLER_TRANSCRIPTION_WAIT_SECONDS", "2", "transcription_wait_seconds", 2.0),
        ("CALLER_TRANSCRIPTION_WAIT_SECONDS", "1.25", "transcription_wait_seconds", 1.25),
        ("CALLER_REASONING_EFFORT", "minimal", "reasoning_effort", "minimal"),
        ("CALLER_REASONING_EFFORT", "medium", "reasoning_effort", "medium"),
        ("CALLER_VOICE_DELEGATION_UPDATES", "true", "voice_delegation_updates", True),
        ("CALLER_VOICE_DELEGATION_UPDATES", "false", "voice_delegation_updates", False),
    ],
)
def test_set_tuning_values_are_used(
    monkeypatch: pytest.MonkeyPatch, name: str, value: str, field: str, expected: object
) -> None:
    assert getattr(load(monkeypatch, {**complete(), name: value}).live(), field) == expected


@pytest.mark.parametrize(
    "name,value",
    [
        ("CALLER_TRANSCRIPTION_WAIT_SECONDS", "2.5"),
        ("CALLER_TRANSCRIPTION_WAIT_SECONDS", "-1"),
        ("CALLER_TRANSCRIPTION_WAIT_SECONDS", "abc"),
        ("CALLER_TRANSCRIPTION_WAIT_SECONDS", "nan"),
        ("CALLER_REASONING_EFFORT", "high"),
        ("CALLER_REASONING_EFFORT", "none"),
        ("CALLER_VOICE_DELEGATION_UPDATES", "yes"),
        ("CALLER_VOICE_DELEGATION_UPDATES", "TRUE"),
    ],
)
def test_an_invalid_tuning_value_stops_the_start(
    monkeypatch: pytest.MonkeyPatch, name: str, value: str
) -> None:
    with pytest.raises(StartupError) as raised:
        load(monkeypatch, {**complete(), name: value}).validate_startup()
    assert raised.value.code == "settings_invalid" and value not in str(raised.value)
