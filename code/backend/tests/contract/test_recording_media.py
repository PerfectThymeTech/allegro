"""Producer conformance to the shared recording exchange, independent of the reader."""

import json
import runpy
import struct
import zlib
from datetime import UTC, datetime
from pathlib import Path

import pytest

VECTORS = runpy.run_path(str(Path(__file__).parents[3] / "contracts/recording_vectors.py"))


def test_metadata_is_immutable_ascii_and_scoped_to_the_signed_source():
    from caller_runtime.domain.recording import Recording

    values = dict(
        id="t_" + "a" * 32,
        owner_key="b" * 64,
        source="test_lab",
        session_id="test-1",
        revision_id="rev-1",
        revision_number=1,
        started_at=datetime(2026, 1, 1, tzinfo=UTC),
    )
    recording = Recording(**values)
    assert recording.path == "v1/test/" + "a" * 32
    assert recording.metadata() == {
        "version": "1",
        "id": values["id"],
        "ownerKey": values["owner_key"],
        "environment": "int",
        "conversationId": "test-1",
        "leg": "1",
        "source": "test_lab",
        "revisionId": "rev-1",
        "revisionNumber": "1",
        "startedAt": "2026-01-01T00:00:00Z",
    }
    with pytest.raises(ValueError):
        recording.source = "quality_run"
    run = "1" * 32
    identifier = f"r_{run}_" + "2" * 32
    for source in ("simulated_caller", "quality_run"):
        item = Recording(**(values | {"id": identifier, "run_id": run, "source": source}))
        assert item.path == f"v1/run/{run}/" + "2" * 32
        assert item.metadata()["runId"] == run
    for changes in (
        {"id": "../bad"},
        {"source": "production"},
        {"environment": "prd"},
        {"source": "quality_run"},
        {"run_id": run},
        {"transcript": "forbidden"},
        {"started_at": datetime(2026, 1, 1)},
        {"revision_id": "bad\nid"},
        {"id": identifier, "source": "quality_run", "run_id": "3" * 32},
    ):
        with pytest.raises(ValueError):
            Recording(**(values | changes))


def index(block):
    assert block.endswith(b"REC1")
    length = int.from_bytes(block[-8:-4], "little")
    assert 0 < length <= 8192
    return json.loads(block[-8 - length : -8])


def window(block):
    size = struct.unpack("<I", block[:4])[0]
    header = json.loads(block[4 : 4 + size])
    offset = 4 + size
    for track in ("caller", "assistant"):
        end = offset + header[track]["bytes"]
        header[track]["pcm"] = zlib.decompress(block[offset:end])
        offset = end
    return header


def test_short_session_matches_shared_bytes_including_muted_gaps_and_partial_peak():
    from caller_runtime.services.recording_media import Encoder

    encoder = Encoder()
    frames = sorted(
        (at, track, pcm) for track, items in VECTORS["FRAMES"].items() for at, pcm in items
    )
    for at, track, pcm in frames:
        assert not list(encoder.push(at, track, pcm))
    data, terminal = encoder.finish(1200, True)
    assert data == VECTORS["OPEN_PREFIX"]
    assert data + terminal == VECTORS["COMPLETE"]
    assert not list(Encoder().finish(240000, True))


def test_bursts_split_at_boundaries_keep_observations_and_pad_through_stop():
    from caller_runtime.services.recording_media import Encoder

    encoder = Encoder()
    pcm = b"\x01\x00" * 480
    assert not list(encoder.push(119760, "assistant", pcm))
    assert not list(encoder.push(119760, "assistant", pcm))
    (first,) = encoder.push(120000, "caller", pcm)
    second, silence, terminal = encoder.finish(240001, False)
    assert window(first)["assistant"]["frames"] == [[119760, 119760, 240]]
    assert window(second)["assistant"]["frames"] == [[119760, 0, 240], [119760, 240, 480]]
    assert window(second)["assistant"]["pcm"] == pcm[480:] + pcm + bytes(240000 - 1440)
    assert window(second)["caller"]["pcm"] == pcm + bytes(240000 - 960)
    assert window(silence)["assistant"]["pcm"] == bytes(2)
    commit = index(terminal)
    assert commit["state"] == "incomplete" and commit["samples"] == 240001
    assert [pair[0] for pair in commit["windows"]] == [0, len(first), len(first) + len(second)]


def test_exact_track_limit_and_time_limit_are_incomplete(monkeypatch):
    from caller_runtime.services import recording_media as media

    pcm = b"\x01\x00" * 480
    for cap, samples in ((len(zlib.compress(pcm, 1)), 480), (28 * 1024**2, 14400000)):
        monkeypatch.setattr(media, "TRACK_LIMIT", cap)
        encoder = media.Encoder()
        assert not list(encoder.push(0, "caller", pcm))
        blocks = list(encoder.finish(samples, True))
        commit = index(blocks[-1])
        assert commit["state"] == "incomplete"
        assert commit["samples"] == samples and commit["callerBytes"] <= cap
        assert len(commit["windows"]) <= 120


def test_timing_overflow_seals_prefix_and_oversize_window_is_not_appended(monkeypatch):
    from caller_runtime.services import recording_media as media

    encoder = media.Encoder()
    for _ in range(4097):
        assert not list(encoder.push(0, "caller", bytes(2)))
    data, terminal = encoder.finish(0, True)
    assert len(window(data)["caller"]["frames"]) == 4096
    assert index(terminal)["state"] == "incomplete"
    monkeypatch.setattr(media, "TRACK_LIMIT", 1)
    encoder = media.Encoder()
    assert not list(encoder.push(0, "assistant", bytes(2)))
    (terminal,) = encoder.finish(1, True)
    assert index(terminal)["windows"] == []
    assert index(terminal)["state"] == "failed"
