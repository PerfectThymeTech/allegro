"""Recording telemetry carries only bounded measurements and opaque references."""

import hashlib
import json

import pytest
from opentelemetry.sdk.metrics.export import InMemoryMetricReader

from caller_runtime.metrics import RuntimeMetrics
from caller_runtime.observability import Telemetry
from tests.unit.test_metrics import points

RECORDING = "t_" + "a" * 32


def test_capture_events_share_trace_and_never_export_media_or_raw_locators(caplog):
    telemetry = Telemetry("caller-runtime", "live")
    try:
        with telemetry.span("http.request"):
            for action, outcome, reason, fields in (
                ("started", "success", "accepted", {"recording_id": RECORDING}),
                ("refused", "failure", "disabled", {}),
                (
                    "finished",
                    "success",
                    "complete",
                    {
                        "recording_id": RECORDING,
                        "duration_ms": 600000,
                        "size_bytes": 1024,
                    },
                ),
                ("failed", "failure", "storage_timeout", {"recording_id": RECORDING}),
            ):
                telemetry.event(
                    f"recording.{action}",
                    outcome,
                    reason=reason,
                    fields=fields,
                    correlation_id="fixture-1",
                )
        events = telemetry.events
        assert len(events) == 4
        assert {e["correlation_id"] for e in events} == {"fixture-1"}
        assert {e["trace_id"] for e in events} == {
            format(telemetry.spans[0].context.trace_id, "032x")
        }
        assert events[2]["duration_ms"] == "600000" and events[2]["size_bytes"] == "1024"
        assert events[3]["reason_code"] == "storage_timeout"
        assert events[0]["recording_ref"] == hashlib.sha256(RECORDING.encode()).hexdigest()
        target = {"recording_id": RECORDING}
        for invalid in (
            {"pcm": b"synthetic-private-audio"},
            {"recording_id": "https://synthetic-private.invalid"},
            {"exception": RuntimeError("synthetic-private-detail")},
            {"duration_ms": 600001},
            {"size_bytes": -1},
            {"size_bytes": True},
            {"size_bytes": 96 * 1024**2 + 1},
        ):
            with pytest.raises(ValueError):
                telemetry.event(
                    "recording.finished", "success", reason="complete", fields=target | invalid
                )
        for reason in ("synthetic-private-text", "storage_timeout"):
            with pytest.raises(ValueError):
                telemetry.event("recording.started", "success", reason=reason, fields=target)
        with pytest.raises(ValueError):
            telemetry.event("recording.refused", "failure", reason="disabled", mode="speech")
        with pytest.raises(ValueError):
            telemetry.event("recording.started", "success", reason="accepted")
        with pytest.raises(ValueError):
            telemetry.event("recording.played", "success", reason="play")
        assert telemetry.events == events
        exported = caplog.text + json.dumps(events) + telemetry.spans[0].to_json()
        assert RECORDING not in exported and "synthetic-private" not in exported
    finally:
        telemetry.close()


def test_recording_metrics_are_bounded_aggregates():
    reader = InMemoryMetricReader()
    metrics = RuntimeMetrics(mode="live", reader=reader)
    try:
        for outcome in ("started", "refused", "failed", "finished", "failed"):
            metrics.recording(outcome)
        metrics.recording_workers(5)
        metrics.saturation("recording_queue", 1)
        metrics.recording_store_duration(0.5)
        metrics.dependency_failure("recording_store", "deadline")
        with pytest.raises(ValueError):
            metrics.recording(RECORDING)
        with pytest.raises(ValueError):
            metrics.recording_workers(6)
        with pytest.raises(ValueError):
            metrics.recording_store_duration(float("nan"))
        values = points(reader)
        assert {p.attributes["outcome"]: p.value for p in values["caller.recordings"]} == {
            "started": 1,
            "refused": 1,
            "failed": 2,
            "finished": 1,
        }
        assert values["caller.recording.workers"][0].value == 5
        assert values["caller.recording.store.duration"][0].sum == 0.5
        assert RECORDING not in repr(values)
    finally:
        metrics.close()
