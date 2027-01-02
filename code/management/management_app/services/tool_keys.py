"""Enter, replace, delete and list the keys of MCP servers, one secret in the vault for each.

The name of a secret comes from the address of its server, and its value repeats the address, so a
key belongs to one address. No key leaves this module except in the value that `read` returns.
"""

import asyncio
import json
import re
from datetime import UTC, datetime
from typing import Literal, Protocol, Self
from uuid import uuid4

from pydantic import Field, SecretStr, field_validator, model_validator

from management_app.adapters.tool_keys import CHANGE_SECONDS, ToolKeyVault
from management_app.models.capabilities import (
    ConfigurationModel,
    Name,
    public_destination,
    server_identifier,
)
from management_app.observability import Telemetry
from management_app.services.audit import AuditRecord
from management_app.services.capability_gateway import McpProblem

SUFFIX = "-key"
# Long enough that an ordinary answer of a server doesn't contain it by chance.
KEY = re.compile(r"[!-~][ -~]{6,4094}[!-~]")
HEADER = re.compile(r"[A-Za-z0-9-]{1,64}")
REFUSED_HEADERS = re.compile(
    r"host|cookie|connection|keep-alive|te|trailer|upgrade|expect|transfer-encoding|range|via"
    r"|forwarded|user-agent|origin|referer|last-event-id"
    r"|(?:content-|accept|proxy-|sec-|if-|x-forwarded-|mcp-).*",
    re.IGNORECASE,
)


class KeyAddress(ConfigurationModel):
    address: str

    @field_validator("address")
    @classmethod
    def check_address(cls, value: str) -> str:
        try:
            if len(value) <= 2048:
                return public_destination(value)
        except ValueError:
            pass
        raise McpProblem("mcp_address_refused")


class Key(KeyAddress):
    header: str
    secret: SecretStr
    server: Name

    @field_validator("header")
    @classmethod
    def check_header(cls, value: str) -> str:
        if not HEADER.fullmatch(value) or REFUSED_HEADERS.fullmatch(value):
            raise McpProblem("mcp_header_refused")
        return value

    @model_validator(mode="after")
    def check_secret(self) -> Self:
        secret = self.secret.get_secret_value()
        if not KEY.fullmatch(secret) or any(
            secret in shown for shown in (self.server, self.address, self.header)
        ):
            raise ValueError("invalid_key")
        return self


class KeyEntry(Key):
    replace: bool


class KeyDelete(KeyAddress):
    version: str | None = Field(default=None, max_length=128)


class StoredKey(Key):
    by: str
    at: str


class AuditPort(Protocol):
    async def record(self, record: AuditRecord) -> bool: ...


def stored_key(value: str) -> StoredKey | None:
    try:
        return StoredKey.model_validate_json(value)
    except ValueError, McpProblem:
        return None


class ToolKeys:
    def __init__(self, *, vault: ToolKeyVault, audit: AuditPort, telemetry: Telemetry) -> None:
        self._vault, self._audit, self._telemetry = vault, audit, telemetry
        self._lock = asyncio.Lock()
        self._running: set[asyncio.Task[dict[str, str]]] = set()

    async def read(self, address: str) -> StoredKey | None:
        found = await self._vault.read(server_identifier(address) + SUFFIX)
        key = stored_key(found[1]) if found else None
        return key if key and key.address == address else None

    async def list(self) -> list[dict[str, str]]:
        keys = []
        for name in await self._vault.names():
            found = await self._vault.read(name)
            if found and (key := stored_key(found[1])):
                keys.append({"keyName": name, "server": key.server, "by": key.by, "at": key.at})
        return keys

    async def change(
        self, asked: KeyEntry | KeyDelete, *, actor: str, by: str, correlation: str
    ) -> dict[str, str]:
        """A change that has started goes on, even if nobody waits for it any more."""
        task = asyncio.create_task(self._change(asked, actor, by, correlation))
        self._running.add(task)
        task.add_done_callback(self._running.discard)
        return await asyncio.shield(task)

    async def _change(
        self, asked: KeyEntry | KeyDelete, actor: str, by: str, correlation: str
    ) -> dict[str, str]:
        server = server_identifier(asked.address)
        name = server + SUFFIX
        action: Literal["tool-key.enter", "tool-key.replace", "tool-key.delete"]
        changed: list[Literal["header", "secret"]] | None = None
        async with asyncio.timeout(CHANGE_SECONDS) as limit, self._lock:
            found = await self._vault.read(name)
            if isinstance(asked, KeyDelete):
                if not found or asked.version not in {None, found[0]}:
                    return {}
                action = "tool-key.delete"
            elif old := stored_key(found[1]) if found else None:
                if not asked.replace:
                    raise McpProblem("mcp_key_exists")
                action = "tool-key.replace"
                changed = ["secret"] if old.header == asked.header else ["header", "secret"]
            else:
                action = "tool-key.enter"

            async def record(
                outcome: Literal["success", "error"],
                reason: Literal["key_change_started", "key_change_done", "dependency_unavailable"],
            ) -> None:
                await self._audit.record(
                    AuditRecord(
                        id="audit-" + uuid4().hex,
                        timestamp=datetime.now(UTC),
                        action=action,
                        outcome=outcome,
                        actor_ref=actor,
                        revision_id=None,
                        correlation_id=correlation,
                        reason_code=reason,
                        serverId=server,
                        changedFields=changed,
                    )
                )

            await record("success", "key_change_started")
            done = False
            try:
                result = await self._store(name, asked, by)
                done = True
            finally:
                # The record has a limit of its own, and a change that is done isn't cut off here.
                if not limit.expired():
                    limit.reschedule(None)
                try:
                    if done:
                        await record("success", "key_change_done")
                    else:
                        await record("error", "dependency_unavailable")
                except Exception:
                    self._telemetry.event(
                        "tool_key.audit",
                        "failure",
                        correlation_id=correlation,
                        reason="dependency_unavailable",
                        fields={"server_id": server},
                    )
            return result

    async def _store(self, name: str, asked: KeyEntry | KeyDelete, by: str) -> dict[str, str]:
        if isinstance(asked, KeyDelete):
            await self._vault.disable(name)
            await self._vault.delete(name)
            return {}
        at = datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
        shown = {"by": by, "at": at}
        value = asked.model_dump(include={"address", "header", "server"}) | shown
        value["secret"] = asked.secret.get_secret_value()
        version = await self._vault.write(name, json.dumps(value))
        await self._vault.disable(name, keep=version)
        return {"version": version} | shown
