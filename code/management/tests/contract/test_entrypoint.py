"""The management entrypoint: local mode unchanged, live mode composes at lifespan startup."""

import asyncio
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, Mock

import pytest
from packaging.version import Version
from reflex import constants

from management_app.fingerprint import fingerprint_of
from management_app.live import (
    LiveManagementApplication,
    build_live_management,
    reviewed_fingerprint,
)
from management_app.management_app import create_app_from_environment, export_app
from management_app.page_registry import LEGACY, RELEASE, V2
from management_app.reflex_security import ReflexEventGuard
from management_app.settings import Settings, StartupError
from tests.unit.test_live_settings import (
    APPROVER,
    DISPLAY,
    EVALUATION,
    INT_SHELL,
    MCP_SERVERS,
    REQUIRED,
    TOOL_KEYS,
    complete,
    load,
)

# Reviewed fingerprint of the original, unbound synthetic configuration.
UNBOUND_FINGERPRINT = (
    "93cc5fbeb3642c585463dcb8634d6c944832c9ec28ba5b7ada230f2cb9d24177"  # pragma: allowlist secret
)

# Non-secret management inputs from int.tfvars.json. Keep endpoints and identities synthetic.
PROFILES = [
    pytest.param({}, id="default"),
    pytest.param(
        {
            "CALLER_MANAGER_ROLE": "Configuration.Manager",
            "CALLER_TEST_ROLE": "Configuration.Tester",
            "CALLER_RUNTIME_ROLE": "Runtime.Caller",
            "CALLER_AUDIT_RETENTION_SECONDS": "86400",
            "CALLER_ENVIRONMENT_CODE": "INT",
        },
        id="int",
    ),
]


@pytest.mark.parametrize("profile", PROFILES)
@pytest.mark.parametrize("registry", [RELEASE, V2], ids=["release", "v2"])
@pytest.mark.parametrize("flag", [None, "malformed", "true"])
def test_no_environment_switch_for_personal_drafts(monkeypatch, profile, registry, flag):
    values = complete() | (DISPLAY if registry.v2 else {}) | profile
    expected = fingerprint_of(values, registry=registry)
    if flag is not None:
        values.update(CALLER_PERSONAL_DRAFTS=flag, CALLER_DRAFTS_ENABLED=flag)
    settings = load(monkeypatch, values | {"CALLER_REVIEWED_FINGERPRINT": expected})
    settings.require_fingerprint(reviewed_fingerprint(settings.live(registry=registry)))
    assert fingerprint_of(values, registry=registry) == expected
    exported = export_app(registry=registry)
    assert type(exported.api_transformer.state.editor_services.guard) is ReflexEventGuard
    editors = {"studio", "channels"} if registry.v2 else {"communities", "settings"}
    assert editors <= exported._unevaluated_pages.keys()
    assert not any("draft" in path for path in exported._unevaluated_pages)

    for invalid, reason in [("", "settings_missing"), ("bad", "settings_invalid")]:
        broken = load(monkeypatch, values | {"CALLER_AUDIT_RETENTION_SECONDS": invalid})
        with pytest.raises(StartupError, match=reason):
            broken.live(registry=registry)


def test_shipped_entry_points_never_load_personal_drafts() -> None:
    """Regression 12: shipped builds never load draft state or FR-009 recovery.

    A fresh process, because other tests in this one load both modules.
    """
    script = (
        "import sys\n"
        "import management_app.live, management_app.start\n"
        "from management_app.management_app import export_app\n"
        "from management_app.page_registry import RELEASE, V2\n"
        "for registry in (RELEASE, V2):\n"
        "    export_app(registry=registry)\n"
        "assert 'management_app.services.draft_recovery' not in sys.modules\n"
        "assert 'management_app.state.drafts' not in sys.modules\n"
        "print('ok')\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=Path(__file__).parents[2],
        env=os.environ | {"CALLER_PERSONAL_DRAFTS": "true", "CALLER_DRAFTS_ENABLED": "true"},
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert result.returncode == 0 and result.stdout.strip().endswith("ok"), result.stderr[-2000:]


class Managed:
    """A stand-in composition that answers lifespan and HTTP like the real one."""

    def __init__(self) -> None:
        self.stopped = False

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] == "lifespan":
            while True:
                message = await receive()
                if message["type"] == "lifespan.startup":
                    await send({"type": "lifespan.startup.complete"})
                else:
                    self.stopped = True
                    await send({"type": "lifespan.shutdown.complete"})
                    return
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"composed"})


def drive(application: LiveManagementApplication) -> dict[str, Any]:
    result: dict[str, Any] = {}

    async def request() -> int:
        sent: list[dict[str, Any]] = []

        async def receive() -> dict[str, Any]:
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message: dict[str, Any]) -> None:
            sent.append(message)

        await application({"type": "http", "path": "/", "headers": []}, receive, send)
        return int(sent[0]["status"])

    async def scenario() -> None:
        inbound: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        outbound: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        task = asyncio.create_task(application({"type": "lifespan"}, inbound.get, outbound.put))
        result["before"] = await request()
        await inbound.put({"type": "lifespan.startup"})
        result["startup"] = await outbound.get()
        if result["startup"]["type"] == "lifespan.startup.complete":
            result["during"] = await request()
            await inbound.put({"type": "lifespan.shutdown"})
            result["shutdown"] = await outbound.get()
        await task
        result["after"] = await request()

    asyncio.run(scenario())
    return result


def test_the_application_composes_inside_lifespan_and_serves_only_while_composed() -> None:
    managed = Managed()

    async def build(settings: Settings) -> Any:
        return managed

    result = drive(LiveManagementApplication(Settings(mode="live"), build=build))
    assert result["before"] == 503 and result["during"] == 200 and result["after"] == 503
    assert result["startup"] == {"type": "lifespan.startup.complete"}
    assert result["shutdown"] == {"type": "lifespan.shutdown.complete"} and managed.stopped


@pytest.mark.parametrize("code", ["fingerprint_mismatch", "review_missing", "key_invalid"])
def test_a_refused_composition_fails_startup_with_the_one_fixed_code(code: str) -> None:
    async def build(settings: Settings) -> Any:
        raise StartupError(code)

    result = drive(LiveManagementApplication(Settings(mode="live"), build=build))
    assert result["startup"] == {"type": "lifespan.startup.failed", "message": code}
    assert result["after"] == 503


def test_an_unexpected_failure_never_leaks_its_text() -> None:
    async def build(settings: Settings) -> Any:
        raise RuntimeError("synthetic-private-detail")

    result = drive(LiveManagementApplication(Settings(mode="live"), build=build))
    assert result["startup"]["message"] == "store_unavailable"
    assert "synthetic-private-detail" not in str(result)


def test_local_mode_keeps_the_existing_shell(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in complete():
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CALLER_RECORDING_ENVIRONMENT", "int")
    assert not isinstance(create_app_from_environment().__wrapped__, LiveManagementApplication)


def assert_published_console(pages):
    from management_app.state.test_console import TestConsoleState

    page = pages["test"]
    assert page.on_load == TestConsoleState.enter_view
    rendered = str(page.component().render())
    for control in ("test-mode", "Start published test", "Stop test"):
        assert control in rendered
    assert 'to:"/test"' in str(pages["configuration/test"].component().render())


@pytest.mark.parametrize("selected", [LEGACY, V2])
def test_container_and_factory_must_agree_before_serving(monkeypatch, tmp_path, selected):
    from management_app import start

    web = tmp_path / ".web"
    monkeypatch.setattr(start, "WEB", web)
    monkeypatch.setattr(start, "EXPORTS", tmp_path)
    monkeypatch.setenv(start.PREPARED, "")
    monkeypatch.setenv("REFLEX_WEB_WORKDIR", str(web))
    monkeypatch.setattr(start.os, "execv", lambda *_: None)
    monkeypatch.setattr(start, "apply", lambda: 0)

    def prepare(registry, *, drafts):
        assert registry is selected and not drafts
        (web / "build/client").mkdir(parents=True)
        (web / "build/client/index.html").write_text("synthetic")
        (web / "reflex.json").write_text("{}")
        (web / "routes.json").write_text("[]")

    monkeypatch.setattr(start, "prepare_frontend", prepare)
    values = complete() | INT_SHELL
    if not selected.v2:
        del values["CALLER_MANAGEMENT_SHELL"]
    load(monkeypatch, values)
    with pytest.raises(StartupError, match="^settings_invalid$"):
        create_app_from_environment()
    start.main()
    assert isinstance(
        create_app_from_environment().__wrapped__.__wrapped__, LiveManagementApplication
    )
    monkeypatch.setenv("CALLER_MANAGEMENT_SHELL", "legacy" if selected.v2 else "v2")
    with pytest.raises(StartupError, match="^settings_invalid$"):
        create_app_from_environment()
    load(monkeypatch, values)
    (web / "build/client/index.html").write_text("changed")
    with pytest.raises(StartupError, match="^settings_invalid$"):
        create_app_from_environment()


@pytest.mark.parametrize("selected,review", [("v2", LEGACY), ("legacy", V2)])
def test_mixed_review_fails_before_azure_clients(monkeypatch, selected, review):
    values = complete() | INT_SHELL | {"CALLER_MANAGEMENT_SHELL": selected}
    values["CALLER_REVIEWED_FINGERPRINT"] = fingerprint_of(values, registry=review)
    clients = Mock()
    monkeypatch.setattr("management_app.live.AzureClients", clients)
    with pytest.raises(StartupError, match="^fingerprint_mismatch$"):
        asyncio.run(build_live_management(load(monkeypatch, values)))
    clients.assert_not_called()


def release(selected: str | None, review: Any) -> dict[str, str]:
    values = complete() | DISPLAY | {"CALLER_ENVIRONMENT_CODE": "INT"}
    if selected is not None:
        values["CALLER_MANAGEMENT_SHELL"] = selected
    values["CALLER_REVIEWED_FINGERPRINT"] = fingerprint_of(values, registry=review)
    return values


def doubles(injected: bool) -> dict[str, Any]:
    if not injected:
        return {}
    return {"credential_factory": Mock(), "cosmos_factory": Mock(), "http": AsyncMock()}


@pytest.mark.parametrize("injected", [False, True], ids=["selected", "doubles"])
@pytest.mark.parametrize("selected,override", [(None, V2), ("legacy", V2), ("v2", LEGACY)])
def test_registry_override_cannot_switch_a_release(monkeypatch, selected, override, injected):
    values = release(selected, override)
    clients = Mock(side_effect=AssertionError("opened clients"))
    monkeypatch.setattr("management_app.live.AzureClients", clients)
    with pytest.raises(StartupError, match="^settings_invalid$"):
        asyncio.run(
            build_live_management(load(monkeypatch, values), registry=override, **doubles(injected))
        )
    clients.assert_not_called()


@pytest.mark.parametrize("injected", [False, True], ids=["selected", "doubles"])
@pytest.mark.parametrize(
    "selected,override,expected",
    [
        (None, None, LEGACY),
        (None, LEGACY, LEGACY),
        ("legacy", None, LEGACY),
        ("legacy", LEGACY, LEGACY),
        ("v2", None, V2),
        ("v2", V2, V2),
    ],
)
def test_a_matching_registry_composes_the_frozen_release(
    monkeypatch, selected, override, expected, injected
):
    values = release(selected, expected)
    composed = []

    async def create_managed_app(settings: Settings, *, registry: Any, **_: Any) -> Any:
        composed.append(registry)
        raise StartupError("store_unavailable")

    clients = Mock(return_value=AsyncMock())
    monkeypatch.setattr("management_app.live.AzureClients", clients)
    monkeypatch.setattr("management_app.live.build_resources", Mock())
    monkeypatch.setattr("management_app.management_app.create_managed_app", create_managed_app)
    with pytest.raises(StartupError, match="^store_unavailable$"):
        asyncio.run(
            build_live_management(load(monkeypatch, values), registry=override, **doubles(injected))
        )
    assert composed == [expected]
    clients.assert_called_once()


def test_no_selection_starts_todays_test_page(monkeypatch):
    from management_app import start

    values = complete() | INT_SHELL
    del values["CALLER_MANAGEMENT_SHELL"]
    load(monkeypatch, values)
    monkeypatch.setenv("REFLEX_WEB_WORKDIR", "unused")
    monkeypatch.setenv(start.PREPARED, "")
    prepare, execv = Mock(), Mock()
    monkeypatch.setattr(start, "prepare_frontend", prepare)
    monkeypatch.setattr(start, "apply", lambda: 0)
    monkeypatch.setattr(start, "_active_identity", lambda *_: "synthetic")
    monkeypatch.setattr(start.os, "execv", execv)
    start.main()
    prepare.assert_called_once_with(LEGACY, drafts=False)
    execv.assert_called_once()
    assert_published_console(export_app(registry=prepare.call_args.args[0])._unevaluated_pages)


@pytest.mark.parametrize(
    "change",
    [
        {"CALLER_MODE": "local"},
        {"CALLER_MANAGEMENT_SHELL": ""},
        {"CALLER_MANAGEMENT_SHELL": "V2"},
        {"CALLER_MANAGEMENT_SHELL": " v2"},
        {"CALLER_MANAGEMENT_SHELL": "private-invalid-value"},
        {"CALLER_ENVIRONMENT_CODE": "TST"},
        {"CALLER_ENVIRONMENT_CODE": "DEV"},
        {"CALLER_ENVIRONMENT_CODE": "PRD"},
    ],
)
def test_invalid_shell_refuses_start_before_export_or_server(monkeypatch, capsys, change):
    from management_app import start

    load(monkeypatch, complete() | INT_SHELL | change)
    monkeypatch.setenv("REFLEX_WEB_WORKDIR", "unused")
    prepare = Mock()
    monkeypatch.setattr(start, "prepare_frontend", prepare)
    monkeypatch.setattr(start.os, "execv", lambda *_: pytest.fail("server started"))
    with pytest.raises(SystemExit) as stopped:
        start.main()
    assert stopped.value.code == 2
    assert capsys.readouterr().err == "settings_invalid\n"
    prepare.assert_not_called()


@pytest.mark.parametrize(
    "labels,v2_error",
    [
        ({}, "settings_missing"),
        (DISPLAY, None),
        ({"CALLER_TENANT_DISPLAY_NAME": "bad\nlabel"}, "settings_missing"),
        (DISPLAY | {"CALLER_ENVIRONMENT_CODE": " "}, "settings_missing"),
        (DISPLAY | {"CALLER_TENANT_DISPLAY_NAME": "bad\nlabel"}, "settings_invalid"),
    ],
)
def test_legacy_release_ignores_shell_settings_on_upgrade_and_rollback(
    monkeypatch, labels, v2_error
):
    for name in ("CALLER_RECORDING_ACCOUNT", "CALLER_RECORDING_ENVIRONMENT"):
        monkeypatch.delenv(name, raising=False)
    values = complete() | labels | {"CALLER_REVIEWED_FINGERPRINT": UNBOUND_FINGERPRINT}
    settings = load(monkeypatch, values)
    assert settings.live().display is None
    assert fingerprint_of(values) == UNBOUND_FINGERPRINT
    settings.require_fingerprint(reviewed_fingerprint(settings.live()))
    assert_published_console(export_app()._unevaluated_pages)
    if v2_error:
        with pytest.raises(StartupError, match=f"^{v2_error}$"):
            settings.live(registry=V2)


@pytest.mark.parametrize("code", ["TST", "INT", "DEV", "PRD"])
def test_rollback_restores_the_export_and_requires_the_legacy_review(monkeypatch, code):
    for name in ("CALLER_RECORDING_ACCOUNT", "CALLER_RECORDING_ENVIRONMENT"):
        monkeypatch.delenv(name, raising=False)
    legacy = complete() | {"CALLER_REVIEWED_FINGERPRINT": UNBOUND_FINGERPRINT}
    load(monkeypatch, legacy)
    baseline = export_app()._unevaluated_pages
    assert_published_console(baseline)

    candidate = legacy | DISPLAY | {"CALLER_ENVIRONMENT_CODE": code}
    settings = load(monkeypatch, candidate)
    with pytest.raises(StartupError, match="^fingerprint_mismatch$"):
        settings.require_fingerprint(reviewed_fingerprint(settings.live(registry=V2)))
    candidate["CALLER_REVIEWED_FINGERPRINT"] = fingerprint_of(candidate, registry=V2)
    settings = load(monkeypatch, candidate)
    settings.require_fingerprint(reviewed_fingerprint(settings.live(registry=V2)))
    upgraded = export_app(registry=V2)._unevaluated_pages
    assert "channels" in upgraded
    lab = str(upgraded["test"].component().render())
    assert "Behind the scenes" in lab and "Start published test" not in lab
    with pytest.raises(StartupError, match="^fingerprint_mismatch$"):
        settings.require_fingerprint(reviewed_fingerprint(settings.live()))

    restored = load(monkeypatch, legacy)
    restored.require_fingerprint(reviewed_fingerprint(restored.live()))
    pages = export_app()._unevaluated_pages
    assert_published_console(pages)
    assert [(path, page.title) for path, page in pages.items()] == [
        (path, page.title) for path, page in baseline.items()
    ]
    assert "settings" in pages and "channels" not in pages


def test_only_a_bound_recording_store_changes_the_reviewed_manifest(monkeypatch) -> None:
    for name in ("CALLER_RECORDING_ACCOUNT", "CALLER_RECORDING_ENVIRONMENT"):
        monkeypatch.delenv(name, raising=False)
    values = complete() | {"CALLER_REVIEWED_FINGERPRINT": UNBOUND_FINGERPRINT}
    unbound = load(monkeypatch, values)
    assert unbound.live().recording_endpoint is None
    assert fingerprint_of(values) == UNBOUND_FINGERPRINT
    unbound.require_fingerprint(reviewed_fingerprint(unbound.live()))
    values.update(CALLER_RECORDING_ACCOUNT="synthetic123", CALLER_RECORDING_ENVIRONMENT="int")
    values["CALLER_REVIEWED_FINGERPRINT"] = fingerprint_of(values)
    settings = load(monkeypatch, values)
    live = settings.live()
    assert live.recording_endpoint == "https://synthetic123.blob.core.windows.net"
    assert live.recording_environment == "int"
    settings.require_fingerprint(reviewed_fingerprint(live))
    for change in (
        {"CALLER_RECORDING_ACCOUNT": "synthetic456"},
        {"CALLER_RECORDING_ENVIRONMENT": "tst"},
        {"CALLER_RECORDING_ACCOUNT": "", "CALLER_RECORDING_ENVIRONMENT": ""},
    ):
        changed = load(monkeypatch, values | change)
        with pytest.raises(StartupError, match="^fingerprint_mismatch$"):
            changed.require_fingerprint(reviewed_fingerprint(changed.live()))


def test_the_vault_for_keys_of_tools_needs_its_own_review(monkeypatch):
    values = complete() | INT_SHELL | MCP_SERVERS
    values["CALLER_REVIEWED_FINGERPRINT"] = fingerprint_of(values, registry=V2)
    clients = Mock()
    monkeypatch.setattr("management_app.live.AzureClients", clients)
    with pytest.raises(StartupError, match="^fingerprint_mismatch$"):
        asyncio.run(build_live_management(load(monkeypatch, values | TOOL_KEYS)))
    clients.assert_not_called()


@pytest.mark.parametrize(
    ("environment", "account", "reason"),
    [
        ("int", "", "settings_missing"),
        ("", "synthetic123", "settings_missing"),
        ("unknown", "synthetic123", "settings_invalid"),
        ("int", "https://example.invalid", "settings_invalid"),
        ("int", "Bad-Account", "settings_invalid"),
        ("int", "a" * 25, "settings_invalid"),
        ("int", "ab", "settings_invalid"),
    ],
)
def test_bad_store_cannot_be_reviewed_or_started(monkeypatch, environment, account, reason):
    values = {
        **complete(),
        "CALLER_RECORDING_ENVIRONMENT": environment,
        "CALLER_RECORDING_ACCOUNT": account,
    }
    with pytest.raises(StartupError, match=f"^{reason}$"):
        fingerprint_of(values)
    clients = Mock()
    monkeypatch.setattr("management_app.live.AzureClients", clients)
    with pytest.raises(StartupError, match=f"^{reason}$"):
        asyncio.run(build_live_management(load(monkeypatch, values)))
    clients.assert_not_called()
    monkeypatch.delenv("CALLER_RECORDING_ACCOUNT")
    monkeypatch.delenv("CALLER_RECORDING_ENVIRONMENT")
    assert reviewed_fingerprint(load(monkeypatch, complete()).live()) == UNBOUND_FINGERPRINT


@pytest.mark.parametrize("name", ["CALLER_EVALUATION_STORAGE", "CALLER_NOTIFICATION_STORAGE"])
def test_only_a_valid_optional_storage_starts(monkeypatch, name) -> None:
    assert fingerprint_of(complete()) == UNBOUND_FINGERPRINT
    assert fingerprint_of(complete() | EVALUATION) != UNBOUND_FINGERPRINT
    clients = Mock()
    monkeypatch.setattr("management_app.live.AzureClients", clients)
    settings = load(monkeypatch, complete() | {name: "on"})
    with pytest.raises(StartupError, match="^settings_invalid$"):
        asyncio.run(build_live_management(settings))
    clients.assert_not_called()


def test_a_required_approval_that_cannot_work_opens_no_client(monkeypatch) -> None:
    clients = Mock()
    monkeypatch.setattr("management_app.live.AzureClients", clients)
    for change, code in ((REQUIRED, "role"), (APPROVER | REQUIRED, "drafts")):
        settings = load(monkeypatch, complete() | INT_SHELL | change)
        with pytest.raises(StartupError, match=f"^approval_needs_{code}$"):
            asyncio.run(build_live_management(settings))
    clients.assert_not_called()


def test_live_mode_returns_the_composing_application(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CALLER_MODE", "live")
    application = create_app_from_environment()
    assert isinstance(application.__wrapped__.__wrapped__, LiveManagementApplication)


def test_live_mode_takes_the_scheme_from_the_ingress(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []

    async def inner(scope: Any, receive: Any, send: Any) -> None:
        seen.append(scope["scheme"])

    monkeypatch.setenv("CALLER_MODE", "live")
    monkeypatch.setattr("management_app.live.LiveManagementApplication", lambda settings: inner)
    application = create_app_from_environment()
    for kind, scheme in (("http", "http"), ("websocket", "ws")):
        scope = {
            "type": kind,
            "scheme": scheme,
            "client": ("100.100.0.7", 41000),
            "headers": [(b"x-forwarded-proto", b"https"), (b"x-forwarded-for", b"203.0.113.9")],
        }
        asyncio.run(application(scope, None, None))
    assert seen == ["https", "wss"]


def test_the_image_provides_a_bun_that_reflex_accepts() -> None:
    dockerfile = (Path(__file__).parents[2] / "Dockerfile").read_text(encoding="utf-8")
    pinned = re.search(r"^COPY --from=oven/bun:([\d.]+)-alpine@sha256:", dockerfile, re.MULTILINE)
    assert pinned
    # An older Bun makes `reflex init` download its own again.
    assert Version(pinned[1]) >= Version(constants.Bun.MIN_VERSION)


def test_the_image_starts_the_factory_entrypoint_through_the_start_script() -> None:
    root = Path(__file__).parents[2]
    dockerfile = (root / "Dockerfile").read_text(encoding="utf-8")
    assert "management_app.start" in dockerfile
    script = (root / "management_app" / "start.py").read_text(encoding="utf-8")
    assert "management_app.management_app:create_app_from_environment" in script
    assert '"--factory"' in script
