"""Management's permits, copies and endpoints against the runtime's own checks."""

import asyncio
import copy
import time
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI, HTTPException
from pydantic import create_model

from management_app import security as roles
from tests.integration.test_test_copies import (
    ORIGIN,
    draft_access,
    lab,
    rename,
    security,
    signing_key,
)

__all__ = ["draft_access", "lab", "security", "signing_key"]


@pytest.fixture
def runtime(lab, signing_key, monkeypatch):  # noqa: F811
    """The runtime's permit check, configuration client and reservation; only its store is fake."""
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[3] / "backend/src"))
    from caller_runtime.adapters.admission_repository import TestAdmissionRepository
    from caller_runtime.adapters.configuration_client import ConfigurationClient
    from caller_runtime.adapters.identity import TestPermitVerifier
    from caller_runtime.domain.configuration import RevisionCache
    from caller_runtime.services.admission import TestAdmissionService
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

    from management_app.api import runtime_configuration, runtime_test_revision
    from management_app.observability import Telemetry

    class Identity:
        async def require_runtime(self, request):
            if request.headers.get("Authorization") != "******":
                raise HTTPException(401, "not_the_runtime")

    class Store:
        document = None

        async def read_item(self, **_):
            return copy.deepcopy(self.document)

        async def create_item(self, document, **_):
            self.document = copy.deepcopy(document) | {"_etag": '"0"'}
            return copy.deepcopy(self.document)

        async def replace_item(self, *, body, etag, **_):
            assert etag == self.document["_etag"]
            count = int(etag.strip('"')) + 1
            return await self.create_item(body) | self._tag(count)

        def _tag(self, count):
            self.document["_etag"] = f'"{count}"'
            return {"_etag": f'"{count}"'}

    class Credential:
        async def get_token(self, scope):
            return SimpleNamespace(token="runtime-fixture", expires_on=time.time() + 900)

    telemetry = Telemetry("management", "local")
    app, shared = FastAPI(), {"identity": Identity(), "telemetry": telemetry}
    app.include_router(runtime_configuration.create_router(repository=lab.store, **shared))
    app.include_router(runtime_test_revision.create_router(revisions=lab.content, **shared))
    env = lab.env
    repository = TestAdmissionRepository(container=Store())
    cache = RevisionCache(monotonic=env.manual.now)
    pem = signing_key.public_key().public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo)
    verifier = TestPermitVerifier(
        issuer=ORIGIN + "/test-permits",
        audience="runtime-fixture",
        keys={"management-test-key": pem},
        utc_now=lambda: env.now,
        max_clock_skew_seconds=0,
    )
    client = ConfigurationClient(
        endpoint=ORIGIN,
        audience="00000000-0000-0000-0000-000000000001",
        credential=Credential(),
        cache=cache,
        transport=httpx.ASGITransport(app=app),
        monotonic=env.manual.now,
    )
    admission = TestAdmissionService(
        repository=repository,
        configuration=cache,
        owner_id="runtime-fixture",
        utc_now=lambda: env.now,
        monotonic=env.manual.now,
        max_clock_skew_seconds=0,
    )

    async def start(raw):
        """Start a session like the runtime does and return the content it is pinned to."""
        permit = await verifier.verify(raw)
        deadline = asyncio.get_running_loop().time() + 5
        await repository.initialize(now=env.now, deadline=deadline)
        assert await client.refresh(require_current=True)
        named = permit.revision
        tested = None if named is None else await client.read(named)
        slot = await admission.reserve(permit, tested=tested)
        return admission.snapshot_for(slot).for_runtime()

    yield SimpleNamespace(start=start, cache=cache, verifier=verifier)
    telemetry.close()


def name(content):
    return content["agents"][3]["name"]


def live_ticket(lab, auth):  # noqa: F811
    body = {"mode": "text", "requestId": "one"}
    return lab.client.post("/v1/console/tickets", headers=auth, json=body).json()["permit"]


def test_a_draft_test_and_a_live_test_side_by_side_each_keep_their_revision(
    lab,  # noqa: F811
    runtime,
):
    editor, other = lab.signed_in(0), lab.signed_in(1)
    lab.save(editor, rename("My draft"))
    draft, live = lab.ticket(editor).json()["permit"], live_ticket(lab, other)
    seen = []

    async def during(*_):
        seen.extend([name(await runtime.start(draft)), name(await runtime.start(live))])
        # The same permit never starts a second session.
        with pytest.raises(RuntimeError, match="permit_replayed"):
            await runtime.start(draft)

    lab.relay.during = during
    assert lab.session(editor, draft) == 1000
    assert seen == ["My draft", "agent-alpha"]
    assert name(runtime.cache.current.for_runtime()) == "agent-alpha"
    assert not lab.stored()


def test_two_editors_each_test_their_own_draft(lab, runtime):  # noqa: F811
    editors = [lab.signed_in(0), lab.signed_in(1)]
    for index, auth in enumerate(editors):
        lab.save(auth, rename(f"Draft {index}"))
    permits = [lab.ticket(auth).json()["permit"] for auth in editors]
    seen = []

    async def during(*_):
        seen.extend([name(await runtime.start(permit)) for permit in permits])

    lab.relay.during = during
    assert lab.session(editors[0], permits[0]) == 1000
    assert seen == ["Draft 0", "Draft 1"]
    # Only the ended session's copy is gone, and nobody can start with a colleague's permit.
    assert len(lab.stored()) == 1
    lab.relay.during = None
    assert lab.session(editors[0], permits[1]) == 1008


def test_a_copy_that_is_gone_or_changed_never_becomes_the_live_revision(
    lab,  # noqa: F811
    runtime,
    monkeypatch,
):
    monkeypatch.setattr(roles, "TESTER_ONLY_TESTS", True)
    editor, other = lab.signed_in(0), lab.signed_in(1)
    for auth in (editor, other):
        lab.save(auth, rename("Draft"))
    removed, changed = (lab.ticket(auth).json()["permit"] for auth in (editor, other))

    async def during(_, validate_current):
        lab.env.revoke(lab.env.owners[0])
        validate_current()

    lab.relay.during = during
    # The editor role went away during the test, and the copy went with the session.
    assert lab.session(editor, removed) == 1008
    [left] = lab.stored()
    lab.env.container.items[left]["revision"]["agents"][3]["prompt"] = "Changed in storage"
    for permit in (removed, changed):
        with pytest.raises(RuntimeError, match="configuration_unavailable"):
            asyncio.run(runtime.start(permit))
    assert name(runtime.cache.current.for_runtime()) == "agent-alpha"


def test_an_older_runtime_refuses_the_permit_instead_of_testing_live(
    lab,  # noqa: F811
    runtime,
    monkeypatch,
):
    from caller_runtime.adapters import identity
    from caller_runtime.domain.conversation import Metadata, StartPermit

    editor, other = lab.signed_in(0), lab.signed_in(1)
    lab.save(editor, rename("My draft"))
    draft, live = lab.ticket(editor).json()["permit"], live_ticket(lab, other)
    fields = {
        key: (field.annotation, field)
        for key, field in StartPermit.model_fields.items()
        if key != "revision"
    }
    monkeypatch.setattr(
        identity, "StartPermit", create_model("OlderPermit", __base__=Metadata, **fields)
    )
    assert asyncio.run(runtime.verifier.verify(live))
    with pytest.raises(PermissionError, match="invalid_test_permit"):
        asyncio.run(runtime.verifier.verify(draft))
