"""The Key Vault for keys of tools, through the real client of Azure without a network."""

import asyncio
import json
import re
import time
from types import SimpleNamespace
from typing import Any
from urllib.parse import urlsplit

import pytest
from azure.core.pipeline.transport import AsyncHttpTransport
from azure.core.rest._http_response_impl_async import AsyncHttpResponseImpl

import management_app.adapters.tool_keys as module
from management_app.adapters.tool_keys import ToolKeyVault, ToolKeyVaultError

URI = "https://tools-int.vault.azure.net"
NAME = "mcp-0123456789abcdef0123456789abcdef-key"
MARKED = "marked-key-of-a-tool"  # pragma: allowlist secret


class Credential:
    """Counts the sign-ins; the real client asks for one token and keeps it."""

    async def get_token(self, *scopes: str, **_: Any) -> Any:
        assert scopes == ("https://vault.azure.net/.default",)
        return SimpleNamespace(token="synthetic-token", expires_on=int(time.time()) + 3600)


class FakeVault(AsyncHttpTransport):
    """Answers like Key Vault: versions, disabled and deleted secrets, and its error codes."""

    def __init__(self) -> None:
        self.live: dict[str, list[dict[str, Any]]] = {}
        self.deleted: dict[str, list[dict[str, Any]]] = {}
        self.calls: list[str] = []
        self.bodies: list[dict[str, Any]] = []
        self.fail: dict[str, int] = {}
        self.hang: set[str] = set()
        self.closed = False
        self._count = 0

    def enabled(self, name: str = NAME) -> list[str]:
        return [v["value"] for v in self.live.get(name, []) if v["enabled"]]

    async def open(self) -> None: ...

    async def close(self) -> None:
        self.closed = True

    async def __aexit__(self, *_: Any) -> None:
        await self.close()

    async def sleep(self, duration: float) -> None:
        await asyncio.sleep(0)

    async def send(self, request: Any, **_: Any) -> Any:
        status, body, headers = await self._answer(request)
        response = AsyncHttpResponseImpl(
            request=request,
            internal_response=None,
            status_code=status,
            headers=headers,
            reason="",
            content_type="application/json",
            stream_download_generator=None,
            block_size=4096,
        )
        response._content = json.dumps(body).encode()
        return response

    async def _answer(self, request: Any) -> tuple[int, dict[str, Any], dict[str, str]]:
        if "Authorization" not in request.headers:
            tenant = "https://login.microsoftonline.com/tenant"
            resource = "https://vault.azure.net"
            challenge = " ".join(("Bearer", f'authorization="{tenant}", resource="{resource}"'))
            return 401, {}, {"WWW-Authenticate": challenge}
        assert request.url.startswith(URI + "/")
        path = urlsplit(request.url).path.strip("/").split("/")
        operation = self._operation(request.method, path)
        self.calls.append(operation)
        if operation in self.hang:
            await asyncio.sleep(60)
        if operation in self.fail:
            return self.fail[operation], {"error": {"code": "Synthetic", "message": MARKED}}, {}
        sent = json.loads(request.content) if request.content else {}
        status, body = getattr(self, f"_{operation}")(path, sent)
        return status, body, {}

    @staticmethod
    def _operation(method: str, path: list[str]) -> str:
        if path[0] == "deletedsecrets":
            return "recover" if path[-1] == "recover" else "get_deleted"
        if len(path) == 1:
            return "names"
        if path[-1] == "versions":
            return "versions"
        return {"GET": "get", "PUT": "set", "PATCH": "update", "DELETE": "delete"}[method]

    def _bundle(self, name: str, version: dict[str, Any], *, value: bool = False) -> dict[str, Any]:
        identifier = f"{URI}/secrets/{name}/{version['id']}"
        found = {"id": identifier, "attributes": {"enabled": version["enabled"]}}
        return found | ({"value": version["value"]} if value else {})

    @staticmethod
    def _missing() -> tuple[int, dict[str, Any]]:
        return 404, {"error": {"code": "SecretNotFound", "message": "not found"}}

    def _get(self, path: list[str], _: Any) -> tuple[int, dict[str, Any]]:
        versions = self.live.get(path[1])
        if not versions:
            return self._missing()
        if not versions[-1]["enabled"]:
            inner = {"code": "SecretDisabled"}
            return 403, {"error": {"code": "Forbidden", "message": "off", "innererror": inner}}
        return 200, self._bundle(path[1], versions[-1], value=True)

    def _set(self, path: list[str], sent: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        if path[1] in self.deleted:
            inner = {"code": "ObjectIsDeletedButRecoverable"}
            return 409, {"error": {"code": "Conflict", "message": "deleted", "innererror": inner}}
        self.bodies.append(sent)
        self._count += 1
        version = {"id": f"{self._count:032x}", "value": sent["value"], "enabled": True}
        self.live.setdefault(path[1], []).append(version)
        return 200, self._bundle(path[1], version, value=True)

    def _update(self, path: list[str], sent: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        version = next(v for v in self.live[path[1]] if v["id"] == path[2])
        version["enabled"] = sent["attributes"]["enabled"]
        return 200, self._bundle(path[1], version)

    def _versions(self, path: list[str], _: Any) -> tuple[int, dict[str, Any]]:
        return 200, {"value": [self._bundle(path[1], v) for v in self.live.get(path[1], [])]}

    def _names(self, *_: Any) -> tuple[int, dict[str, Any]]:
        found = [self._bundle(name, versions[-1]) for name, versions in self.live.items()]
        return 200, {"value": found}

    def _delete(self, path: list[str], _: Any) -> tuple[int, dict[str, Any]]:
        if path[1] not in self.live:
            return self._missing()
        self.deleted[path[1]] = self.live.pop(path[1])
        return self._get_deleted(path, _)

    def _get_deleted(self, path: list[str], _: Any) -> tuple[int, dict[str, Any]]:
        bundle = self._bundle(path[1], self.deleted[path[1]][-1])
        return 200, bundle | {"recoveryId": f"{URI}/deletedsecrets/{path[1]}"}

    def _recover(self, path: list[str], _: Any) -> tuple[int, dict[str, Any]]:
        self.live[path[1]] = self.deleted.pop(path[1])
        return 200, self._bundle(path[1], self.live[path[1]][-1])


@pytest.fixture
def remote() -> FakeVault:
    return FakeVault()


@pytest.fixture
def vault(remote: FakeVault) -> ToolKeyVault:
    return ToolKeyVault(URI, Credential(), transport=remote)


def test_a_key_is_written_read_and_listed_without_tags(vault, remote) -> None:
    async def scenario() -> None:
        assert await vault.read(NAME) is None
        version = await vault.write(NAME, MARKED)
        assert re.fullmatch(r"[0-9a-f]{32}", version)
        assert await vault.read(NAME) == (version, MARKED)
        assert await vault.names() == [NAME]

    asyncio.run(scenario())
    assert remote.bodies == [{"value": MARKED}]


def test_disabling_keeps_only_the_named_version(vault, remote) -> None:
    async def scenario() -> None:
        await vault.write(NAME, "first")
        await vault.write(NAME, "second")
        newest = await vault.write(NAME, "third")
        await vault.disable(NAME, keep=newest)
        assert remote.enabled() == ["third"]
        await vault.disable(NAME)
        assert remote.enabled() == []
        # A disabled secret counts as missing, not as a vault that fails.
        assert await vault.read(NAME) is None
        assert await vault.names() == []

    asyncio.run(scenario())


def test_writing_after_a_deletion_never_brings_an_old_key_back(vault, remote) -> None:
    async def scenario() -> None:
        await vault.write(NAME, "old")
        await vault.delete(NAME)
        assert await vault.read(NAME) is None
        # An older release of the console may have deleted it without disabling it.
        assert remote.deleted[NAME][0]["enabled"]
        await vault.write(NAME, "new")
        await vault.delete("mcp-never-there-key")

    asyncio.run(scenario())
    assert remote.enabled() == ["new"]
    order = [call for call in remote.calls if call in {"recover", "update", "set"}]
    assert order == ["set", "set", "recover", "update", "set"]


@pytest.mark.parametrize("status", [403, 429, 500, 503])
def test_a_failing_vault_gives_one_fixed_code_and_reading_has_no_second_try(
    vault, remote, status
) -> None:
    remote.fail = {"get": status}
    with pytest.raises(ToolKeyVaultError, match="^dependency_unavailable$") as failure:
        asyncio.run(vault.read(NAME))
    assert remote.calls == ["get"]
    assert failure.value.__cause__ is None and failure.value.__suppress_context__


@pytest.mark.parametrize(
    ("operation", "run"),
    [
        ("get", lambda vault: vault.read(NAME)),
        ("names", lambda vault: vault.names()),
        ("set", lambda vault: vault.write(NAME, MARKED)),
        ("versions", lambda vault: vault.disable(NAME)),
        ("delete", lambda vault: vault.delete(NAME)),
    ],
)
def test_each_request_ends_with_its_own_limit(vault, remote, monkeypatch, operation, run) -> None:
    assert (module.READ_SECONDS, module.CHANGE_SECONDS) == (2, 30)
    limit = "READ_SECONDS" if operation == "get" else "CHANGE_SECONDS"
    other = "CHANGE_SECONDS" if operation == "get" else "READ_SECONDS"
    monkeypatch.setattr(module, limit, 0.05)
    monkeypatch.setattr(module, other, 50)
    remote.hang = {operation}

    async def scenario() -> None:
        async with asyncio.timeout(10):
            await run(vault)

    with pytest.raises(ToolKeyVaultError):
        asyncio.run(scenario())


def test_closing_closes_the_connection_to_the_vault(vault, remote) -> None:
    asyncio.run(vault.close())
    assert remote.closed
