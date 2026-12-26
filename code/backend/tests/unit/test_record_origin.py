"""Record provenance belongs to admission, never to a caller or a later snapshot."""

from datetime import timedelta

import pytest
from pydantic import ValidationError

from caller_runtime.adapters.record_repository import (
    RecordConflict,
    RecordExpired,
    RecordRepository,
)
from caller_runtime.api.connection import parse_settings
from caller_runtime.api.text import TextRequest
from caller_runtime.api.voice import Authenticate
from caller_runtime.services import admission
from caller_runtime.services.record_writer import RecordWriter
from tests.record_doubles import RecordStore
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_record_writer import anyio_backend as anyio_backend


@pytest.mark.parametrize("field", ["origin", "runId", "itemId"])
def test_caller_cannot_supply_record_source(admission_case, field):
    extra = {field: "production"}
    request = {"permit": "synthetic", "requestId": "r1"} | extra
    with pytest.raises(ValidationError):
        TextRequest.model_validate(request)
    with pytest.raises(ValidationError):
        Authenticate.model_validate(request | {"type": "authenticate"})
    with pytest.raises(PermissionError, match="settings_not_supported"):
        parse_settings(extra)
    permit = admission_case[4](1)
    with pytest.raises(ValidationError):
        type(permit).model_validate(permit.model_dump() | extra)


@pytest.mark.parametrize(
    "fields",
    [
        {"origin": "unknown"},
        {"origin": "console_test", "run_id": "run-1"},
        {"origin": "production", "item_id": "item-1"},
        {"origin": "quality_run", "run_id": "not an opaque id"},
        {"origin": "simulated_caller", "item_id": "x" * 129},
        {"origin": "console_test", "actor_id": "owner"},
    ],
)
def test_trusted_source_is_closed(fields):
    with pytest.raises(ValidationError):
        admission.RecordSource(**fields)


@pytest.mark.anyio
@pytest.mark.parametrize(
    "origin,linkage,days",
    [
        ("console_test", {}, 30),
        ("production", {}, 90),
        ("simulated_caller", {"run_id": "run-1"}, 30),
        ("quality_run", {"run_id": "run-2", "item_id": "item-1"}, 30),
    ],
)
async def test_source_and_retention_survive_reopen(origin, linkage, days):
    source = admission.RecordSource(origin=origin, **linkage)
    with pytest.raises(ValidationError):
        source.origin = "production"
    store = RecordStore(deletion_delay=10)
    now = store.clock.utc_now
    repo = RecordRepository(container=store.replica("a"), utc_now=now)
    async with RecordWriter(repo, utc_now=now) as writer:
        for number in (1, 2):
            turn = writer.admit(
                "chat",
                "text",
                new=number == 1,
                agent="welcome",
                revision_id=f"r{number}",
                number=number,
                idle=30,
                source=source,
            )
            assert turn is not None
            turn.waiting()
            await writer.flush()
            saved = await repo.load("chat")
            assert saved.record.origin == origin
            assert saved.record.run_id == linkage.get("run_id")
            assert saved.record.item_id == linkage.get("item_id")
            assert saved.expires_at == now() + timedelta(days=days)
            if number == 1:
                store.clock.advance(31)
        assert saved.record.reopen_count == 1
        for field, value in {
            "origin": "quality_run" if origin == "production" else "production",
            "run_id": "new-run",
            "item_id": "new-item",
        }.items():
            with pytest.raises(RecordConflict):
                await repo.save(
                    saved.record.model_copy(update={field: value}),
                    previous=saved,
                    mutation_id="b" * 32,
                )
    store.clock.advance(days * 86400 - 1)
    assert await repo.load("chat") == saved
    store.clock.advance(1)
    with pytest.raises(RecordExpired):
        await repo.load("chat")
