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


ADDRESS = "https://crm.example.invalid/mcp"
OTHER_KEY = "another-key-of-a-tool"  # pragma: allowlist secret
WHO = {"actor": "editor-1", "by": "Erika Editor", "correlation": "synthetic"}


class Records:
    """An audit store that can fail for the first or the second record of a change."""

    def __init__(self, *, fail: int | None = None) -> None:
        self.kept: list[Any] = []
        self.fail, self.asked = fail, 0

    async def record(self, record: Any) -> bool:
        self.asked += 1
        if self.asked == self.fail:
            raise RuntimeError("audit_store_unavailable")
        self.kept.append(record)
        return True

    def seen(self) -> list[tuple[str, str, str]]:
        return [(r.action, r.outcome, r.reason_code) for r in self.kept]


def entry(secret: str = MARKED, **changes: Any) -> Any:
    from management_app.services.tool_keys import KeyEntry

    body = {"address": ADDRESS, "server": "CRM", "header": "Authorization", "replace": False}
    return KeyEntry.model_validate_json(json.dumps(body | changes | {"secret": secret}))


def removal(version: str | None = None) -> Any:
    from management_app.services.tool_keys import KeyDelete

    return KeyDelete(address=ADDRESS, version=version)


def service(vault: Any, audit: Any = None) -> Any:
    from management_app.observability import Telemetry
    from management_app.services.tool_keys import ToolKeys

    return ToolKeys(
        vault=vault, audit=audit or Records(), telemetry=Telemetry("management", "local")
    )


def key_name() -> str:
    from management_app.models.capabilities import server_identifier

    return server_identifier(ADDRESS) + "-key"


def kept(remote: FakeVault) -> list[str]:
    return [json.loads(value)["secret"] for value in remote.enabled(key_name())]


STARTED, DONE = ("success", "key_change_started"), ("success", "key_change_done")
FAILED = ("error", "dependency_unavailable")


def test_a_key_is_entered_replaced_listed_and_deleted(vault, remote) -> None:
    audit = Records()
    keys = service(vault, audit)

    async def scenario() -> None:
        first = await keys.change(entry(), **WHO)
        assert first.keys() == {"version", "by", "at"} and first["by"] == "Erika Editor"
        second = await keys.change(entry(OTHER_KEY, header="X-Key", replace=True), **WHO)
        assert second["version"] != first["version"] and kept(remote) == [OTHER_KEY]
        listed = {"keyName": key_name(), "server": "CRM", "by": "Erika Editor", "at": second["at"]}
        assert await keys.list() == [listed]
        await keys.change(removal(), **WHO)
        await keys.change(removal(), **WHO)
        assert await keys.list() == []

    asyncio.run(scenario())
    actions = ("tool-key.enter", "tool-key.replace", "tool-key.delete")
    assert audit.seen() == [(action, *end) for action in actions for end in (STARTED, DONE)]
    assert [r.changed_fields for r in audit.kept] == [
        *(None, None),
        *(["header", "secret"], ["header", "secret"]),
        *(None, None),
    ]
    assert {(r.actor_ref, r.server_id) for r in audit.kept} == {("editor-1", key_name()[:-4])}
    texts = repr(audit.kept) + "".join(r.model_dump_json(by_alias=True) for r in audit.kept)
    assert MARKED not in texts and OTHER_KEY not in texts and "X-Key" not in texts
    assert all(body.keys() == {"value"} for body in remote.bodies)


def test_an_entered_key_hides_itself_when_printed() -> None:
    shown = entry()
    assert MARKED not in f"{shown!r} {shown} {shown.model_dump()} {shown.model_dump_json()}"


@pytest.mark.parametrize("version", ["first", "second"])
def test_cancel_deletes_only_the_key_that_was_entered_there(vault, remote, version) -> None:
    keys = service(vault)

    async def scenario() -> None:
        first = await keys.change(entry(), **WHO)
        second = await keys.change(entry(OTHER_KEY, replace=True), **WHO)
        asked = {"first": first, "second": second}[version]
        await keys.change(removal(asked["version"]), **WHO)

    asyncio.run(scenario())
    assert kept(remote) == ([OTHER_KEY] if version == "first" else [])


def test_without_the_first_record_nothing_changes(vault, remote) -> None:
    async def scenario() -> None:
        with pytest.raises(RuntimeError):
            await service(vault, Records(fail=1)).change(entry(), **WHO)
        assert "set" not in remote.calls
        await service(vault).change(entry(), **WHO)
        for change in (
            lambda keys: keys.change(entry(OTHER_KEY, replace=True), **WHO),
            lambda keys: keys.change(removal(), **WHO),
        ):
            with pytest.raises(RuntimeError):
                await change(service(vault, Records(fail=1)))

    asyncio.run(scenario())
    assert kept(remote) == [MARKED] and remote.calls.count("set") == 1


def test_if_the_second_record_fails_the_change_stays_and_an_event_reports_it(
    vault, remote, caplog
) -> None:
    keys = service(vault, Records(fail=2))
    with caplog.at_level("INFO"):
        asyncio.run(keys.change(entry(), **WHO))
    assert kept(remote) == [MARKED]
    [event] = keys._telemetry.events
    assert (event["event"], event["outcome"]) == ("tool_key.audit", "failure")
    assert event["reason_code"] == "dependency_unavailable"
    assert event["server_id"] == key_name()[:-4] and MARKED not in caplog.text


@pytest.mark.parametrize(
    ("step", "left"),
    [
        ("get", [MARKED]),
        ("set", [MARKED]),
        ("versions", [MARKED, OTHER_KEY]),
        ("update", [MARKED, OTHER_KEY]),
    ],
)
def test_the_vault_fails_at_a_step_of_a_replacement(vault, remote, step, left) -> None:
    audit = Records()

    async def scenario() -> None:
        await service(vault).change(entry(), **WHO)
        remote.fail = {step: 403}
        with pytest.raises(ToolKeyVaultError):
            await service(vault, audit).change(entry(OTHER_KEY, replace=True), **WHO)
        assert kept(remote) == left
        remote.fail = {}
        # The next change disables what was left.
        await service(vault).change(entry("the-third-key", replace=True), **WHO)
        assert kept(remote) == ["the-third-key"]

    asyncio.run(scenario())
    replace = "tool-key.replace"
    assert audit.seen() == ([] if step == "get" else [(replace, *STARTED), (replace, *FAILED)])


@pytest.mark.parametrize(
    ("step", "left"),
    [("get", [MARKED]), ("versions", [MARKED]), ("update", [MARKED]), ("delete", [])],
)
def test_the_vault_fails_at_a_step_of_a_deletion(vault, remote, step, left) -> None:
    audit = Records()

    async def scenario() -> None:
        keys = service(vault, audit)
        await service(vault).change(entry(), **WHO)
        remote.fail = {step: 403}
        with pytest.raises(ToolKeyVaultError):
            await keys.change(removal(), **WHO)
        remote.fail = {}
        # If only the last step failed, the key is already disabled and counts as missing.
        assert kept(remote) == left and len(await keys.list()) == len(left)

    asyncio.run(scenario())
    delete = "tool-key.delete"
    assert audit.seen() == ([] if step == "get" else [(delete, *STARTED), (delete, *FAILED)])


def test_a_change_goes_on_if_the_page_stops_waiting(vault, remote) -> None:
    audit = Records()
    keys = service(vault, audit)

    async def scenario() -> None:
        await keys.change(entry(), **WHO)
        written, go = asyncio.Event(), asyncio.Event()
        disable = vault.disable

        async def waiting(name: str, *, keep: str | None = None) -> None:
            written.set()
            await go.wait()
            await disable(name, keep=keep)

        vault.disable = waiting
        page = asyncio.create_task(keys.change(entry(OTHER_KEY, replace=True), **WHO))
        await written.wait()
        page.cancel()
        with pytest.raises(asyncio.CancelledError):
            await page
        assert kept(remote) == [MARKED, OTHER_KEY]
        go.set()
        await asyncio.gather(*keys._running)

    asyncio.run(scenario())
    assert kept(remote) == [OTHER_KEY]
    assert audit.seen()[-1] == ("tool-key.replace", *DONE)


def test_a_change_that_runs_out_of_time_is_recorded_and_the_next_one_cleans_up(
    vault, remote, monkeypatch
) -> None:
    import management_app.services.tool_keys as changes

    assert changes.CHANGE_SECONDS == 30
    audit = Records()
    keys = service(vault, audit)

    async def scenario() -> None:
        await keys.change(entry(), **WHO)
        remote.hang = {"versions"}
        monkeypatch.setattr(changes, "CHANGE_SECONDS", 0.2)
        with pytest.raises(TimeoutError):
            await keys.change(entry(OTHER_KEY, replace=True), **WHO)
        assert kept(remote) == [MARKED, OTHER_KEY]
        assert audit.seen()[-1] == ("tool-key.replace", *FAILED)
        remote.hang = set()
        monkeypatch.setattr(changes, "CHANGE_SECONDS", 30)
        await keys.change(entry("the-third-key", replace=True), **WHO)
        assert kept(remote) == ["the-third-key"]

    asyncio.run(scenario())


def test_changes_at_the_same_time_run_one_after_the_other(vault, remote) -> None:
    audit = Records()
    keys = service(vault, audit)

    async def scenario() -> None:
        first = await keys.change(entry(), **WHO)
        await asyncio.gather(
            keys.change(entry(OTHER_KEY, replace=True), **WHO),
            keys.change(removal(first["version"]), **WHO),
            keys.change(entry("the-third-key", replace=True), **WHO),
        )
        assert kept(remote) == ["the-third-key"]
        await asyncio.gather(keys.change(removal(), **WHO), keys.change(entry(replace=True), **WHO))

    asyncio.run(scenario())
    assert kept(remote) == [MARKED]
    # Each change ends before the next one starts.
    assert [end for _, *end in audit.seen()] == [list(STARTED), list(DONE)] * (len(audit.kept) // 2)
    assert remote.calls.count("recover") == 1


def test_a_secret_in_another_form_or_for_another_address_is_no_key(vault, remote) -> None:
    keys = service(vault)

    async def scenario() -> None:
        good = {"address": ADDRESS, "header": "X-Key", "secret": MARKED, "server": "CRM"}
        good |= {"by": "Erika Editor", "at": "2027-01-02T10:00:00Z"}
        await vault.write(key_name(), json.dumps(good))
        found = await keys.read(ADDRESS)
        assert found is not None and found.secret.get_secret_value() == MARKED
        for broken in (
            "no json",
            json.dumps(good | {"address": ADDRESS + "/other"}),
            json.dumps(good | {"header": "Host"}),
            json.dumps(good | {"secret": "short"}),  # pragma: allowlist secret
            json.dumps({key: value for key, value in good.items() if key != "by"}),
        ):
            await vault.write(key_name(), broken)
            assert await keys.read(ADDRESS) is None

    asyncio.run(scenario())


def test_the_event_of_a_lost_record_has_only_the_code_and_the_server() -> None:
    from management_app.observability import Telemetry

    telemetry, good = Telemetry("management", "local"), {"server_id": key_name()[:-4]}
    lost = "dependency_unavailable"
    for outcome, reason, fields in (
        ("failure", lost, {"server_id": ADDRESS}),
        ("failure", lost, good | {"more": "text"}),
        ("failure", lost, None),
        ("failure", MARKED, good),
        ("success", lost, good),
    ):
        with pytest.raises(ValueError, match="^unsafe_"):
            telemetry.event("tool_key.audit", outcome, reason=reason, fields=fields)
    assert not telemetry.events
