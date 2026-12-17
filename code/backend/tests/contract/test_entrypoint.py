"""The container entrypoint: local mode stays health-only, live mode refuses with one code."""

from pathlib import Path
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from caller_runtime.entrypoint import create_app_from_environment
from caller_runtime.live import build_live_runtime
from caller_runtime.settings import StartupError
from tests.unit.test_live_settings import complete, load

LIVE_NAMES = (
    "CALLER_REVIEW_REFERENCE",
    "CALLER_COSMOS_ENDPOINT",
    "CALLER_MANAGEMENT_ENDPOINT",
    "CALLER_TEXT_ENDPOINT",
    "CALLER_PERMIT_VERIFICATION_KEYS",
    "CALLER_TENANT_ID",
)


def test_local_mode_keeps_the_health_only_app(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CALLER_MODE", raising=False)
    monkeypatch.setenv("CALLER_TEST_RECORDING_ENABLED", "true")
    with TestClient(create_app_from_environment()) as client:
        assert client.get("/healthz").json()["mode"] == "local"
        assert client.get("/readyz").status_code == 200
        assert client.post("/v1/conversations/text").status_code == 404


def test_recording_requires_explicit_enablement_and_an_int_store(monkeypatch) -> None:
    for name in ("RECORDING_ACCOUNT", "RECORDING_ENVIRONMENT", "TEST_RECORDING_ENABLED"):
        monkeypatch.delenv(f"CALLER_{name}", raising=False)
    unbound = load(monkeypatch, complete()).live()
    assert not unbound.test_recording_enabled and unbound.recording_endpoint is None
    monkeypatch.setenv("CALLER_RECORDING_ACCOUNT", "synthetic123")
    monkeypatch.setenv("CALLER_RECORDING_ENVIRONMENT", "int")
    assert not load(monkeypatch, complete()).live().test_recording_enabled
    for value in ("true", "false"):
        monkeypatch.setenv("CALLER_TEST_RECORDING_ENABLED", value)
        bound = load(monkeypatch, complete()).live()
        assert bound.test_recording_enabled is (value == "true")
        assert bound.recording_environment == "int"
        assert bound.recording_endpoint == "https://synthetic123.blob.core.windows.net"


@pytest.mark.parametrize(
    ("flag", "environment", "account", "reason"),
    [
        ("true", "", "", "settings_missing"),
        ("false", "int", "", "settings_missing"),
        ("false", "", "synthetic123", "settings_missing"),
        ("true", "prd", "synthetic123", "settings_invalid"),
        ("true", "dev", "synthetic123", "settings_invalid"),
        ("false", "unknown", "synthetic123", "settings_invalid"),
        ("1", "int", "synthetic123", "settings_invalid"),
        ("yes", "int", "synthetic123", "settings_invalid"),
        ("true", "int", "https://example.invalid", "settings_invalid"),
        ("false", "int", "a" * 25, "settings_invalid"),
        ("true", "int", "ab", "settings_invalid"),
    ],
)
def test_invalid_recording_settings_refuse_live_start(
    monkeypatch, flag, environment, account, reason
):
    values = {
        **complete(),
        "CALLER_TEST_RECORDING_ENABLED": flag,
        "CALLER_RECORDING_ENVIRONMENT": environment,
        "CALLER_RECORDING_ACCOUNT": account,
    }
    clients = Mock()
    monkeypatch.setattr("caller_runtime.live.AzureClients", clients)
    with pytest.raises(StartupError, match=f"^{reason}$"):
        build_live_runtime(load(monkeypatch, values))
    clients.assert_not_called()
    for name in ("RECORDING_ACCOUNT", "RECORDING_ENVIRONMENT", "TEST_RECORDING_ENABLED"):
        monkeypatch.delenv(f"CALLER_{name}")
    restored = load(monkeypatch, complete()).live()
    assert not restored.test_recording_enabled and restored.recording_endpoint is None


def test_live_mode_without_settings_refuses_with_one_code(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CALLER_MODE", "live")
    for name in LIVE_NAMES:
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(StartupError) as raised:
        create_app_from_environment()
    assert raised.value.code == "settings_missing"


def test_the_image_starts_the_factory_entrypoint() -> None:
    dockerfile = (Path(__file__).parents[2] / "Dockerfile").read_text(encoding="utf-8")
    assert "caller_runtime.entrypoint:create_app_from_environment" in dockerfile
    assert '"--factory"' in dockerfile
    # The ingress terminates TLS; the scheme checks need its X-Forwarded-Proto.
    assert '"--forwarded-allow-ips", "*"' in dockerfile
