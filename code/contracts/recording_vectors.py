"""Synthetic v1 permit fragments, media and playback expectations for both apps."""

import json
import struct
import zlib

PERMITS = {
    "legacy": {"mode": "speech"},
    "text": {"mode": "text"},
    "test_lab": {
        "mode": "speech",
        "recording": {"v": 1, "requested": True, "source": "test_lab"},
    },
    "simulated_caller": {
        "mode": "speech",
        "origin": "simulated_caller",
        "recording": {
            "v": 1,
            "requested": True,
            "source": "simulated_caller",
            "runId": "1" * 32,
            "ownerId": "starter-fixture",
        },
    },
    "quality_run": {
        "mode": "speech",
        "origin": "simulated_caller",
        "recording": {
            "v": 1,
            "requested": True,
            "source": "quality_run",
            "runId": "2" * 32,
            "ownerId": "starter-fixture",
        },
    },
}

# 1 kHz and 500 Hz square waves, then a final 10 ms at the PCM16 limits.
_CALLER = (struct.pack("<h", 24000) * 12 + struct.pack("<h", -24000) * 12) * 20
_ASSISTANT = (struct.pack("<h", 16000) * 24 + struct.pack("<h", -16000) * 24) * 10
_EXTREMES = struct.pack("<hh", -32768, 32767) * 120
FRAMES = {
    "caller": ((0, _CALLER), (960, _EXTREMES)),
    "assistant": ((240, _ASSISTANT),),
}
PCM = {
    "caller": _CALLER + bytes(960) + _EXTREMES,
    "assistant": bytes(480) + _ASSISTANT + bytes(960),
}
_LEFT = zlib.compress(PCM["caller"], level=1)
_RIGHT = zlib.compress(PCM["assistant"], level=1)
_HEADER = json.dumps(
    {
        "version": 1,
        "window": 0,
        "samples": 1200,
        "caller": {
            "bytes": len(_LEFT),
            "frames": [[0, 0, 480], [960, 960, 240]],
            "peaks": [24000, 0, 32768],
        },
        "assistant": {
            "bytes": len(_RIGHT),
            "frames": [[240, 240, 480]],
            "peaks": [16000, 16000, 0],
        },
    },
    separators=(",", ":"),
).encode()
_WINDOW = struct.pack("<I", len(_HEADER)) + _HEADER + _LEFT + _RIGHT


def _index(state: str, end: int = len(_WINDOW)) -> bytes:
    payload = json.dumps(
        {
            "state": state,
            "samples": 1200,
            "callerBytes": len(_LEFT),
            "assistantBytes": len(_RIGHT),
            "windows": [[0, end]],
        },
        separators=(",", ":"),
    ).encode()
    return payload + struct.pack("<I", len(payload)) + b"REC1"


OPEN_PREFIX = _WINDOW + _index("open")
COMPLETE = OPEN_PREFIX + _index("complete")
CORRUPT = {
    "bad_magic": COMPLETE[:-4] + b"BAD!",
    "oversize_index": COMPLETE[:-8] + struct.pack("<I", 8193) + b"REC1",
    "window_past_end": OPEN_PREFIX + _index("complete", len(COMPLETE) + 1),
}

# Track, startMs, inclusive first and last WAV bytes, expected response.
SLICES = (
    ("caller", 0, 0, 3, b"RIFF"),
    ("caller", 40, 40, 43, b"\xe0\x01\x00\x00"),
    ("caller", 40, 43, 47, b"\x00\x00\x80\xff\x7f"),
    ("assistant", 10, 45, 46, b"\x3e\x80"),
    ("both", 10, 44, 45, b"\xff\x7f"),
    ("both", 10, 116, 117, b"\x00\x80"),
    ("both", 30, 44, 47, bytes(4)),
)
