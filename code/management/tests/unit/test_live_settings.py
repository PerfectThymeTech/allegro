"""Management live settings: every management setting of the contract, fixed reason codes."""

import pytest

from management_app.settings import REASON_CODES, LiveSettings, Settings, StartupError

SENTINEL = "synthetic-value-that-must-never-appear"
PRIVATE_PEM = (
    "-----BEGIN PRIVATE KEY-----\n"  # pragma: allowlist secret
    "MIGHAgEAMBMGByqGSM49AgEGCCqGSM49AwEHBG0wawIBAQQgsynthetic\n"
    "-----END PRIVATE KEY-----\n"
)
FINGERPRINT = "a" * 64
CLIENT = "00000000-0000-4000-8000-000000000005"
DISPLAY = {
    "CALLER_ENVIRONMENT_CODE": "TST",
    "CALLER_ENVIRONMENT_NAME": "Synthetic test",
    "CALLER_ENVIRONMENT_DESCRIPTION": "Isolated · test only",
    "CALLER_TENANT_DISPLAY_NAME": "Fixture organization",
}
EVALUATION = {"CALLER_EVALUATION_STORAGE": "enabled"}
NOTIFICATIONS = {"CALLER_NOTIFICATION_STORAGE": "enabled"}
DRAFTS = {"CALLER_DRAFT_STORAGE": "enabled"}
APPROVER = {"CALLER_APPROVER_ROLE": "Configuration.Approver"}
REQUIRED = {"CALLER_DRAFT_APPROVAL": "required"}
GATE = {"CALLER_QUALITY_GATE": "required"}
MCP_SERVERS = {"CALLER_MCP_SERVERS": "enabled"}
TOOL_KEYS = {"CALLER_TOOL_KEYS_URI": "https://tools-int.vault.azure.net/"}
INT_SHELL = DISPLAY | {"CALLER_ENVIRONMENT_CODE": "INT", "CALLER_MANAGEMENT_SHELL": "v2"}


def complete() -> dict[str, str]:
    return {
        "CALLER_MODE": "live",
        "AZURE_CLIENT_ID": "00000000-0000-4000-8000-000000000030",
        "CALLER_REVIEW_REFERENCE": "review-2026-001",
        "CALLER_REVIEWED_FINGERPRINT": FINGERPRINT,
        "CALLER_COSMOS_ENDPOINT": "https://cosmos-int.documents.azure.com:443/",
        "CALLER_COSMOS_DATABASE": "caller",
        "CALLER_AUDIT_RETENTION_SECONDS": "7776000",
        "CALLER_TENANT_ID": "00000000-0000-4000-8000-000000000002",
        "CALLER_ENTRA_CLIENT_ID": CLIENT,
        "CALLER_ENTRA_CLIENT_SECRET": "synthetic-sign-in-credential",  # pragma: allowlist secret
        "CALLER_API_AUDIENCE": CLIENT,
        "CALLER_MANAGER_ROLE": "Caller.Editor",
        "CALLER_MANAGER_SCOPE": f"api://{CLIENT}/.default",
        "CALLER_TEST_ROLE": "Caller.Tester",
        "CALLER_RUNTIME_ROLE": "Caller.Runtime",
        "CALLER_MANAGEMENT_ORIGIN": "https://management.example.azurecontainerapps.io",
        "CALLER_RUNTIME_ENDPOINT": "https://runtime.example.azurecontainerapps.io",
        "CALLER_RUNTIME_AUDIENCE": "00000000-0000-4000-8000-000000000008",
        "CALLER_RUNTIME_CLIENT_ID": "00000000-0000-4000-8000-000000000020",
        "CALLER_PERMIT_ISSUER": "https://management.example.azurecontainerapps.io",
        "CALLER_PERMIT_AUDIENCE": "https://runtime.example.azurecontainerapps.io",
        "CALLER_SIGNING_KEY_ID": "key-1",
        "CALLER_SIGNING_KEY_PEM": PRIVATE_PEM,
        "CALLER_PUBLIC_ORIGIN": "https://management.example.azurecontainerapps.io",
    }


def load(monkeypatch: pytest.MonkeyPatch, values: dict[str, str]) -> Settings:
    optional = INT_SHELL | EVALUATION | NOTIFICATIONS | DRAFTS | APPROVER | REQUIRED | GATE
    for name in complete() | optional | MCP_SERVERS | TOOL_KEYS:
        monkeypatch.delenv(name, raising=False)
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    return Settings()


def test_only_an_explicit_live_int_selection_uses_v2(monkeypatch):
    from management_app.page_registry import LEGACY, V2

    values = complete() | INT_SHELL
    settings = load(monkeypatch, values)
    monkeypatch.setenv("CALLER_MANAGEMENT_SHELL", "legacy")
    assert settings.release_registry() is V2
    assert settings.live().display == settings.live(registry=V2).display
    assert Settings().release_registry() is LEGACY
    assert Settings().live().display is None
    for key in DISPLAY:
        with pytest.raises(StartupError, match="^settings_missing$"):
            load(monkeypatch, {k: v for k, v in values.items() if k != key}).validate_startup()


@pytest.mark.parametrize(
    "change",
    [
        {"CALLER_MODE": "local"},
        {"CALLER_MANAGEMENT_SHELL": ""},
        {"CALLER_MANAGEMENT_SHELL": "V2"},
        {"CALLER_MANAGEMENT_SHELL": " v2"},
        {"CALLER_MANAGEMENT_SHELL": "private-invalid-value"},
        {"CALLER_ENVIRONMENT_CODE": "DEV"},
        {"CALLER_ENVIRONMENT_CODE": "PRD"},
        {"CALLER_ENVIRONMENT_CODE": "TST"},
        {"CALLER_TENANT_DISPLAY_NAME": "untrimmed "},
    ],
)
def test_invalid_release_is_refused_without_echoing_settings(monkeypatch, change):
    settings = load(monkeypatch, complete() | INT_SHELL | change)
    with pytest.raises(StartupError, match="^settings_invalid$"):
        settings.validate_startup()


def test_display_requires_explicit_v2_selection(monkeypatch):
    from management_app.page_registry import V2
    from management_app.settings import Display

    settings = load(monkeypatch, complete() | DISPLAY)
    assert settings.live().display is None
    assert settings.live(registry=V2).display == Display(*DISPLAY.values())
    assert DISPLAY["CALLER_TENANT_DISPLAY_NAME"] not in repr(settings)
    for name in DISPLAY:
        partial = complete() | DISPLAY
        del partial[name]
        with pytest.raises(StartupError, match="^settings_missing$"):
            load(monkeypatch, partial).live(registry=V2)


@pytest.mark.parametrize("bad", ["", "  ", " leading", "trailing ", "a\nb", "a\x7fb", "a\u202eb"])
def test_v2_rejects_invalid_labels_without_echoing_them(monkeypatch, bad):
    from management_app.page_registry import V2

    for name in DISPLAY:
        values = complete() | DISPLAY | {name: bad}
        with pytest.raises(StartupError, match="^settings_(missing|invalid)$"):
            load(monkeypatch, values).live(registry=V2)


@pytest.mark.parametrize("name", [*EVALUATION, *NOTIFICATIONS, *DRAFTS])
@pytest.mark.parametrize("value", ["", " ", "true", "Enabled", "enabled ", "disabled", SENTINEL])
def test_optional_storage_accepts_only_enabled(monkeypatch, name, value):
    from management_app.fingerprint import fingerprint_of

    values = complete() | {name: value}
    settings = load(monkeypatch, values)
    assert SENTINEL not in repr(settings)
    local = load(monkeypatch, {"CALLER_MODE": "local", name: value})
    for start in (
        settings.validate_startup,
        local.validate_startup,
        lambda: fingerprint_of(values),
    ):
        with pytest.raises(StartupError, match="^settings_invalid$"):
            start()


def test_a_storage_address_switches_on_audio_and_nothing_else(monkeypatch):
    address = "https://madeup1.blob.core.windows.net"

    def start(name, value):
        settings = load(monkeypatch, complete() | {name: value})
        settings.validate_startup()
        return settings.live()

    assert start("CALLER_EVALUATION_STORAGE", address).clip_endpoint == address
    assert start("CALLER_EVALUATION_STORAGE", "enabled").clip_endpoint is None
    assert load(monkeypatch, complete()).live().clip_endpoint is None
    for name, value in (
        ("CALLER_EVALUATION_STORAGE", "https://madeup1.example.com"),
        ("CALLER_EVALUATION_STORAGE", "https://madeup1.blob.core.windows.net.example.com"),
        ("CALLER_EVALUATION_STORAGE", address + "/evaluation"),
        ("CALLER_EVALUATION_STORAGE", "http://madeup1.blob.core.windows.net"),
        ("CALLER_NOTIFICATION_STORAGE", address),
    ):
        with pytest.raises(StartupError, match="^settings_invalid$"):
            start(name, value)


@pytest.mark.parametrize(
    ("name", "setting"),
    [("notification_storage", NOTIFICATIONS), ("draft_storage", DRAFTS)],
)
def test_optional_storage_changes_the_review_only_in_the_v2_shell(monkeypatch, name, setting):
    from management_app.live import reviewed_fingerprint
    from management_app.page_registry import LEGACY, V2

    def read(values, registry):
        live = load(monkeypatch, values).live(registry=registry)
        return getattr(live, name), reviewed_fingerprint(live)

    v2 = INT_SHELL | complete()
    assert read(complete() | setting, LEGACY) == read(complete(), LEGACY)
    enabled, off = read(v2 | setting, V2), read(v2, V2)
    assert enabled[0] == "enabled" and off[0] is None
    assert enabled[1] != off[1]


@pytest.mark.parametrize(
    "change,code",
    [
        ({"CALLER_APPROVER_ROLE": ""}, "settings_invalid"),
        ({"CALLER_APPROVER_ROLE": SENTINEL + " "}, "settings_invalid"),
        ({"CALLER_APPROVER_ROLE": "Caller.Tester"}, "settings_invalid"),
        (APPROVER | {"CALLER_DRAFT_APPROVAL": "true"}, "settings_invalid"),
        (REQUIRED, "approval_needs_role"),
        (APPROVER | REQUIRED, "approval_needs_drafts"),
        (EVALUATION | {"CALLER_QUALITY_GATE": ""}, "settings_invalid"),
        (GATE, "quality_gate_needs_evaluation"),
        (DRAFTS | GATE, "quality_gate_needs_evaluation"),
        (EVALUATION | GATE, "quality_gate_needs_drafts"),
        (
            EVALUATION | DRAFTS | GATE | {"CALLER_MANAGEMENT_SHELL": "legacy"},
            "quality_gate_needs_drafts",
        ),
    ],
)
def test_a_condition_for_publishing_that_cannot_work_refuses_the_start(monkeypatch, change, code):
    from management_app.fingerprint import fingerprint_of

    values = complete() | INT_SHELL | change
    with pytest.raises(StartupError, match=f"^{code}$"):
        load(monkeypatch, values).validate_startup()
    with pytest.raises(StartupError, match=f"^{code}$"):
        fingerprint_of(values)


def test_the_quality_gate_starts_with_evaluation_and_drafts_and_needs_a_new_review(monkeypatch):
    from management_app.live import reviewed_fingerprint

    def read(values):
        settings = load(monkeypatch, values)
        settings.validate_startup()
        return settings.live().quality_gate, reviewed_fingerprint(settings.live())

    off = complete() | INT_SHELL | EVALUATION | DRAFTS
    assert read(off)[0] is None and read(off | GATE)[0] == "required"
    assert read(off)[1] != read(off | GATE)[1]


def test_servers_from_the_console_are_off_until_a_reviewed_setting_turns_them_on(monkeypatch):
    from management_app.live import management_request, reviewed_fingerprint
    from management_app.page_registry import LEGACY, V2

    def read(values, registry):
        live = load(monkeypatch, values).live(registry=registry)
        return management_request(live).mcp_servers_enabled, reviewed_fingerprint(live)

    v2 = complete() | INT_SHELL
    assert read(complete() | MCP_SERVERS, LEGACY) == read(complete(), LEGACY)
    enabled, off = read(v2 | MCP_SERVERS, V2), read(v2, V2)
    assert enabled[0] is True and off[0] is False
    assert enabled[1] != off[1]


@pytest.mark.parametrize("value", ["", "true", "Enabled", "disabled"])
def test_any_other_value_for_servers_from_the_console_refuses_the_start(monkeypatch, value):
    with pytest.raises(StartupError, match="^settings_invalid$"):
        load(monkeypatch, complete() | INT_SHELL | {"CALLER_MCP_SERVERS": value}).validate_startup()


def test_keys_of_tools_are_off_until_a_reviewed_setting_names_their_vault(monkeypatch):
    from management_app.live import reviewed_fingerprint
    from management_app.page_registry import LEGACY, V2

    def read(values, registry):
        live = load(monkeypatch, values).live(registry=registry)
        return live.tool_keys_uri, reviewed_fingerprint(live)

    servers = complete() | INT_SHELL | MCP_SERVERS
    off, on = read(servers, V2), read(servers | TOOL_KEYS, V2)
    assert off[0] is None and on[0] == "https://tools-int.vault.azure.net"
    assert off[1] != on[1]
    older = complete() | MCP_SERVERS
    assert read(older | TOOL_KEYS, LEGACY) == read(older, LEGACY)


@pytest.mark.parametrize(
    "value",
    [
        "",
        "enabled",
        "http://tools-int.vault.azure.net",
        "https://tools-int.vault.azure.net.example.com",
        "https://tools-int.vault.azure.net/secrets",
        "https://user@tools-int.vault.azure.net",
        "https://vault.azure.net",
    ],
)
def test_any_other_address_for_the_keys_of_tools_refuses_the_start(monkeypatch, value):
    values = complete() | INT_SHELL | MCP_SERVERS | {"CALLER_TOOL_KEYS_URI": value}
    with pytest.raises(StartupError, match="^settings_invalid$"):
        load(monkeypatch, values).validate_startup()


def test_keys_of_tools_need_the_servers_from_the_console(monkeypatch):
    with pytest.raises(StartupError, match="^settings_invalid$"):
        load(monkeypatch, complete() | INT_SHELL | TOOL_KEYS).validate_startup()


def test_only_a_named_approver_role_in_v2_needs_a_new_review(monkeypatch):
    from management_app.live import reviewed_fingerprint
    from management_app.page_registry import LEGACY, V2

    def read(values, registry):
        live = load(monkeypatch, values).live(registry=registry)
        return live.approver_role, reviewed_fingerprint(live)

    v2 = complete() | INT_SHELL
    assert read(complete() | APPROVER, LEGACY) == read(complete(), LEGACY)
    named, absent = read(v2 | APPROVER, V2), read(v2, V2)
    assert named[0] == "Configuration.Approver" and absent[0] is None
    assert named[1] != absent[1]


def test_evaluation_storage_needs_its_own_review_and_leaves_no_trace_when_removed(monkeypatch):
    from management_app.fingerprint import fingerprint_of
    from management_app.live import reviewed_fingerprint
    from tests.contract.test_entrypoint import UNBOUND_FINGERPRINT

    # The fixed value from before this release: what an older release computes and accepts.
    before = complete() | {"CALLER_REVIEWED_FINGERPRINT": UNBOUND_FINGERPRINT}

    def start(values):
        settings = load(monkeypatch, values)
        settings.require_fingerprint(reviewed_fingerprint(settings.live()))
        return settings.live().evaluation_storage

    assert start(before) is None and fingerprint_of(before) == UNBOUND_FINGERPRINT
    with pytest.raises(StartupError, match="^fingerprint_mismatch$"):
        start(before | EVALUATION)
    enabled = before | EVALUATION
    enabled["CALLER_REVIEWED_FINGERPRINT"] = fingerprint_of(enabled)
    assert start(enabled) == "enabled"
    with pytest.raises(StartupError, match="^fingerprint_mismatch$"):
        start({name: value for name, value in enabled.items() if name not in EVALUATION})
    assert start(before) is None


def test_a_complete_set_gives_the_frozen_live_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    live = load(monkeypatch, complete()).live()
    assert isinstance(live, LiveSettings)
    assert live.manager_role == "Caller.Editor" and live.audit_retention_seconds == 7776000
    assert live.signing_key_id == "key-1" and live.entra_client_id == CLIENT
    with pytest.raises(AttributeError):
        live.cosmos_database = "other"  # type: ignore[misc]


def test_secrets_never_enter_repr_or_the_fingerprint_input(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = load(monkeypatch, complete())
    live = settings.live()
    for text in (repr(settings), repr(live), str(settings.entra_client_secret)):
        assert "synthetic-sign-in-credential" not in text and "synthetic\n" not in text
    assert "entra_client_secret" not in live.non_secret()
    assert "signing_key_pem" not in live.non_secret()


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


@pytest.mark.parametrize(
    "name,value",
    [
        ("AZURE_CLIENT_ID", "x"),
        ("CALLER_REVIEWED_FINGERPRINT", "ABC"),
        ("CALLER_COSMOS_ENDPOINT", "http://cosmos"),
        ("CALLER_COSMOS_DATABASE", "bad name"),
        ("CALLER_AUDIT_RETENTION_SECONDS", "0"),
        ("CALLER_TENANT_ID", "tenant"),
        ("CALLER_ENTRA_CLIENT_ID", "client"),
        ("CALLER_API_AUDIENCE", "api"),
        ("CALLER_MANAGER_ROLE", "bad role"),
        ("CALLER_MANAGER_SCOPE", "api://x/.default"),
        ("CALLER_TEST_ROLE", ""),
        ("CALLER_RUNTIME_ROLE", "bad role!"),
        ("CALLER_MANAGEMENT_ORIGIN", "management.example"),
        ("CALLER_RUNTIME_ENDPOINT", "https://runtime/x"),
        ("CALLER_RUNTIME_AUDIENCE", "https://runtime.example"),
        ("CALLER_PERMIT_ISSUER", "http://issuer"),
        ("CALLER_PERMIT_AUDIENCE", "audience"),
        ("CALLER_SIGNING_KEY_ID", "bad key id"),
    ],
)
def test_each_invalid_setting_stops_the_start_without_echoing_the_value(
    monkeypatch: pytest.MonkeyPatch, name: str, value: str
) -> None:
    values = {**complete(), name: value}
    expected = "settings_missing" if value == "" else "settings_invalid"
    with pytest.raises(StartupError) as raised:
        load(monkeypatch, values).validate_startup()
    assert raised.value.code == expected
    assert value not in str(raised.value) or value == ""


def test_an_unusable_signing_key_is_key_invalid_and_never_echoed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    values = {**complete(), "CALLER_SIGNING_KEY_PEM": SENTINEL}
    with pytest.raises(StartupError) as raised:
        load(monkeypatch, values).validate_startup()
    assert raised.value.code == "key_invalid"
    assert SENTINEL not in str(raised.value) and SENTINEL not in repr(raised.value)


def test_a_reviewed_fingerprint_that_differs_stops_the_start(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = load(monkeypatch, complete())
    settings.require_fingerprint(FINGERPRINT)
    with pytest.raises(StartupError) as raised:
        settings.require_fingerprint("b" * 64)
    assert raised.value.code == "fingerprint_mismatch"


def test_an_empty_review_reference_is_review_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    values = {**complete(), "CALLER_REVIEW_REFERENCE": " "}
    with pytest.raises(StartupError) as raised:
        load(monkeypatch, values).validate_startup()
    assert raised.value.code == "review_missing"


def test_the_reason_codes_are_the_fixed_contract_set() -> None:
    assert set(REASON_CODES) == {
        "settings_missing",
        "settings_invalid",
        "review_missing",
        "fingerprint_mismatch",
        "identity_unavailable",
        "store_unavailable",
        "key_invalid",
        "approval_needs_role",
        "approval_needs_drafts",
        "quality_gate_needs_evaluation",
        "quality_gate_needs_drafts",
    }


def test_a_public_origin_that_is_not_the_management_origin_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    other = {**complete(), "CALLER_PUBLIC_ORIGIN": "https://elsewhere.example.net"}
    with pytest.raises(StartupError) as raised:
        load(monkeypatch, other).live()
    assert raised.value.code == "settings_invalid"


@pytest.mark.parametrize(
    ("change", "code"),
    [
        (REQUIRED | APPROVER, "approval_needs_drafts"),
        (REQUIRED, "approval_needs_role"),
        (REQUIRED | APPROVER | GATE | EVALUATION, "approval_needs_drafts"),
    ],
)
def test_approval_still_stops_a_start_with_drafts(monkeypatch, change, code):
    settings = load(monkeypatch, complete() | INT_SHELL | DRAFTS | change)
    with pytest.raises(StartupError, match=f"^{code}$"):
        settings.validate_startup()
