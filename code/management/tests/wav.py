"""Made-up WAV files, also with a wrong header."""

import struct


def wav(samples=800, *, tag=1, channels=1, rate=8000, bits=16, claimed=None, extra=b""):
    frame = channels * bits // 8
    data = bytes(samples * frame)
    form = struct.pack("<4sIHHIIHH", b"fmt ", 16, tag, channels, rate, rate * frame, frame, bits)
    length = len(data) if claimed is None else claimed
    body = b"WAVE" + form + extra + struct.pack("<4sI", b"data", length) + data
    return struct.pack("<4sI", b"RIFF", len(body)) + body
