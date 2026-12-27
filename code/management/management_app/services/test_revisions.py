"""The content of one test: a published revision by its id, as the runtime receives it.

Only a revision id is ever looked up, because the store also holds the pointer to the live revision
and the permission authority. The runtime projection carries no layout, credential reference,
author name or release note, and its `policyHash` is the fingerprint that a start permit signs.
"""

import re
from typing import Protocol

from management_app.adapters.configuration_repository import Document, verified_revision
from management_app.services.configuration_publication import runtime_projection

REVISION = re.compile(r"revision-[A-Za-z0-9-]{1,64}")


class RevisionPort(Protocol):
    async def read_revision(self, revision_id: str) -> Document | None: ...


class NamedRevisions:
    def __init__(self, repository: RevisionPort) -> None:
        self._repository = repository

    async def published(self, identifier: str) -> Document | None:
        """The verified revision, or None; a store failure or invalid content raises."""
        if not REVISION.fullmatch(identifier):
            return None
        document = await self._repository.read_revision(identifier)
        return verified_revision(document) if document is not None else None

    async def content(self, identifier: str) -> Document | None:
        """What the runtime reads for the session whose permit names this id."""
        snapshot = await self.published(identifier)
        return runtime_projection(snapshot) if snapshot is not None else None
