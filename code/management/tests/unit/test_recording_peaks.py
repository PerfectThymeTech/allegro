"""Stored waveform bins must follow session time without decoding the audio tracks."""

import asyncio
import json
import struct
import zlib
from dataclasses import replace
from unittest.mock import AsyncMock, Mock

import pytest

from management_app.adapters.recording_store import WINDOW, CorruptRecording, Media
from management_app.services.recordings import Recordings
from tests.unit.test_recording_playback import media, paired
from tests.unit.test_recording_store import ID, NOW, VECTOR
from tests.unit.test_recording_store import storage as storage


@pytest.fixture
def recordings():
    service = Recordings(AsyncMock(), Mock(), "int", lambda: NOW)
    try:
        yield service
    finally:
        service.playback.close()


@pytest.mark.parametrize("track", ["caller", "assistant"])
def test_stored_peaks_match_pcm_including_silence_and_short_bin(
    storage, recordings, track, monkeypatch
):
    store, _, blob, _, _ = storage
    recordings.store = store
    item = asyncio.run(store.open(asyncio.run(store.locate(ID)), NOW))
    blob.download_blob.reset_mock()
    monkeypatch.setattr(zlib, "decompressobj", Mock(side_effect=AssertionError))
    samples = [value for (value,) in struct.iter_unpack("<h", VECTOR["PCM"][track])]
    expected = [max(map(abs, samples[i : i + 480])) for i in range(0, len(samples), 480)]
    assert asyncio.run(recordings.peaks(item, track, 0, 600_000)) == expected
    assert [
        (c.kwargs["offset"], c.kwargs["length"]) for c in blob.download_blob.await_args_list
    ] == [
        (0, 4),
        (4, len(VECTOR["_HEADER"])),
    ]


@pytest.mark.parametrize(
    "start,stop,expected",
    [
        (0, 20, [24000]),
        (19, 21, [24000, 0]),
        (20, 40, [0]),
        (39, 50, [0, 32768]),
        (49, 500, [32768]),
        (50, 51, []),
        (51, 60, []),
    ],
)
def test_half_open_intersections_clip_to_samples_not_padded_bin(recordings, start, stop, expected):
    recordings.store.read_header.return_value = VECTOR["_HEADER"]
    assert asyncio.run(recordings.peaks(media("incomplete"), "caller", start, stop)) == expected
    assert recordings.store.read_header.await_count == int(bool(expected))
    recordings.store.read_window.assert_not_awaited()


def test_only_intersecting_windows_are_read_once(recordings):
    blocks = [paired(i, struct.pack("<h", -10 - i) * WINDOW, bytes(WINDOW * 2)) for i in range(3)]
    item = Media(
        None,
        "complete",
        3 * WINDOW,
        sum(block[1] for block in blocks),
        sum(block[2] for block in blocks),
        tuple((0, len(block[0])) for block in blocks),
    )

    def header(_, number):
        data, left, right = blocks[number]
        return data[4 : -left - right]

    read = recordings.store.read_header
    read.side_effect = header
    assert asyncio.run(recordings.peaks(item, "caller", 9999, 10001)) == [11, 12]
    assert [call.args[1] for call in read.await_args_list] == [1, 2]
    read.reset_mock()
    assert asyncio.run(recordings.peaks(item, "caller", 5000, 10000)) == [11] * 250
    read.assert_awaited_once_with(item, 1)


@pytest.mark.parametrize("length", [0, len(VECTOR["_WINDOW"]), 262145])
def test_header_length_checked_before_second_fetch(storage, recordings, length):
    store, _, blob, _, data = storage
    recordings.store = store
    item = asyncio.run(store.open(asyncio.run(store.locate(ID)), NOW))
    blob.download_blob.reset_mock()
    data.data = struct.pack("<I", length) + data.data[4:]
    with pytest.raises(CorruptRecording):
        asyncio.run(recordings.peaks(item, "caller", 0, 1))
    assert blob.download_blob.await_count == 1


@pytest.mark.parametrize("values", [[1], [1, True, 0], [0, -1, 0], [32769, 0, 0]])
def test_corrupt_descriptor_never_returns_partial_values(recordings, values):
    header = json.loads(VECTOR["_HEADER"])
    header["caller"]["peaks"] = values
    payload = json.dumps(header).encode()
    recordings.store.read_header.return_value = payload
    size = 4 + len(payload) + media().caller_bytes + media().assistant_bytes
    item = replace(media(), windows=((0, size),))
    with pytest.raises(CorruptRecording):
        asyncio.run(recordings.peaks(item, "caller", 0, 1))
