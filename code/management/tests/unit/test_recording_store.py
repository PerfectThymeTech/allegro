"""Consumer-side checks for private, bounded and version-pinned v1 media reads."""

import asyncio
import json
import runpy
import struct
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest
from azure.core import MatchConditions
from azure.core.exceptions import ResourceModifiedError, ResourceNotFoundError

VECTOR = runpy.run_path(str(Path(__file__).parents[3] / "contracts/recording_vectors.py"))
NOW = datetime(2026, 1, 1, tzinfo=UTC)
ID = "t_" + "a" * 32
RUN = "1" * 32
MEMBER = f"r_{RUN}_" + "b" * 32
METADATA = {
    "version": "1",
    "id": ID,
    "environment": "int",
    "ownerKey": "b" * 64,
    "source": "test_lab",
    "conversationId": "test-1",
    "leg": "1",
    "revisionId": "rev-1",
    "revisionNumber": "1",
    "startedAt": "2026-01-01T00:00:00Z",
}


@pytest.fixture
def storage():
    from management_app.adapters.recording_store import RecordingStore

    endpoint, credential = "https://fixture.blob.core.windows.net", Mock()
    with patch("management_app.adapters.recording_store.ContainerClient") as client:
        store = RecordingStore(endpoint, credential, "int")
        client.assert_called_once_with(endpoint, "recordings", credential=credential, retry_total=0)
        container, blob = client.return_value, AsyncMock()
        container.get_blob_client.return_value = blob
        container.close = AsyncMock()
        props = SimpleNamespace(metadata=METADATA.copy(), etag='"v1"', size=len(VECTOR["COMPLETE"]))
        blob.get_blob_properties.return_value = props
        media = SimpleNamespace(data=VECTOR["COMPLETE"])

        async def download(*, offset, length, etag, match_condition):
            assert etag == props.etag and match_condition == MatchConditions.IfNotModified
            assert 0 <= offset < offset + length <= props.size
            return SimpleNamespace(
                readall=AsyncMock(return_value=media.data[offset : offset + length])
            )

        blob.download_blob.side_effect = download
        yield store, container, blob, props, media
        asyncio.run(store.close())
        container.close.assert_awaited_once()


def test_media_vector_and_conditional_window(storage):
    store, container, blob, props, _ = storage
    props.metadata = {k.lower(): v for k, v in METADATA.items()}
    location = asyncio.run(store.locate(ID))
    container.get_blob_client.assert_called_once_with("v1/test/" + "a" * 32)
    assert location.started_at == NOW and location.owner_key == METADATA["ownerKey"]
    media = asyncio.run(store.open(location, NOW))
    assert (media.state, media.samples) == ("complete", 1200)
    assert asyncio.run(store.read_window(media, 0)) == VECTOR["_WINDOW"]
    assert blob.download_blob.await_count == 2
    with pytest.raises(ValueError):
        asyncio.run(store.read_window(media, -1))


@pytest.mark.parametrize(
    "change",
    [
        {"id": MEMBER},
        {"source": "production"},
        {"source": "quality_run"},
        {"environment": "dev"},
        {"runId": RUN},
        {"version": "2"},
        {"leg": "2"},
        {"revisionNumber": "-1"},
        {"ownerKey": "unknown"},
        {"startedAt": "2026-01-01"},
        {"extra": "private"},
        {"ownerkey": "a" * 64},
        {"conversationId": "a" * 4097},
    ],
)
def test_invalid_metadata_is_not_a_read_capability(storage, change):
    store, _, blob, props, _ = storage
    props.metadata.update(change)
    assert asyncio.run(store.locate(ID)) is None
    blob.download_blob.assert_not_called()


def test_first_run_member_must_belong_to_exact_prefix(storage):
    store, container, _, props, _ = storage
    props.metadata.update(source="quality_run", id=MEMBER, runId=RUN)
    prefix = f"v1/run/{RUN}/"

    async def listing(name):
        yield SimpleNamespace(name=name)
        pytest.fail("must not enumerate the run to establish ownership")

    container.list_blobs.return_value = listing(prefix + "b" * 32)
    assert asyncio.run(store.first(RUN)).id == MEMBER
    container.list_blobs.assert_called_once_with(name_starts_with=prefix, results_per_page=1)
    container.list_blobs.return_value = listing(prefix + "other/" + "b" * 32)
    assert asyncio.run(store.first(RUN)) is None
    assert container.get_blob_client.call_count == 1


@pytest.mark.parametrize(
    "field,value", [("size", 2**30), ("size", -1), ("etag", "*"), ("etag", "")]
)
def test_unsafe_properties_cannot_authorize_reads(storage, field, value):
    store, _, blob, props, _ = storage
    setattr(props, field, value)
    assert asyncio.run(store.locate(ID)) is None
    blob.download_blob.assert_not_called()


def test_scoped_run_and_invalid_paths(storage):
    store, container, blob, props, _ = storage
    for invalid in ("../other", ID.upper(), ID + "/", MEMBER + "0"):
        assert asyncio.run(store.locate(invalid)) is None
    container.get_blob_client.assert_not_called()
    props.metadata.update(source="simulated_caller", id=MEMBER, runId=RUN)
    assert asyncio.run(store.locate(MEMBER)).run_id == RUN
    container.get_blob_client.assert_called_once_with(f"v1/run/{RUN}/" + "b" * 32)
    props.metadata["runId"] = "2" * 32
    assert asyncio.run(store.locate(MEMBER)) is None
    missing = ResourceNotFoundError(response=Mock(status_code=404))
    missing.error_code = "BlobNotFound"
    blob.get_blob_properties.side_effect = missing
    assert asyncio.run(store.locate(MEMBER)) is None


@pytest.mark.parametrize("code", ["ContainerNotFound", None])
def test_container_or_ambiguous_not_found_is_not_proof_of_erasure(storage, code):
    from management_app.adapters.recording_store import StoreUnavailable

    store, _, blob, _, _ = storage
    location = asyncio.run(store.locate(ID))
    error = ResourceNotFoundError(response=Mock(status_code=404))
    error.error_code = code
    blob.get_blob_properties.side_effect = blob.delete_blob.side_effect = error
    with pytest.raises(StoreUnavailable):
        asyncio.run(store.locate(ID))
    with pytest.raises(StoreUnavailable):
        asyncio.run(store.erase(location))


@pytest.mark.parametrize("data,state", [(VECTOR["OPEN_PREFIX"], "incomplete"), (b"", "failed")])
def test_open_prefix_stays_private_through_the_finalizer_deadline(storage, data, state):
    store, _, _, props, media = storage
    props.size, media.data = len(data), data
    location = asyncio.run(store.locate(ID))
    assert asyncio.run(store.open(location, NOW + timedelta(seconds=615))).state == "open"
    assert asyncio.run(store.open(location, NOW + timedelta(seconds=616))).state == state


@pytest.mark.parametrize("corrupt", list(VECTOR["CORRUPT"].values()))
def test_reject_invalid_index(storage, corrupt):
    from management_app.adapters.recording_store import CorruptRecording

    store, _, _, props, media = storage
    props.size, media.data = len(corrupt), corrupt
    with pytest.raises(CorruptRecording):
        asyncio.run(store.open(asyncio.run(store.locate(ID)), NOW))


@pytest.mark.parametrize(
    "change",
    [
        {"callerBytes": 28 * 1024**2 + 1},
        {"samples": 120001},
        {"samples": True},
        {"windows": [[1, 8]]},
        {"windows": [[0, 2], [1, 10]], "samples": 120001},
        {"state": "complete", "samples": 0},
        {"extra": "x"},
    ],
)
def test_reject_inconsistent_lengths_before_window_read(storage, change):
    from management_app.adapters.recording_store import CorruptRecording

    store, _, blob, props, media = storage
    raw = VECTOR["COMPLETE"]
    length = struct.unpack("<I", raw[-8:-4])[0]
    payload = json.dumps(json.loads(raw[-8 - length : -8]) | change).encode()
    media.data = raw[: -8 - length] + payload + struct.pack("<I", len(payload)) + b"REC1"
    props.size = len(media.data)
    with pytest.raises(CorruptRecording):
        asyncio.run(store.open(asyncio.run(store.locate(ID)), NOW))
    blob.download_blob.assert_awaited_once()


def test_bounded_tail_one_transient_retry_and_stale_etag(storage):
    from management_app.adapters.recording_store import VersionConflict

    store, _, blob, props, _ = storage
    props.size = 20_000
    blob.get_blob_properties.side_effect = [TimeoutError(), props]
    location = asyncio.run(store.locate(ID))
    assert blob.get_blob_properties.await_count == 2
    blob.download_blob.side_effect = ResourceModifiedError("private")
    with pytest.raises(VersionConflict) as error:
        asyncio.run(store.open(location, NOW))
    assert "private" not in str(error.value)
    blob.download_blob.assert_awaited_once_with(
        offset=11800, length=8200, etag=props.etag, match_condition=MatchConditions.IfNotModified
    )
