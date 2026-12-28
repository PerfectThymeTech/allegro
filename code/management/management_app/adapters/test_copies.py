"""An editor's own draft, frozen for one test session or one run, and stored beside the drafts.

A copy has its own kind and keeps the content nested, so no reader of drafts, revisions or their
history accepts it. It is written once and never updated. The session or the run deletes it when it
ends; a crash or an unused ticket leaves it to the expiry, which every read checks itself.
"""

import hashlib
import re
from datetime import UTC, datetime, timedelta
from typing import Any, Final, Literal
from uuid import uuid4

from azure.cosmos.exceptions import CosmosBatchOperationError
from pydantic import Field

from management_app.adapters.configuration_repository import (
    CONFLICTS,
    COPY_KIND,
    Document,
    verified_revision,
)
from management_app.adapters.draft_repository import (
    DraftRepository,
    DraftView,
    namespace,
    owner_key,
)
from management_app.models.capabilities import ConfigurationModel
from management_app.security import DraftAccess, DraftScope
from management_app.services.configuration_publication import runtime_projection
from management_app.services.configuration_validation import encoded

COPY = re.compile(r"test-copy-[0-9a-f]{32}")
# The ten-minute limit of a session, its start and a reserve.
COPY_SECONDS: Final = 900
# A run can wait for others. It ends or stops before this.
RUN_COPY_SECONDS: Final = 86400


class StoredCopy(ConfigurationModel):
    id: str
    organizationId: Literal["default"]
    kind: Literal["test-copy-v1"]
    owner: str = Field(pattern=r"^[0-9a-f]{64}$")
    namespace: str = Field(pattern=r"^[0-9a-f]{64}$")
    source: str = Field(pattern=r'^"[^"]+"$')
    revision: dict[str, Any]
    expiresAt: datetime
    ttl: Literal[900, 86400]
    etag: str = Field(alias="_etag", pattern=r'^"[^"]+"$')


class DraftCopies:
    def __init__(self, access: DraftAccess, drafts: DraftRepository) -> None:
        self._access, self._drafts = access, drafts

    def require(self, session: str) -> DraftScope:
        """The editor behind a browser session, or an HTTP error once the grant is gone."""
        return self._access.require_session(session)

    async def own(self, session: str) -> DraftView | None:
        """The caller's own draft. No parameter could name another person's."""
        scope = self.require(session)
        view = await self._drafts.load(scope)
        self._access.recheck(scope)
        self._drafts.check_deadline(view)
        return view if view.created is not None else None

    def frozen(self, view: DraftView, seconds: int = COPY_SECONDS) -> Document:
        now = datetime.fromtimestamp(self._drafts.clock(), UTC)
        identifier = "test-copy-" + uuid4().hex
        return {
            "id": identifier,
            "organizationId": "default",
            "kind": COPY_KIND,
            "owner": owner_key(view.scope),
            "namespace": namespace(view.scope),
            "source": view.item_tag,
            "revision": {
                **view.graph,
                "id": identifier,
                "organizationId": "default",
                "revisionNumber": view.live[0]["revisionNumber"] + 1,
                "createdAt": now.isoformat(),
                "createdBy": view.scope.actor_id,
                "graphHash": hashlib.sha256(encoded(view.graph)).hexdigest(),
            },
            "expiresAt": (now + timedelta(seconds=seconds)).isoformat(),
            "ttl": seconds,
        }

    def fingerprint(self, view: DraftView) -> str:
        """The fingerprint of a loaded draft, as a frozen copy of it has."""
        return str(runtime_projection(self.frozen(view)["revision"])["policyHash"])

    async def write(self, copy: Document) -> None:
        await self._drafts.writer.container.execute_item_batch(
            batch_operations=[("create", (copy,))], partition_key="default", retry_write=0
        )

    async def _stored(self, identifier: str) -> StoredCopy | None:
        if not COPY.fullmatch(identifier):
            return None
        item = await self._drafts.writer._read(identifier)
        if item is None:
            return None
        stored = StoredCopy.model_validate_json(encoded(item))
        if stored.id != identifier or stored.revision.get("id") != identifier:
            raise ValueError("invalid_test_copy")
        return stored

    async def _unexpired(self, identifier: str) -> StoredCopy | None:
        stored = await self._stored(identifier)
        if stored is None or stored.expiresAt.timestamp() <= self._drafts.clock():
            return None
        return stored

    async def read(self, identifier: str) -> Document | None:
        """The verified content, or None once it is gone or expired; a changed copy raises."""
        stored = await self._unexpired(identifier)
        return verified_revision(stored.revision) if stored is not None else None

    async def mine(self, session: str, identifier: str) -> StoredCopy | None:
        """A test's copy of the caller's own draft: the browser reports which one it uses."""
        scope = self.require(session)
        stored = await self._unexpired(identifier)
        self._access.recheck(scope)
        owners = owner_key(scope), namespace(scope)
        if stored is None or stored.ttl != COPY_SECONDS:
            return None
        return stored if (stored.owner, stored.namespace) == owners else None

    async def discard(self, identifier: str) -> None:
        stored = await self._stored(identifier)
        if stored is None:
            return
        try:
            await self._drafts.writer.container.execute_item_batch(
                batch_operations=[("delete", (stored.id,), {"if_match_etag": stored.etag})],
                partition_key="default",
                retry_write=0,
            )
        except CosmosBatchOperationError as error:
            if error.status_code not in CONFLICTS:
                raise
