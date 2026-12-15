"""Conditional Blob writes must never replay or recreate a recording."""

import asyncio
from datetime import UTC, datetime
from unittest.mock import AsyncMock, Mock, call, patch

import pytest
from azure.core import MatchConditions
from azure.core.exceptions import ResourceExistsError, ResourceModifiedError, ResourceNotFoundError

from caller_runtime.adapters.recording_store import RecordingStore, StoreError
from caller_runtime.domain.recording import Recording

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
def storage():
    credential = Mock()
    with patch("caller_runtime.adapters.recording_store.ContainerClient") as client:
        store = RecordingStore(ENDPOINT, credential)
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


@pytest.mark.parametrize(
    "error", [TimeoutError(), ResourceNotFoundError(), ResourceModifiedError()]
)
def test_ambiguous_deleted_or_wrong_position_ends_writer(storage, error):
    store, blob = storage
    writer = asyncio.run(store.create(ITEM))
    blob.append_block.side_effect = error
    with pytest.raises(StoreError):
        asyncio.run(writer.append(b"pair"))
    with pytest.raises(StoreError):
        asyncio.run(writer.append(b"seal"))
    blob.create_append_blob.assert_awaited_once()
    blob.append_block.assert_awaited_once()
