"""Virtual WAV bytes must address session samples, never compressed storage positions."""

import asyncio
import io
import json
import struct
import threading
import wave
import zlib
from dataclasses import replace
from unittest.mock import AsyncMock

import pytest

from management_app.adapters.recording_store import WINDOW, CorruptRecording, Media
from tests.unit.test_recording_store import VECTOR


def media(state="complete"):
    return Media(
        None,
        state,
        1200,
        len(VECTOR["_LEFT"]),
        len(VECTOR["_RIGHT"]),
        ((0, len(VECTOR["_WINDOW"])),),
    )


def block(header, left, right):
    payload = json.dumps(header, separators=(",", ":")).encode()
    return struct.pack("<I", len(payload)) + payload + left + right


def paired(number, caller, assistant):
    samples = len(caller) // 2
    header = {"version": 1, "samples": samples, "window": number}
    streams = []
    for name, pcm in (("caller", caller), ("assistant", assistant)):
        streams.append(zlib.compress(pcm, 1))
        header[name] = {
            "bytes": len(streams[-1]),
            "frames": [[number * WINDOW, 0, samples]],
            "peaks": [
                max(abs(n) for (n,) in struct.iter_unpack("<h", pcm[i : i + 960]))
                for i in range(0, len(pcm), 960)
            ],
        }
    return block(header, *streams), len(streams[0]), len(streams[1])


def render(item, track, start_ms, first=0, stop=None, store=None):
    from management_app.services.recording_playback import Playback

    async def run():
        pool = Playback()
        reader = store or AsyncMock()
        if store is None:
            reader.read_window.return_value = VECTOR["_WINDOW"]
        try:
            return b"".join(
                [part async for part in pool.chunks(reader, item, track, start_ms, first, stop)]
            )
        finally:
            pool.close()

    return asyncio.run(run())


@pytest.mark.parametrize("track,start,first,last,expected", VECTOR["SLICES"])
def test_exact_seek_vectors(track, start, first, last, expected):
    assert render(media(), track, start, first, last + 1) == expected


@pytest.mark.parametrize("state", ["complete", "incomplete", "failed"])
@pytest.mark.parametrize("track", ["caller", "assistant", "both"])
def test_canonical_wav_preserves_gaps_and_clips_both_extremes(track, state):
    pcm = VECTOR["PCM"]
    if track == "both":
        expected = b"".join(
            struct.pack("<h", min(32767, max(-32768, a + b)))
            for (a,), (b,) in zip(
                struct.iter_unpack("<h", pcm["caller"]),
                struct.iter_unpack("<h", pcm["assistant"]),
                strict=True,
            )
        )
    else:
        expected = pcm[track]
    for start in (0, 1, 20, 40, 49):
        wav = render(media(state), track, start)
        with wave.open(io.BytesIO(wav)) as reader:
            assert reader.getparams()[:4] == (1, 2, 24000, 1200 - 24 * start)
            assert reader.readframes(1200) == expected[start * 48 :]
        assert len(wav) == 44 + 2400 - 48 * start


def test_header_only_and_empty_prefix_need_no_window():
    store = AsyncMock()
    assert render(media(), "both", 0, 0, 44, store)[:4] == b"RIFF"
    empty = Media(None, "failed", 0, 0, 0, ())
    assert render(empty, "caller", 0, store=store) == b""
    store.read_window.assert_not_awaited()


def test_seek_across_window_boundary_only_reads_intersecting_windows():
    blocks = [paired(i, struct.pack("<h", 10 + i) * WINDOW, bytes(2 * WINDOW)) for i in range(3)]
    item = Media(
        None,
        "complete",
        3 * WINDOW,
        sum(b[1] for b in blocks),
        sum(b[2] for b in blocks),
        tuple((0, len(b[0])) for b in blocks),
    )
    store = AsyncMock()
    store.read_window.side_effect = lambda _, i: blocks[i][0]
    assert render(item, "caller", 9999, 89, 95, store) == b"\x00\x0b\x00\x0c\x00\x0c"
    assert [call.args[1] for call in store.read_window.await_args_list] == [1, 2]
    store.read_window.reset_mock()
    assert render(item, "both", 10000, 44, 46, store) == b"\x0c\x00"
    store.read_window.assert_awaited_once_with(item, 2)


@pytest.mark.parametrize(
    "fault",
    [
        "version",
        "window",
        "samples",
        "boolean",
        "extra",
        "oversized",
        "overlap",
        "future",
        "peak_count",
        "peak_limit",
        "compressed_count",
        "truncated",
        "short",
        "expansion",
        "trailing",
        "second_stream",
        "invalid_json",
        "header_limit",
    ],
)
def test_corrupt_windows_never_yield_pcm(fault):
    header = json.loads(VECTOR["_HEADER"])
    caller = header["caller"]
    left, right = VECTOR["_LEFT"], VECTOR["_RIGHT"]
    if fault in ("version", "window", "samples", "extra"):
        header[fault] = 7
    elif fault == "boolean":
        header["version"] = True
    elif fault == "oversized":
        caller["frames"] = [[0, 0, 1]] * 4097
    elif fault == "overlap":
        caller["frames"][1] = [0, 479, 1]
    elif fault == "future":
        caller["frames"][0] = [1, 0, 1]
    elif fault == "peak_count":
        caller["peaks"].pop()
    elif fault == "peak_limit":
        caller["peaks"][0] = 32769
    elif fault == "compressed_count":
        caller["bytes"] += 1
    elif fault in ("truncated", "short", "expansion", "trailing", "second_stream"):
        left = {
            "truncated": left[:-1],
            "short": zlib.compress(b"12"),
            "expansion": zlib.compress(bytes(2_000_000)),
            "trailing": left + b"x",
            "second_stream": left + left,
        }[fault]
        caller["bytes"] = len(left)
    data = block(header, left, right)
    if fault == "invalid_json":
        data = data[:4] + b"!" + data[5:]
    if fault == "header_limit":
        data = struct.pack("<I", 262145) + data[4:]
    store = AsyncMock()
    store.read_window.return_value = data
    with pytest.raises(CorruptRecording):
        render(
            replace(media(), windows=((0, len(data)),), caller_bytes=len(left)),
            "both",
            0,
            store=store,
        )


def test_decoder_caps_output_and_runs_off_loop(monkeypatch):
    original, main = zlib.decompressobj, threading.get_ident()
    limits = []

    class Decoder:
        def __init__(self):
            self.inner = original()

        def decompress(self, data, max_length=0):
            assert threading.get_ident() != main
            limits.append(max_length)
            return self.inner.decompress(data, max_length)

        def __getattr__(self, name):
            return getattr(self.inner, name)

    monkeypatch.setattr(zlib, "decompressobj", Decoder)
    assert len(render(media(), "both", 0)) == 2444
    assert limits == [2401, 2401]


def test_cancelled_decode_keeps_capacity_until_thread_returns(monkeypatch):
    from management_app.services import recording_playback

    async def run():
        available = asyncio.Event()
        pool = recording_playback.Playback(lambda ratio: available.set() if ratio < 1 else None)
        started, finish = asyncio.Event(), threading.Event()
        loop = asyncio.get_running_loop()

        def blocked(*_):
            loop.call_soon_threadsafe(started.set)
            assert finish.wait(5)
            return bytes(2400)

        monkeypatch.setattr(recording_playback, "_decode", blocked)
        store = AsyncMock()
        store.read_window.return_value = VECTOR["_WINDOW"]
        try:
            async with asyncio.timeout(3):
                assert all(pool.acquire() for _ in range(5))
                available.clear()
                chunks = pool.chunks(store, media(), "both", 0, 0, None)
                reading = asyncio.create_task(anext(chunks))
                await started.wait()
                reading.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await reading
                pool.release()
                assert not pool.acquire()
                finish.set()
                await available.wait()
                assert pool.acquire()
                assert not pool.acquire()
        finally:
            finish.set()
            pool.close()

    asyncio.run(run())
