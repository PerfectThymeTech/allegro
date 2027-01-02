"""The Key Vault that is only for the keys of tools.

Every fault becomes one fixed code, so neither a key nor a detail of the vault reaches a caller.
"""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from azure.core.credentials_async import AsyncTokenCredential
from azure.core.exceptions import HttpResponseError, ResourceExistsError, ResourceNotFoundError
from azure.keyvault.secrets.aio import SecretClient

READ_SECONDS = 2.0
# Recovering a deleted name takes the vault some time.
CHANGE_SECONDS = 30.0


class ToolKeyVaultError(Exception):
    """The vault can't be asked."""


@asynccontextmanager
async def _limited(seconds: float) -> AsyncIterator[None]:
    try:
        async with asyncio.timeout(seconds):
            yield
    except Exception:
        raise ToolKeyVaultError("dependency_unavailable") from None


def _is_disabled(error: HttpResponseError) -> bool:
    inner = getattr(error.error, "innererror", None) or {}
    return error.status_code == 403 and inner.get("code") == "SecretDisabled"


class ToolKeyVault:
    def __init__(self, uri: str, credential: AsyncTokenCredential, **options: Any) -> None:
        self._client = SecretClient(uri, credential, **options)

    async def read(self, name: str) -> tuple[str, str] | None:
        """The version and the value, or None if there is none or it is disabled."""
        async with _limited(READ_SECONDS):
            try:
                found = await self._client.get_secret(name, retry_total=0)
            except ResourceNotFoundError:
                return None
            except HttpResponseError as error:
                if _is_disabled(error):
                    return None
                raise
            return found.properties.version or "", found.value or ""

    async def names(self) -> list[str]:
        async with _limited(CHANGE_SECONDS):
            secrets = self._client.list_properties_of_secrets()
            return [item.name async for item in secrets if item.enabled and item.name]

    async def write(self, name: str, value: str) -> str:
        async with _limited(CHANGE_SECONDS):
            try:
                found = await self._client.set_secret(name, value)
            except ResourceExistsError:
                # Deleted, but not yet gone. No old version may become active again.
                await self._client.recover_deleted_secret(name)
                await self._disable(name)
                found = await self._client.set_secret(name, value)
            return found.properties.version or ""

    async def disable(self, name: str, *, keep: str | None = None) -> None:
        """Disable every version except the one to keep."""
        async with _limited(CHANGE_SECONDS):
            await self._disable(name, keep)

    async def delete(self, name: str) -> None:
        async with _limited(CHANGE_SECONDS):
            try:
                await self._client.delete_secret(name)
            except ResourceNotFoundError:
                return

    async def close(self) -> None:
        await self._client.close()

    async def _disable(self, name: str, keep: str | None = None) -> None:
        async for item in self._client.list_properties_of_secret_versions(name):
            if item.enabled and item.version != keep:
                await self._client.update_secret_properties(name, item.version, enabled=False)
