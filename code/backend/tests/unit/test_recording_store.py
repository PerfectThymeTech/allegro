"""A repeated Blob write must never store a block twice or recreate a recording."""

import asyncio
import hashlib
from datetime import UTC, datetime
from unittest.mock import AsyncMock, Mock, call, patch

import pytest
from azure.core import MatchConditions
from azure.core.exceptions import (
    HttpResponseError,
    ResourceExistsError,
    ResourceModifiedError,
    ResourceNotFoundError,
    ServiceRequestError,
    ServiceResponseError,
)

from caller_runtime.adapters import recording_store
from caller_runtime.adapters.recording_store import RecordingStore, StoreError
from caller_runtime.domain.recording import Recording
from caller_runtime.observability import Telemetry

ENDPOINT = "https://testrecordings.blob.core.windows.net"
ITEM = Recording(
    id="t_" + "a" * 32,
    owner_key="a" * 64,
    source="test_lab",
    session_id="test-1",
    revision_id="rev-1",
    revision_number=1,
    started_at=datetime(2026, 1, 1, tzinfo=UTC),
)


@pytest.fixture
def telemetry():
    telemetry = Telemetry("caller-runtime", "live")
    yield telemetry
    telemetry.close()


@pytest.fixture
def storage(telemetry):
    credential = Mock()
    with patch("caller_runtime.adapters.recording_store.ContainerClient") as client:
        store = RecordingStore(ENDPOINT, credential, telemetry)
        client.assert_called_once_with(ENDPOINT, "recordings", credential=credential, retry_total=0)
        container = client.return_value
        blob = AsyncMock()
        container.get_blob_client.return_value = blob
        container.close = AsyncMock()
        yield store, blob
        container.get_blob_client.assert_called_once_with(ITEM.path)
        asyncio.run(store.close())
        container.close.assert_awaited_once()


def test_create_once_then_append_pairs_at_confirmed_positions(storage):
    store, blob = storage
    writer = asyncio.run(store.create(ITEM))
    blob.create_append_blob.assert_awaited_once_with(
        metadata=ITEM.metadata(), match_condition=MatchConditions.IfMissing
    )
    asyncio.run(writer.append(b"pair"))
    asyncio.run(writer.append(b"seal"))
    assert blob.append_block.await_args_list == [
        call(b"pair", appendpos_condition=0),
        call(b"seal", appendpos_condition=4),
    ]


def test_collision_never_overwrites(storage):
    store, blob = storage
    blob.create_append_blob.side_effect = ResourceExistsError("private")
    with pytest.raises(StoreError, match="^collision$"):
        asyncio.run(store.create(ITEM))
    blob.create_append_blob.assert_awaited_once()
    blob.append_block.assert_not_called()


def answer(status, code=None, kind=HttpResponseError):
    error = kind("private")
    error.status_code, error.error_code = status, code
    return error


ARRIVED = answer(412, "AppendPositionConditionNotMet", ResourceModifiedError)


@pytest.fixture
def short(monkeypatch):
    assert (
        recording_store.ATTEMPT_SECONDS,
        recording_store.PAUSE_SECONDS,
        recording_store.FAULT_SECONDS,
    ) == (2, 1, 30)
    monkeypatch.setattr(recording_store, "ATTEMPT_SECONDS", 0.05)
    monkeypatch.setattr(recording_store, "PAUSE_SECONDS", 0)


@pytest.mark.parametrize(
    "error",
    [
        TimeoutError(),
        ServiceRequestError("private"),
        ServiceResponseError("private"),
        *map(answer, (408, 429, 500, 502, 503, 504)),
    ],
    ids=lambda error: str(getattr(error, "status_code", None) or type(error).__name__),
)
def test_a_passing_fault_repeats_the_same_write(storage, short, error):
    store, blob = storage
    blob.create_append_blob.side_effect = [error, None]
    writer = asyncio.run(store.create(ITEM))
    assert (
        blob.create_append_blob.await_args_list
        == [call(metadata=ITEM.metadata(), match_condition=MatchConditions.IfMissing)] * 2
    )
    blob.append_block.side_effect = [error, error, None, None]
    asyncio.run(writer.append(b"pair"))
    asyncio.run(writer.append(b"seal"))
    assert blob.append_block.await_args_list == [
        *[call(b"pair", appendpos_condition=0)] * 3,
        call(b"seal", appendpos_condition=4),
    ]


@pytest.mark.parametrize("answers", [[ARRIVED], [answer(503), ARRIVED]])
def test_a_refused_position_means_that_the_block_arrived(storage, short, answers):
    store, blob = storage
    writer = asyncio.run(store.create(ITEM))
    blob.append_block.side_effect = [*answers, None]
    asyncio.run(writer.append(b"pair"))
    asyncio.run(writer.append(b"seal"))
    assert blob.append_block.await_args == call(b"seal", appendpos_condition=4)
    assert blob.append_block.await_count == len(answers) + 1


def test_a_recording_that_exists_after_a_failed_attempt_is_our_own(storage, short):
    store, blob = storage
    blob.create_append_blob.side_effect = [
        answer(503),
        answer(409, "BlobAlreadyExists", ResourceExistsError),
    ]
    asyncio.run(asyncio.run(store.create(ITEM)).append(b"pair"))
    blob.append_block.assert_awaited_once_with(b"pair", appendpos_condition=0)


@pytest.mark.parametrize(
    "error",
    [
        answer(403),
        answer(404, "BlobNotFound", ResourceNotFoundError),
        answer(412, "ConditionNotMet", ResourceModifiedError),
        ValueError("private"),
    ],
)
def test_a_lasting_refusal_ends_the_writer_at_once(storage, short, error):
    store, blob = storage
    writer = asyncio.run(store.create(ITEM))
    blob.append_block.side_effect = error
    for block in (b"pair", b"seal"):
        with pytest.raises(StoreError, match="^storage_unavailable$"):
            asyncio.run(writer.append(block))
    blob.create_append_blob.assert_awaited_once()
    blob.append_block.assert_awaited_once()


@pytest.mark.parametrize(
    ("fault", "pause", "reason"),
    [
        ("first", 60, None),
        ("lost", 60, "storage_timeout"),
        ("lost", 0, "storage_timeout"),
        ("503", 60, "storage_unavailable"),
    ],
)
def test_a_cancelled_repeat_keeps_the_reason_of_the_storage(
    storage, short, monkeypatch, fault, pause, reason
):
    store, blob = storage
    monkeypatch.setattr(recording_store, "PAUSE_SECONDS", pause)
    monkeypatch.setattr(recording_store, "FAULT_SECONDS", 120)
    if fault == "first":
        monkeypatch.setattr(recording_store, "ATTEMPT_SECONDS", 60)

    async def append(block, **_):
        if fault == "503":
            raise answer(503)
        await asyncio.Event().wait()

    async def cancelled():
        writer = await store.create(ITEM)
        blob.append_block.side_effect = append
        task = asyncio.create_task(writer.append(b"pair"))
        # In the first attempt, in the pause after it, or in a later attempt.
        await asyncio.sleep(0.2)
        task.cancel()
        await task

    with pytest.raises(StoreError if reason else asyncio.CancelledError, match=reason):
        asyncio.run(cancelled())
    assert blob.append_block.await_count > 1 if pause == 0 else blob.append_block.await_count == 1


def test_each_survived_fault_is_one_line_with_its_duration_and_last_reason(
    storage, short, telemetry
):
    store, blob = storage
    blob.create_append_blob.side_effect = [answer(503), TimeoutError(), None]
    writer = asyncio.run(store.create(ITEM))
    # Neither a write without a fault nor one that arrived on its first attempt is a line.
    blob.append_block.side_effect = [None, ARRIVED, answer(503), ARRIVED]
    for block in (b"one", b"two", b"three"):
        asyncio.run(writer.append(block))
    assert [
        (event["event"], event["outcome"], event["reason_code"]) for event in telemetry.events
    ] == [
        ("recording.recovered", "success", "storage_timeout"),
        ("recording.recovered", "success", "storage_unavailable"),
    ]
    for event in telemetry.events:
        assert event["recording_ref"] == hashlib.sha256(ITEM.id.encode()).hexdigest()
        assert 0 <= int(event["duration_ms"]) < 1000


def test_the_line_measures_from_the_first_failed_attempt(storage, short, telemetry, monkeypatch):
    store, blob = storage
    monkeypatch.setattr(recording_store, "PAUSE_SECONDS", 0.2)
    writer = asyncio.run(store.create(ITEM))
    blob.append_block.side_effect = [answer(503), answer(503), None]
    asyncio.run(writer.append(b"pair"))
    (event,) = telemetry.events
    assert 400 <= int(event["duration_ms"]) < 2000


def test_a_failing_log_does_not_end_the_recording(storage, short, telemetry, monkeypatch):
    store, blob = storage
    monkeypatch.setattr(telemetry, "event", Mock(side_effect=RuntimeError("synthetic")))
    writer = asyncio.run(store.create(ITEM))
    blob.append_block.side_effect = [answer(503), None, None]
    asyncio.run(writer.append(b"pair"))
    telemetry.event.assert_called_once()
    asyncio.run(writer.append(b"seal"))
    assert blob.append_block.await_args == call(b"seal", appendpos_condition=4)
