"""Refreshes the published configuration from management over HTTPS with a workload token.

The endpoint must be a bare HTTPS origin; redirects, environment proxies and credentials in the URL
are refused. Responses are capped at 512 KiB, parsed with duplicate-key rejection and installed
into the `RevisionCache` only if its policy hash verifies. `If-None-Match` makes an unchanged
revision a validated 304. Refresh is rate-limited to once per 30 s unless `require_current` is set,
and a failure returns False and counts a dependency failure; the cache is ordinary configuration,
never the authority for permissions.

`read` fetches the content that the permit of one test names. It never touches the cache, and any
difference from the permit's id or fingerprint returns None, so the session is refused.
"""

import asyncio
import json
import time
from collections.abc import Callable
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

import httpx

from caller_runtime.adapters.strict_json import unique_object
from caller_runtime.domain.configuration import RevisionCache, RevisionSnapshot
from caller_runtime.domain.conversation import NamedRevision
from caller_runtime.domain.ports import CredentialPort
from caller_runtime.metrics import RuntimeMetrics


class ConfigurationClient:
    def __init__(
        self,
        *,
        endpoint: str,
        audience: str,
        credential: CredentialPort,
        cache: RevisionCache,
        transport: httpx.AsyncBaseTransport | None = None,
        monotonic: Callable[[], float] = time.monotonic,
        metrics: RuntimeMetrics | None = None,
    ) -> None:
        try:
            parts = urlsplit(endpoint)
            if (
                parts.scheme != "https"
                or not parts.hostname
                or parts.username is not None
                or parts.password is not None
                or parts.path not in {"", "/"}
                or parts.query
                or parts.fragment
                or parts.port not in {None, 443}
                or "\\" in endpoint
                or any(ord(character) < 33 for character in endpoint)
                or credential is None
                or not isinstance(cache, RevisionCache)
            ):
                raise ValueError("invalid_configuration_origin")
            self._audience = str(UUID(audience))
        except ValueError, TypeError:
            raise ValueError("invalid_configuration_client") from None
        self._url = endpoint.rstrip("/") + "/v2/runtime/configuration"
        self._named_url = endpoint.rstrip("/") + "/v2/runtime/test-revisions/"
        self._credential, self._transport, self._cache = credential, transport, cache
        self._monotonic, self._metrics = monotonic, metrics
        self._due = float("-inf")
        self._last_ok = False
        self._lock = asyncio.Lock()

    @property
    def cache(self) -> RevisionCache:
        return self._cache

    async def _headers(self, remaining: float) -> dict[str, str]:
        token = await self._credential.get_token(f"api://{self._audience}/.default")
        if token.expires_on <= time.time() + remaining:
            # A token that dies mid-request would fail after the work is half done.
            raise ValueError("configuration_token_not_current")
        return {"Authorization": "Bearer " + token.token}

    def _client(self, remaining: float) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            transport=self._transport,
            verify=True,
            trust_env=False,
            follow_redirects=False,
            timeout=httpx.Timeout(remaining),
        )

    @staticmethod
    async def _document(response: httpx.Response) -> dict[str, Any]:
        content = bytearray()
        async for chunk in response.aiter_bytes():
            content.extend(chunk)
            if len(content) > 512 * 1024:
                raise ValueError("oversized_configuration_response")
        document = json.loads(content, object_pairs_hook=unique_object)
        if not isinstance(document, dict):
            raise ValueError("invalid_configuration_response")
        return document

    def _failed(self) -> None:
        if self._metrics is not None:
            self._metrics.dependency_failure("configuration", "unavailable")

    async def read(self, named: NamedRevision) -> RevisionSnapshot | None:
        """The named content for one session, or None; the caller's deadline bounds it too."""
        try:
            async with asyncio.timeout(10):
                headers = await self._headers(10)
                async with (
                    self._client(10) as client,
                    client.stream("GET", self._named_url + named.id, headers=headers) as response,
                ):
                    if response.status_code != 200:
                        raise ValueError("configuration_request_rejected")
                    document = await self._document(response)
            snapshot = RevisionSnapshot.validate(document, etag=f'"{named.fingerprint}"')
            if (snapshot.revision_id, snapshot.policy_hash) != (named.id, named.fingerprint):
                raise ValueError("named_revision_mismatch")
            return snapshot
        except Exception:
            self._failed()
            return None

    async def refresh(self, *, require_current: bool = False) -> bool:
        if type(require_current) is not bool:
            return False
        deadline = asyncio.get_running_loop().time() + 10
        try:
            async with asyncio.timeout_at(deadline):
                async with self._lock:
                    observed = self._monotonic()
                    if not require_current and observed < self._due:
                        return self._last_ok
                    self._due = observed + 30
                    self._last_ok = False
                    current = self._cache.current
                    remaining = deadline - asyncio.get_running_loop().time()
                    headers = await self._headers(remaining)
                    if current is not None:
                        headers["If-None-Match"] = current.etag
                    async with self._client(remaining) as client:
                        async with client.stream("GET", self._url, headers=headers) as response:
                            etag = response.headers.get("etag", "")
                            if response.status_code == 304:
                                if current is None or etag != current.etag:
                                    raise ValueError("unsolicited_configuration_not_modified")
                                self._cache.revalidate(current, validated_at=observed)
                            elif response.status_code == 200:
                                document = await self._document(response)
                                self._cache.install(document, etag=etag, validated_at=observed)
                            else:
                                raise ValueError("configuration_request_rejected")
                    self._last_ok = True
                    return True
        except Exception:
            self._failed()
            return False

    async def run(self, stop: asyncio.Event) -> None:
        """Explicitly owned loop only; constructor/import never schedules background work."""
        while not stop.is_set():
            await self.refresh()
            try:
                await asyncio.wait_for(
                    stop.wait(), timeout=max(0.01, self._due - self._monotonic())
                )
            except TimeoutError:
                pass
