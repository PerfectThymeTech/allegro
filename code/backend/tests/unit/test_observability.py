"""Application traces and structured events must never carry caller content."""

import json
from datetime import datetime

import pytest

from caller_runtime.observability import DIAGNOSTICS, Telemetry


def test_runtime_lifecycle_binds_explicit_bounded_nonblocking_alert_sink():
    from queue import Queue

    from fastapi.testclient import TestClient

    from caller_runtime.main import create_app

    pending = Queue(maxsize=1)
    attempted = []

    def enqueue(event):
        attempted.append(event)
        pending.put_nowait(event)

    application = create_app(alert_sink=enqueue)
    with TestClient(application) as client:
        assert client.get("/readyz").status_code == 200
        telemetry = application.state.telemetry
        with telemetry.span(
            "test.work", headers={"traceparent": "00-" + "1" * 32 + "-" + "2" * 16 + "-01"}
        ):
            for _ in range(3):
                telemetry.event(
                    "test.work",
                    "failure",
                    mode="text",
                    reason="unavailable",
                    correlation_id="cross-service-fixture",
                )
        telemetry.event(
            "test.alert",
            "failure",
            mode="speech",
            reason="cleanup_uncertain",
            correlation_id="cross-service-fixture",
        )
        assert pending.qsize() == 1 and len(attempted) == 2
        event = pending.get_nowait()
        assert event["service"] == "caller-runtime" and event["event"] == "test.alert"
        assert event["correlation_id"] == "cross-service-fixture"
        assert event["trace_id"] == "1" * 32
        assert set(event) <= {
            "timestamp",
            "severity",
            "service",
            "environment",
            "event",
            "outcome",
            "correlation_id",
            "trace_id",
            "span_id",
            "kind",
            "reason_code",
        }
        event["reason_code"] = "detached-fixture"
        assert all(item.get("reason_code") != "detached-fixture" for item in telemetry.events)
    telemetry.event("test.alert", "failure", mode="text", reason="dependency_failures")
    assert len(attempted) == 2 and not telemetry.events


def test_test_alert_thresholds_are_bounded_correlated_and_content_free():
    clock, delivered = [0.0], []
    telemetry = Telemetry(
        "caller-runtime", "local", monotonic=lambda: clock[0], alert_sink=delivered.append
    )
    try:
        for _ in range(2):
            telemetry.event("test.work", "failure", mode="text", reason="unavailable")
        assert not delivered
        telemetry.event("test.work", "success", mode="text", reason="ready")
        telemetry.event("test.work", "failure", mode="text", reason="unavailable")
        assert not delivered
        for _ in range(2):
            telemetry.event("test.work", "failure", mode="text", reason="unavailable")
        assert [event["reason_code"] for event in delivered] == ["dependency_failures"]
        for _ in range(19):
            telemetry.event(
                "test.latency",
                "success",
                mode="text",
                reason="ready",
                measurement="backend_first_text_seconds",
                value=2.1,
            )
        assert len(delivered) == 1
        telemetry.event(
            "test.latency",
            "success",
            mode="text",
            reason="ready",
            measurement="backend_first_text_seconds",
            value=2.1,
        )
        assert delivered[-1]["reason_code"] == "latency_high"
        telemetry.event(
            "test.cleanup",
            "failure",
            mode="speech",
            reason="cleanup_pending",
            correlation_id="cleanup-fixture",
        )
        clock[0] = 10
        telemetry.poll_alerts()
        assert len(delivered) == 2
        clock[0] = 10.001
        telemetry.poll_alerts()
        assert delivered[-1]["reason_code"] == "cleanup_uncertain"
        assert delivered[-1]["correlation_id"] == "cleanup-fixture"
        telemetry.event(
            "test.cleanup",
            "success",
            mode="speech",
            reason="stopped",
            correlation_id="cleanup-fixture",
        )
        clock[0] = 301
        for _ in range(19):
            telemetry.event(
                "test.latency",
                "success",
                mode="text",
                reason="ready",
                measurement="backend_first_text_seconds",
                value=2.1,
            )
        assert len(delivered) == 3
        telemetry.event(
            "test.session",
            "failure",
            mode="speech",
            reason="cleanup_pending",
            correlation_id="already-waited",
        )
        telemetry.event(
            "test.latency",
            "failure",
            mode="speech",
            reason="cleanup_pending",
            correlation_id="already-waited",
            measurement="cleanup_seconds",
            value=10.1,
        )
        assert len(delivered) == 4 and delivered[-1]["reason_code"] == "cleanup_uncertain"
        assert all(event["event"] == "test.alert" for event in delivered)
        assert all(
            set(event)
            <= {
                "timestamp",
                "severity",
                "service",
                "environment",
                "event",
                "outcome",
                "correlation_id",
                "trace_id",
                "span_id",
                "kind",
                "reason_code",
            }
            for event in delivered
        )
    finally:
        telemetry.close()


def test_alert_windows_and_owned_timers_remain_bounded_and_close(monkeypatch):
    from types import SimpleNamespace

    from caller_runtime import observability

    timers = []

    class Timer:
        cancelled = False

        def cancel(self):
            self.cancelled = True

    def schedule(delay, callback):
        assert 0 < delay <= 10.001
        timer = Timer()
        timers.append(timer)
        return timer

    monkeypatch.setattr(
        observability.asyncio, "get_running_loop", lambda: SimpleNamespace(call_later=schedule)
    )
    telemetry = Telemetry("caller-runtime", "local", monotonic=lambda: 0.0)
    for number in range(10):
        telemetry.event(
            "test.cleanup",
            "failure",
            mode="text",
            reason="cleanup_pending",
            correlation_id="pending-" + str(number),
        )
    assert len(telemetry._pending_cleanup) == len(timers) == 5
    for _ in range(600):
        telemetry.event(
            "test.latency",
            "success",
            mode="text",
            reason="ready",
            measurement="backend_first_text_seconds",
            value=0.1,
        )
    assert len(telemetry._response_samples["text"]) == 512
    telemetry.close()
    assert all(timer.cancelled for timer in timers) and not telemetry._pending_cleanup
    telemetry.event("test.cleanup", "failure", mode="text", reason="cleanup_pending")
    assert not telemetry.events and not telemetry._pending_cleanup


def test_alert_sink_failure_never_exposes_provider_details(caplog):
    def sink(event):
        raise RuntimeError("synthetic-private-alert-sink-body")

    telemetry = Telemetry("caller-runtime", "local", alert_sink=sink)
    for _ in range(3):
        telemetry.event("test.work", "failure", mode="text", reason="unavailable")
    assert any(event["event"] == "test.alert" for event in telemetry.events)
    assert "synthetic-private-alert-sink-body" not in caplog.text
    telemetry.close()


@pytest.mark.parametrize(
    "key",
    [
        "credential",
        "prompt",
        "audio",
        "transcript",
        "tool_arguments",
        "tool_result",
        "permit",
        "provider_body",
        "session_id",
        "actor_id",
    ],
)
def test_sensitive_trace_attributes_are_rejected(key: str) -> None:
    telemetry = Telemetry("caller-runtime", "local")
    with pytest.raises(ValueError, match="unsafe_trace_attribute"):
        with telemetry.span("http.request", {key: "sensitive-synthetic-content"}):
            pytest.fail("Forbidden trace attribute accepted")
    assert not telemetry.spans
    telemetry.close()


def test_trace_context_propagates_without_baggage() -> None:
    telemetry = Telemetry("caller-runtime", "local")
    incoming = "00-" + "1" * 32 + "-" + "2" * 16 + "-01"
    with telemetry.span(
        "http.request", headers={"traceparent": incoming, "baggage": "prompt=secret"}
    ):
        headers = telemetry.headers()
        assert set(headers) == {"traceparent"}
        assert headers["traceparent"].split("-")[1] == "1" * 32
        telemetry.event("request", "success", correlation_id="runtime-001")
    span = telemetry.spans[-1]
    assert span.context.trace_id == int("1" * 32, 16)
    assert span.parent.span_id == int("2" * 16, 16)
    event = telemetry.events[-1]
    assert {
        "timestamp",
        "severity",
        "service",
        "environment",
        "event",
        "outcome",
        "correlation_id",
        "trace_id",
        "span_id",
    } <= event.keys()
    assert (
        datetime.fromisoformat(event["timestamp"].replace("Z", "+00:00"))
        .utcoffset()
        .total_seconds()
        == 0
    )
    assert event["service"] == "caller-runtime"
    assert event["environment"] == "local"
    assert event["correlation_id"] == "runtime-001"
    assert event["trace_id"] == "1" * 32
    assert "secret" not in json.dumps(event)
    telemetry.close()


def test_multimodal_metadata_uses_fixed_vocabulary_and_correlated_safe_events():
    telemetry = Telemetry("caller-runtime", "local")
    with telemetry.span(
        "test.session",
        {"http.route": "/v1/conversations/voice", "test.kind": "voice", "test.phase": "active"},
    ):
        telemetry.event(
            "test.session",
            "success",
            correlation_id="test-runtime-001",
            mode="speech",
            reason="ready",
        )
    event = telemetry.events[-1]
    assert event["kind"] == "voice" and event["reason_code"] == "ready"
    assert event["correlation_id"] == "test-runtime-001"
    assert event["trace_id"] and event["span_id"]
    assert set(event) == {
        "timestamp",
        "severity",
        "service",
        "environment",
        "event",
        "outcome",
        "correlation_id",
        "trace_id",
        "span_id",
        "kind",
        "reason_code",
    }
    with telemetry.span("configuration.refresh", {"http.route": "/v2/runtime/configuration"}):
        telemetry.event("configuration", "success")
    assert len(telemetry.spans) == len(telemetry.events) == 2
    telemetry.close()


@pytest.mark.parametrize(
    "mode,reason", [("synthetic-private-mode", "ready"), ("text", "synthetic-private-reason")]
)
def test_multimodal_metadata_rejects_unbounded_mode_or_reason(mode, reason, caplog):
    telemetry = Telemetry("caller-runtime", "local")
    with pytest.raises(ValueError, match="unsafe_test_metadata"):
        telemetry.event("test.session", "failure", mode=mode, reason=reason)
    assert not telemetry.events and "synthetic-private" not in caplog.text
    telemetry.close()


def test_test_usage_latency_and_delegation_measurements_are_closed_and_content_free(caplog):
    telemetry = Telemetry("caller-runtime", "local")
    try:
        telemetry.event(
            "test.usage",
            "success",
            mode="speech",
            reason="stopped",
            measurement="voice_seconds_final",
            value=3.5,
        )
        telemetry.event(
            "test.latency",
            "success",
            mode="text",
            reason="ready",
            measurement="backend_first_text_seconds",
            value=0.25,
        )
        telemetry.event("test.delegation", "success", mode="speech", reason="ready")
        assert telemetry.events[0]["measurement"] == "voice_seconds_final"
        assert telemetry.events[0]["value"] == "3.5"
        assert telemetry.events[1]["value"] == "0.25"
        for value in (float("nan"), float("inf"), -1, True, "synthetic-private-value"):
            with pytest.raises(ValueError):
                telemetry.event(
                    "test.usage",
                    "success",
                    mode="speech",
                    reason="ready",
                    measurement="voice_seconds_final",
                    value=value,
                )
        with pytest.raises(ValueError):
            telemetry.event(
                "test.usage",
                "success",
                mode="speech",
                reason="ready",
                measurement="synthetic-private-label",
                value=1,
            )
        with pytest.raises(ValueError):
            telemetry.event("request", "success", measurement="voice_seconds_final", value=1)
        assert len(telemetry.events) == 3 and "synthetic-private" not in caplog.text
        telemetry.event("test.usage", "failure", mode="text", reason="unavailable")
        assert "value" not in telemetry.events[-1]
    finally:
        telemetry.close()


def test_model_requests_have_closed_fields_and_raise_no_alert(caplog):
    delivered = []
    telemetry = Telemetry("caller-runtime", "local", alert_sink=delivered.append)
    allowed = {
        "role": ["welcome", "routing", "goodbye", "ordinary"],
        "model": ["strong", "fast", "strong_for_fast"],
        "first": [True, False],
        "connection_reused": [True, False],
        "request_seconds": [0, 0.25, 600.0],
        "input_tokens": [0, 2150],
        "cached_tokens": [0, 1536],
    }
    refused = {
        "role": ["synthetic-private-agent", True],
        "model": ["synthetic-private-deployment", None],
        "first": ["true", 1],
        "connection_reused": ["false", 0],
        "request_seconds": [-1, float("nan"), 601, True, "1"],
        "input_tokens": [-1, 1.5, True, "8", 2**31 + 1],
        "cached_tokens": [-1, 1.5, False, "8", 2**31 + 1],
        "agent": ["synthetic-private-agent"],
    }
    outcomes = {
        "ready": "success",
        "interrupted": "success",
        "unavailable": "failure",
        "deadline": "failure",
    }

    def request(reason, outcome, **fields):
        telemetry.event("test.model.request", outcome, mode="speech", reason=reason, fields=fields)

    try:
        for name, values in allowed.items():
            for value in values:
                request("ready", "success", **{name: value})
                shown = str(value).lower() if type(value) is bool else str(value)
                assert telemetry.events[-1][name] == shown
        count = len(telemetry.events)
        for name, values in refused.items():
            for value in values:
                with pytest.raises(ValueError, match="unsafe_test_field"):
                    request("ready", "success", **{name: value})
        for reason, outcome in outcomes.items():
            with pytest.raises(ValueError, match="unsafe_test_metadata"):
                request(reason, "failure" if outcome == "success" else "success")
        with pytest.raises(ValueError, match="unsafe_test_metadata"):
            request("completed", "success")
        assert len(telemetry.events) == count and "synthetic-private" not in caplog.text
        for _ in range(4):
            for reason, outcome in outcomes.items():
                request(reason, outcome, role="routing", model="fast")
        telemetry.poll_alerts()
        assert not delivered
        assert {event["event"] for event in telemetry.events} == {"test.model.request"}
    finally:
        telemetry.close()


def test_exception_content_is_not_recorded_and_capture_is_bounded() -> None:
    telemetry = Telemetry("caller-runtime", "local")
    with pytest.raises(RuntimeError):
        with telemetry.span("http.request"):
            raise RuntimeError("sensitive-internal-content")
    assert "sensitive-internal-content" not in telemetry.spans[-1].to_json()
    for sequence in range(600):
        with telemetry.span("http.request"):
            telemetry.event("request", "success", correlation_id=f"probe-{sequence}")
    assert len(telemetry.spans) <= 512
    assert len(telemetry.events) <= 512
    telemetry.close()
    telemetry.close()


def test_history_store_event_carries_only_outcome_and_latency():
    telemetry = Telemetry("caller-runtime", "local")
    try:
        telemetry.event("history.store", "success", measurement="store_seconds", value=0.01)
        event = telemetry.events[-1]
        assert event["event"] == "history.store" and event["measurement"] == "store_seconds"
        assert "kind" not in event and "reason_code" not in event
        with pytest.raises(ValueError, match="unsafe_test_metadata"):
            telemetry.event("history.store", "success", mode="text", reason="ready")
        with pytest.raises(ValueError, match="unsafe_test_measurement"):
            telemetry.event("history.store", "success", measurement="work_seconds", value=1)
    finally:
        telemetry.close()


def test_status_probe_event_carries_only_model_outcome_and_duration():
    telemetry = Telemetry("caller-runtime", "local")
    try:
        telemetry.event("status.probe", "failure", measurement="voice_probe_seconds", value=2.0)
        event = telemetry.events[-1]
        assert event["event"] == "status.probe" and event["outcome"] == "failure"
        assert event["measurement"] == "voice_probe_seconds" and event["value"] == "2.0"
        assert "kind" not in event and "reason_code" not in event
        assert "openai.azure.com" not in json.dumps(event)
        with pytest.raises(ValueError, match="unsafe_test_measurement"):
            telemetry.event("status.probe", "success", measurement="host_seconds", value=1)
        with pytest.raises(ValueError, match="unsafe_test_metadata"):
            telemetry.event("status.probe", "success", mode="text", reason="ready")
    finally:
        telemetry.close()


def test_only_a_second_voice_attempt_can_be_a_diagnostic_event_with_success():
    telemetry = Telemetry("caller-runtime", "local")
    try:
        for outcome in ("success", "failure"):
            telemetry.diagnostic("test.live.second_attempt", mode="speech", outcome=outcome)
            assert telemetry.events[-1]["outcome"] == outcome
        recorded = len(telemetry.events)
        for name in DIAGNOSTICS.keys() - {"test.live.second_attempt"}:
            mode = None if name == "test.clock.refused" else "speech"
            with pytest.raises(ValueError, match="unsafe_diagnostic"):
                telemetry.diagnostic(name, mode=mode, outcome="success")
        with pytest.raises(ValueError, match="unsafe_diagnostic"):
            telemetry.diagnostic("test.live.second_attempt", mode="speech", outcome="unknown")
        assert len(telemetry.events) == recorded
    finally:
        telemetry.close()


def test_diagnostic_events_follow_the_event_schema_and_drop_free_text(caplog):
    telemetry = Telemetry("caller-runtime", "live")
    try:
        with caplog.at_level("WARNING", logger="caller-runtime.events"):
            telemetry.diagnostic(
                "test.work.failure", mode="text", error="PermissionError", code="model_unavailable"
            )
            telemetry.diagnostic(
                "test.admission.failure",
                mode="speech",
                error="RuntimeError",
                code="Synthetic provider said: caller name is Alice",
            )
            telemetry.diagnostic(
                "test.speech.unobserved",
                mode="speech",
                numbers={
                    "end_ms": 25400,
                    "since_first_frame_ms": 46348,
                    "since_last_frame_ms": None,
                },
            )
            telemetry.diagnostic(
                "test.session.failure",
                mode="speech",
                error="PermissionError",
                code="live_unavailable",
            )
        work, admission, speech, session = telemetry.events[-4:]
        for event in (work, admission, speech, session):
            assert {
                "timestamp",
                "severity",
                "service",
                "environment",
                "event",
                "outcome",
                "correlation_id",
                "trace_id",
                "span_id",
            } <= event.keys()
            assert event["severity"] == "WARNING" and event["outcome"] == "failure"
        assert (
            work["error_class"] == "PermissionError" and work["error_code"] == "model_unavailable"
        )
        # Anything outside the closed shape of a fixed code is dropped, never logged.
        assert "error_code" not in admission and "Alice" not in caplog.text
        assert speech["end_ms"] == "25400" and "since_last_frame_ms" not in speech
        assert session["kind"] == "voice" and session["error_code"] == "live_unavailable"
        assert [json.loads(record.message)["event"] for record in caplog.records] == [
            "test.work.failure",
            "test.admission.failure",
            "test.speech.unobserved",
            "test.session.failure",
        ]
        for name, keywords in (
            ("test.unknown", {}),
            ("test.work.failure", {"numbers": {"end_ms": 1}}),
            ("test.speech.unobserved", {"numbers": {"end_ms": 1.5}}),
        ):
            with pytest.raises(ValueError, match="unsafe_diagnostic"):
                telemetry.diagnostic(name, mode="speech", **keywords)
        for name, mode in (
            ("test.work.failure", "video"),
            ("test.work.failure", None),
            ("test.clock.refused", "text"),
        ):
            with pytest.raises(ValueError, match="unsafe_diagnostic"):
                telemetry.diagnostic(name, mode=mode)
    finally:
        telemetry.close()


def test_library_request_logs_stay_out_of_the_structured_application_log():
    import logging

    telemetry = Telemetry("caller-runtime", "live")
    try:
        # On int each authority read logged about forty unstructured header lines at INFO.
        for name in (
            "azure.core.pipeline.policies.http_logging_policy",
            "azure.identity",
            "httpx",
            "uvicorn.access",
        ):
            assert not logging.getLogger(name).isEnabledFor(logging.INFO)
            assert logging.getLogger(name).isEnabledFor(logging.WARNING)
        assert logging.getLogger("caller-runtime.events").isEnabledFor(logging.INFO)
    finally:
        telemetry.close()


def test_greeting_speech_parts_and_progress_events_use_closed_sets(caplog):
    telemetry = Telemetry("caller-runtime", "local")
    try:
        telemetry.event(
            "test.greeting",
            "success",
            mode="speech",
            reason="ready",
            measurement="greeting_seconds",
            value=1.5,
        )
        telemetry.event(
            "test.greeting",
            "success",
            mode="text",
            reason="fallback",
            measurement="greeting_seconds",
            value=4.0,
        )
        telemetry.event(
            "test.greeting",
            "failure",
            mode="speech",
            reason="deadline",
            measurement="greeting_seconds",
            value=5.0,
        )
        telemetry.event("test.greeting", "success", mode="speech", reason="skipped")
        telemetry.event(
            "test.speech_parts",
            "success",
            mode="speech",
            reason="ready",
            measurement="parts",
            value=5,
        )
        telemetry.event(
            "test.speech_parts",
            "success",
            mode="speech",
            reason="ready",
            measurement="dropped_parts",
            value=2,
        )
        for reason in ("still_working", "waiting_for_input", "completed", "failed"):
            telemetry.event("test.progress", "success", mode="text", reason=reason)
        telemetry.event("test.progress", "success", mode="speech", reason="cancellation_confirmed")
        for reason in ("rate_limited", "stale", "fallback_line"):
            telemetry.event("test.progress", "failure", mode="speech", reason=reason)
        events = telemetry.events
        assert len(events) == 14
        assert events[0]["event"] == "test.greeting" and events[0]["kind"] == "voice"
        assert events[0]["measurement"] == "greeting_seconds" and events[0]["value"] == "1.5"
        assert events[1]["reason_code"] == "fallback" and events[1]["kind"] == "text"
        assert events[3]["reason_code"] == "skipped" and "measurement" not in events[3]
        assert events[5]["measurement"] == "dropped_parts"
        with pytest.raises(ValueError, match="unsafe_test_metadata"):
            telemetry.event("test.progress", "success", mode="text", reason="synthetic-private")
        with pytest.raises(ValueError, match="unsafe_test_measurement"):
            telemetry.event(
                "test.greeting",
                "success",
                mode="text",
                reason="ready",
                measurement="parts",
                value=1,
            )
        with pytest.raises(ValueError, match="unsafe_test_measurement"):
            telemetry.event(
                "test.speech_parts",
                "success",
                mode="speech",
                reason="ready",
                measurement="greeting_seconds",
                value=1,
            )
        with pytest.raises(ValueError, match="unsafe_test_measurement"):
            telemetry.event(
                "test.greeting",
                "success",
                mode="text",
                reason="ready",
                measurement="greeting_seconds",
                value="synthetic-private-text",
            )
        assert len(telemetry.events) == 14 and "synthetic-private" not in caplog.text
        assert all(
            set(event)
            <= {
                "timestamp",
                "severity",
                "service",
                "environment",
                "event",
                "outcome",
                "correlation_id",
                "trace_id",
                "span_id",
                "kind",
                "reason_code",
                "measurement",
                "value",
            }
            for event in events
        )
    finally:
        telemetry.close()


def test_handover_history_and_delegation_events_use_closed_fields(caplog):
    telemetry = Telemetry("caller-runtime", "local")
    try:
        telemetry.event(
            "test.handover",
            "success",
            mode="text",
            reason="applied",
            fields={"source_role": "routing", "destination_role": "ordinary", "path": "routing"},
        )
        for reason in ("refused_graph", "refused_stale", "refused_budget", "refused_step_limit"):
            telemetry.event(
                "test.handover",
                "failure",
                mode="speech",
                reason=reason,
                fields={"source_role": "ordinary", "destination_role": "ordinary", "path": "peer"},
            )
        for kib in ("<16", "16-64", "64-128", "128-192", ">=192"):
            telemetry.event(
                "test.history", "success", mode="text", reason="ready", fields={"history_kib": kib}
            )
        telemetry.event(
            "test.history",
            "success",
            mode="speech",
            reason="condensed",
            fields={"history_kib": ">=192"},
        )
        telemetry.event(
            "test.history", "failure", mode="text", reason="limit", fields={"history_kib": ">=192"}
        )
        telemetry.event(
            "test.delegation",
            "success",
            mode="speech",
            reason="ready",
            fields={
                "first_role": "routing",
                "handled_role": "ordinary",
                "handed_on": True,
                "untranscribed": False,
                "transcript_gap_seconds": 0.7,
            },
        )
        telemetry.event(
            "test.latency",
            "success",
            mode="text",
            reason="ready",
            measurement="handover_seconds",
            value=1.25,
            fields={"path": "direct"},
        )
        telemetry.event(
            "test.latency",
            "success",
            mode="speech",
            reason="ready",
            measurement="transcription_wait_seconds",
            value=0.5,
        )
        events = telemetry.events
        assert len(events) == 15
        assert events[0]["path"] == "routing" and events[0]["source_role"] == "routing"
        assert events[0]["reason_code"] == "applied" and events[1]["reason_code"] == "refused_graph"
        assert events[5]["history_kib"] == "<16" and events[10]["reason_code"] == "condensed"
        delegation = events[12]
        assert delegation["handed_on"] == "true" and delegation["untranscribed"] == "false"
        assert float(delegation["transcript_gap_seconds"]) == 0.7
        assert events[13]["measurement"] == "handover_seconds" and events[13]["path"] == "direct"
        unsafe = [
            ("test.handover", {"path": "synthetic-private"}),
            ("test.handover", {"source_role": "Billing agent"}),
            ("test.handover", {"history_kib": "<16"}),
            ("test.history", {"history_kib": "17"}),
            ("test.delegation", {"handed_on": "yes"}),
            ("test.delegation", {"untranscribed": 1}),
            ("test.delegation", {"transcript_gap_seconds": -0.1}),
            ("test.delegation", {"transcript_gap_seconds": 600.1}),
            ("test.delegation", {"transcript_gap_seconds": True}),
            ("test.delegation", {"transcript_gap_seconds": "synthetic-private"}),
            ("test.work", {"path": "peer"}),
            ("test.handover", {"transcript": "synthetic-private"}),
        ]
        for name, fields in unsafe:
            with pytest.raises(ValueError, match="unsafe_test_field"):
                telemetry.event(name, "success", mode="text", reason="ready", fields=fields)
        with pytest.raises(ValueError, match="unsafe_test_metadata"):
            telemetry.event("test.handover", "failure", mode="text", reason="refused_by_user_text")
        with pytest.raises(ValueError, match="unsafe_test_field"):
            telemetry.event("startup", "success", fields={"path": "peer"})
        assert len(telemetry.events) == 15 and "synthetic-private" not in caplog.text
    finally:
        telemetry.close()


def test_a_repeated_check_names_a_fixed_cause(caplog):
    """Issue 709: `test.check` has closed values and no text of the store."""
    telemetry = Telemetry("caller-runtime", "local")
    try:
        for cause in ("state_slow", "state_refused", "sign_in_unavailable"):
            for outcome, reason in (("success", "recovered"), ("failure", "ended")):
                telemetry.event(
                    "test.check",
                    outcome,
                    mode="speech",
                    reason=reason,
                    fields={"cause": cause, "check_seconds": 1.25},
                )
        assert [(e["reason_code"], e["cause"]) for e in telemetry.events][:2] == [
            ("recovered", "state_slow"),
            ("ended", "state_slow"),
        ]
        assert len(telemetry.events) == 6
        for fields in ({"cause": "synthetic-private"}, {"message": "synthetic-private"}):
            with pytest.raises(ValueError, match="unsafe_test_field"):
                telemetry.event(
                    "test.check", "failure", mode="speech", reason="ended", fields=fields
                )
        assert "synthetic-private" not in caplog.text
    finally:
        telemetry.close()


def test_slot_release_and_unconfirmed_cleanup_events_use_closed_sets(caplog):
    """Feature 008 (FR-029): `test.slot` and the `unconfirmed` cleanup reason, without content."""
    from caller_runtime.observability import SLOT_FAILURES, slot_failure

    telemetry = Telemetry("caller-runtime", "local")
    try:
        assert SLOT_FAILURES == {
            "live_start",
            "live_connection",
            "live_unconfirmed",
            "model",
            "state_store",
            "browser",
            "restart",
            "cleanup",
            "other",
        }
        for failure in sorted(SLOT_FAILURES):
            for by in ("close", "sweep_fenced", "sweep_owner"):
                telemetry.event(
                    "test.slot",
                    "success",
                    mode="speech",
                    reason="released",
                    measurement="slot_release_seconds",
                    value=12.5,
                    fields={"failure": failure, "unconfirmed": True, "by": by},
                )
        for unconfirmed in ("live", "model", "live+model"):
            telemetry.event(
                "test.cleanup",
                "failure",
                mode="text",
                reason="unconfirmed",
                fields={"unconfirmed": unconfirmed},
            )
        events = telemetry.events
        slot = [event for event in events if event["event"] == "test.slot"]
        assert len(slot) == 27
        assert set(slot[0]) == {
            "timestamp",
            "severity",
            "service",
            "environment",
            "event",
            "outcome",
            "correlation_id",
            "trace_id",
            "span_id",
            "kind",
            "reason_code",
            "failure",
            "unconfirmed",
            "by",
            "measurement",
            "value",
        }
        assert (slot[0]["unconfirmed"], slot[0]["measurement"]) == ("true", "slot_release_seconds")
        for name, fields in (
            ("test.slot", {"failure": "synthetic-private"}),
            ("test.slot", {"by": "operator"}),
            ("test.slot", {"unconfirmed": "yes"}),
            ("test.cleanup", {"unconfirmed": "capability"}),
            ("test.slot", {"transcript": "synthetic-private"}),
        ):
            with pytest.raises(ValueError, match="unsafe_test_field"):
                telemetry.event(name, "success", mode="speech", reason="released", fields=fields)
        with pytest.raises(ValueError, match="unsafe_test_measurement"):
            telemetry.event(
                "test.slot",
                "success",
                mode="speech",
                reason="released",
                measurement="cleanup_seconds",
                value=1,
            )
        assert "synthetic-private" not in caplog.text
        # Internal error codes map to the closed categories; anything else is `other`.
        assert slot_failure("browser_silent") == "browser"
        assert slot_failure("live_closure_unverified") == "live_unconfirmed"
        assert slot_failure("live_unavailable") == "live_connection"
        assert slot_failure("live_identity_unavailable") == "live_start"
        assert slot_failure("model_unavailable") == "model"
        assert slot_failure("authority_unavailable") == "state_store"
        assert slot_failure("synthetic private text") == "other"
        assert slot_failure(None) == "other"
    finally:
        telemetry.close()


def test_server_side_end_events_use_closed_sets_without_content(caplog):
    """Feature 008 (FR-029): `test.session.end` names the reason and the goodbye, nothing more."""
    from caller_runtime.observability import GOODBYES

    telemetry = Telemetry("caller-runtime", "local")
    try:
        assert GOODBYES == {"delivered", "fallback", "not_delivered"}
        for reason in ("inactivity", "time_limit", "other"):
            for goodbye in sorted(GOODBYES):
                for cancelled in (False, True):
                    telemetry.event(
                        "test.session.end",
                        "failure" if goodbye == "not_delivered" else "success",
                        mode="speech",
                        reason=reason,
                        measurement="goodbye_seconds",
                        value=6.5,
                        fields={"goodbye": goodbye, "cancelled_wait": cancelled},
                    )
        ended = [event for event in telemetry.events if event["event"] == "test.session.end"]
        assert len(ended) == 18
        assert set(ended[0]) == {
            "timestamp",
            "severity",
            "service",
            "environment",
            "event",
            "outcome",
            "correlation_id",
            "trace_id",
            "span_id",
            "kind",
            "reason_code",
            "goodbye",
            "cancelled_wait",
            "measurement",
            "value",
        }
        assert {(event["reason_code"], event["outcome"]) for event in ended} >= {
            ("inactivity", "success"),
            ("time_limit", "failure"),
            ("other", "success"),
        }
        assert {event["cancelled_wait"] for event in ended} == {"true", "false"}
        for fields in (
            {"goodbye": "Thank you for calling, goodbye."},
            {"goodbye": "spoken"},
            {"cancelled_wait": "yes"},
            {"text": "synthetic-private"},
        ):
            with pytest.raises(ValueError, match="unsafe_test_field"):
                telemetry.event(
                    "test.session.end", "success", mode="speech", reason="inactivity", fields=fields
                )
        with pytest.raises(ValueError, match="unsafe_test_measurement"):
            telemetry.event(
                "test.session.end",
                "success",
                mode="speech",
                reason="inactivity",
                measurement="greeting_seconds",
                value=1,
            )
        with pytest.raises(ValueError):
            telemetry.event("test.session.end", "success", mode="speech", reason="goodbye_said")
        assert "Thank you for calling" not in caplog.text
    finally:
        telemetry.close()


def test_the_question_to_a_silent_caller_is_logged_without_words():
    """Feature 584 (FR-008): `test.idle.question` tells whether it was sent, nothing more."""
    telemetry = Telemetry("caller-runtime", "local")
    try:
        for outcome, reason, moment in (
            ("success", "asked", True),
            ("failure", "unavailable", False),
        ):
            telemetry.event(
                "test.idle.question",
                outcome,
                mode="speech",
                reason=reason,
                fields={"moment": moment},
            )
        assert [
            (event["outcome"], event["reason_code"], event["moment"]) for event in telemetry.events
        ] == [("success", "asked", "true"), ("failure", "unavailable", "false")]
        for fields in ({"moment": "Take your time."}, {"question": "Are you still there?"}):
            with pytest.raises(ValueError, match="unsafe_test_field"):
                telemetry.event(
                    "test.idle.question", "success", mode="speech", reason="asked", fields=fields
                )
        with pytest.raises(ValueError, match="unsafe_test_metadata"):
            telemetry.event(
                "test.idle.question", "success", mode="speech", reason="Are you still there?"
            )
    finally:
        telemetry.close()


def test_entries_of_a_model_failure_hold_only_fixed_codes():
    """Feature 740 (FR-013): no words of the call and no text of the service."""
    telemetry = Telemetry("caller-runtime", "local")
    words = "The caller said: my invoice"
    try:
        for name in ("test.model.replaced", "test.model.broken"):
            telemetry.diagnostic(name, mode="speech", error=words, code=words)
            entry = telemetry.events[-1]
            assert (entry["event"], entry["outcome"]) == (name, "failure")
            assert not {"error_class", "error_code"} & entry.keys()
            telemetry.diagnostic(name, mode="text", error="TimeoutError", code="strong_failed")
            entry = telemetry.events[-1]
            assert (entry["error_class"], entry["error_code"]) == ("TimeoutError", "strong_failed")
        for reason in ("model_broken", "service_unavailable"):
            telemetry.event("test.alert", "failure", mode="text", reason=reason)
            assert telemetry.events[-1]["reason_code"] == reason
        with pytest.raises(ValueError, match="unsafe_test_metadata"):
            telemetry.event("test.alert", "failure", mode="text", reason=words)
        assert words not in json.dumps(telemetry.events)
    finally:
        telemetry.close()


def test_delivery_events_carry_only_the_reason():
    """Feature 542 (FR-005): an answer was sent again (success) or not delivered (failure)."""
    telemetry = Telemetry("caller-runtime", "local")
    try:
        reasons = ("caller_spoke", "no_words", "newer_request", "closing", "budget")
        for reason in reasons:
            telemetry.event("test.delivery", "failure", mode="speech", reason=reason)
        assert [event["reason_code"] for event in telemetry.events] == list(reasons)
        assert "measurement" not in telemetry.events[0]
        with pytest.raises(ValueError, match="unsafe_test_metadata"):
            telemetry.event("test.delivery", "failure", mode="speech", reason="Your invoice")
        with pytest.raises(ValueError, match="unsafe_test_field"):
            telemetry.event(
                "test.delivery",
                "failure",
                mode="speech",
                reason="no_words",
                fields={"answer": "Your invoice"},
            )
    finally:
        telemetry.close()


def test_wait_events_carry_the_count_and_the_times_without_content(caplog):
    """Feature 008 (FR-029): `test.wait` names how a voice wait ended, its remarks and times."""
    telemetry = Telemetry("caller-runtime", "local")
    try:
        for reason in ("answer", "failed", "cancelled", "budget", "closing"):
            for remarks in range(11):
                telemetry.event(
                    "test.wait",
                    "failure" if reason in {"failed", "budget"} else "success",
                    mode="speech",
                    reason=reason,
                    measurement="wait_seconds",
                    value=12.75,
                    fields={"remarks": str(remarks)}
                    | ({"first_remark_seconds": 2.5} if remarks else {}),
                )
        waits = [event for event in telemetry.events if event["event"] == "test.wait"]
        assert len(waits) == 55
        assert set(waits[-1]) == {
            "timestamp",
            "severity",
            "service",
            "environment",
            "event",
            "outcome",
            "correlation_id",
            "trace_id",
            "span_id",
            "kind",
            "reason_code",
            "remarks",
            "first_remark_seconds",
            "measurement",
            "value",
        }
        assert (waits[-1]["measurement"], waits[-1]["value"]) == ("wait_seconds", "12.75")
        assert waits[-1]["first_remark_seconds"] == "2.5"
        assert "first_remark_seconds" not in waits[0] and waits[0]["remarks"] == "0"
        assert {event["remarks"] for event in waits} == {str(count) for count in range(11)}
        for fields in (
            {"remarks": "11"},
            {"remarks": 3},
            {"remarks": "Let the caller know you are still working."},
            {"first_remark_seconds": "2.5"},
            {"first_remark_seconds": True},
            {"first_remark_seconds": -1.0},
            {"first_remark_seconds": float("nan")},
            {"first_remark_seconds": 601.0},
            {"cue": "synthetic-private"},
            {"sound": "played"},
        ):
            with pytest.raises(ValueError, match="unsafe_test_field"):
                telemetry.event(
                    "test.wait", "success", mode="speech", reason="answer", fields=fields
                )
        for measurement in ("first_remark_seconds", "goodbye_seconds"):
            with pytest.raises(ValueError, match="unsafe_test_measurement"):
                telemetry.event(
                    "test.wait",
                    "success",
                    mode="speech",
                    reason="answer",
                    measurement=measurement,
                    value=1,
                )
        # A numeric field belongs to `test.wait` only.
        with pytest.raises(ValueError, match="unsafe_test_field"):
            telemetry.event(
                "test.session.end",
                "success",
                mode="speech",
                reason="inactivity",
                fields={"first_remark_seconds": 2.5},
            )
        with pytest.raises(ValueError):
            telemetry.event("test.wait", "success", mode="speech", reason="remark_spoken")
        assert "still working" not in caplog.text
    finally:
        telemetry.close()


def test_turn_events_hold_only_closed_words_flags_and_durations():
    """`test.turn` (feature 125, FR-014): one entry per turn, without ids or content."""
    telemetry = Telemetry("caller-runtime", "local")
    fields = {
        "delegated": True,
        "estimated": False,
        "start_seconds": 0.7,
        "agents_seconds": 1.3,
        "answer_seconds": 0.35,
        "handover": True,
        "early": True,
        "written_seconds": 2.6,
        "rest_wait_seconds": 0.3,
        "pause_seconds": 0.4,
    }

    def turn(outcome="success", reason="completed", **changes):
        telemetry.event(
            "test.turn",
            outcome,
            mode="speech",
            reason=reason,
            measurement="turn_seconds",
            value=2.35,
            fields=fields | changes,
        )

    try:
        turn()
        turn(reason="interrupted")
        turn("failure", "failed")
        assert [event["reason_code"] for event in telemetry.events] == [
            "completed",
            "interrupted",
            "failed",
        ]
        assert (
            telemetry.events[0].items()
            >= {
                "event": "test.turn",
                "kind": "voice",
                "measurement": "turn_seconds",
                "value": "2.35",
                "delegated": "true",
                "agents_seconds": "1.3",
                "handover": "true",
                "early": "true",
                "written_seconds": "2.6",
                "rest_wait_seconds": "0.3",
                "pause_seconds": "0.4",
            }.items()
        )
        for changes in (
            {"agent": "billing"},
            {"messageId": "text-1"},
            {"delegated": "yes"},
            {"start_seconds": 601.0},
            {"answer_seconds": "0.35"},
            {"early": 1.0},
            {"pause_seconds": 601.0},
            {"rest_wait_seconds": 601.0},
            {"rest_wait_seconds": "It arrives tomorrow."},
            {"written": 2.6},
        ):
            with pytest.raises(ValueError, match="unsafe_test_field"):
                turn(**changes)
        assert len(telemetry.events) == 3
    finally:
        telemetry.close()


def test_the_offer_of_routing_holds_only_the_number_of_agents_left_out():
    """`test.routing.offer` (feature 587, FR-011): no agent and no community is named."""
    telemetry = Telemetry("caller-runtime", "local")

    def offer(value=3, measurement="agents_left_out", fields=None):
        telemetry.event(
            "test.routing.offer",
            "success",
            mode="speech",
            reason="limited",
            measurement=measurement,
            value=value,
            fields=fields,
        )

    try:
        offer()
        offer(200)
        # Only the text about other communities was left out (feature 672).
        offer(0)
        assert telemetry.events[0]["reason_code"] == "limited"
        assert [event["value"] for event in telemetry.events] == ["3", "200", "0"]
        for value in (-1, 201, 2.0):
            with pytest.raises(ValueError, match="unsafe_test_measurement"):
                offer(value)
        with pytest.raises(ValueError, match="unsafe_test_measurement"):
            offer(measurement="agents")
        for fields in ({"agent": "billing"}, {"community": "Billing"}):
            with pytest.raises(ValueError, match="unsafe_test_field"):
                offer(fields=fields)
        assert len(telemetry.events) == 3
    finally:
        telemetry.close()


def test_a_switch_to_text_logs_only_its_result_and_its_time():
    """`test.switch` (feature 121, SC-005): no words and no id."""
    telemetry = Telemetry("caller-runtime", "local")

    def switch(value=0.4, measurement="switch_seconds", fields=None):
        telemetry.event(
            "test.switch",
            "success",
            reason="ready",
            mode="text",
            measurement=measurement,
            value=value,
            fields=fields,
        )

    try:
        switch()
        assert (telemetry.events[0]["kind"], telemetry.events[0]["value"]) == ("text", "0.4")
        with pytest.raises(ValueError, match="unsafe_test_measurement"):
            switch(measurement="turn_seconds")
        with pytest.raises(ValueError, match="unsafe_test_field"):
            switch(fields={"conversation": "c-1"})
        assert len(telemetry.events) == 1
    finally:
        telemetry.close()


def test_the_load_of_the_runtime_has_closed_fields_without_content(caplog):
    line = {
        "conversations": 5,
        "processor_percent": 87.5,
        "processor_limit_known": True,
        "memory_mib": 412,
        "longest_delay_seconds": 0.25,
    }
    telemetry = Telemetry("caller-runtime", "local")
    try:
        telemetry.event("runtime.load", "success", fields=line)
        (event,) = telemetry.events
        assert {name: event[name] for name in line} == {
            "conversations": "5",
            "processor_percent": "87.5",
            "processor_limit_known": "true",
            "memory_mib": "412",
            "longest_delay_seconds": "0.25",
        }
        assert set(event) - set(line) == {
            "timestamp",
            "severity",
            "service",
            "environment",
            "event",
            "outcome",
            "correlation_id",
            "trace_id",
            "span_id",
        }
        for extra in (
            {"caller": "synthetic-private-person"},
            {"conversations": "synthetic-private-person"},
            {"conversations": 1.5},
            {"processor_percent": 601},
            {"longest_delay_seconds": float("nan")},
            {"processor_limit_known": "synthetic-private-person"},
        ):
            with pytest.raises(ValueError, match="^unsafe_test_field$"):
                telemetry.event("runtime.load", "success", fields=line | extra)
        with pytest.raises(ValueError, match="^unsafe_test_metadata$"):
            telemetry.event("runtime.load", "success", mode="speech", reason="ready")
        assert len(telemetry.events) == 1 and "synthetic-private" not in caplog.text
    finally:
        telemetry.close()
