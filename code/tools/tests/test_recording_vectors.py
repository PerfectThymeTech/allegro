"""Check the shared recording examples independently of either application."""

import json
import runpy
import struct
import wave
import zlib
from io import BytesIO
from pathlib import Path

import pytest

VECTORS = runpy.run_path(str(Path(__file__).parents[2] / "contracts" / "recording_vectors.py"))


def test_permit_examples_omit_unrequested_recording_and_bind_runs() -> None:
    permits = VECTORS["PERMITS"]
    assert permits["legacy"] == {"mode": "speech"}
    assert permits["text"] == {"mode": "text"}
    for source in ("test_lab", "simulated_caller", "quality_run"):
        claim = permits[source]["recording"]
        assert claim["source"] == source and claim["v"] == 1 and claim["requested"] is True
        if source == "test_lab":
            assert "runId" not in claim and "ownerId" not in claim
        else:
            assert permits[source]["origin"] == "simulated_caller" and claim["ownerId"]
            assert len(bytes.fromhex(claim["runId"])) == 16


def _index(blob: bytes) -> dict:
    assert blob.endswith(b"REC1")
    length = int.from_bytes(blob[-8:-4], "little")
    return json.loads(blob[-8 - length : -8])


def test_interrupted_and_corrupt_index_examples() -> None:
    prefix = VECTORS["OPEN_PREFIX"]
    assert VECTORS["COMPLETE"].startswith(prefix)
    assert _index(prefix) == _index(VECTORS["COMPLETE"]) | {"state": "open"}
    corrupt = VECTORS["CORRUPT"]
    assert not corrupt["bad_magic"].endswith(b"REC1")
    assert int.from_bytes(corrupt["oversize_index"][-8:-4], "little") > 8192
    malformed = corrupt["window_past_end"]
    assert _index(malformed)["windows"][0][1] > len(malformed)


def test_committed_window_matches_timed_frames_and_peaks() -> None:
    blob = VECTORS["COMPLETE"]
    index = _index(blob)
    assert index["state"] == "complete" and index["samples"] == 1200
    ((start, end),) = index["windows"]
    window = blob[start:end]
    offset = 4 + int.from_bytes(window[:4], "little")
    header = json.loads(window[4:offset])
    assert header["samples"] == index["samples"]
    for direction in ("caller", "assistant"):
        track = header[direction]
        size = index[direction + "Bytes"]
        assert track["bytes"] == size
        pcm = zlib.decompress(window[offset : offset + size])
        offset += size
        expected = bytearray(2400)
        frames = VECTORS["FRAMES"][direction]
        for (observed, rendered, count), (at, data) in zip(track["frames"], frames, strict=True):
            assert observed == rendered == at and count * 2 == len(data)
            expected[2 * at : 2 * (at + count)] = data
        assert pcm == expected
        assert pcm == VECTORS["PCM"][direction]
        samples = struct.unpack("<1200h", pcm)
        assert track["peaks"] == [max(map(abs, samples[i : i + 480])) for i in (0, 480, 960)]
    assert offset == len(window)


@pytest.mark.parametrize(("track", "start_ms", "first", "last", "expected"), VECTORS["SLICES"])
def test_inclusive_ranges_apply_after_seek(track, start_ms, first, last, expected) -> None:
    pcm = VECTORS["PCM"]
    if track == "both":
        samples = (
            max(-32768, min(32767, a + b))
            for a, b in zip(
                struct.unpack("<1200h", pcm["caller"]),
                struct.unpack("<1200h", pcm["assistant"]),
                strict=True,
            )
        )
        audio = struct.pack("<1200h", *samples)
    else:
        audio = pcm[track]
    stream = BytesIO()
    with wave.open(stream, "wb") as wav:
        wav.setparams((1, 2, 24000, 0, "NONE", ""))
        wav.writeframes(audio[start_ms * 48 :])
    assert stream.getvalue()[first : last + 1] == expected
