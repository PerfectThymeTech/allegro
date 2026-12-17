"""Run both application commands against isolated SDK clients."""

import asyncio
import json
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from evaluation import main


@pytest.fixture
def clients(monkeypatch, signing_key):
    public = signing_key.public_key().public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo)
    for name, value in {
        "AZURE_CLIENT_ID": "11111111-1111-4111-8111-111111111111",
        "EVALUATION_ENVIRONMENT": "test",
        "EVALUATION_TENANT": "tenant",
        "EVALUATION_COSMOS_ENDPOINT": "https://test.documents.azure.com:443/",
        "EVALUATION_DATABASE": "test",
        "EVALUATION_BLOB_ENDPOINT": "https://test.blob.core.windows.net/",
        "EVALUATION_ISSUER": "https://management",
        "EVALUATION_AUDIENCE": "https://evaluation",
        "EVALUATION_TESTER_ROLE": "Tester",
        "EVALUATION_VERIFICATION_KEYS": json.dumps({"current": public.decode()}),
        "EVALUATION_CATALOGUE": json.dumps(
            {"version": "v1", "scenarios": ["hours"], "agents": ["shop"], "communities": []}
        ),
    }.items():
        monkeypatch.setenv(name, value)
    credential, cosmos, blob = MagicMock(), MagicMock(), MagicMock()
    for name, client in (
        ("ManagedIdentityCredential", credential),
        ("CosmosClient", cosmos),
        ("ContainerClient", blob),
    ):
        client.close = AsyncMock()
        monkeypatch.setattr(main, name, MagicMock(return_value=client))
    cosmos.__aenter__.return_value = cosmos
    container = cosmos.get_database_client.return_value.get_container_client.return_value
    container.read = AsyncMock(return_value={"id": "container"})
    blob.get_container_properties = AsyncMock(return_value={})
    return credential, cosmos, blob, container


@pytest.mark.parametrize(
    "name",
    [
        "AZURE_CLIENT_ID",
        "EVALUATION_COSMOS_ENDPOINT",
        "EVALUATION_BLOB_ENDPOINT",
        "EVALUATION_VERIFICATION_KEYS",
        "EVALUATION_CATALOGUE",
        "EVALUATION_DATABASE",
    ],
)
def test_fail_closed_before_startup(clients, monkeypatch, name, capsys):
    monkeypatch.setenv(name, "invalid/?private-value")
    assert asyncio.run(main.run("api")) == 1
    main.ManagedIdentityCredential.assert_not_called()
    assert "private-value" not in str(capsys.readouterr())


def test_service_probes_and_shutdown(clients, monkeypatch):
    credential, cosmos, blob, _ = clients

    async def serve(app):
        async with (
            app.router.lifespan_context(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="https://evaluation"
            ) as client,
        ):
            assert (await client.get("/readyz")).status_code == 200
            blob.get_container_properties.side_effect = TimeoutError()
            assert (await client.get("/readyz")).status_code == 503
            assert (await client.get("/healthz")).status_code == 200

    monkeypatch.setattr(main, "serve", serve)
    assert asyncio.run(main.run("api")) == 0
    cosmos.__aenter__.assert_awaited_once()
    cosmos.__aexit__.assert_awaited_once()
    for client in (credential, blob):
        client.close.assert_awaited_once()


def test_purge_reports_failure_then_restarts_without_api(clients, monkeypatch):
    _, cosmos, blob, container = clients
    monkeypatch.setattr(main, "serve", AsyncMock())
    monkeypatch.delenv("EVALUATION_CATALOGUE")
    container.query_items.side_effect = TimeoutError()
    assert asyncio.run(main.run("purge")) == 1
    container.query_items.side_effect = None
    assert asyncio.run(main.run("purge")) == 0
    main.serve.assert_not_called()
    assert cosmos.__aenter__.await_count == cosmos.__aexit__.await_count == 2
    assert blob.close.await_count == 2
